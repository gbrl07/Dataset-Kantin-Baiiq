"""Menerapkan SPLIT RESMI tim AE ke data/splits/ (keputusan 9 Des 2026).

Sumber tunggal split: ae/fatiyya/data_ner/split.csv (dev 279 / test 71, 5 fold di dev,
random_state=42, group-aware). Label diambil dari ds/Dataset_Ground_Truth_Final.csv TERBARU
(memuat perbaikan baris 5, 123, 283), jadi dev.csv/test.csv di sini selalu sinkron dengan DS.

Format keluaran sama dengan scripts/split_data.py (kolom excel_row, Waktu_Clean, is_order,
is_hard_negative, group_id, cv_fold) sehingga train_eval.py & tests/ tetap berjalan.
scripts/split_data.py TIDAK dipakai lagi untuk membuat split.

Jalankan:  python scripts/sync_split_resmi.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.preprocess import clean_waktu, normalize_for_group  # noqa: E402
from src.schema import validate_ground_truth  # noqa: E402

SPLIT_RESMI = REPO_ROOT / "ae" / "fatiyya" / "data_ner" / "split.csv"
GT_CSV = REPO_ROOT / "ds" / "Dataset_Ground_Truth_Final.csv"


def run_sync(
    split_csv: Path = SPLIT_RESMI,
    input_csv: Path = GT_CSV,
    out_dir: Path = ROOT_DIR / "data" / "splits",
) -> dict:
    df = pd.read_csv(input_csv, dtype=str)
    validate_ground_truth(df, expected_rows=350)

    df = df.copy()
    df["excel_row"] = df.index + 2
    df["Waktu_Clean"] = df["Waktu"].apply(clean_waktu)
    df["is_order"] = df["Target_Menu"].str.strip() != "-"
    df["is_hard_negative"] = (~df["is_order"]) & (df["Kategori_Pesan"] != "Basa_Basi_atau_Tanya")
    df["group_id"] = df["Pesan_Gabungan"].apply(normalize_for_group)

    sp = pd.read_csv(split_csv)
    assert len(sp) == 350 and sp["baris_excel"].is_unique, "split.csv harus 350 baris unik"
    sp = sp.rename(columns={"baris_excel": "excel_row", "fold": "cv_fold"})
    df = df.merge(sp[["excel_row", "split", "cv_fold"]], on="excel_row", how="left", validate="1:1")
    assert df["split"].notna().all(), "Ada baris GT yang tidak ada di split.csv"

    df_dev = df[df["split"] == "dev"].drop(columns="split").reset_index(drop=True)
    df_test = df[df["split"] == "test"].drop(columns=["split", "cv_fold"]).reset_index(drop=True)

    # Validasi anti-leakage (aturan yang sama dengan split_data.py)
    assert len(df_dev) + len(df_test) == 350
    assert (df_dev["cv_fold"] >= 0).all()
    overlap = set(df_dev["group_id"]) & set(df_test["group_id"])
    assert not overlap, f"Leakage group_id dev-test: {overlap}"
    for f1 in range(5):
        g1 = set(df_dev.loc[df_dev["cv_fold"] == f1, "group_id"])
        for f2 in range(f1 + 1, 5):
            g2 = set(df_dev.loc[df_dev["cv_fold"] == f2, "group_id"])
            assert not (g1 & g2), f"Leakage antar fold {f1} dan {f2}"
    dup_dev = set(df_dev["excel_row"]) & {136, 254}
    assert len(dup_dev) in (0, 2), "Duplikat Excel 136 & 254 terpecah"

    out_dir.mkdir(parents=True, exist_ok=True)
    df_dev.to_csv(out_dir / "dev.csv", index=False)
    df_test.to_csv(out_dir / "test.csv", index=False)

    summary = {
        "sumber_split": "ae/fatiyya/data_ner/split.csv (split resmi tim AE, disepakati 9 Des 2026)",
        "sumber_label": "ds/Dataset_Ground_Truth_Final.csv",
        "total_rows": int(len(df)),
        "dev_rows": int(len(df_dev)),
        "test_rows": int(len(df_test)),
        "zero_group_leakage_dev_test": True,
        "dup_rows_136_254_location": "dev" if dup_dev else "test",
        "dev_stats": {
            "is_order_true": int(df_dev["is_order"].sum()),
            "is_order_false": int((~df_dev["is_order"]).sum()),
            "hard_negative": int(df_dev["is_hard_negative"].sum()),
            "kategori": df_dev["Kategori_Pesan"].value_counts().to_dict(),
            "kesulitan": df_dev["Tingkat_Kesulitan_Teks"].value_counts().to_dict(),
            "cv_fold_sizes": {int(k): int(v) for k, v in df_dev["cv_fold"].value_counts().sort_index().items()},
        },
        "test_stats": {
            "is_order_true": int(df_test["is_order"].sum()),
            "is_order_false": int((~df_test["is_order"]).sum()),
            "hard_negative": int(df_test["is_hard_negative"].sum()),
            "kategori": df_test["Kategori_Pesan"].value_counts().to_dict(),
            "kesulitan": df_test["Tingkat_Kesulitan_Teks"].value_counts().to_dict(),
        },
    }
    with open(out_dir / "split_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    return summary


if __name__ == "__main__":
    res = run_sync()
    print("=== SPLIT RESMI DITERAPKAN ===")
    print(json.dumps(res, indent=2, ensure_ascii=False))
