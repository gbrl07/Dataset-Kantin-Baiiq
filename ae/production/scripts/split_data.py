"""Skrip pembagian dataset anti-leakage (80% Dev 5-Fold CV + 20% Locked Test)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

ROOT_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT_DIR.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.preprocess import clean_waktu, normalize_for_group  # noqa: E402
from src.schema import validate_ground_truth  # noqa: E402


def build_strat_key(df: pd.DataFrame, min_count: int = 5) -> pd.Series:
    """Membangun kunci stratifikasi gabungan dengan penggabungan strata ultra-kecil."""
    fine = (
        df["Kategori_Pesan"].astype(str)
        + "__"
        + df["is_order"].astype(str)
        + "__"
        + df["Tingkat_Kesulitan_Teks"].astype(str)
    )
    counts = fine.value_counts()
    coarse = df["Kategori_Pesan"].astype(str) + "__" + df["is_order"].astype(str)
    merged = fine.where(fine.map(counts) >= min_count, coarse)
    # Pastikan jika masih ada strata < min_count (misal 4 baris Titipan_Staf non-order), tetap valid untuk 5 fold
    # StratifiedGroupKFold mendukung strata < n_splits, tapi penggabungan mengurangi varian
    merged_counts = merged.value_counts()
    return merged.where(merged_counts[merged].values >= 4, df["is_order"].astype(str))


def run_split(
    input_csv: Path = REPO_ROOT / "ds" / "Dataset_Ground_Truth_Final.csv",
    out_dir: Path = ROOT_DIR / "data" / "splits",
    random_state: int = 42,
) -> dict:
    """Memvalidasi dataset GT dan membuat partisi 80/20 + 5-fold CV anti-leakage."""
    df = pd.read_csv(input_csv, dtype=str)
    validate_ground_truth(df, expected_rows=350)

    df = df.copy()
    df["excel_row"] = df.index + 2
    df["Waktu_Clean"] = df["Waktu"].apply(clean_waktu)
    df["is_order"] = df["Target_Menu"].str.strip() != "-"
    df["is_hard_negative"] = (~df["is_order"]) & (df["Kategori_Pesan"] != "Basa_Basi_atau_Tanya")
    df["group_id"] = df["Pesan_Gabungan"].apply(normalize_for_group)
    df["strat_key"] = build_strat_key(df)

    # 1. Split 80% Dev vs 20% Locked Test via StratifiedGroupKFold (5 splits, ambil fold 0 sebagai test)
    outer_cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=random_state)
    splits = list(outer_cv.split(df, y=df["strat_key"], groups=df["group_id"]))
    dev_idx, test_idx = splits[0]

    df_dev = df.iloc[dev_idx].copy().reset_index(drop=True)
    df_test = df.iloc[test_idx].copy().reset_index(drop=True)

    # 2. Buat 5-Fold StratifiedGroupKFold di dalam Dev (280 baris)
    df_dev["strat_key_dev"] = build_strat_key(df_dev, min_count=5)
    inner_cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=random_state)
    df_dev["cv_fold"] = -1
    for fold_num, (_, val_idx) in enumerate(
        inner_cv.split(df_dev, y=df_dev["strat_key_dev"], groups=df_dev["group_id"])
    ):
        df_dev.loc[val_idx, "cv_fold"] = fold_num

    # 3. Validasi ketat anti-leakage
    assert len(df_dev) + len(df_test) == 350, "Total baris dev + test harus 350!"
    assert (df_dev["cv_fold"] >= 0).all(), "Semua baris dev harus memiliki cv_fold >= 0!"

    dev_groups = set(df_dev["group_id"])
    test_groups = set(df_test["group_id"])
    overlap_outer = dev_groups.intersection(test_groups)
    assert len(overlap_outer) == 0, f"Ditemukan leakage group_id antara dev dan test: {overlap_outer}"

    # Pastikan pasangan duplikat Excel 136 & 254 berada pada partisi yang sama
    dup_in_dev = set(df_dev["excel_row"]).intersection({136, 254})
    dup_in_test = set(df_test["excel_row"]).intersection({136, 254})
    assert len(dup_in_dev) in (0, 2) and len(dup_in_test) in (0, 2), (
        f"Duplikat Excel 136 & 254 terpecah! dev={dup_in_dev}, test={dup_in_test}"
    )

    # Pastikan tidak ada leakage antar fold CV
    for f1 in range(5):
        g1 = set(df_dev.loc[df_dev["cv_fold"] == f1, "group_id"])
        for f2 in range(f1 + 1, 5):
            g2 = set(df_dev.loc[df_dev["cv_fold"] == f2, "group_id"])
            assert len(g1.intersection(g2)) == 0, f"Leakage antar fold {f1} dan {f2}!"

    out_dir.mkdir(parents=True, exist_ok=True)
    dev_path = out_dir / "dev.csv"
    test_path = out_dir / "test.csv"
    summary_path = out_dir / "split_summary.json"

    df_dev.drop(columns=["strat_key", "strat_key_dev"]).to_csv(dev_path, index=False)
    df_test.drop(columns=["strat_key"]).to_csv(test_path, index=False)

    summary = {
        "total_rows": int(len(df)),
        "dev_rows": int(len(df_dev)),
        "test_rows": int(len(df_test)),
        "zero_group_leakage_dev_test": True,
        "dup_rows_136_254_location": "dev" if len(dup_in_dev) == 2 else "test",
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
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    return summary


if __name__ == "__main__":
    res = run_split()
    print("=== SPLIT ANTI-LEAKAGE SELESAI ===")
    print(json.dumps(res, indent=2, ensure_ascii=False))
