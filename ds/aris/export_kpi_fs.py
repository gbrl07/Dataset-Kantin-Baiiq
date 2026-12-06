"""
Skrip Ekspor KPI Referensi untuk Dashboard Tim Full-Stack (fs/)
===============================================================
Program Capstone Asah 2026 (Tim A26-CS265 — Path Data Science)

Menghasilkan file `ds/aris/kpi_referensi_fs.json` sesuai target `ds/ROADMAP_DS.md`:
1. Daftar 8 kategori kuliner standar + Top 5 menu terpopuler per kategori.
2. Indikator jam sibuk (08:00–09:59 WIB) & rata-rata transaksi/porsi harian.
3. Estimasi kuota masakan awal per hari (Senin–Minggu) dari hasil forecasting.

Cara menjalankan dari root repositori Dataset-Kantin-Baiiq:
    py ds/aris/export_kpi_fs.py
"""

from collections import Counter
from pathlib import Path
import json
import re

import pandas as pd

# ==============================================================================
# 1. KONFIGURASI PATH (MEMBACA LANGSUNG DARI SSOT ds/)
# ==============================================================================
ARIS_DIR = Path(__file__).resolve().parent
DS_DIR = ARIS_DIR.parent

FULL_CSV = DS_DIR / "Dataset_Pesanan_Bersih_Full.csv"
GT_CSV = DS_DIR / "Dataset_Ground_Truth_Final.csv"
FORECAST_JSON = ARIS_DIR / "forecasting" / "hasil_prediksi.json"
OUTPUT_JSON = ARIS_DIR / "kpi_referensi_fs.json"

KATEGORI_8 = [
    "Lauk Ayam",
    "Sayur & Kuah",
    "Gorengan/Pendamping",
    "Lauk Ikan/Seafood",
    "Tahu/Tempe/Telur",
    "Lauk Daging",
    "Nasi/Mie/Bihun",
    "Minuman & Jus",
]


def map_kategori_kuliner(nama_menu: str) -> str:
    """Pemetaan 8 kategori kuliner standar (konsisten dengan 3_exploratory_data_analysis.ipynb)."""
    m = str(nama_menu).lower()
    if any(k in m for k in ["jus", "juice", "jeruk", "jeniper", "lemon", "teh", "kopi", "minum"]):
        return "Minuman & Jus"
    if any(k in m for k in ["ayam", "chicken", "katsu", "ati", "ampla", "ampela", "ceker", "usus"]):
        return "Lauk Ayam"
    if any(
        k in m
        for k in [
            "ikan", "lele", "nila", "kembung", "tongkol", "bandeng", "gurame", "udang",
            "cumi", "dori", "salem", "bawal", "cue", "pari", "manyung",
            "pindang", "pakang", "kerang", "kakap", "pesmol",
        ]
    ) or bool(re.search(r"\bteri\b", m)):
        return "Lauk Ikan/Seafood"
    if any(
        k in m
        for k in [
            "daging", "sapi", "rendang", "gepuk", "empal", "kikil", "iga", "tetelan",
            "beef", "bulgogi", "teriyaki", "rawon", "bakso", "sosis", "paru", "lada hitam",
        ]
    ):
        return "Lauk Daging"
    if any(k in m for k in ["nasi", "mie", "bihun", "kwetiau", "lontong", "ketupat", "spagheti", "spaghetti"]):
        return "Nasi/Mie/Bihun"
    if any(
        k in m
        for k in [
            "bakwan", "perkedel", "mendoan", "martabak", "kroket", "risol", "lumpia",
            "sosis solo", "kerupuk", "krupuk", "peyek", "tahu isi", "bala", "dadar gulung",
        ]
    ):
        return "Gorengan/Pendamping"
    if any(k in m for k in ["tahu", "tempe", "orek", "oreg", "telur", "telor", "puyuh", "fu yung hai", "fuyunghai"]):
        return "Tahu/Tempe/Telur"
    if any(
        k in m
        for k in [
            "sayur", "sop", "soto", "tumis", "cah", "lodeh", "asem", "kimlo", "capcay",
            "cap cay", "kangkung", "bayam", "genjer", "pare", "buncis", "toge", "tauge",
            "oyong", "labu", "jengkol", "krecek", "urap", "pecel", "gado", "buntil",
            "daun singkong", "jantung pisang", "jamur", "terong", "sambal", "pepes",
            "ulukutek", "ulukuteuk", "tekwan", "bobor", "daun paya", "acar", "gule", "opor", "semur",
        ]
    ):
        return "Sayur & Kuah"
    return "Lainnya"


def main() -> None:
    # 1. Muat dataset bersih & normalisasi waktu (\u202f)
    df_full = pd.read_csv(FULL_CSV, dtype=str)
    df_full["Waktu_Clean"] = (
        df_full["Waktu"].astype(str).str.replace("\u202f", " ", regex=False).str.strip()
    )
    df_full["Timestamp"] = pd.to_datetime(
        df_full["Tanggal"].astype(str).str.strip() + " " + df_full["Waktu_Clean"],
        format="%m/%d/%y %I:%M %p",
        errors="raise",
    )
    df_full["Jam"] = df_full["Timestamp"].dt.hour
    df_full["Tanggal_Saja"] = df_full["Timestamp"].dt.date

    total_tx = int(len(df_full))
    total_hari_aktif = int(df_full["Tanggal_Saja"].nunique())
    porsi_jam_puncak = round(float(df_full["Jam"].isin([8, 9]).mean() * 100), 2)

    # 2. Muat Ground Truth & hitung 8 kategori kuliner + Top 5 menu per kategori
    df_gt = pd.read_csv(GT_CSV, dtype=str)
    valid_gt = df_gt[df_gt["Target_Menu"].str.strip() != "-"].copy()
    n_valid = int(len(valid_gt))

    order_presence = Counter()
    porsi_per_kategori_menu = {k: Counter() for k in KATEGORI_8}
    total_porsi_semua = 0

    for _, row in valid_gt.iterrows():
        menus = [m.strip() for m in str(row["Target_Menu"]).split("|")]
        qtys = [int(q.strip()) for q in str(row["Target_Jumlah_Porsi"]).split("|")]

        kategori_di_order = set()
        for menu, qty in zip(menus, qtys):
            total_porsi_semua += qty
            bagian = [p.strip() for p in menu.split("+")] if "+" in menu else [menu]
            for b in bagian:
                kat = map_kategori_kuliner(b)
                if kat in porsi_per_kategori_menu:
                    kategori_di_order.add(kat)
                    porsi_per_kategori_menu[kat][menu] += qty

        for kat in kategori_di_order:
            order_presence[kat] += 1

    rata_porsi_per_order = round(total_porsi_semua / n_valid, 2)

    daftar_kategori = []
    for kat in sorted(KATEGORI_8, key=lambda c: order_presence[c], reverse=True):
        top_5 = [
            {"nama_menu": nama, "total_porsi_gt": int(jml)}
            for nama, jml in porsi_per_kategori_menu[kat].most_common(5)
        ]
        daftar_kategori.append(
            {
                "kategori": kat,
                "jumlah_order_gt": int(order_presence[kat]),
                "persentase_kehadiran_order": round(order_presence[kat] / n_valid * 100, 2),
                "top_5_menu_populer": top_5,
            }
        )

    # 3. Ambil estimasi kuota harian dari hasil forecasting (jika sudah tersedia)
    estimasi_kuota_harian = {}
    if FORECAST_JSON.exists():
        info_pred = json.loads(FORECAST_JSON.read_text(encoding="utf-8"))
        for hari, est_tx in info_pred.get("rata_transaksi_per_hari", {}).items():
            estimasi_kuota_harian[hari] = {
                "estimasi_transaksi": est_tx,
                "estimasi_total_porsi_dasar": round(est_tx * rata_porsi_per_order),
                "estimasi_total_porsi_buffer_10_persen": round(est_tx * rata_porsi_per_order * 1.10),
            }

    payload = {
        "sumber_data": {
            "dataset_bersih": "ds/Dataset_Pesanan_Bersih_Full.csv",
            "dataset_ground_truth": "ds/Dataset_Ground_Truth_Final.csv",
            "total_transaksi_bersih": total_tx,
            "total_hari_aktif": total_hari_aktif,
            "jumlah_order_valid_gt": n_valid,
        },
        "indikator_operasional": {
            "jam_puncak_reguler_wib": "08:00-09:59",
            "persentase_order_jam_puncak": porsi_jam_puncak,
            "jam_puncak_ramadan_wib": "15:00",
            "rata_rata_transaksi_per_hari_aktif": round(total_tx / total_hari_aktif, 2),
            "rata_rata_porsi_per_transaksi": rata_porsi_per_order,
        },
        "kategori_kuliner_8": daftar_kategori,
        "estimasi_kuota_harian_awal": estimasi_kuota_harian,
        "catatan_penggunaan": (
            "Angka estimasi kuota merupakan pendukung keputusan (decision support) berbasis "
            "histori WhatsApp dan tetap memerlukan konfirmasi pemilik Kantin Baiiq MBR."
        ),
    }

    OUTPUT_JSON.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Berhasil mengekspor {OUTPUT_JSON} ({len(daftar_kategori)} kategori kuliner).")


if __name__ == "__main__":
    main()
