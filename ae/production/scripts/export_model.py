"""Ekspor model AI Order Parser terpilih menjadi artefak produksi siap serving FastAPI."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def export_selected_model(
    model_choice: str | None = None,
    out_dir: Path = ROOT_DIR / "artifacts" / "order_parser_v1",
) -> Path:
    report_path = ROOT_DIR / "artifacts" / "evaluation_report.json"
    if not report_path.exists():
        raise FileNotFoundError(
            "artifacts/evaluation_report.json tidak ditemukan. Jalankan scripts/train_eval.py terlebih dahulu."
        )

    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    chosen = model_choice or report["selected_model"]
    src_rel = report["models"][chosen]["locked_test"]["saved_path"]
    src_dir = ROOT_DIR / src_rel
    if not src_dir.exists():
        raise FileNotFoundError(f"Direktori model sumber tidak ditemukan: {src_dir}")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(src_dir, out_dir)

    meta_path = out_dir / "config_meta.json"
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    meta["version"] = "v1.0.0"
    meta["selected_key"] = chosen
    meta["locked_test_metrics"] = report["models"][chosen]["locked_test"]["test_metrics"]
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"Model terpilih '{chosen}' berhasil diekspor ke: {out_dir}")
    return out_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, default=None, choices=["model1_baseline_crf", "model2_indobert"])
    args = parser.parse_args()
    export_selected_model(model_choice=args.model)
