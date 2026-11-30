"""Group-aware stratified 80:20 split for Dataset_Ground_Truth_Final.csv."""

import math
import pandas as pd


INPUT_CSV = "Dataset_Ground_Truth_Final.csv"
TRAIN_CSV = "train_ground_truth.csv"
TEST_CSV = "test_ground_truth.csv"
RANDOM_STATE = 42
TEST_RATIO = 0.20


def build_strata_series(df: pd.DataFrame) -> pd.Series:
    """Build combined stratification label from category, difficulty, and order validity."""
    is_valid_order = (df["Target_Menu"].str.strip() != "-").astype(str)
    return (
        df["Kategori_Pesan"].str.strip()
        + "|"
        + df["Tingkat_Kesulitan_Teks"].str.strip()
        + "|"
        + is_valid_order
    )


def allocate_test_quotas(
    strata: pd.Series,
    eligible_counts: pd.Series,
    total_test: int,
    test_ratio: float,
) -> dict[str, int]:
    """Allocate integer test counts per stratum via largest-remainder apportionment."""
    stratum_sizes = strata.value_counts()
    quotas: dict[str, int] = {}
    remainders: list[tuple[float, int, str]] = []

    for stratum, total_count in stratum_sizes.items():
        exact = total_count * test_ratio
        base = min(math.floor(exact), int(eligible_counts.get(stratum, 0)))
        quotas[stratum] = base
        remainders.append((exact - base, int(total_count), str(stratum)))

    remaining = total_test - sum(quotas.values())
    # Break ties deterministically by larger stratum size, then stratum name.
    remainders.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)

    for _, _, stratum in remainders:
        if remaining <= 0:
            break
        cap = int(eligible_counts.get(stratum, 0))
        if quotas[stratum] < cap:
            quotas[stratum] += 1
            remaining -= 1

    if remaining != 0:
        raise RuntimeError(f"Unable to allocate exact test size {total_test}; remaining={remaining}")

    return quotas


def group_aware_stratified_split(
    df: pd.DataFrame,
    test_ratio: float = TEST_RATIO,
    random_state: int = RANDOM_STATE,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split dataset 80:20 while keeping identical Pesan_Gabungan groups intact in train."""
    strata = build_strata_series(df)
    msg_counts = df["Pesan_Gabungan"].value_counts()
    duplicate_msgs = set(msg_counts[msg_counts > 1].index)

    is_unique_msg = ~df["Pesan_Gabungan"].isin(duplicate_msgs)
    eligible_counts = strata[is_unique_msg].value_counts()

    total_test = round(len(df) * test_ratio)
    quotas = allocate_test_quotas(strata, eligible_counts, total_test, test_ratio)

    test_indices: list[int] = []
    for stratum in sorted(quotas):
        quota = quotas[stratum]
        if quota == 0:
            continue
        candidates = df.index[(strata == stratum) & is_unique_msg]
        sampled = candidates.to_series().sample(n=quota, random_state=random_state)
        test_indices.extend(sampled.tolist())

    test_idx_set = set(test_indices)
    train_mask = ~df.index.isin(test_idx_set)

    df_train = df.loc[train_mask].sample(frac=1, random_state=random_state).reset_index(drop=True)
    df_test = df.loc[df.index.isin(test_idx_set)].sample(frac=1, random_state=random_state).reset_index(drop=True)
    return df_train, df_test


def validate_split(df_orig: pd.DataFrame, df_train: pd.DataFrame, df_test: pd.DataFrame) -> None:
    """Assert dimensions, zero NaNs, exact schema, and zero Pesan_Gabungan leakage."""
    expected_cols = list(df_orig.columns)
    assert df_train.shape == (280, 10), f"Dimensi train salah: {df_train.shape}"
    assert df_test.shape == (70, 10), f"Dimensi test salah: {df_test.shape}"
    assert list(df_train.columns) == expected_cols, "Kolom train berubah!"
    assert list(df_test.columns) == expected_cols, "Kolom test berubah!"
    assert int(df_train.isna().sum().sum()) == 0, "Ditemukan NaN pada train!"
    assert int(df_test.isna().sum().sum()) == 0, "Ditemukan NaN pada test!"

    train_msgs = set(df_train["Pesan_Gabungan"])
    test_msgs = set(df_test["Pesan_Gabungan"])
    overlap = train_msgs & test_msgs
    assert len(overlap) == 0, f"Ditemukan kebocoran data pada Pesan_Gabungan: {overlap}"

    msg_counts = df_orig["Pesan_Gabungan"].value_counts()
    dup_msgs = set(msg_counts[msg_counts > 1].index)
    assert dup_msgs.issubset(train_msgs), "Pesan duplikat harus berada di dalam train!"
    assert dup_msgs.isdisjoint(test_msgs), "Pesan duplikat tidak boleh masuk ke test!"


def print_distribution_comparison(df_orig: pd.DataFrame, df_train: pd.DataFrame, df_test: pd.DataFrame) -> None:
    """Print side-by-side count and percentage distributions across Full, Train, and Test."""
    def _status_label(df: pd.DataFrame) -> pd.Series:
        return df["Target_Menu"].str.strip().ne("-").map({True: "Valid_Order", False: "Negative_Sample"})

    sections = [
        ("Status Pesanan (Valid vs Negative Sample)", _status_label(df_orig), _status_label(df_train), _status_label(df_test)),
        ("Kategori_Pesan", df_orig["Kategori_Pesan"], df_train["Kategori_Pesan"], df_test["Kategori_Pesan"]),
        ("Tingkat_Kesulitan_Teks", df_orig["Tingkat_Kesulitan_Teks"], df_train["Tingkat_Kesulitan_Teks"], df_test["Tingkat_Kesulitan_Teks"]),
    ]

    for title, s_full, s_train, s_test in sections:
        table = pd.DataFrame({
            "Full_n": s_full.value_counts(),
            "Full_%": (s_full.value_counts(normalize=True) * 100).round(2),
            "Train_n": s_train.value_counts(),
            "Train_%": (s_train.value_counts(normalize=True) * 100).round(2),
            "Test_n": s_test.value_counts(),
            "Test_%": (s_test.value_counts(normalize=True) * 100).round(2),
        }).fillna(0)
        for col in ("Full_n", "Train_n", "Test_n"):
            table[col] = table[col].astype(int)
        print(f"\n=== {title} ===")
        print(table.to_string())


def main() -> None:
    df = pd.read_csv(INPUT_CSV, dtype=str)
    df_train, df_test = group_aware_stratified_split(df)
    validate_split(df, df_train, df_test)

    df_train.to_csv(TRAIN_CSV, index=False)
    df_test.to_csv(TEST_CSV, index=False)

    # Re-read exported CSVs with dtype=str to confirm persisted outputs pass all assertions.
    train_check = pd.read_csv(TRAIN_CSV, dtype=str)
    test_check = pd.read_csv(TEST_CSV, dtype=str)
    validate_split(df, train_check, test_check)

    print(f"Split berhasil: {TRAIN_CSV} {train_check.shape}, {TEST_CSV} {test_check.shape}")
    print("Validasi assert LOLOS: 0 NaN, 0 irisan Pesan_Gabungan, seluruh duplikat berada di train.")
    print_distribution_comparison(df, train_check, test_check)


if __name__ == "__main__":
    main()
