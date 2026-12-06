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
   - Menghasilkan [`Dataset_Ground_Truth_Final.csv`](Dataset_Ground_Truth_Final.csv) & `.xlsx` (**350 baris × 10 kolom**, 0 sel kosong, 918 item pesanan / 1.813 porsi, 274 variasi menu unik dengan 51,82% *singleton*).
   - Menyediakan aset domain berharga (`kamus_normalisasi_menu` dan `pola_catatan`) yang dipakai ulang oleh tim Applied AI.
4. **Exploratory Data Analysis Komprehensif (`3_exploratory_data_analysis.ipynb`)**:
   - Memvalidasi temuan bisnis kunci Q1–Q5:
     - **Jam Puncak Transaksi**: Pagi `08:00–09:59 WIB` (**61,28%**) dan lonjakan khusus Ramadan pukul `15:00 WIB` (**43,35%** vs `0,03%`).
     - **Retensi & Pelanggan Pareto**: Top 20 pelanggan menyumbang **63,37%** pesanan langsung.
     - **Ukuran Keranjang**: Rata-rata **3,24 jenis item** dan **6,41 porsi** per transaksi.
     - **Frekuensi Catatan Khusus**: Muncul di **45,58%** pesanan (`129/283` transaksi valid) dan **18,30%** slot item (`168/918`).
     - **Pemetaan 8 Kategori Kuliner**: Seluruh item terpetakan tanpa sisa (*0 unmapped items*).

---

## 2. Langkah Berikutnya (*Main Quest* Tim DS hingga 20 Des 2026)

1. **Verifikasi Sinkronisasi 3 Baris Revisi Ground Truth (Prioritas Dekat)**:
   - Meninjau dan mengonfirmasi pembaruan konsistensi 3 baris pada [`Dataset_Ground_Truth_Final.csv`](Dataset_Ground_Truth_Final.csv) (baris Excel `5`, `123`, `283`) yang sudah disinkronkan ke salinan `.xlsx`-nya agar tetap menjadi *Single Source of Truth* (SSOT) tunggal bagi tim DS dan AE.
2. **Penyelarasan Insight & Rekomendasi KPI untuk Dashboard Tim FS**:
   - Menyediakan ringkasan metrik/agregasi referensi dari `Dataset_Pesanan_Bersih_Full.csv` dan `3_exploratory_data_analysis.ipynb` bagi tim Full-Stack (`fs/`), misalnya:
     - Daftar **8 kategori kuliner** dan pemetaan menu populer per kategori untuk visualisasi dashboard rekap dapur.
     - Indikator jam sibuk (`08:00–09:59 WIB`), rata-rata porsi harian, dan estimasi kuota masakan awal untuk membantu pemilik kantin menentukan stok harian.
3. **Finalisasi Narasi Analitis & Visualisasi untuk Deliverables (Target Internal 15–16 Des, Deadline 20 Des)**:
   - Menyiapkan grafik EDA terpilih (pola jam puncak, Pareto pelanggan, proporsi catatan khusus, komposisi kategori menu) untuk dimasukkan ke **Project Brief**, **slide presentasi**, dan **video demo 10 menit**.
   - Membantu penyusunan metrik dampak bisnis menjelang **Demo & Final Survey PIC UMKM (24–31 Des 2026)**.
