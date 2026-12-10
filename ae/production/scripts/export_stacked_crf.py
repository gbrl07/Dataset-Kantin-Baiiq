"""Mengemas Model 1 (Stacking CRF, ae/fatiyya/model/model1_crf.joblib) menjadi artefak serving.

Keluaran: artifacts/stacked_crf_v1/{model1_crf.joblib, config_meta.json} (~300 KB, boleh di-commit).
Muat di FastAPI:  ORDER_PARSER_MODEL_DIR=artifacts/stacked_crf_v1  (juga dipakai otomatis bila
artifacts/order_parser_v1 tidak ada).

Jalankan:  python scripts/export_stacked_crf.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models import parser_crf as pc  # noqa: E402
from src.models.stacked_crf import StackedCRFOrderParser  # noqa: E402

SUMBER = REPO_ROOT / "ae" / "fatiyya" / "model" / "model1_crf.joblib"
TUJUAN = ROOT_DIR / "artifacts" / "stacked_crf_v1"


def export(src: Path = SUMBER, out_dir: Path = TUJUAN) -> Path:
    model = StackedCRFOrderParser(pc.ParserCRF.muat(src))
    model.save(out_dir, extra_meta={
        "version": "v1.0.0",
        "sumber": "ae/fatiyya/model/model1_crf.joblib (6_model_crf.ipynb bagian 8c)",
        "split": "ae/fatiyya/data_ner/split.csv (dev 279 baris)",
        "post_processing": "src/postprocess_hybrid.py (ke_json + lapisan kontrak produksi)",
    })
    print(f"Diekspor ke {out_dir}")
    return out_dir


if __name__ == "__main__":
    export()
