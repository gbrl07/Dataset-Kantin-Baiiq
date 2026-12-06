# Roadmap Data Science (`ds/`) — Kantin Baiiq MBR

> **Navigasi**: Kembali ke [`../ROADMAP.md`](../ROADMAP.md) | Lihat juga: [`../ae/ROADMAP_AE.md`](../ae/ROADMAP_AE.md) · [`../fs/ROADMAP_FS.md`](../fs/ROADMAP_FS.md)

> [!NOTE]
> **Draf Inisiasi Terbuka untuk Tim Data Science (Gabriel & Aristya)**: Dokumen ini disusun sebagai titik awal penyelarasan lintas tim dan **bebas diubah, ditambah, atau disesuaikan** sepenuhnya oleh tim Data Science sesuai kebutuhan *Main Quest DS*.

---

## 1. Ringkasan Pencapaian yang Sudah Selesai

Seluruh artefak fondasi data telah selesai diproses dan terdokumentasi di folder `ds/`:

1. **Parsing & Anonimisasi Log WhatsApp (`preprocessing_data.ipynb`)**:
   - Mem-parsing log mentah `chat_mentah.txt` (67.830 baris) menjadi `dataset_wa.csv` (13.736 baris pesan terstruktur) dengan pseudonimisasi nomor HP pelanggan.
2. **Pembersihan, Klasifikasi 8 Kelas, & Penggabungan Bubble (`cleaning_dan_kategorisasi.ipynb`)**:
   - Menghasilkan [`Dataset_Pesanan_Bersih_Full.csv`](Dataset_Pesanan_Bersih_Full.csv) & `.xlsx` (**3.949 baris × 5 kolom**) dengan akurasi audit klasifikasi 98,70%, nol nomor HP terbuka, dan penggabungan 264 pasangan pesan titipan staf (`👆`).
3. **Pre-Labeling & Audit Manual 100% Ground Truth (`2b_prelabeling_ground_truth.ipynb`)**:
   - Menghasilkan [`Dataset_Ground_Truth_Final.csv`](Dataset_Ground_Truth_Final.csv) & `.xlsx` (**350 baris × 10 kolom**, 0 sel kosong, 918 item pesanan / **1.815 porsi** pasca-revisi 3 baris, 274 variasi menu unik dengan 51,82% *singleton*).
   - Menyediakan aset domain berharga (`kamus_normalisasi_menu` dan `pola_catatan`) yang dipakai ulang oleh tim Applied AI.
4. **Exploratory Data Analysis Komprehensif (`3_exploratory_data_analysis.ipynb`)**:
   - Memvalidasi temuan bisnis kunci Q1–Q5:
     - **Jam Puncak Transaksi**: Pagi `08:00–09:59 WIB` (**61,28%**) dan lonjakan khusus Ramadan pukul `15:00 WIB` (**43,35%** vs `0,03%`).
     - **Retensi & Pelanggan Pareto**: Top 20 pelanggan menyumbang **63,37%** pesanan langsung.
     - **Ukuran Keranjang**: Rata-rata **3,24 jenis item** dan **6,41 porsi** per transaksi.
     - **Frekuensi Catatan Khusus**: Muncul di **45,58%** pesanan (`129/283` transaksi valid) dan **18,41%** slot item (`169/918` pasca-revisi 3 baris).
     - **Pemetaan 8 Kategori Kuliner**: Seluruh item terpetakan tanpa sisa (*0 unmapped items*).

---

## 2. Langkah Berikutnya (*Main Quest* Tim DS hingga 20 Des 2026)

1. **Verifikasi Sinkronisasi 3 Baris Revisi Ground Truth (Prioritas Dekat — ✅ Terverifikasi 6 Des 2026)**:
   - Meninjau dan mengonfirmasi pembaruan konsistensi 3 baris pada [`Dataset_Ground_Truth_Final.csv`](Dataset_Ground_Truth_Final.csv) (baris Excel `5`, `123`, `283`) yang sudah disinkronkan ke salinan `.xlsx`-nya agar tetap menjadi *Single Source of Truth* (SSOT) tunggal bagi tim DS dan AE. *(Hasil audit otomatis Aristya: dimensi `(350, 10)`, `0` sel `NaN`, dan `0` sel berbeda dari 3.500 sel antara `.csv` dan `.xlsx`, termasuk baris Excel `5`, `123`, `283`.)*
2. **Penyelarasan Insight & Rekomendasi KPI untuk Dashboard Tim FS**:
   - Menyediakan ringkasan metrik/agregasi referensi dari `Dataset_Pesanan_Bersih_Full.csv` dan `3_exploratory_data_analysis.ipynb` bagi tim Full-Stack (`fs/`), misalnya:
     - Daftar **8 kategori kuliner** dan pemetaan menu populer per kategori untuk visualisasi dashboard rekap dapur.
     - Indikator jam sibuk (`08:00–09:59 WIB`), rata-rata porsi harian, dan estimasi kuota masakan awal untuk membantu pemilik kantin menentukan stok harian.
   - **Progres Terbaru (Aristya — 6 Des 2026)**:
     - ✅ **Dasbor Interaktif Streamlit (`ds/aris/dashboard_streamlit/app.py`)** selesai dibangun & teruji (*Side Quest DS #1*): 5 tab analitik (Jam Sibuk & Tren Bulanan, Pelanggan & Titipan Staf, Menu Terlaris & Catatan, Market Basket Analysis 8 kategori, dan Prediksi & Simulator Kuota) + fitur unggah CSV & ekspor ringkasan JSON.
     - ✅ **Model Prediksi Permintaan Harian (`ds/aris/forecasting/train_demand_model.py`)** selesai dilatih & dievaluasi kronologis (*Side Quest DS #3*): membandingkan Baseline, Ridge Regression, dan Random Forest (`MAE` terbaik `2,65` tx/hari; `RMSE` terbaik `3,39` tx/hari) lengkap dengan artefak evaluasi JSON/CSV.
     - ✅ **KPI Referensi Siap Konsumsi Tim FS (`ds/aris/kpi_referensi_fs.json` via `ds/aris/export_kpi_fs.py`)**: memuat daftar 8 kategori kuliner + Top 5 menu terpopuler per kategori, indikator jam puncak (`08:00–09:59 WIB` & Ramadan `15:00 WIB`), rata-rata porsi/transaksi, serta estimasi kuota harian awal Senin–Minggu.
3. **Finalisasi Narasi Analitis & Visualisasi untuk Deliverables (Target Internal 15–16 Des, Deadline 20 Des)**:
   - Menyiapkan grafik EDA terpilih (pola jam puncak, Pareto pelanggan, proporsi catatan khusus, komposisi kategori menu) untuk dimasukkan ke **Project Brief**, **slide presentasi**, dan **video demo 10 menit**.
   - Menyinkronkan angka minor pasca-revisi 3 baris (`1.813` → `1.815` total porsi; `168/918` → `169/918` slot catatan) serta instruksi cara menjalankan `ds/` (`ds/requirements.txt` & Streamlit) pada `README.md` utama bersama Gabriel.
   - Membantu penyusunan metrik dampak bisnis menjelang **Demo & Final Survey PIC UMKM (24–31 Des 2026)**.
