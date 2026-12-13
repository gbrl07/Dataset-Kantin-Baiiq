"""Unit & Integration Tests untuk endpoint Generatif AI POST /api/v1/generate-summary."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api.main import app  # noqa: E402
from src.genai import summary as genai_summary  # noqa: E402

client = TestClient(app)


def _sample_payload(*, with_forecast: bool = True) -> dict:
    payload = {
        "tanggal": "2026-12-13",
        "ringkasan_pesanan": {
            "total_confirmed": 12,
            "total_needs_review": 2,
            "total_porsi_terpesan": 34,
        },
        "rekap_dapur_per_menu": [
            {
                "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
                "nama_menu": "Ayam Penyet Cabe Ijo",
                "kuota_awal": 20,
                "sisa_kuota": 2,
                "total_porsi_dipesan": 18,
            },
            {
                "daily_menu_id": "c2d3e4f5-1111-2222-3333-444455556666",
                "nama_menu": "Sop Kimlo",
                "kuota_awal": 16,
                "sisa_kuota": 0,
                "total_porsi_dipesan": 16,
            },
        ],
        "catatan_khusus": [
            {
                "nama_pemesan": "Melina",
                "nama_menu": "Ayam Penyet Cabe Ijo",
                "jumlah_porsi": 2,
                "catatan_item": "paha, sambal dipisah",
                "catatan_transaksi": "alamat mbr f9/33",
                "metode_antar": "Antar MBR",
            }
        ],
        "forecast_besok": (
            {
                "tanggal": "2026-12-14",
                "estimasi_pesanan": 15,
                "estimasi_porsi": 40,
                "catatan": "Hari Senin cenderung padat di jam pagi.",
            }
            if with_forecast
            else None
        ),
    }
    return payload


def test_generate_summary_gemini_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setenv("GEMINI_TIMEOUT_SECONDS", "10")

    captured: dict = {}

    def fake_call_gemini(**kwargs) -> str:
        captured.update(kwargs)
        return json.dumps(
            {
                "ringkasan_dapur": (
                    "Total 34 porsi dari 12 pesanan terkonfirmasi pada 2026-12-13: "
                    "Ayam Penyet Cabe Ijo 18 porsi dan Sop Kimlo 16 porsi. "
                    "Catatan Melina: Ayam Penyet Cabe Ijo 2 porsi (paha, sambal dipisah)."
                ),
                "ringkasan_pemilik": (
                    "Tercatat 12 pesanan terkonfirmasi (34 porsi) dan 2 pesanan needs_review. "
                    "Sop Kimlo habis (sisa 0), Ayam Penyet Cabe Ijo sisa 2. "
                    "Forecast 2026-12-14 sekitar 15 pesanan (40 porsi)."
                ),
                "poin_penting": [
                    "Total 34 porsi dari 12 pesanan terkonfirmasi.",
                    "Sop Kimlo habis (sisa 0) dan Ayam Penyet Cabe Ijo sisa 2.",
                    "Ada 2 pesanan needs_review yang perlu dicek admin.",
                ],
            }
        )

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_call_gemini)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["tanggal"] == "2026-12-13"
    assert body["source"] == "gemini"
    assert body["model_used"] == "gemini-3.5-flash-lite"
    assert body["fallback_reason"] is None
    assert "34" in body["ringkasan_dapur"]
    assert len(body["poin_penting"]) == 3
    # Pastikan UUID internal tidak dikirim ke prompt Gemini
    assert "b1a2c3d4" not in captured["user_prompt"]


def test_generate_summary_missing_api_key_uses_fallback_without_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "   ")
    called = False

    def should_not_be_called(**kwargs) -> str:
        nonlocal called
        called = True
        return "{}"

    monkeypatch.setattr(genai_summary, "call_gemini_api", should_not_be_called)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert called is False
    assert body["source"] == "fallback"
    assert body["model_used"] == "template-deterministik"
    assert body["fallback_reason"] == "missing_api_key"
    assert "34 porsi" in body["ringkasan_dapur"]
    assert "12 pesanan" in body["ringkasan_pemilik"]


def test_generate_summary_timeout_triggers_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")

    def fake_timeout(**kwargs) -> str:
        raise TimeoutError("Request timed out after 10000 ms")

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_timeout)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "fallback"
    assert body["model_used"] == "template-deterministik"
    assert body["fallback_reason"] == "timeout"
    assert body["poin_penting"]


def test_generate_summary_quota_exceeded_triggers_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")

    class FakeQuotaError(Exception):
        code = 429

    def fake_quota(**kwargs) -> str:
        raise FakeQuotaError("429 RESOURCE_EXHAUSTED: quota exceeded")

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_quota)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "fallback"
    assert body["model_used"] == "template-deterministik"
    assert body["fallback_reason"] == "quota_exceeded"


def test_generate_summary_hallucinated_numbers_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")

    def fake_hallucinated(**kwargs) -> str:
        return json.dumps(
            {
                "ringkasan_dapur": "Total 99 porsi dari 12 pesanan terkonfirmasi harus dimasak hari ini.",
                "ringkasan_pemilik": "Ada 12 pesanan dengan total 99 porsi terjual.",
                "poin_penting": ["Total 99 porsi terjual."],
            }
        )

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_hallucinated)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "fallback"
    assert body["model_used"] == "template-deterministik"
    assert body["fallback_reason"] == "validation_mismatch"
    assert "34" in body["ringkasan_dapur"]
    assert "99" not in body["ringkasan_dapur"]


def test_generate_summary_invalid_json_triggers_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")

    def fake_bad_json(**kwargs) -> str:
        return "Maaf, berikut ringkasan hariannya: bukan JSON valid."

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_bad_json)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "fallback"
    assert body["model_used"] == "template-deterministik"
    assert body["fallback_reason"] == "invalid_json"


def test_generate_summary_minimal_empty_day_and_forecast_payload(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "")

    empty_payload = {
        "tanggal": "2026-12-13",
        "ringkasan_pesanan": {
            "total_confirmed": 0,
            "total_needs_review": 1,
            "total_porsi_terpesan": 0,
        },
        "rekap_dapur_per_menu": [],
    }
    resp_empty = client.post("/api/v1/generate-summary", json=empty_payload)
    assert resp_empty.status_code == 200
    body_empty = resp_empty.json()
    assert body_empty["source"] == "fallback"
    assert body_empty["fallback_reason"] == "missing_api_key"
    assert "Belum ada pesanan terkonfirmasi" in body_empty["ringkasan_dapur"]
    assert "1 pesanan" in body_empty["ringkasan_dapur"]

    # Uji juga payload lengkap dengan forecast_besok pada mode fallback
    resp_full = client.post("/api/v1/generate-summary", json=_sample_payload(with_forecast=True))
    assert resp_full.status_code == 200
    body_full = resp_full.json()
    assert body_full["source"] == "fallback"
    assert "15 pesanan" in body_full["ringkasan_pemilik"]
    assert "40 porsi" in body_full["ringkasan_pemilik"]
    assert any("Melina" in p for p in body_full["poin_penting"])


def test_call_gemini_api_wires_timeout_ms_and_json_config(monkeypatch: pytest.MonkeyPatch) -> None:
    from google import genai

    recorded: dict = {}

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            recorded["model"] = model
            recorded["contents"] = contents
            recorded["config"] = config
            return type("Resp", (), {"text": '{"ringkasan_dapur":"a","ringkasan_pemilik":"b","poin_penting":["c"]}'})()

    class FakeClient:
        def __init__(self, *, api_key, http_options):
            recorded["api_key"] = api_key
            recorded["timeout_ms"] = http_options.timeout
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)

    out = genai_summary.call_gemini_api(
        system_instruction="sys",
        user_prompt="usr",
        api_key="key-123",
        model="gemini-3.5-flash-lite",
        timeout_seconds=10.0,
    )
    assert "ringkasan_dapur" in out
    assert recorded["api_key"] == "key-123"
    assert recorded["timeout_ms"] == 10000
    assert recorded["model"] == "gemini-3.5-flash-lite"
    assert recorded["config"].response_mime_type == "application/json"
    assert recorded["config"].temperature == 0.2


def test_generate_summary_deprecated_model_404_retries_default_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")

    class FakeNotFoundError(Exception):
        code = 404

    attempted_models: list[str] = []

    def fake_call_gemini(**kwargs) -> str:
        attempted_models.append(kwargs["model"])
        if kwargs["model"] == "gemini-2.5-flash":
            raise FakeNotFoundError("404 NOT_FOUND: models/gemini-2.5-flash is no longer available")
        return json.dumps(
            {
                "ringkasan_dapur": (
                    "Total 34 porsi dari 12 pesanan terkonfirmasi pada 2026-12-13: "
                    "Ayam Penyet Cabe Ijo 18 porsi dan Sop Kimlo 16 porsi."
                ),
                "ringkasan_pemilik": "Tercatat 12 pesanan (34 porsi) dan 2 pesanan needs_review.",
                "poin_penting": ["Total 34 porsi dari 12 pesanan terkonfirmasi."],
            }
        )

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_call_gemini)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert attempted_models == ["gemini-2.5-flash", "gemini-3.5-flash-lite"]
    assert body["source"] == "gemini"
    assert body["model_used"] == "gemini-3.5-flash-lite"
    assert body["fallback_reason"] is None


def test_generate_summary_model_not_found_on_default_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    class FakeNotFoundError(Exception):
        code = 404

    def fake_404(**kwargs) -> str:
        raise FakeNotFoundError("404 NOT_FOUND")

    monkeypatch.setattr(genai_summary, "call_gemini_api", fake_404)

    resp = client.post("/api/v1/generate-summary", json=_sample_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["source"] == "fallback"
    assert body["model_used"] == "template-deterministik"
    assert body["fallback_reason"] == "model_not_found"
