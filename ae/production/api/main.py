"""FastAPI Microservice untuk AI Order Parser Kantin Baiiq MBR (siap konsumsi backend Express)."""

from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi import FastAPI, HTTPException

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT_DIR / ".env")
except ImportError:
    pass

from src.genai.summary import generate_daily_summary  # noqa: E402
from src.schema import (  # noqa: E402
    BatchOrderParseRequest,
    BatchOrderParseResponse,
    GenerateSummaryRequest,
    GenerateSummaryResponse,
    OrderParseRequest,
    OrderParseResponse,
)

# Model di-import saat dimuat (lazy) agar container CPU dengan stacked_crf tidak butuh torch/transformers.
# Default: artifacts/order_parser_v1 bila ada, selain itu artifacts/stacked_crf_v1 (Model 1, ~300 KB, ikut di Git).
_ORDER_PARSER_V1 = ROOT_DIR / "artifacts" / "order_parser_v1"
DEFAULT_MODEL_DIR = _ORDER_PARSER_V1 if _ORDER_PARSER_V1.exists() else ROOT_DIR / "artifacts" / "stacked_crf_v1"
_STATE: dict[str, Any] = {"model": None, "meta": {}}


def load_parser_from_dir(model_dir: Path) -> tuple[Any, dict[str, Any]]:
    meta_path = model_dir / "config_meta.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"config_meta.json tidak ditemukan di {model_dir}")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    mtype = meta.get("model_type")
    if mtype == "stacked_crf":
        from src.models.stacked_crf import StackedCRFOrderParser

        model = StackedCRFOrderParser.load(model_dir)
    elif mtype == "baseline_crf":
        from src.models.baseline_crf import BaselineCRFOrderParser

        model = BaselineCRFOrderParser.load(model_dir)
    elif mtype == "indobert_two_stage":
        from src.models.neural_parser import IndoBERTOrderParser

        quantize_cpu = os.getenv("QUANTIZE_CPU", "false").lower() == "true"
        model = IndoBERTOrderParser.load(model_dir, quantize_cpu=quantize_cpu)
    else:
        raise ValueError(f"Tipe model tidak dikenali: {mtype}")
    return model, meta


@asynccontextmanager
async def lifespan(_: FastAPI):
    model_dir = Path(os.getenv("ORDER_PARSER_MODEL_DIR", str(DEFAULT_MODEL_DIR)))
    if model_dir.exists():
        model, meta = load_parser_from_dir(model_dir)
        _STATE["model"] = model
        _STATE["meta"] = meta
    yield
    _STATE["model"] = None
    _STATE["meta"] = {}


app = FastAPI(
    title="Kantin Baiiq MBR — AI Order Parser API",
    version="1.0.0",
    description="Microservice ekstraksi entitas pesanan WhatsApp open-vocabulary untuk backend Express.",
    lifespan=lifespan,
    docs_url=None,
)

SWAGGER_CDN = "https://cdnjs.cloudflare.com/ajax/libs/swagger-ui/5.17.14"


@app.get("/docs", include_in_schema=False)
def swagger_ui():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} — Swagger UI",
        swagger_js_url=f"{SWAGGER_CDN}/swagger-ui-bundle.js",
        swagger_css_url=f"{SWAGGER_CDN}/swagger-ui.css",
    )

def _get_model() -> Any:
    if _STATE["model"] is None:
        model_dir = Path(os.getenv("ORDER_PARSER_MODEL_DIR", str(DEFAULT_MODEL_DIR)))
        if not model_dir.exists():
            raise HTTPException(
                status_code=503,
                detail="Artefak model belum tersedia. Jalankan scripts/train_eval.py dan scripts/export_model.py.",
            )
        model, meta = load_parser_from_dir(model_dir)
        _STATE["model"] = model
        _STATE["meta"] = meta
    return _STATE["model"]


@app.get("/health")
def health() -> dict[str, Any]:
    model_dir = Path(os.getenv("ORDER_PARSER_MODEL_DIR", str(DEFAULT_MODEL_DIR)))
    loaded = _STATE["model"] is not None or model_dir.exists()
    return {
        "status": "ok" if loaded else "model_missing",
        "model_type": _STATE["meta"].get("model_type"),
        "version": _STATE["meta"].get("version", "v1.0.0"),
    }


@app.post("/api/v1/parse-order", response_model=OrderParseResponse)
def parse_order(req: OrderParseRequest) -> OrderParseResponse:
    model = _get_model()
    ctx = [c.model_dump() for c in req.context_messages] if req.context_messages else None
    return model.predict_one(
        pesan=req.pesan,
        pengirim=req.pengirim,
        daily_active_menu=req.daily_active_menu,
        context_messages=ctx,
    )


@app.post("/api/v1/parse-batch", response_model=BatchOrderParseResponse)
def parse_batch(req: BatchOrderParseRequest) -> BatchOrderParseResponse:
    model = _get_model()
    results = []
    for item in req.requests:
        ctx = [c.model_dump() for c in item.context_messages] if item.context_messages else None
        results.append(
            model.predict_one(
                pesan=item.pesan,
                pengirim=item.pengirim,
                daily_active_menu=item.daily_active_menu,
                context_messages=ctx,
            )
        )
    return BatchOrderParseResponse(results=results, total=len(results))


@app.post(
    "/api/v1/generate-summary",
    response_model=GenerateSummaryResponse,
    summary="Generate Rekap Harian Dapur & Pemilik (Generatif AI + Fallback)",
    description=(
        "Menghasilkan ringkasan operasional harian untuk dapur dan pemilik Kantin Baiiq MBR "
        "menggunakan Google Gemini API dengan validasi angka anti-halusinasi dan mekanisme "
        "graceful fallback template deterministik."
    ),
)
def generate_summary(req: GenerateSummaryRequest) -> GenerateSummaryResponse:
    return generate_daily_summary(req)
