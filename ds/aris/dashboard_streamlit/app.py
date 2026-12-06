"""
Dasbor Analitik & Tren Penjualan — UMKM Kantin Baiiq MBR
========================================================
Program Capstone Asah 2026 (Tim A26-CS265 — Path Data Science)

Cara menjalankan dari terminal (di root repositori Dataset-Kantin-Baiiq):
    py -m streamlit run ds/aris/dashboard_streamlit/app.py
"""

from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import re

import pandas as pd
import plotly.express as px
import streamlit as st

# ==============================================================================
# 1. KONFIGURASI HALAMAN STREAMLIT
# ==============================================================================
st.set_page_config(
    page_title="Dasbor Analitik Kantin Baiiq MBR",
    page_icon="🍱",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Lokasi folder kerja Aristya (ds/aris/) dan folder SSOT dataset (ds/)
ARIS_DIR = Path(__file__).resolve().parent.parent
DS_DIR = ARIS_DIR.parent
DEFAULT_FULL_CSV = DS_DIR / "Dataset_Pesanan_Bersih_Full.csv"
DEFAULT_GT_CSV = DS_DIR / "Dataset_Ground_Truth_Final.csv"
FORECAST_DIR = ARIS_DIR / "forecasting"

# Urutan hari dalam Bahasa Indonesia agar grafik rapi dari Senin sampai Minggu
URUTAN_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
MAP_HARI_ID = {
    "Monday": "Senin",
    "Tuesday": "Selasa",
    "Wednesday": "Rabu",
    "Thursday": "Kamis",
    "Friday": "Jumat",
    "Saturday": "Sabtu",
    "Sunday": "Minggu",
}

# 8 kategori kuliner standar (konsisten dengan 3_exploratory_data_analysis.ipynb)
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


# ==============================================================================
# 2. FUNGSI PEMUATAN & PEMBERSIHAN DATA (SESUAI ATURAN AGENTS.MD)
# ==============================================================================
def normalisasi_waktu_dan_tanggal(df: pd.DataFrame) -> pd.DataFrame:
    """
    Membersihkan karakter Unicode Narrow No-Break Space (\u202f) pada kolom Waktu
    lalu menggabungkan Tanggal + Waktu menjadi kolom Timestamp bertipe datetime.

    Catatan penting:
    Format Tanggal pada dataset WhatsApp Kantin Baiiq adalah M/D/YY (format Amerika),
    sehingga wajib memakai format '%m/%d/%y %I:%M %p' (BUKAN dayfirst=True).
    """
    data = df.copy()

    # Langkah 1: Ganti spasi tipis \u202f bawaan WhatsApp dengan spasi biasa
    data["Waktu_Clean"] = (
        data["Waktu"].astype(str).str.replace("\u202f", " ", regex=False).str.strip()
    )

    # Langkah 2: Gabungkan Tanggal & Waktu_Clean menjadi Timestamp
    data["Timestamp"] = pd.to_datetime(
        data["Tanggal"].astype(str).str.strip() + " " + data["Waktu_Clean"],
        format="%m/%d/%y %I:%M %p",
        errors="raise",
    )

    # Langkah 3: Buat kolom bantu waktu untuk analisis pola jam, hari, dan bulan
    data["Jam"] = data["Timestamp"].dt.hour
    data["Hari"] = data["Timestamp"].dt.day_name().map(MAP_HARI_ID)
    data["YearMonth"] = data["Timestamp"].dt.strftime("%Y-%m")
    data["Tanggal_Saja"] = data["Timestamp"].dt.date

    return data


@st.cache_data
def muat_dataset_bersih(sumber_file) -> pd.DataFrame:
    """Memuat Dataset_Pesanan_Bersih_Full.csv dengan dtype=str lalu mem-parsing waktu."""
    df = pd.read_csv(sumber_file, dtype=str)
    kolom_wajib = {"Tanggal", "Waktu", "Pengirim_Bersih", "Kategori_Pesan", "Pesan_Gabungan"}
    if not kolom_wajib.issubset(df.columns):
        raise ValueError(f"Kolom wajib tidak lengkap. Harus ada: {sorted(kolom_wajib)}")
    return normalisasi_waktu_dan_tanggal(df)


@st.cache_data
def muat_dataset_ground_truth(sumber_file) -> pd.DataFrame:
    """Memuat Dataset_Ground_Truth_Final.csv dengan dtype=str lalu memvalidasi skema '|'."""
    df = pd.read_csv(sumber_file, dtype=str)
    kolom_wajib = {
        "Tanggal",
        "Waktu",
        "Pengirim_Bersih",
        "Kategori_Pesan",
        "Pesan_Gabungan",
        "Target_Nama_Pemesan",
        "Target_Menu",
        "Target_Jumlah_Porsi",
        "Target_Catatan_Khusus",
        "Tingkat_Kesulitan_Teks",
    }
    if not kolom_wajib.issubset(df.columns):
        raise ValueError(f"Kolom wajib Ground Truth tidak lengkap: {sorted(kolom_wajib)}")
    return normalisasi_waktu_dan_tanggal(df)


def map_kategori_kuliner(nama_menu: str) -> str:
    """
    Mengelompokkan nama menu ke dalam 8 kategori kuliner standar Kantin Baiiq MBR.
    Pendekatan ini diperlukan karena >51% nama menu unik hanya muncul 1 kali (rotating menu).
    """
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


def ekstrak_item_ground_truth(df_gt: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Mengurai kolom ber-delimiter '|' pada pesanan valid menjadi tabel level-item
    (1 baris = 1 item menu) sekaligus menghitung ukuran keranjang tiap pesanan.
    """
    valid_gt = df_gt[df_gt["Target_Menu"].str.strip() != "-"].copy()
    daftar_item = []
    jumlah_jenis_list = []
    total_porsi_list = []

    for idx, row in valid_gt.iterrows():
        menus = [m.strip() for m in str(row["Target_Menu"]).split("|")]
        qtys = [int(q.strip()) for q in str(row["Target_Jumlah_Porsi"]).split("|")]
        notes = [n.strip() for n in str(row["Target_Catatan_Khusus"]).split("|")]

        jumlah_jenis_list.append(len(menus))
        total_porsi_list.append(sum(qtys))

        for menu, qty, note in zip(menus, qtys, notes):
            daftar_item.append(
                {
                    "Order_Index": idx,
                    "YearMonth": row["YearMonth"],
                    "Nama_Menu": menu,
                    "Jumlah_Porsi": qty,
                    "Ada_Catatan": note != "-",
                    "Catatan_Khusus": note,
                    "Kategori_Kuliner": map_kategori_kuliner(menu),
                }
            )

    valid_gt["Jumlah_Jenis_Item"] = jumlah_jenis_list
    valid_gt["Total_Porsi"] = total_porsi_list
    df_items = pd.DataFrame(daftar_item)
    return valid_gt, df_items


def hitung_market_basket(valid_gt: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Menghitung frekuensi kehadiran 8 kategori kuliner serta metrik Market Basket Analysis
    (Support, Confidence, Lift) untuk kombinasi 2 kategori menu yang sering dibeli bersamaan.
    """
    order_categories = []
    for _, row in valid_gt.iterrows():
        cats = set()
        for item in [x.strip() for x in str(row["Target_Menu"]).split("|")]:
            # Menu paket bertanda '+' diurai komponennya khusus untuk analisis kombinasi kategori
            bagian = [p.strip() for p in item.split("+")] if "+" in item else [item]
            for b in bagian:
                cat = map_kategori_kuliner(b)
                if cat != "Lainnya":
                    cats.add(cat)
        order_categories.append(cats)

    total_order = len(valid_gt)
    if total_order == 0:
        return pd.DataFrame(), pd.DataFrame()

    cat_counts = Counter(c for cs in order_categories for c in cs)
    df_cat = pd.DataFrame(
        [
            {
                "Kategori Kuliner": c,
                "Jumlah Pesanan": cat_counts[c],
                "Persentase Pesanan (%)": round(cat_counts[c] / total_order * 100, 1),
            }
            for c in sorted(cat_counts, key=cat_counts.get, reverse=True)
        ]
    )

    pair_counts = Counter()
    for cs in order_categories:
        for a, b in combinations(sorted(cs), 2):
            pair_counts[(a, b)] += 1

    baris_pasangan = []
    for (a, b), cnt in pair_counts.most_common(10):
        sup_ab = cnt / total_order
        sup_a = cat_counts[a] / total_order
        sup_b = cat_counts[b] / total_order
        baris_pasangan.append(
            {
                "Kombinasi 2 Kategori": f"{a} + {b}",
                "Muncul Bersama (Order)": cnt,
                "Support (%)": round(sup_ab * 100, 1),
                "Confidence A→B (%)": round((cnt / cat_counts[a]) * 100, 1),
                "Lift": round(sup_ab / (sup_a * sup_b), 2),
            }
        )
    df_pairs = pd.DataFrame(baris_pasangan)
    return df_cat, df_pairs


# ==============================================================================
# 3. SIDEBAR: SUMBER DATA (TERMASUK UNGGAH FILE) & FILTER INTERAKTIF
# ==============================================================================
st.sidebar.title("🍱 Filter & Sumber Data")
st.sidebar.caption("Dasbor Analitik Kantin Baiiq MBR (Tim A26-CS265)")

with st.sidebar.expander("📂 Perbarui Data (Unggah CSV)", expanded=False):
    st.write("Gunakan dataset bawaan atau unggah file CSV baru dengan skema yang sama.")
    upload_full = st.file_uploader(
        "Unggah Dataset_Pesanan_Bersih_Full.csv", type=["csv"], key="upload_full"
    )
    upload_gt = st.file_uploader(
        "Unggah Dataset_Ground_Truth_Final.csv", type=["csv"], key="upload_gt"
    )

# Muat data (dari unggahan jika ada, atau dari file default repositori)
try:
    df_full = muat_dataset_bersih(upload_full if upload_full is not None else DEFAULT_FULL_CSV)
    df_gt = muat_dataset_ground_truth(upload_gt if upload_gt is not None else DEFAULT_GT_CSV)
except Exception as err:
    st.error(f"Gagal memuat dataset: {err}")
    st.stop()

# Filter bulan (YearMonth)
semua_bulan = sorted(df_full["YearMonth"].unique())
bulan_terpilih = st.sidebar.multiselect(
    "Pilih Bulan Transaksi",
    options=semua_bulan,
    default=semua_bulan,
    help="Pilih satu atau beberapa bulan untuk memfokuskan grafik.",
)

# Filter kategori pesanan (langsung vs titipan staf)
kategori_opsi = ["Semua", "Pesanan_Pelanggan", "Pesanan_Titipan_Staf"]
kategori_terpilih = st.sidebar.selectbox(
    "Jenis Pesanan",
    options=kategori_opsi,
    index=0,
    help="Pesanan_Pelanggan = order langsung; Pesanan_Titipan_Staf = diteruskan staf kantin.",
)

# Terapkan filter pada Dataset Pesanan Bersih
df_filtered = df_full[df_full["YearMonth"].isin(bulan_terpilih)].copy()
if kategori_terpilih != "Semua":
    df_filtered = df_filtered[df_filtered["Kategori_Pesan"] == kategori_terpilih]

# Terapkan filter bulan pada Ground Truth
df_gt_filtered = df_gt[df_gt["YearMonth"].isin(bulan_terpilih)].copy()

if df_filtered.empty:
    st.warning("Tidak ada data transaksi pada kombinasi filter yang dipilih. Silakan pilih minimal satu bulan.")
    st.stop()

# ==============================================================================
# 4. HEADER & RINGKASAN KPI UTAMA
# ==============================================================================
st.title("🍱 Dasbor Analitik & Tren Penjualan — Kantin Baiiq MBR")
st.markdown(
    "Visualisasi interaktif berbasis histori pesanan WhatsApp teranonimisasi untuk membantu "
    "pengelola memahami **jam sibuk**, **pelanggan utama**, **menu terlaris**, dan **kombinasi menu**."
)

total_tx = len(df_filtered)
total_hari_aktif = df_filtered["Tanggal_Saja"].nunique()
rata_tx_harian = total_tx / total_hari_aktif if total_hari_aktif > 0 else 0
jumlah_pengirim = df_filtered["Pengirim_Bersih"].nunique()
porsi_jam_puncak = (
    df_filtered["Jam"].isin([8, 9]).sum() / total_tx * 100 if total_tx > 0 else 0
)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Transaksi Pesanan", f"{total_tx:,}", help="Jumlah pesan pesanan valid sesuai filter.")
col2.metric("Rata-rata Pesanan / Hari Aktif", f"{rata_tx_harian:.1f} tx", f"{total_hari_aktif} hari aktif")
col3.metric("Akun Pengirim Unik", f"{jumlah_pengirim}", help="Termasuk pelanggan langsung & akun staf penerus titipan.")
col4.metric("Porsi Jam Puncak (08:00–09:59)", f"{porsi_jam_puncak:.1f}%", help="Persentase pesanan yang masuk pada jam sibuk pagi.")

st.divider()

# ==============================================================================
# 5. TAB ANALITIK BISNIS (Q1 – Q5)
# ==============================================================================
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "⏰ Jam Sibuk & Tren Bulanan",
        "👥 Pelanggan & Titipan Staf",
        "🍗 Menu Terlaris & Catatan",
        "🛒 Kombinasi Menu (MBA)",
        "🔮 Prediksi & Estimasi Kuota",
    ]
)

# ------------------------------------------------------------------------------
# TAB 1: POLA WAKTU & TREN BULANAN (Q1 & Q4)
# ------------------------------------------------------------------------------
with tab1:
    st.subheader("Distribusi Jam Pemesanan & Hari Terpadat")
    kiri, kanan = st.columns(2)

    with kiri:
        df_jam = df_filtered.groupby("Jam").size().reset_index(name="Jumlah Transaksi")
        fig_jam = px.bar(
            df_jam,
            x="Jam",
            y="Jumlah Transaksi",
            title="Distribusi Pesanan Berdasarkan Jam (WIB)",
            labels={"Jam": "Jam Pemesanan (0–23 WIB)", "Jumlah Transaksi": "Jumlah Transaksi"},
            text="Jumlah Transaksi",
            color="Jumlah Transaksi",
            color_continuous_scale="YlOrRd",
        )
        fig_jam.update_layout(xaxis=dict(dtick=1), coloraxis_showscale=False)
        st.plotly_chart(fig_jam, width="stretch")

    with kanan:
        df_hari = (
            df_filtered.groupby("Hari")
            .size()
            .reindex(URUTAN_HARI, fill_value=0)
            .reset_index(name="Jumlah Transaksi")
        )
        fig_hari = px.bar(
            df_hari,
            x="Hari",
            y="Jumlah Transaksi",
            title="Total Transaksi Berdasarkan Hari",
            labels={"Hari": "Hari Operasional", "Jumlah Transaksi": "Jumlah Transaksi"},
            text="Jumlah Transaksi",
            color_discrete_sequence=["#2E86AB"],
        )
        st.plotly_chart(fig_hari, width="stretch")

    st.subheader("Tren Jumlah Transaksi Bulanan")
    df_bulanan = (
        df_filtered.groupby("YearMonth")
        .agg(
            Jumlah_Transaksi=("Pesan_Gabungan", "count"),
            Pelanggan_Aktif=("Pengirim_Bersih", "nunique"),
        )
        .reset_index()
    )
    fig_bulan = px.line(
        df_bulanan,
        x="YearMonth",
        y="Jumlah_Transaksi",
        markers=True,
        title="Perkembangan Transaksi Pesanan per Bulan",
        labels={"YearMonth": "Bulan (YYYY-MM)", "Jumlah_Transaksi": "Jumlah Transaksi"},
        text="Jumlah_Transaksi",
    )
    fig_bulan.update_traces(textposition="top center", line=dict(width=3, color="#E67E22"))
    st.plotly_chart(fig_bulan, width="stretch")

    st.info(
        "**Insight & Rekomendasi Operasional:** Mayoritas pesanan menumpuk pada **pukul 08:00–09:59 WIB** "
        "(dan bergeser ke **15:00 WIB saat bulan Ramadan**). Fitur *AI Order Parser* dan pemantauan kuota "
        "porsi di aplikasi web sangat krusial dipakai pada rentang jam tersebut agar staf tidak kewalahan "
        "merekap chat manual."
    )

# ------------------------------------------------------------------------------
# TAB 2: PELANGGAN SETIA & PESANAN TITIPAN STAF (Q2)
# ------------------------------------------------------------------------------
with tab2:
    st.subheader("Perbandingan Pesanan Langsung vs Titipan Staf & Top Pelanggan")
    col_a, col_b = st.columns([1, 2])

    with col_a:
        df_kat = df_filtered["Kategori_Pesan"].value_counts().reset_index()
        df_kat.columns = ["Jenis Pesanan", "Jumlah"]
        fig_pie = px.pie(
            df_kat,
            names="Jenis Pesanan",
            values="Jumlah",
            hole=0.45,
            title="Proporsi Pesanan Langsung vs Titipan Staf",
            color_discrete_sequence=["#2E86AB", "#F39C12"],
        )
        st.plotly_chart(fig_pie, width="stretch")

    with col_b:
        df_direct = df_filtered[df_filtered["Kategori_Pesan"] == "Pesanan_Pelanggan"]
        if not df_direct.empty:
            top_pelanggan = (
                df_direct["Pengirim_Bersih"]
                .value_counts()
                .head(10)
                .reset_index()
            )
            top_pelanggan.columns = ["ID Pelanggan", "Jumlah Transaksi"]
            fig_top = px.bar(
                top_pelanggan.sort_values("Jumlah Transaksi"),
                x="Jumlah Transaksi",
                y="ID Pelanggan",
                orientation="h",
                title="Top 10 Pelanggan Langsung Paling Aktif",
                text="Jumlah Transaksi",
                color="Jumlah Transaksi",
                color_continuous_scale="Blues",
            )
            fig_top.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig_top, width="stretch")
        else:
            st.info("Filter saat ini tidak memuat pesanan langsung (`Pesanan_Pelanggan`).")

    st.info(
        "**Insight & Rekomendasi Operasional:** Transaksi sangat terkonsentrasi pada pelanggan tetap "
        "(Top 10 pelanggan langsung menyumbang >42% pesanan langsung, dan ada pesanan titipan rutin "
        "melalui staf). Aplikasi web sebaiknya menyediakan fitur **pilihan cepat nama pelanggan rutin** "
        "serta **rekap tagihan berkala per pelanggan**."
    )

# ------------------------------------------------------------------------------
# TAB 3: MENU TERLARIS, KERANJANG, & CATATAN KHUSUS (Q3)
# ------------------------------------------------------------------------------
with tab3:
    st.subheader("Analisis Menu Terlaris & Ukuran Keranjang (Berbasis Sampel Ground Truth Teranotasi)")
    valid_gt, df_items = ekstrak_item_ground_truth(df_gt_filtered)

    if valid_gt.empty or df_items.empty:
        st.warning("Tidak ada sampel Ground Truth valid pada bulan yang dipilih.")
    else:
        m1, m2, m3 = st.columns(3)
        m1.metric("Pesanan Valid (Ground Truth)", f"{len(valid_gt)} order")
        m2.metric("Rata-rata Jenis Menu / Order", f"{valid_gt['Jumlah_Jenis_Item'].mean():.2f} menu")
        m3.metric("Rata-rata Porsi / Order", f"{valid_gt['Total_Porsi'].mean():.2f} porsi")

        c_left, c_right = st.columns(2)
        with c_left:
            top_menu = (
                df_items.groupby("Nama_Menu")["Jumlah_Porsi"]
                .sum()
                .sort_values(ascending=False)
                .head(12)
                .reset_index()
            )
            fig_menu = px.bar(
                top_menu.sort_values("Jumlah_Porsi"),
                x="Jumlah_Porsi",
                y="Nama_Menu",
                orientation="h",
                title="Top 12 Menu Berdasarkan Total Porsi",
                labels={"Jumlah_Porsi": "Total Porsi", "Nama_Menu": "Nama Menu"},
                text="Jumlah_Porsi",
                color="Jumlah_Porsi",
                color_continuous_scale="Teal",
            )
            fig_menu.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig_menu, width="stretch")

        with c_right:
            persen_catatan = df_items["Ada_Catatan"].mean() * 100
            df_catatan = pd.DataFrame(
                {
                    "Status Catatan": ["Ada Catatan Khusus", "Tanpa Catatan"],
                    "Jumlah Item": [
                        int(df_items["Ada_Catatan"].sum()),
                        int((~df_items["Ada_Catatan"]).sum()),
                    ],
                }
            )
            fig_note = px.pie(
                df_catatan,
                names="Status Catatan",
                values="Jumlah Item",
                hole=0.45,
                title=f"Proporsi Item dengan Catatan Khusus ({persen_catatan:.1f}%)",
                color_discrete_sequence=["#E74C3C", "#95A5A6"],
            )
            st.plotly_chart(fig_note, width="stretch")

        st.info(
            "**Insight & Rekomendasi Operasional:** Pelanggan rata-rata memesan **3+ jenis menu (~6 porsi)** "
            "dalam satu chat, dengan porsi terbanyak berasal dari gorengan satuan (Martabak Telur, Bakwan, Perkedel) "
            "dan lauk ayam. Tingginya catatan khusus (seperti request paha/dada atau lokasi antar) menegaskan "
            "pentingnya kolom **catatan item** terpisah pada ringkasan dapur."
        )

# ------------------------------------------------------------------------------
# TAB 4: MARKET BASKET ANALYSIS 8 KATEGORI KULINER (Q5)
# ------------------------------------------------------------------------------
with tab4:
    st.subheader("Market Basket Analysis — Kombinasi 8 Kategori Kuliner")
    st.caption(
        "Karena menu Kantin Baiiq berganti setiap hari (>51% menu unik hanya muncul 1 kali), "
        "analisis kombinasi dilakukan pada level **8 kategori kuliner standar**."
    )

    valid_gt_mba, _ = ekstrak_item_ground_truth(df_gt_filtered)
    df_cat_mba, df_pairs_mba = hitung_market_basket(valid_gt_mba)

    if df_cat_mba.empty:
        st.warning("Tidak ada sampel Ground Truth valid untuk Market Basket Analysis pada bulan terpilih.")
    else:
        k1, k2 = st.columns(2)
        with k1:
            fig_cat = px.bar(
                df_cat_mba.sort_values("Persentase Pesanan (%)"),
                x="Persentase Pesanan (%)",
                y="Kategori Kuliner",
                orientation="h",
                title="Persentase Kehadiran Kategori Kuliner per Order",
                text="Persentase Pesanan (%)",
                color="Persentase Pesanan (%)",
                color_continuous_scale="Viridis",
            )
            fig_cat.update_layout(coloraxis_showscale=False)
            st.plotly_chart(fig_cat, width="stretch")

        with k2:
            st.markdown("**Top 10 Pasangan Kategori yang Paling Sering Dibeli Bersamaan**")
            st.dataframe(df_pairs_mba, width="stretch", hide_index=True)

        st.info(
            "**Insight & Rekomendasi Operasional:** Kategori **Lauk Ayam**, **Sayur & Kuah**, dan "
            "**Gorengan/Pendamping** adalah 3 pilar utama yang paling sering dibeli bersama dalam satu pesanan. "
            "Untuk membantu mengatasi masalah **sisa sayur 2–3 porsi/hari**, pemilik kantin dapat menawarkan "
            "**paket hemat (Lauk Ayam + Sayur + Gorengan)** serta menyesuaikan kuota masak sayur mengikuti "
            "estimasi porsi lauk utama."
        )

# ------------------------------------------------------------------------------
# TAB 5: PREDIKSI PERMINTAAN HARIAN & SIMULATOR KUOTA (SIDE QUEST DS #3)
# ------------------------------------------------------------------------------
with tab5:
    st.subheader("Prediksi Permintaan Harian & Simulator Estimasi Kuota Masakan")
    st.caption(
        "Evaluasi dilakukan secara kronologis (80% hari awal untuk pelatihan, 20% hari terakhir untuk pengujian) "
        "agar bebas kebocoran data masa depan (*zero future data leakage*)."
    )

    eval_csv = FORECAST_DIR / "evaluasi_model.csv"
    uji_csv = FORECAST_DIR / "prediksi_data_uji.csv"
    pred_json = FORECAST_DIR / "hasil_prediksi.json"

    if not (eval_csv.exists() and uji_csv.exists() and pred_json.exists()):
        st.warning(
            "File hasil evaluasi model belum ditemukan. Jalankan perintah berikut terlebih dahulu:\n\n"
            "`py ds/aris/forecasting/train_demand_model.py`"
        )
    else:
        df_eval = pd.read_csv(eval_csv)
        df_uji = pd.read_csv(uji_csv)
        info_pred = json.loads(pred_json.read_text(encoding="utf-8"))

        # 1. Tabel Perbandingan Model & Grafik Aktual vs Prediksi
        k_eval, k_chart = st.columns([1, 1.3])
        with k_eval:
            st.markdown("**Perbandingan Kinerja Model pada Data Uji (20% Hari Terakhir)**")
            st.dataframe(df_eval, width="stretch", hide_index=True)
            st.caption(
                f"Periode Latih: {info_pred['periode_train']['mulai']} s.d. {info_pred['periode_train']['akhir']} "
                f"({info_pred['periode_train']['jumlah_hari']} hari) | "
                f"Periode Uji: {info_pred['periode_test']['mulai']} s.d. {info_pred['periode_test']['akhir']} "
                f"({info_pred['periode_test']['jumlah_hari']} hari)."
            )

        with k_chart:
            df_uji_melt = df_uji.melt(
                id_vars=["Tanggal_Date", "nama_hari"],
                value_vars=["Jumlah_Transaksi", "Prediksi_Terbaik"],
                var_name="Jenis",
                value_name="Jumlah Transaksi",
            )
            df_uji_melt["Jenis"] = df_uji_melt["Jenis"].map(
                {
                    "Jumlah_Transaksi": "Aktual",
                    "Prediksi_Terbaik": f"Prediksi ({info_pred['model_terbaik']})",
                }
            )
            fig_pred = px.line(
                df_uji_melt,
                x="Tanggal_Date",
                y="Jumlah Transaksi",
                color="Jenis",
                markers=True,
                title="Perbandingan Transaksi Aktual vs Prediksi (Data Uji)",
                labels={"Tanggal_Date": "Tanggal", "Jumlah Transaksi": "Transaksi / Hari"},
            )
            st.plotly_chart(fig_pred, width="stretch")

        st.divider()

        # 2. Simulator Estimasi Kuota Masakan Harian untuk Pengelola Kantin
        st.markdown("### 🍲 Simulator Estimasi Kuota Masakan Harian (Decision Support)")
        sim_kiri, sim_kanan = st.columns([1, 2])

        rata_per_hari = info_pred["rata_transaksi_per_hari"]
        rasio_gt = info_pred["referensi_porsi_gt"]
        rata_porsi_tx = rasio_gt["rata_rata_porsi_per_transaksi"]
        proporsi_kat = rasio_gt["proporsi_kategori_utama"]

        with sim_kiri:
            hari_sim = st.selectbox("Pilih Hari Operasional", options=URUTAN_HARI, index=0)
            buffer_persen = st.slider(
                "Persentase Cadangan Stok (Buffer %)",
                min_value=0,
                max_value=20,
                value=10,
                step=5,
                help="Tambahan porsi cadangan untuk mengantisipasi lonjakan pesanan mendadak.",
            )

        est_tx = float(rata_per_hari.get(hari_sim, 12.0))
        est_total_porsi = est_tx * rata_porsi_tx * (1 + buffer_persen / 100)

        with sim_kanan:
            s1, s2, s3 = st.columns(3)
            s1.metric(f"Estimasi Order ({hari_sim})", f"{est_tx:.1f} tx")
            s2.metric("Rata-rata Porsi / Order", f"{rata_porsi_tx:.2f} porsi")
            s3.metric(f"Estimasi Total Porsi (+{buffer_persen}%)", f"{round(est_total_porsi)} porsi")

            # Estimasi kebutuhan order per kategori utama (membantu atur kuota sayur & lauk)
            df_kuota = pd.DataFrame(
                [
                    {
                        "Kategori Kuliner": kat,
                        "Peluang Muncul / Order": f"{prop * 100:.1f}%",
                        "Estimasi Order Memuat Kategori Ini": f"{est_tx * prop:.1f} order",
                    }
                    for kat, prop in proporsi_kat.items()
                ]
            )
            st.dataframe(df_kuota, width="stretch", hide_index=True)

        with st.expander("ℹ️ Keterbatasan Model (Catatan Jujur Data Science)", expanded=True):
            for catatan in info_pred["keterbatasan_model"]:
                st.write(f"- {catatan}")

# ==============================================================================
# 6. EKSPOR RINGKASAN JSON (UNTUK INTEGRASI TIM FULL-STACK)
# ==============================================================================
st.divider()
with st.expander("🔌 Ekspor Ringkasan Statistik JSON (Untuk Integrasi Tim Full-Stack)", expanded=False):
    ringkasan_json = {
        "periode_bulan": bulan_terpilih,
        "filter_jenis_pesanan": kategori_terpilih,
        "total_transaksi": int(total_tx),
        "total_hari_aktif": int(total_hari_aktif),
        "rata_rata_transaksi_harian": round(float(rata_tx_harian), 2),
        "persentase_jam_puncak_08_09": round(float(porsi_jam_puncak), 2),
        "transaksi_per_bulan": df_bulanan.to_dict(orient="records"),
    }
    st.download_button(
        label="⬇️ Unduh Ringkasan Analitik (.json)",
        data=json.dumps(ringkasan_json, indent=2, ensure_ascii=False),
        file_name="ringkasan_analitik_kantin_baiiq.json",
        mime="application/json",
    )
