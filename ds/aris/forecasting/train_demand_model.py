"""
Model Prediksi Permintaan Harian — UMKM Kantin Baiiq MBR
========================================================
Program Capstone Asah 2026 (Tim A26-CS265 — Path Data Science, Side Quest #3)

Tujuan:
1. Mengagregasi Dataset_Pesanan_Bersih_Full.csv menjadi jumlah transaksi per hari aktif.
2. Melakukan Feature Engineering (fitur kalender + fitur historis lag & rolling mean).
3. Membagi data secara kronologis (80% hari awal = Train, 20% hari terakhir = Test)
   agar TIDAK terjadi data leakage dari masa depan.
4. Membandingkan 3 model (Baseline Rata-rata Hari, Ridge Regression, Random Forest)
   beserta evaluasi dampak Feature Engineering (MAE & RMSE).
5. Menyimpan hasil evaluasi dan estimasi kuota porsi per kategori kuliner ke JSON/CSV
   agar dapat ditampilkan di Dasbor Streamlit maupun diakses Tim Full-Stack.

Cara menjalankan dari terminal (di root repositori Dataset-Kantin-Baiiq):
    py ds/aris/forecasting/train_demand_model.py
"""

from pathlib import Path
import json

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

# ==============================================================================
# 1. KONFIGURASI PATH & KONSTANTA
# ==============================================================================
OUTPUT_DIR = Path(__file__).resolve().parent
ARIS_DIR = OUTPUT_DIR.parent
DS_DIR = ARIS_DIR.parent
INPUT_FULL_CSV = DS_DIR / "Dataset_Pesanan_Bersih_Full.csv"
INPUT_GT_CSV = DS_DIR / "Dataset_Ground_Truth_Final.csv"

RANDOM_STATE = 42

MAP_HARI_ID = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}


# ==============================================================================
# 2. PEMUATAN DATA & AGREGASI HARIAN
# ==============================================================================
def muat_dan_agregasi_harian(csv_path: Path) -> pd.DataFrame:
    """
    Memuat Dataset_Pesanan_Bersih_Full.csv, membersihkan karakter Unicode \u202f,
    mem-parsing tanggal format M/D/YY, lalu menghitung jumlah transaksi per hari aktif.
    """
    df = pd.read_csv(csv_path, dtype=str)

    # Normalisasi wajib karakter Narrow No-Break Space (\u202f)
    df["Waktu_Clean"] = (
        df["Waktu"].astype(str).str.replace("\u202f", " ", regex=False).str.strip()
    )
    df["Timestamp"] = pd.to_datetime(
        df["Tanggal"].astype(str).str.strip() + " " + df["Waktu_Clean"],
        format="%m/%d/%y %I:%M %p",
        errors="raise",
    )
    df["Tanggal_Date"] = df["Timestamp"].dt.normalize()

    # Agregasi: 1 baris = 1 hari operasional aktif
    harian = (
        df.groupby("Tanggal_Date")
        .agg(
            Jumlah_Transaksi=("Pesan_Gabungan", "count"),
            Pelanggan_Unik=("Pengirim_Bersih", "nunique"),
        )
        .reset_index()
        .sort_values("Tanggal_Date")
        .reset_index(drop=True)
    )
    return harian


# ==============================================================================
# 3. FEATURE ENGINEERING (KALENDER + HISTORIS LAG/ROLLING)
# ==============================================================================
def buat_fitur(harian: pd.DataFrame) -> pd.DataFrame:
    """
    Membuat fitur prediktor tanpa kebocoran data masa depan (shift(1) untuk fitur historis):
    - Fitur Kalender: hari_ke (0=Senin..6=Minggu), bulan, is_akhir_pekan, is_ramadan.
    - Fitur Historis (Lag & Rolling): transaksi 1 hari aktif sebelumnya (lag_1),
      rata-rata 3 hari aktif sebelumnya (rolling_3), dan rata-rata 7 hari aktif sebelumnya (rolling_7).
    """
    df = harian.copy()

    # Fitur Kalender
    df["hari_ke"] = df["Tanggal_Date"].dt.dayofweek
    df["nama_hari"] = df["hari_ke"].map(MAP_HARI_ID)
    df["bulan"] = df["Tanggal_Date"].dt.month
    df["is_akhir_pekan"] = df["hari_ke"].isin([5, 6]).astype(int)

    # Periode Ramadan 2026 (Februari–Maret 2026 sesuai temuan EDA Q1)
    df["is_ramadan"] = (
        (df["Tanggal_Date"] >= "2026-02-18") & (df["Tanggal_Date"] <= "2026-03-20")
    ).astype(int)

    # Fitur Historis (WAJIB pakai shift(1) agar hanya melihat masa lalu, bukan hari target!)
    df["lag_1"] = df["Jumlah_Transaksi"].shift(1)
    df["rolling_3"] = df["Jumlah_Transaksi"].shift(1).rolling(window=3, min_periods=1).mean()
    df["rolling_7"] = df["Jumlah_Transaksi"].shift(1).rolling(window=7, min_periods=1).mean()

    # Hapus 1 baris paling awal karena belum punya lag_1
    df = df.dropna(subset=["lag_1"]).reset_index(drop=True)
    return df


def hitung_rasio_porsi_ground_truth(gt_path: Path) -> dict:
    """
    Menghitung rata-rata porsi per transaksi dari Dataset_Ground_Truth_Final.csv
    agar prediksi jumlah transaksi dapat dikonversi menjadi estimasi porsi masakan.
    """
    df_gt = pd.read_csv(gt_path, dtype=str)
    valid = df_gt[df_gt["Target_Menu"].str.strip() != "-"].copy()

    total_porsi = 0
    for _, row in valid.iterrows():
        qtys = [int(q.strip()) for q in str(row["Target_Jumlah_Porsi"]).split("|")]
        total_porsi += sum(qtys)

    rata_porsi_per_tx = total_porsi / len(valid)
    return {
        "jumlah_order_valid_gt": int(len(valid)),
        "rata_rata_porsi_per_transaksi": round(rata_porsi_per_tx, 2),
        # Proporsi kehadiran kategori utama dari hasil EDA Q5 (untuk estimasi kuota dapur)
        "proporsi_kategori_utama": {
            "Lauk Ayam": 0.615,
            "Sayur & Kuah": 0.565,
            "Gorengan/Pendamping": 0.502,
            "Lauk Ikan/Seafood": 0.449,
        },
    }


# ==============================================================================
# 4. PELATIHAN, PERBANDINGAN MODEL, & EVALUASI TEMPORAL (80% TRAIN / 20% TEST)
# ==============================================================================
def evaluasi_prediksi(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """Menghitung MAE (Mean Absolute Error) dan RMSE (Root Mean Squared Error)."""
    mae = mean_absolute_error(y_true, y_pred)
    rmse = root_mean_squared_error(y_true, y_pred)
    return {"MAE": round(float(mae), 2), "RMSE": round(float(rmse), 2)}


def main() -> None:
    print("1. Memuat data & mengagregasi transaksi harian...")
    harian = muat_dan_agregasi_harian(INPUT_FULL_CSV)
    df_feat = buat_fitur(harian)
    print(f"   -> Total hari operasional siap latih/uji: {len(df_feat)} hari aktif.")

    # Pembagian Kronologis (Time-Based Split: 80% awal = Train, 20% akhir = Test)
    batas_split = int(len(df_feat) * 0.80)
    train_df = df_feat.iloc[:batas_split].copy()
    test_df = df_feat.iloc[batas_split:].copy()

    assert train_df["Tanggal_Date"].max() < test_df["Tanggal_Date"].min(), (
        "Data leakage terdeteksi: rentang tanggal train & test bertumpuk!"
    )

    y_train = train_df["Jumlah_Transaksi"].values
    y_test = test_df["Jumlah_Transaksi"].values

    fitur_kalender = ["hari_ke", "bulan", "is_akhir_pekan", "is_ramadan"]
    fitur_lengkap = fitur_kalender + ["lag_1", "rolling_3", "rolling_7"]

    hasil_eval = []

    # --- Model 1: Baseline (Rata-rata Historis per Hari di Data Train) ---
    rata_per_hari = train_df.groupby("hari_ke")["Jumlah_Transaksi"].mean().to_dict()
    rata_global = float(train_df["Jumlah_Transaksi"].mean())
    pred_baseline = test_df["hari_ke"].map(rata_per_hari).fillna(rata_global).values
    metrik_base = evaluasi_prediksi(y_test, pred_baseline)
    hasil_eval.append(
        {
            "Model": "1. Baseline (Rata-rata per Hari)",
            "Set_Fitur": "Hari dalam Minggu",
            "MAE": metrik_base["MAE"],
            "RMSE": metrik_base["RMSE"],
        }
    )

    # --- Model 2A: Ridge Regression (Hanya Fitur Kalender — Sebelum Feature Engineering Historis) ---
    ridge_cal = Ridge(alpha=1.0, random_state=RANDOM_STATE)
    ridge_cal.fit(train_df[fitur_kalender], y_train)
    pred_ridge_cal = np.clip(ridge_cal.predict(test_df[fitur_kalender]), 1, None)
    metrik_rc = evaluasi_prediksi(y_test, pred_ridge_cal)
    hasil_eval.append(
        {
            "Model": "2A. Ridge Regression (Tanpa Lag/Rolling)",
            "Set_Fitur": "Kalender (4 fitur)",
            "MAE": metrik_rc["MAE"],
            "RMSE": metrik_rc["RMSE"],
        }
    )

    # --- Model 2B: Ridge Regression (Fitur Lengkap — Setelah Feature Engineering) ---
    ridge_full = Ridge(alpha=1.0, random_state=RANDOM_STATE)
    ridge_full.fit(train_df[fitur_lengkap], y_train)
    pred_ridge_full = np.clip(ridge_full.predict(test_df[fitur_lengkap]), 1, None)
    metrik_rf_lin = evaluasi_prediksi(y_test, pred_ridge_full)
    hasil_eval.append(
        {
            "Model": "2B. Ridge Regression (Fitur Lengkap)",
            "Set_Fitur": "Kalender + Lag & Rolling (7 fitur)",
            "MAE": metrik_rf_lin["MAE"],
            "RMSE": metrik_rf_lin["RMSE"],
        }
    )

    # --- Model 3: Random Forest Regressor (Fitur Lengkap) ---
    rf_model = RandomForestRegressor(
        n_estimators=150, max_depth=6, min_samples_leaf=4, random_state=RANDOM_STATE
    )
    rf_model.fit(train_df[fitur_lengkap], y_train)
    pred_rf = np.clip(rf_model.predict(test_df[fitur_lengkap]), 1, None)
    metrik_rf = evaluasi_prediksi(y_test, pred_rf)
    hasil_eval.append(
        {
            "Model": "3. Random Forest Regressor (Fitur Lengkap)",
            "Set_Fitur": "Kalender + Lag & Rolling (7 fitur)",
            "MAE": metrik_rf["MAE"],
            "RMSE": metrik_rf["RMSE"],
        }
    )

    df_eval = pd.DataFrame(hasil_eval).sort_values("MAE").reset_index(drop=True)
    model_terbaik = df_eval.iloc[0]["Model"]

    # Pilih prediksi terbaik untuk grafik aktual vs prediksi pada data uji
    peta_prediksi = {
        "1. Baseline (Rata-rata per Hari)": pred_baseline,
        "2A. Ridge Regression (Tanpa Lag/Rolling)": pred_ridge_cal,
        "2B. Ridge Regression (Fitur Lengkap)": pred_ridge_full,
        "3. Random Forest Regressor (Fitur Lengkap)": pred_rf,
    }
    test_df["Prediksi_Terbaik"] = np.round(peta_prediksi[model_terbaik], 1)

    # Simpan semua artefak ke folder forecasting/
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df_eval.to_csv(OUTPUT_DIR / "evaluasi_model.csv", index=False, encoding="utf-8")

    df_uji_export = test_df[
        ["Tanggal_Date", "nama_hari", "Jumlah_Transaksi", "Prediksi_Terbaik"]
    ].copy()
    df_uji_export["Tanggal_Date"] = df_uji_export["Tanggal_Date"].dt.strftime("%Y-%m-%d")
    df_uji_export.to_csv(OUTPUT_DIR / "prediksi_data_uji.csv", index=False, encoding="utf-8")

    # Rata-rata transaksi per hari (untuk referensi simulator kuota di Streamlit)
    rata_hari_semua = (
        df_feat.groupby("nama_hari")["Jumlah_Transaksi"].mean().round(1).to_dict()
    )
    rasio_gt = hitung_rasio_porsi_ground_truth(INPUT_GT_CSV)

    ringkasan = {
        "periode_train": {
            "mulai": str(train_df["Tanggal_Date"].min().date()),
            "akhir": str(train_df["Tanggal_Date"].max().date()),
            "jumlah_hari": int(len(train_df)),
        },
        "periode_test": {
            "mulai": str(test_df["Tanggal_Date"].min().date()),
            "akhir": str(test_df["Tanggal_Date"].max().date()),
            "jumlah_hari": int(len(test_df)),
        },
        "model_terbaik": model_terbaik,
        "tabel_evaluasi": df_eval.to_dict(orient="records"),
        "koefisien_ridge_lengkap": {
            "intercept": round(float(ridge_full.intercept_), 4),
            "koefisien": {
                k: round(float(v), 4) for k, v in zip(fitur_lengkap, ridge_full.coef_)
            },
        },
        "rata_transaksi_per_hari": rata_hari_semua,
        "referensi_porsi_gt": rasio_gt,
        "keterbatasan_model": [
            "Model memprediksi jumlah transaksi harian dari pola kalender & tren 7 hari terakhir, "
            "belum memasukkan variasi daftar menu harian spesifik (rotating daily menu).",
            "Belum memasukkan faktor eksternal seperti cuaca hujan di Bogor atau tanggal merah nasional.",
            "Hasil estimasi bersifat pendukung keputusan (decision support) dan tetap memerlukan "
            "konfirmasi pemilik Kantin Baiiq MBR sebelum menentukan kuota masak final.",
        ],
    }

    (OUTPUT_DIR / "hasil_prediksi.json").write_text(
        json.dumps(ringkasan, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("2. Hasil Perbandingan Model pada Data Uji (20% Hari Terakhir):")
    print(df_eval.to_string(index=False))
    print(f"\n3. Model Terbaik (MAE terendah): {model_terbaik}")
    print(f"   -> Output tersimpan di: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
