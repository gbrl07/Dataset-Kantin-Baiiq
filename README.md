# Dokumentasi Teknis & Serah Terima Data — Sistem Manajemen & Ekstraksi Pesanan Otomatis UMKM Kantin Baiiq MBR

> **Program Capstone ASAH (A26-CS265)** | **Dokumentasi Serah Terima Lintas Tim (Data Science, Applied AI, dan Full-Stack Web)**
>
> 🗺️ **Roadmap Kolaborasi & Timeline MVP**: [`ROADMAP.md`](ROADMAP.md) · [`ds/ROADMAP_DS.md`](ds/ROADMAP_DS.md) · [`ae/ROADMAP_AE.md`](ae/ROADMAP_AE.md) · [`fs/ROADMAP_FS.md`](fs/ROADMAP_FS.md)
>
> 🌐 **Aplikasi online (deploy 18 Des 2026)**: [`https://kantin-baiiq.duckdns.org`](https://kantin-baiiq.duckdns.org) · **API AI / Swagger untuk reviewer**: [`https://ai.kantin-baiiq.duckdns.org/docs`](https://ai.kantin-baiiq.duckdns.org/docs) (dilindungi login; kredensial dibagikan terpisah) · detail di §8.6.
>
> 📦 **Model AI (Google Drive)**: [`stacked_crf_v1`](https://drive.google.com/drive/folders/13D4U21Hz_LppGb7kRaFzvgh1gg0B84gD?usp=sharing) — model produksi Stacked CRF (`model1_crf.joblib` + `config_meta.json`), salinan dari [`ae/production/artifacts/stacked_crf_v1/`](ae/production/artifacts/stacked_crf_v1/).

Dokumen ini merupakan referensi teknis utama (*Single Source of Truth*) untuk ekosistem data proyek **Sistem Manajemen & Ekstraksi Pesanan Otomatis UMKM Kantin Baiiq MBR**. Seluruh skema kolom, metrik statistik, alur *pipeline*, aturan *edge case*, serta kontrak integrasi di dalam dokumen ini telah diverifikasi langsung terhadap berkas aktual pada direktori utama (*root*) repositori.

---

## 1. Ringkasan Proyek & Konteks Domain Bisnis

### 1.1 Tujuan Proyek
Proyek ini bertujuan mengotomatiskan proses pencatatan pesanan pelanggan yang masuk melalui grup WhatsApp operasional **UMKM Kantin Baiiq MBR** menjadi data transaksi terstruktur. Data terstruktur tersebut selanjutnya digunakan untuk:
1. **Analisis Data & Pemodelan (Data Science)**: Eksplorasi pola permintaan harian, jam puncak transaksi, retensi pelanggan, asosiasi kategori menu, serta penyusunan dataset *ground truth*.
2. **Ekstraksi Pesanan Berbasis NLP/LLM (Applied AI)**: Mengurai pesan percakapan bebas (*unstructured Indonesian/Sundanese-mixed WhatsApp text*) menjadi entitas terstruktur (`nama_pemesan`, `nama_menu`, `jumlah_porsi`, `catatan_item`, `catatan_transaksi`, serta penanda *review*).
3. **Integrasi Aplikasi & Dasbor Admin (Full-Stack Web)**: Menyajikan antarmuka pencatatan pesanan otomatis, manajemen menu harian, pencatatan pesanan titipan (*proxy ordering*), serta antrean verifikasi manual (*needs review*).

### 1.2 Karakteristik Domain Data: *Rotating Daily Menu*
Berbeda dengan restoran cepat saji yang memiliki daftar menu tetap, **Kantin Baiiq MBR menerapkan model bisnis menu harian berganti (*rotating daily menu*)** yang disiarkan setiap pagi oleh staf melalui pesan *broadcast* WhatsApp (`Katalog_Menu_Harian`).

Berdasarkan hasil audit pada 350 sampel *ground truth* (`Dataset_Ground_Truth_Final.csv`), ditemukan karakteristik leksikal sebagai berikut:
- **918 total kemunculan item pesanan** (akumulasi **1.813 porsi**) pada **283 baris transaksi valid**.
- **274 variasi nama menu unik** hasil normalisasi (*case-insensitive*).
- **142 nama menu (51,82% dari seluruh menu unik) hanya muncul satu kali (*singleton*)** di dalam sampel *ground truth*.

Implikasi arsitektural lintas tim dari karakteristik *long-tail* tersebut:
- **Tim Applied AI**: Model ekstraksi **tidak boleh** bergantung pada klasifikasi multi-kelas terhadap daftar menu statis (*closed-set classification*). Pendekatan wajib menggunakan **ekstraksi entitas berbasis *open-vocabulary*** (misalnya *prompted LLM / structured output* atau *sequence-to-sequence / NER*), dan dapat diperkaya dengan konteks *broadcast* `Katalog_Menu_Harian` pada tanggal terkait serta `kamus_normalisasi_menu` di `2b_prelabeling_ground_truth.ipynb`.
- **Tim Full-Stack Web**: Basis data dan antarmuka admin tidak boleh mengunci input pada satu katalog permanen saja, melainkan harus menyediakan skema ***Daily Active Menu*** (menu aktif per tanggal transaksi) sekaligus mendukung penambahan/pencocokan item dinamis (*ad-hoc item*) saat ekstraksi AI menemukan variasi menu baru.

---

## 2. Struktur Direktori Root & Tata Kelola Privasi Data

### 2.1 Struktur Direktori Root (Monorepo Lintas Tim)
Direktori utama repositori dikelompokkan ke dalam 3 folder *learning path* (`ds/`, `ae/`, `fs/`) agar eksperimen tiap tim terisolasi rapi sementara artefak siap pakai untuk integrasi tetap terpusat:

```text
Dataset-Kantin-Baiiq/
│
├── ds/                                      # [Data Science] Notebook wrangling, EDA, & dataset tunggal (SSOT)
│   ├── ROADMAP_DS.md                        # Draf roadmap & tindak lanjut tim DS (Gabriel & Aristya)
│   ├── preprocessing_data.ipynb             # Tahap 1: Parsing log mentah WA -> dataset_wa.csv
│   ├── cleaning_dan_kategorisasi.ipynb      # Tahap 2: Anonimisasi lanjutan, klasifikasi 8 kelas, filter PII
│   ├── 2b_prelabeling_ground_truth.ipynb    # Tahap 3: Sampling terstratifikasi, auto pre-labeling, audit skema
│   ├── 3_exploratory_data_analysis.ipynb    # Tahap 4: EDA komprehensif Q1–Q5, retensi MoM, & market basket
│   ├── Dataset_Pesanan_Bersih_Full.{csv,xlsx} # 3.949 baris × 5 kolom (transaksi bersih untuk EDA)
│   └── Dataset_Ground_Truth_Final.{csv,xlsx}  # 350 baris × 10 kolom (Single Source of Truth, termasuk perbaikan 3 baris)
│
├── ae/                                      # [Applied AI] Eksperimen individu & layanan produksi FastAPI
│   ├── ROADMAP_AE.md                        # Pembagian ruang lingkup Naufal vs Fatiyya, aturan Git, & roadmap integrasi
│   ├── naufal/                              # Eksperimen Deep Learning (IndoBERT Colab) & laporan evaluasi
│   │   ├── 4_modeling_and_evaluation_colab.ipynb
│   │   └── evaluation_report.json
│   ├── fatiyya/                             # Eksperimen Stacking CRF, data_ner/, hasil_eksperimen/, & analisis error
│   │   ├── 4_konversi_ner_dan_split.ipynb .. 7_model_indobert.ipynb
│   │   ├── parser_crf.py & evaluasi.py
│   │   ├── data_ner/, hasil_eksperimen/, model/model1_crf.joblib
│   │   └── Knowledge_Capstone_AI_Parser_A26-CS265.md & laporan_analisis_teknis.md
│   └── production/                          # Modul produksi & FastAPI microservice siap konsumsi tim FS
│       ├── api/main.py                      # Endpoint /health, /api/v1/parse-order, /api/v1/parse-batch
│       ├── src/                             # schema.py, preprocess.py, bio_aligner.py, postprocess.py, evaluate.py, models/
│       ├── scripts/                         # split_data.py, train_eval.py, export_model.py
│       ├── tests/test_parser_edges.py       # Unit & integration tests (4 edge cases + FastAPI)
│       ├── data/splits/                     # dev.csv, test.csv, split_summary.json
│       ├── artifacts/                       # evaluation_report.json & order_parser_v1/ (di-ignore Git jika >100MB)
│       └── requirements.txt
│
├── fs/                                      # [Full-Stack Web] Ruang kerja tim Samuel & Jelita
│   ├── ROADMAP_FS.md                        # Draf roadmap MVP & kontrak JSON untuk tim FS
│   └── README.md                            # Panduan kontrak API & cara menjalankan microservice FastAPI
│
├── ROADMAP.md                               # Roadmap kolaborasi lintas tim & timeline hingga Des 2026
├── README.md                                # Dokumentasi utama repositori (dokumen ini)
├── .gitignore                               # Pengecualian PII lokal, *.zip, *.safetensors, & artefak bobot besar
└── # Data Sensitif Lokal (DILARANG PUSH — dikecualikan via .gitignore): chat_mentah.txt, dataset_wa.csv
```

> [!NOTE]
> **Pembaruan Dataset Ground Truth (`ds/Dataset_Ground_Truth_Final.{csv,xlsx}`)**:
> Dataset ground truth telah diperbarui konsistensinya pada 3 baris dari hasil audit tim AE (baris Excel `5` menambahkan catatan logistik `diambil jam 11.30`, serta baris Excel `123` dan `283` menyelaraskan kuantitas porsi `Ayam Bakar` menjadi `2` dengan catatan `pedas, dada`). Semua skrip dan notebook merujuk ke lokasi tunggal di `ds/`.

### 2.2 Peringatan Kepatuhan Privasi Data (Standar Program ASAH)
> [!CAUTION]
> **KEWAJIBAN PERLINDUNGAN PII (*PERSONALLY IDENTIFIABLE INFORMATION*):**
> 1. **`chat_mentah.txt`** memuat seluruh log ekspor WhatsApp mentah termasuk **nomor telepon pelanggan (`+62 ...`)**, **nama asli kontak**, dan **alamat blok perumahan** secara terbuka.
> 2. **`dataset_wa.csv`** meskipun telah memetakan nomor telepon menjadi `Pelanggan_1` s.d. `Pelanggan_139`, **masih memuat 10 identitas kontak bernama non-numerik** pada kolom `Pengirim_Anonim` yang mengandung nama asli pelanggan dan kode blok rumah (misalnya `D6/8`, `E5/19`), serta 1 baris bernilai `NaN`.
> 3. **Kedua berkas tersebut (`chat_mentah.txt` dan `dataset_wa.csv`) DILARANG KERAS untuk di-commit/di-push ke GitHub, diunggah ke penyimpanan publik, maupun dibagikan ke luar tim inti proyek.**
> 4. File **`.gitignore`** di root repositori harus memastikan `chat_mentah.txt`, `dataset_wa.csv`, serta artefak perantara (`Template_Ground_Truth_*.csv`, `Draft_Ground_Truth_*.*`) tidak ikut terunggah ke Git.
> 5. Tim Data Science, Applied AI, dan Full-Stack **hanya diperkenankan** menggunakan berkas pada kelompok `[1]` dan `[3]` (beserta notebook/skrip kelompok `[2]`) sebagai bahan kerja bersama.

> [!NOTE]
> **Catatan Alamat Blok & Nama Penerima Titipan (Untuk Kebijakan API Eksternal):**
> Pada `Dataset_Pesanan_Bersih_Full.*` dan `Dataset_Ground_Truth_Final.*`, seluruh nomor telepon telah disensor (`0` kemunculan nomor HP) dan `Pengirim_Bersih` telah dipseudonimisasi menjadi `Pelanggan_N` atau akun staf. Namun, masih terdapat:
> - Keterangan lokasi antar klaster perumahan di dalam `Pesan_Gabungan` (seperti `MBR F9/33`, `Sevila C8/1`, `Blok F 4 no 8`, `Takeshi`, `Bensi`: `67` baris di `Dataset_Pesanan_Bersih_Full.csv` dan `6` baris di `Dataset_Ground_Truth_Final.csv`) yang dipertahankan agar model AI dapat mengekstrak `catatan_transaksi` dan lokasi antar.
> - Nama pelanggan titipan pada kolom `Target_Nama_Pemesan` (`64` baris / `12` nama unik seperti `Bu Lita`, `Melina`, `Ma Naqvi`).
> Apabila repositori atau data akan dipublikasikan secara terbuka di luar tim inti, lakukan *masking* token lokasi blok dan nama pelanggan terlebih dahulu.

---

## 3. Alur Data Wrangling Pipeline (End-to-End)

Seluruh proses transformasi hingga analisis data dikerjakan secara berurutan melalui empat *Jupyter Notebook* berikut:

```text
chat_mentah.txt (Log ekspor chat WhatsApp mentah — LOKAL/PRIVAT)
   │
   ▼ [1] preprocessing_data.ipynb
dataset_wa.csv (13.736 baris pesan × 4 kolom — LOKAL/PRIVAT)
   │
   ▼ [2] cleaning_dan_kategorisasi.ipynb
   ├──► Dataset_Pesanan_Bersih_Full.csv & .xlsx (3.949 baris transaksi × 5 kolom)
   └──► Template_Ground_Truth_Aris.csv (artefak perantara: 350 baris terstratifikasi)
           │
           ▼ [3] 2b_prelabeling_ground_truth.ipynb + Audit Manual 350/350 Baris
           ├──► Draft_Ground_Truth_PreLabeled.csv & .xlsx (artefak draf review)
           └──► Dataset_Ground_Truth_Final.csv & .xlsx (350 baris × 10 kolom)
                   │
                   ▼ [4] 3_exploratory_data_analysis.ipynb
                   └──► Insight Bisnis Q1–Q5, Retensi MoM, & Rekomendasi Fitur Full-Stack/AI
```

### Tahap 1 — `preprocessing_data.ipynb`
- **Input**: `chat_mentah.txt` (log ekspor chat WhatsApp mentah, dimulai dari pesan sistem `7/26/25, 6:27 PM` hingga pesan terakhir `11/18/26, 11:12 AM`).
- **Proses Transformasi (`baca_file_wa` & `sensor_nama`)**:
  - Ekstraksi token baris menggunakan Regex deterministik `pola_wa` dengan format `[Tanggal], [Waktu] - [Pengirim]: [Pesan]`, mengakomodasi spasi tipis Unicode `\u202f` sebelum `AM`/`PM`.
  - Rekonstruksi pesan *multiline* dengan menggabungkan baris lanjutan tanpa *timestamp* menggunakan pemisah `\n`.
  - Penyaringan *event* sistem WhatsApp melalui `pola_sistem` (pesan dengan *timestamp* tanpa pemisah `:`, misalnya notifikasi enkripsi atau mutasi anggota grup).
  - Pseudonimisasi awal nomor telepon (`+62` atau string numerik) menjadi `Pelanggan_1`, `Pelanggan_2`, dst. melalui tabel pemetaan `kamus_anonim`, lalu menghapus kolom asli `Pengirim`.
- **Output**: `dataset_wa.csv` (**13.736 baris pesan** × 4 kolom: `Tanggal`, `Waktu`, `Pesan`, `Pengirim_Anonim`; rentang tanggal pesan `7/27/25` s.d. `11/18/26`, dengan transaksi pesanan dimulai `7/29/25`).

### Tahap 2 — `cleaning_dan_kategorisasi.ipynb`
- **Input**: `dataset_wa.csv` (13.736 baris pesan).
- **Proses Transformasi**:
  1. **Penyempurnaan Anonimisasi (`sempurnakan_anonim`)**:
     - Mengimputasi 1 nilai `NaN` pada `Pengirim_Anonim` menjadi `Pelanggan_Anonim_Null`.
     - Mengunci 3 identitas akun operasional/staf kantin pada `akun_staf`: `['Afri Kantin Baiiq MBR', 'Pelanggan_5', 'Pelanggan_15']`.
     - Memetakan sisa 10 kontak bernama non-numerik menjadi ID pseudonim lanjutan mulai dari `Pelanggan_140` ke atas ke dalam kolom `Pengirim_Bersih`, menghasilkan **140 pengirim unik** di seluruh korpus 13.736 pesan.
  2. **Klasifikasi Fungsional 8 Kategori (`klasifikasi_pesan`) & Penyaringan PII/Non-Order**:
     Memetakan seluruh 13.736 pesan ke dalam 8 kategori berbasis aturan heuristik dan Regex (termasuk `pola_filter_pii_non_order` untuk menyaring nomor telepon, tautan eksternal, undangan pernikahan, serta ucapan Idul Fitri):
     | Kategori Pesan | Jumlah Baris | Kesesuaian Audit | Keterangan |
     | :--- | ---: | ---: | :--- |
     | `Respon_atau_Info_Staf` | 4.059 | 4.040/4.059 (99,53%) | Info stok, jam buka/tutup, konfirmasi dari `akun_staf` |
     | `Pesanan_Pelanggan` | 3.645 | 3.522/3.645 (96,63%) | Pesanan aktif langsung dari pelanggan |
     | `Noise_Media_atau_Hapus` | 3.192 | 3.192/3.192 (100,00%) | `<Media omitted>` dan pesan terhapus |
     | `List_Estafet_Sarapan` | 1.186 | 1.186/1.186 (100,00%) | Pesan berantai *copy-paste* PO sarapan |
     | `Basa_Basi_atau_Tanya` | 750 | 726/750 (96,80%) | Salam, pertanyaan non-transaksi, PII/URL/ucapan sosial |
     | `Pesanan_Titipan_Staf` | 304 | 293/304 (96,38%) | Pesanan titipan yang diteruskan oleh `akun_staf` |
     | `Katalog_Menu_Harian` | 303 | 303/303 (100,00%) | *Broadcast* daftar menu harian oleh `akun_staf` |
     | `Tag_Nama_Titipan` | 297 | 295/297 (99,33%) | *Bubble* pendek penanda nama pemesan (`👆`, `< 40` karakter) |
     | **Total Korpus** | **13.736** | **13.557/13.736 (98,70%)** | Total janggal heuristik: 179 baris (1,30%) |
  3. **Pembersihan Artefak & *Chat Bubble Merging***:
     - Menghapus teks sistem `<This message was edited>` dari payload pesan.
     - Menggabungkan **264 pasangan baris berurutan** (`shift(-1)`) di mana `Pesanan_Titipan_Staf` diikuti langsung oleh `Tag_Nama_Titipan` menjadi satu sel utuh pada kolom `Pesan_Gabungan`.
  4. **Penyaringan & Ekspor**:
     - Menyaring hanya `Pesanan_Pelanggan` (3.645 baris) + `Pesanan_Titipan_Staf` (304 baris) yang bebas PII & *non-order* menjadi **3.949 baris transaksi bersih** (tercatat dari `7/29/25` s.d. `11/18/26`, mencakup **119 `Pengirim_Bersih` unik**: 116 pelanggan langsung + 3 akun staf).
     - Menarik sampel terstratifikasi awal 350 baris (`random_state=42`) dengan 5 kolom target kosong ke artefak perantara `Template_Ground_Truth_Aris.csv`.
- **Output Utama**: `Dataset_Pesanan_Bersih_Full.csv` (**3.949 baris × 5 kolom**).

### Tahap 3 — `2b_prelabeling_ground_truth.ipynb`
- **Input**: Artefak perantara `Template_Ground_Truth_Aris.csv` (350 baris terstratifikasi: `250 Pesanan_Pelanggan`, `50 Pesanan_Titipan_Staf`, `50 Basa_Basi_atau_Tanya`).
- **Proses Transformasi**:
  1. **Normalisasi Leksikal (`norm_nama_menu`)**: Mengeliminasi nomor urut/bullet awal baris dan menormalisasi variasi ejaan serta singkatan kuliner lokal melalui `kamus_normalisasi_menu` (misal: `aym` $\rightarrow$ `ayam`, `grg` $\rightarrow$ `goreng`, `bkr` $\rightarrow$ `bakar`, `cb ijo` $\rightarrow$ `cabe ijo`, `prekedel`/`perkadel` $\rightarrow$ `perkedel`, `ote2`/`bala2` $\rightarrow$ `bakwan udang`, `telor` $\rightarrow$ `telur`, `sambel` $\rightarrow$ `sambal`, `alupakat` $\rightarrow$ `alpukat`).
  2. **Auto Pre-Labeling & Triage (`pre_label_baris`)**:
     - Memetakan `Basa_Basi_atau_Tanya` menjadi `-` pada seluruh slot target dengan status `AMAN`.
     - Mengekstrak nama pemesan dari baris `👆` pada `Pesanan_Titipan_Staf`.
     - Memecah item berdasarkan baris baru dan tanda koma di luar tanda kurung (`r',(?![^(]*\))'`), mengekstrak `pola_catatan`, serta mengurai kuantitas porsi awal/akhir baris (default `1`).
     - Menandai baris berisiko ambigu sebagai `WAJIB_CEK` (**170 baris**) dan sisanya `AMAN` (**180 baris**) ke draf review.
  3. **Audit & Kurasi Manual Menyeluruh (350/350 Baris)**:
     - Seluruh 350 baris diaudit dan dikoreksi secara manual (*human-in-the-loop*), mencakup penanganan *hard negative*, pemisahan catatan logistik/pembayaran, normalisasi paket bertanda `+`, dan penghapusan kolom bantu `Status_Review`.
  4. **Audit Skema Otomatis Final**:
     - Memvalidasi dimensi `(350, 10)`, **0 sel `NaN`**, **0 ketidaksejajaran pemisah `|`**, dan **0 nilai porsi non-bilangan bulat**.
- **Output Utama**: `Dataset_Ground_Truth_Final.csv` & `Dataset_Ground_Truth_Final.xlsx` (**350 baris × 10 kolom**).

### Tahap 4 — `3_exploratory_data_analysis.ipynb`
- **Input**: `Dataset_Pesanan_Bersih_Full.csv` (`3.949` baris) dan `Dataset_Ground_Truth_Final.csv` (`350` baris, `283` pesanan valid).
- **Proses Analisis & Visualisasi (Q1 – Q5)**:
  - **Q1 (Pola Waktu & Musiman)**: Distribusi jam puncak pagi (`08:00–09:59 WIB` = `61,28%` / `2.420` tx), hari terpadat (`Senin` = `15,10` tx/hari aktif; `891` tx), dan pergeseran pesanan sore pukul `15:00 WIB` pada Ramadan Feb–Mar 2026 (`137/316` tx = `43,35%` vs `1/3.633` tx = `0,03%` bulan reguler).
  - **Q2 (Pareto & Titipan Staf)**: Analisis kontribusi Top 10 (`1.554/3.645` = `42,63%` *direct*) & Top 20 (`2.310/3.645` = `63,37%` *direct*) dari 116 pelanggan langsung, serta ekstraksi penerima pesanan titipan staf dari tag `👆` (`Bu Lita` = `200` tx, `Ma Naqvi` = `35` tx).
  - **Q3 (Keranjang & Kustomisasi)**: Penguraian delimiter `|` (`3,24` jenis item & `6,41` porsi per order), Top 12 menu berdasarkan porsi, dan proporsi catatan khusus per elemen slot (`129/283` order = `45,58%`; `168/918` slot = `18,30%`).
  - **Q4 (Pertumbuhan & Retensi MoM)**: Tren transaksi bulanan (`2025-07` s.d. `2026-11`), retensi *Month-over-Month* (`71,79%–87,50%`), dan distribusi *tenure* pelanggan (mean `9,33` bulan, median `10,00` bulan).
  - **Q5 (*Market Basket Analysis*)**: Pemetaan 8 kategori kuliner (`Lauk Ayam` `61,48%`, `Sayur & Kuah` `56,54%`, `Gorengan/Pendamping` `50,18%`, `Lauk Ikan/Seafood` `47,35%`), metrik *Support/Confidence/Lift* *2-itemset* (`Gorengan/Pendamping + Lauk Ayam` Support `33,57%`, Lift `1,09`; `Gorengan/Pendamping + Sayur & Kuah` Support `33,22%`, Lift `1,17`) & *3-itemset* teratas (`Gorengan/Pendamping + Lauk Ayam + Sayur & Kuah` = `62` order / `21,91%`), serta matriks *co-occurrence*.
- **Output Utama**: `3_exploratory_data_analysis.ipynb` (insight bisnis terverifikasi + pemetaan fitur Full-Stack & Applied AI).

---

## 4. Data Dictionary Lengkap (Skema Kolom)

### 4.1 Tabel Skema `Dataset_Pesanan_Bersih_Full.csv` (3.949 baris × 5 kolom)

| Nama Kolom | Tipe Data | Contoh Nilai | Deskripsi & Aturan Teknis |
| :--- | :--- | :--- | :--- |
| `Tanggal` | `string` (`M/D/YY`) | `7/29/25` | Tanggal pengiriman pesan WhatsApp dalam format Amerika tanpa *zero-padding* (`%m/%d/%y`, rentang `7/29/25` s.d. `11/18/26`). |
| `Waktu` | `string` | `8:38\u202fAM` | Waktu pengiriman pesan dalam format 12 jam (`AM`/`PM`). **Lihat peringatan `\u202f` di bawah.** |
| `Pengirim_Bersih` | `string` | `Pelanggan_4` / `Pelanggan_5` | Identitas pengirim teranonimisasi (119 identitas unik pada subset bersih ini). Akun staf kantin tercatat sebagai `Afri Kantin Baiiq MBR`, `Pelanggan_5`, atau `Pelanggan_15`. |
| `Kategori_Pesan` | `string` (kategorikal) | `Pesanan_Pelanggan` | Kelas fungsional pesan hasil pipeline pembersihan: `Pesanan_Pelanggan` (3.645 baris) atau `Pesanan_Titipan_Staf` (304 baris). |
| `Pesan_Gabungan` | `string` (multiline) | `Pesan\nSop ayam jamur 1\n...` | Teks pesan bersih setelah penghapusan `<This message was edited>` dan penggabungan *bubble* `Tag_Nama_Titipan` (`👆`) pada pesanan titipan staf. |

> [!WARNING]
> **PERINGATAN WAJIB PARSING KOLOM `Waktu` (`\u202f`):**
> Seluruh **3.949 baris** di `Dataset_Pesanan_Bersih_Full.csv` dan **350 baris** di `Dataset_Ground_Truth_Final.csv` mengandung karakter Unicode ***Narrow No-Break Space*** (`\u202f`) tepat sebelum `AM` atau `PM` (bawaan ekspor WhatsApp modern). Pemanggilan `pd.to_datetime()` secara langsung tanpa normalisasi spasi dapat gagal pada format ketat. **Wajib** lakukan pembersihan terlebih dahulu:
> ```python
> df['Waktu'] = df['Waktu'].astype(str).str.replace('\u202f', ' ', regex=False)
> ```

---

### 4.2 Tabel Skema `Dataset_Ground_Truth_Final.csv` & `.xlsx` (350 baris × 10 kolom)

#### A. Kolom Input (5 Kolom Pertama)

| Nama Kolom | Tipe Data | Contoh Nilai | Deskripsi & Aturan Teknis |
| :--- | :--- | :--- | :--- |
| `Tanggal` | `string` (`M/D/YY`) | `8/1/25` | Tanggal pengiriman pesan sampel (format `%m/%d/%y`). |
| `Waktu` | `string` | `9:15\u202fAM` | Waktu pengiriman pesan (mengandung `\u202f` sebelum `AM`/`PM`; wajib dinormalisasi sebelum parsing `datetime`). |
| `Pengirim_Bersih` | `string` | `Pelanggan_43` | Identitas pengirim yang sudah dianonimisasi (`Pelanggan_N` atau akun staf). |
| `Kategori_Pesan` | `string` (kategorikal) | `Pesanan_Titipan_Staf` | Kategori sumber stratifikasi: `Pesanan_Pelanggan` (250), `Pesanan_Titipan_Staf` (50), `Basa_Basi_atau_Tanya` (50). |
| `Pesan_Gabungan` | `string` (multiline) | `Cah toge tahu 2...\nBu lita👆` | Teks masukan mentah (input utama bagi model AI Order Parser). |

#### B. Kolom Target & Metadata Anotasi (5 Kolom Terakhir)

| Nama Kolom | Tipe Data | Contoh Nilai | Deskripsi & Aturan Teknis |
| :--- | :--- | :--- | :--- |
| `Target_Nama_Pemesan` | `string` | `Bu Lita` / `Pelanggan_43` / `-` | Nama pemesan aktual. Pada pesanan langsung memakai `Pengirim_Bersih`; pada pesanan titipan/header memakai nama penerima titipan (mis. `Bu Lita`, `Melina`, `Ma Naqvi`). Bernilai `-` jika bukan pesanan valid (*negative sample*). |
| `Target_Menu` | `string` (delimited `\|`) | `Ayam Bakar Madu \| Balado Telur` | Daftar nama menu yang sudah dinormalisasi, dipisahkan dengan `' | '` (spasi-pipa-spasi). Bernilai `-` jika pesan bukan pesanan valid. |
| `Target_Jumlah_Porsi` | `string` (delimited `\|`) | `4 \| 4` | Jumlah porsi tiap item menu dalam urutan yang sejajar dengan `Target_Menu`. Pada baris pesanan valid, setiap slot **wajib** berupa bilangan bulat positif (`> 0`). Bernilai `-` jika bukan pesanan valid. |
| `Target_Catatan_Khusus` | `string` (delimited `\|`) | `paha \| -` | Catatan spesifikasi tiap item (potongan, tingkat pedas, kemasan) serta catatan logistik/pembayaran sesuai aturan penempatan slot. Slot tanpa catatan diisi `-`. |
| `Tingkat_Kesulitan_Teks` | `string` (kategorikal) | `Sulit` | Label kompleksitas parsing pesan: `Sulit` (200), `Sedang` (81), `Mudah` (69). |

### 4.3 Konvensi Delimiter Pipa (`|`) pada Ground Truth
1. **Kesejajaran Indeks 1-ke-1 (*One-to-One Positional Alignment*)**: Jika sebuah transaksi memiliki $k$ item menu, maka `Target_Menu.split('|')`, `Target_Jumlah_Porsi.split('|')`, dan `Target_Catatan_Khusus.split('|')` **harus tepat memiliki $k$ elemen**, di mana elemen ke-$i$ pada ketiga kolom merujuk pada item yang sama.
2. **Representasi Slot Kosong**: Tidak diperbolehkan ada sel kosong (`NaN` atau string kosong `""`). Item tanpa catatan maupun baris non-pesanan (*negative sample*) wajib diisi karakter tunggal `-`.
3. **Integritas Tipe Porsi**: Pada seluruh baris pesanan valid (`Target_Menu != '-'`), setiap elemen dalam `Target_Jumlah_Porsi` dipastikan merupakan **bilangan bulat positif murni** (tanpa satuan seperti `pcs`/`porsi`/`bungkus` dan tanpa nominal rupiah seperti `10k`).

### 4.4 Statistik Distribusi Terverifikasi (`Dataset_Ground_Truth_Final.csv`)
Seluruh metrik berikut diverifikasi langsung dari berkas `Dataset_Ground_Truth_Final.csv` (350 baris, 0 sel `NaN`, 0 ketidaksesuaian `|`):

- **Distribusi Kelas Target**:
  - **Pesanan Valid (`Target_Menu != '-'`)**: **283 baris (80,86%)**, memuat total **918 kemunculan item pesanan** (**1.813 porsi**) dengan **274 variasi nama menu unik** (142 menu hanya muncul 1 kali).
  - **Negative Sample (`Target_Menu == '-'`)**: **67 baris (19,14%)**, terdiri atas:
    - **50 baris** dari kategori `Basa_Basi_atau_Tanya`.
    - **17 baris *Hard Negative*** yang lolos saringan rule-based awal namun bukan pesanan valid (**13 baris** dari `Pesanan_Pelanggan` dan **4 baris** dari `Pesanan_Titipan_Staf`), mencakup: ucapan Hari Raya Idul Fitri/doa (baris Excel 94, 298), perkenalan penghuni blok (baris Excel 23), list estafet sarapan berantai (baris Excel 28, 124), konfirmasi nominal uang/transfer (baris Excel 168), klarifikasi jumlah/nomor menu/jam oleh staf atau pelanggan (baris Excel 7, 9, 25, 188, 210, 264, 351), serta pertanyaan ketersediaan tanpa pesanan konkret (baris Excel 29, 33, 68, 95).
- **Distribusi `Kategori_Pesan`**:
  - `Pesanan_Pelanggan`: **250 baris** (71,43%)
  - `Pesanan_Titipan_Staf`: **50 baris** (14,29%)
  - `Basa_Basi_atau_Tanya`: **50 baris** (14,29%)
- **Distribusi `Tingkat_Kesulitan_Teks`**:
  - `Sulit`: **200 baris** (57,14%)
  - `Sedang`: **81 baris** (23,14%)
  - `Mudah`: **69 baris** (19,71%)

---

## 5. Panduan Integrasi, Edge Cases, dan Kontrak Teknis (Tim AI & Full-Stack)

### 5.1 Kontrak Skema JSON Keluaran AI Order Parser
Pada sistem produksi (API backend dan dasbor Full-Stack), hasil ekstraksi AI **tidak boleh** mencampur catatan masakan spesifik item dengan instruksi pengiriman/pembayaran tingkat transaksi. Kontrak JSON standar wajib memisahkan `items[].catatan_item` dari `catatan_transaksi` tingkat order, serta menyertakan bendera `needs_review` (`boolean`):

```json
{
  "is_order": true,
  "nama_pemesan": "Melina",
  "items": [
    {
      "nama_menu": "Ayam Penyet Cabe Ijo",
      "jumlah_porsi": 2,
      "catatan_item": "paha"
    },
    {
      "nama_menu": "Kembung Balado",
      "jumlah_porsi": 2,
      "catatan_item": null
    },
    {
      "nama_menu": "Sop Kimlo",
      "jumlah_porsi": 1,
      "catatan_item": null
    },
    {
      "nama_menu": "Martabak Telur",
      "jumlah_porsi": 3,
      "catatan_item": null
    }
  ],
  "catatan_transaksi": "alamat mbr f9/33",
  "metode_antar_terdeteksi": "Antar MBR",
  "needs_review": false,
  "alasan_review": null
}
```

Untuk kasus *negative sample* (`is_order: false`), skema mengembalikan `"nama_pemesan": null`, `"items": []`, `"catatan_transaksi": null`, dan `"needs_review": false`.

### 5.2 Aturan Penanganan *Edge Cases* pada Dataset Ground Truth
Saat melatih maupun mengevaluasi model terhadap `Dataset_Ground_Truth_Final.csv`, Tim AI dan Full-Stack wajib memperhitungkan 4 pola *edge case* berikut (nomor baris merujuk pada **nomor baris Excel**, yaitu indeks DataFrame + 2):

1. **Pemisahan Catatan Logistik & Pembayaran (31 Baris)**
   Karena tabel CSV *ground truth* tidak memiliki kolom terpisah untuk catatan tingkat transaksi, keterangan logistik/pembayaran (seperti `dititip pak satpam`, `uangnya ditransfer`, `digantung di pagar`, `diambil sore`, `antar ke sevila c8/1`, `titip di takeshi`, `jam 1 di bensi`, atau `alamat mbr f9/33`) ditempatkan di kolom `Target_Catatan_Khusus` dengan konvensi berikut:
   - **Slot Item Terakhir (26 baris)**: Baris Excel `6, 15, 21, 31, 59, 75, 76, 126, 156, 158, 203, 212, 223, 231, 242, 257, 258, 260, 276, 284, 290, 296, 309, 320, 322, 332`.
   - **Slot Item Pertama untuk Header `*Melina - MBR F9/33*` (4 baris)**: Baris Excel `125`, `129`, `187`, dan `340` (`alamat mbr f9/33` berada pada slot ke-1, digabungkan koma jika item ke-1 juga memiliki catatan potongan seperti `paha, alamat mbr f9/33` pada baris `125`).
   - **Per-Item untuk Pengiriman Terpisah (1 baris)**: Baris Excel `176` (`*Melina*` dengan sub-bagian `A. Antar ke Rumah` untuk 4 item pertama dan `B. Grab ke RS` untuk 5 item terakhir).
   > **Catatan Evaluasi**: Saat mengevaluasi skema JSON produksi, pisahkan frasa logistik/pembayaran ke `catatan_transaksi` (kecuali kasus multi-tujuan seperti baris `176`), atau lakukan normalisasi pemetaan terhadap aturan slot di atas saat membandingkan dengan CSV *ground truth*.

2. **Pesanan Nominal Rupiah & Bersyarat (7 Baris)**
   - **Nominal Rupiah (3 baris)**:
     - Baris Excel `27`: `"pesen soto Bandung 20k"` $\rightarrow$ `Target_Jumlah_Porsi = 1`, `Target_Catatan_Khusus = "20k"`.
     - Baris Excel `316`: `"Bu tambah opor tahu 10 rb 🙏"` $\rightarrow$ `Target_Jumlah_Porsi = 1`, `Target_Catatan_Khusus = "10 rb"`.
     - Baris Excel `318`: `"Balado telor 10k / Opor tahu 10k / tumis sawi bihun 10k"` $\rightarrow$ `Target_Jumlah_Porsi = "1 | 1 | 1"`, `Target_Catatan_Khusus = "10k | 10k | 10k"`.
   - **Pesanan Bersyarat / Kondisional (4 baris)**:
     - Baris Excel `153`: `Nasi Kebuli Ayam` (`porsi = 3`, `catatan = "jika masih ada"`).
     - Baris Excel `161`: `Nasi Liwet` (`porsi = 2`, `catatan = "jika masih ada"`).
     - Baris Excel `292`: `Sambal Goreng Krecek Telur Puyuh | Tempe Mendoan` (`porsi = "1 | 2"`, `catatan = "sambal tidak usah | cabe rawit kalau ada"`).
     - Baris Excel `322`: `Dori Asam Manis | Perkedel` (`porsi = "1 | 1"`, `catatan = "jika masih ada | diambil nanti"`).
   - **Aturan Produksi**: Di CSV, pesanan nominal rupiah memakai porsi placeholder `1` dan pesanan bersyarat mencantumkan syarat di catatan; namun pada **aplikasi produksi wajib memicu `"needs_review": true`** agar admin mengonfirmasi harga/takaran/ketersediaan stok sebelum transaksi disahkan.

3. **Item Paket Gabungan Bertanda `+` (4 Baris)**
   - Baris Excel `192`: `Nasi + Tumis Kacang Panjang + Salem Balado` (2 porsi)
   - Baris Excel `221`: `Nasi + Tumis Pare + Telur` (2 porsi)
   - Baris Excel `256`: `Nasi + Tumis Terong + Bakwan` (2 porsi)
   - Baris Excel `293`: `Nasi + Capcay + Perkedel` (2 porsi)
   - **Aturan**: Paket nasi rames/bungkus gabungan bertanda `+` dihitung sebagai **1 entri item menu tunggal**, **bukan** dipecah menjadi 3 item terpisah.

4. **Ketergantungan Konteks Lintas *Bubble* (2 Baris)**
   - **Baris Excel `10`**: `"Ya ibu , apa ada yang antar ibu ,, ayam bakarnya  agag gosong 2 paha bu + sambelnya."` $\rightarrow$ `Target_Nama_Pemesan = "Bu Anna Sevila"`, `Target_Menu = "Ayam Bakar | Sambal"`, `Target_Jumlah_Porsi = "2 | 2"`, `Target_Catatan_Khusus = "paha agak gosong | -"`. Identitas pemesan dan konteks keluhan/pesanan merujuk pada percakapan sebelumnya.
   - **Baris Excel `322`**: `"Mau ya kalau ada nanti diambil sama pergedel 1"` $\rightarrow$ `Target_Menu = "Dori Asam Manis | Perkedel"`, `Target_Jumlah_Porsi = "1 | 1"`. Frasa `"Mau ya"` merujuk pada penawaran menu pada *bubble* sebelumnya (`Dori Asam Manis`).
   - **Rekomendasi Arsitektur AI**: Pada lingkungan produksi, sertakan *sliding window context* (2–3 pesan terakhir dari staf/pelanggan terkait) ke dalam *prompt* parser atau tandai `"needs_review": true` apabila terdeteksi anafora tanpa entitas menu eksplisit.

### 5.3 Rekomendasi Evaluasi AI & Spesifikasi Fitur Full-Stack

#### Untuk Tim Applied AI
1. **Stratified Group-Aware Split (*Zero-Leakage*)**: Saat memecah `Dataset_Ground_Truth_Final.csv` (`350` baris) menjadi data latih dan uji, lakukan *stratified split* berdasarkan kombinasi `Kategori_Pesan`, `Tingkat_Kesulitan_Teks`, dan validitas order (`Target_Menu != '-'`), sambil memastikan pesan duplikat identik pada `Pesan_Gabungan` (seperti `'Ayam goreng serundeng dada 2'`) tidak terpecah antara *train* dan *test*.
2. **Wajib *Open-Vocabulary* (Dominasi Menu *Singleton*)**: Sebanyak **142 dari 274 variasi nama menu unik (51,82%)** pada `Dataset_Ground_Truth_Final.csv` hanya muncul 1 kali. Model tidak boleh bergantung pada *closed-set classification*; gunakan ekstraksi entitas *open-vocabulary* (LLM *structured output* / *in-context learning*).
3. **Metrik Evaluasi Hibrida**:
   - **Deteksi Transaksi (*Order vs Non-Order*)**: Precision, Recall, dan F1-Score biner (mengukur ketahanan terhadap 17 *hard negative*).
   - **Kuantitas Porsi & Nama Pemesan**: *Exact Match* (nilai integer porsi harus presisi 100%; ejaan nama seperti `Melina` telah distandardisasi di GT).
   - **Ekstraksi Nama Menu (*Open-Vocabulary*)**: Kombinasi *Normalized Exact Match* (ejaan varian di GT seperti `Capcay`, `Orek Tempe`, `Ayam Rica-Rica`, `Bakso`, `Saus`, dan `Kembung Bakar Kecap` telah diseragamkan) + *Fuzzy Matching* (misal *Levenshtein / Token Set Ratio*) dan/atau *Semantic Embedding Similarity* untuk variasi penulisan bebas pada data produksi.
4. **Penanganan *Single-Turn Unresolvable Context***: Dua baris pada GT (baris Excel `10` dan `322`) bergantung pada konteks pesan sebelumnya. Dalam evaluasi *single-message*, baris tersebut perlu ditandai khusus atau dievaluasi dengan *context window* pesan sebelumnya.

#### Untuk Tim Full-Stack Web
1. **Modul *Daily Active Menu* & Jadwal Operasional**: Admin dapat menginput atau mem-parsing pesan *broadcast* `Katalog_Menu_Harian` tiap pagi untuk menjadi daftar referensi/autocompletion harian tanpa membatasi parser untuk membuat item *ad-hoc*, dilengkapi pengaturan status operasional (`Buka Reguler 08:00–14:00`, `Mode Ramadan PO 15:00`, `PO Paket Khusus`, dan `Libur`).
2. **Fitur *Proxy Ordering* (Pesanan Titipan)**: Sediakan kolom terpisah antara **Akun Pengirim/Penerus** (`Pengirim_Bersih`, misal staf kantin) dan **Nama Pemesan Aktual** (`nama_pemesan`), dilengkapi daftar pilihan cepat/autocomplete pelanggan titipan rutin yang teridentifikasi di data (seperti `Bu Lita`, `Melina`, `Ma Naqvi`, `Bu Grace`, `Bu Anna Sevila`).
3. **Pilihan Cepat Titik Antar & Metode Logistik**: Sediakan *tag/chip* pilihan cepat untuk lokasi pengiriman dan catatan logistik berulang di klaster perumahan & sekolah sekitar: `MBR` (termasuk format blok seperti `MBR F9/33`), `Sevila`, `Takeshi`, `Bensi`, `Titip Satpam`, `Gantung Pagar`, dan `Diambil Sore`.
4. **Antrean *Needs Review* (Human-in-the-Loop)**: Halaman khusus bagi admin untuk memvalidasi pesanan berbendera `"needs_review": true` (pesanan nominal rupiah seperti `10k`/`20k`, pesanan kondisional `jika masih ada`, atau pesan dengan referensi lintas *bubble*) sebelum masuk ke rekap omzet/dapur.

---

## 6. Panduan Memuat & Memvalidasi Dataset (Python)

Skrip berikut telah diuji langsung terhadap berkas aktual pada repositori ini untuk memuat kedua dataset utama, membersihkan karakter Unicode `\u202f` pada kolom `Waktu`, memvalidasi integritas pemisah `|`, serta mengonversi setiap baris *ground truth* menjadi struktur *dictionary*/JSON terstandardisasi.

```python
import json
import pandas as pd

# 1. Memuat dataset bersih penuh dan ground truth final
df_full = pd.read_csv("Dataset_Pesanan_Bersih_Full.csv", dtype=str)
df_gt = pd.read_csv("Dataset_Ground_Truth_Final.csv", dtype=str)

# 2. Normalisasi karakter Narrow No-Break Space (\u202f) sebelum konversi datetime
for df_target in (df_full, df_gt):
    df_target["Waktu_Clean"] = (
        df_target["Waktu"]
        .astype(str)
        .str.replace("\u202f", " ", regex=False)
        .str.strip()
    )
    df_target["Timestamp"] = pd.to_datetime(
        df_target["Tanggal"].astype(str).str.strip() + " " + df_target["Waktu_Clean"],
        format="%m/%d/%y %I:%M %p",
        errors="raise",
    )


def validate_ground_truth(df: pd.DataFrame, expected_rows: int = 350) -> None:
    """Memvalidasi dimensi, kelengkapan nilai, kesejajaran pemisah '|', dan tipe porsi."""
    expected_cols = [
        "Tanggal", "Waktu", "Pengirim_Bersih", "Kategori_Pesan", "Pesan_Gabungan",
        "Target_Nama_Pemesan", "Target_Menu", "Target_Jumlah_Porsi",
        "Target_Catatan_Khusus", "Tingkat_Kesulitan_Teks",
    ]
    assert list(df[expected_cols].columns) == expected_cols, "Skema kolom tidak sesuai!"
    assert df.shape[0] == expected_rows, f"Jumlah baris seharusnya {expected_rows}, ditemukan {df.shape[0]}"
    assert int(df[expected_cols].isna().sum().sum()) == 0, "Ditemukan sel NaN!"

    for idx, row in df.iterrows():
        excel_row = idx + 2
        menus = [m.strip() for m in str(row["Target_Menu"]).split("|")]
        qtys = [q.strip() for q in str(row["Target_Jumlah_Porsi"]).split("|")]
        notes = [n.strip() for n in str(row["Target_Catatan_Khusus"]).split("|")]

        if not (len(menus) == len(qtys) == len(notes)):
            raise ValueError(
                f"Baris Excel {excel_row} tidak sejajar: "
                f"menu={len(menus)}, porsi={len(qtys)}, catatan={len(notes)}"
            )

        if str(row["Target_Menu"]).strip() != "-":
            for q in qtys:
                if not q.isdigit() or int(q) <= 0:
                    raise ValueError(
                        f"Baris Excel {excel_row} memiliki porsi tidak valid: '{q}'"
                    )


def parse_gt_row(row: pd.Series) -> dict:
    """Mengonversi satu baris Dataset_Ground_Truth_Final menjadi dictionary/JSON terstruktur."""
    menu_str = str(row["Target_Menu"]).strip()
    nama_raw = str(row["Target_Nama_Pemesan"]).strip()

    if menu_str == "-":
        return {
            "is_order": False,
            "nama_pemesan": None if nama_raw == "-" else nama_raw,
            "items": [],
            "tingkat_kesulitan": str(row["Tingkat_Kesulitan_Teks"]).strip(),
        }

    menus = [m.strip() for m in menu_str.split("|")]
    qtys = [int(q.strip()) for q in str(row["Target_Jumlah_Porsi"]).split("|")]
    notes = [n.strip() for n in str(row["Target_Catatan_Khusus"]).split("|")]

    if not (len(menus) == len(qtys) == len(notes)):
        raise ValueError("Jumlah elemen pemisah '|' tidak sejajar pada baris input.")

    items = [
        {
            "nama_menu": menu,
            "jumlah_porsi": qty,
            "catatan_item": None if note == "-" else note,
        }
        for menu, qty, note in zip(menus, qtys, notes)
    ]

    return {
        "is_order": True,
        "nama_pemesan": nama_raw,
        "items": items,
        "tingkat_kesulitan": str(row["Tingkat_Kesulitan_Teks"]).strip(),
    }


if __name__ == "__main__":
    validate_ground_truth(df_gt, expected_rows=350)
    print(f"Dataset_Pesanan_Bersih_Full : {len(df_full)} baris dimuat.")
    print(f"Dataset_Ground_Truth_Final  : {len(df_gt)} baris tervalidasi 100%.")
    print(json.dumps(parse_gt_row(df_gt.iloc[3]), indent=2, ensure_ascii=False))
```

---

## 8. Ringkasan Benchmark Applied AI & Panduan Menjalankan FastAPI (`ae/production/`)

### 8.1 Perbandingan Hasil Benchmark Model 1 vs Model 2 (Standar Resmi Fase 2)

Evaluasi resmi Fase 2 dilakukan secara *group-aware* bebas *data leakage* di atas split tunggal [`ae/fatiyya/data_ner/split.csv`](ae/fatiyya/data_ner/split.csv) (**279 baris `dev` 5-fold / 71 baris *locked test***), menggunakan tokenisasi `parser_crf.tokenisasi`, *post-processing* hybrid terpadu (`ae/production/src/postprocess_hybrid.py::decode_hybrid()`), serta evaluator utama [`ae/fatiyya/evaluasi.py`](ae/fatiyya/evaluasi.py) (`ITEM_F1`) dan metrik pelengkap [`ae/production/src/evaluate.py`](ae/production/src/evaluate.py). Ringkasan lengkap tersimpan di [`ae/production/artifacts/final_benchmark_report.json`](ae/production/artifacts/final_benchmark_report.json).

#### A. Evaluasi 5-Fold CV Dev (279 Baris, Out-of-Fold)

| Metrik Evaluasi | Model 1: `Stacked CRF + decode_hybrid` (`289.4 KB`) | Model 2: `IndoBERT Two-Stage + decode_hybrid` (`~947 MB`) |
| :--- | :---: | :---: |
| **`ITEM_F1` (Menu + Porsi) [Utama]** | **`0.9756`** (`0.976 ± 0.011` / fold) | `0.9683` (`0.968 ± 0.010` / fold) |
| **`is_order` F1** | **`0.9821`** | `0.9777` |
| **Hard-Negative Lolos** | `2/14` | `2/14` |
| **`menu_f1`** | **`0.9783`** | `0.9710` |
| **Pesanan Sempurna** | **`0.9200`** | `0.8889` |
| **Akurasi Nama Pemesan** | `0.9556` | **`0.9600`** |
| **`item_note_f1` / `tx_logistic_f1`** | `0.8398` / **`0.9492`** | **`0.8448`** / `0.9180` |
| **Latensi P50** | **`1.57 ms`** (CPU; `decode` `0.23 ms`) | `17.67 ms` (T4 GPU) |

#### B. Evaluasi Final 1× *Locked Test* (71 Baris, Zero-Leakage)

| Metrik Evaluasi | Model 1: `Stacked CRF + decode_hybrid` (`stacked_crf_v1`) | Model 2: `IndoBERT Two-Stage + decode_hybrid` |
| :--- | :---: | :---: |
| **`ITEM_F1` (Menu + Porsi) [Utama]** | `0.9106` | **`0.9529`** |
| **`is_order` F1** | `0.9828` | **`0.9915`** |
| **Hard-Negative Lolos** | `1/3` | `1/3` |
| **`menu_f1`** | `0.9106` | **`0.9640`** |
| **Pesanan Sempurna** | `0.8448` | **`0.8793`** |
| **Akurasi Nama Pemesan** | `0.9655` | `0.9655` |
| **`item_note_f1` / `tx_logistic_f1`** | **`0.8718`** / **`1.0000`** | `0.8500` / `0.8000` |
| **Edge Case 2 `needs_review` Recall** | `N/A (0/0)`* | `N/A (0/0)`* |
| **Latensi P50 (P95)** | **`1.52 ms`** (`2.26 ms`, CPU) | `22.59 ms` (T4 GPU) |

*\*Catatan*: Seluruh 7 sampel Edge Case 2 (nominal rupiah & pesanan bersyarat) berada di `dev.csv` (`edge2_total = 0` di `test.csv`), sehingga metrik Edge Case 2 pada *locked test* bernilai `N/A` (bukan kegagalan model; di `dev.csv` recall Model 1 tercatat `0.7143`).

> [!TIP]
> **Keputusan Model Produksi (`stacked_crf_v1`)**: Model produksi resmi dikunci pada **`Stacked CRF + decode_hybrid`** karena unggul di 5-Fold CV Dev (`ITEM_F1` `0.9756` vs `0.9683`), unggul pada `item_note_f1` (`0.8718`) dan `tx_logistic_f1` (`1.0000`) di test, hanya berukuran **`289.4 KB` (`~296 KB`)** (vs `~947 MB`), berjalan di CPU murni tanpa `torch`/`transformers`, dan berlatensi **`1.52 ms` P50**. Rincian lengkap & arsip eksperimen Fase 1 (`ae/naufal/evaluation_report.json` pada split lama 281/69) terdokumentasi di [`ae/ROADMAP_AE.md`](ae/ROADMAP_AE.md).

### 8.2 Cara Menjalankan FastAPI Microservice & Pengujian (`ae/production/`)

1. **Jalankan server FastAPI dari direktori `ae/production/`**:
   ```bash
   cd ae/production
   # Gunakan virtual environment proyek di root (.venv)
   ../../.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
   ```
   Variabel lingkungan opsional:
   - `ORDER_PARSER_MODEL_DIR`: path ke direktori artefak model (default otomatis memakai `ae/production/artifacts/stacked_crf_v1` jika `order_parser_v1` tidak tersedia).
   - `QUANTIZE_CPU=true`: mengaktifkan *dynamic INT8 quantization* di CPU apabila memilih model IndoBERT.

2. **Jalankan seluruh unit & integration test**:
   ```bash
   .venv/bin/python -m pytest ae/production/tests/ -v
   ```

3. **Jalankan sebagai container Docker (CPU-only, sama dengan lingkungan produksi)**: lihat §8.6.

### 8.3 Sumber Data, Model, & Library

| Komponen | Sumber / Keterangan |
| :--- | :--- |
| **Data latih & uji** | `ds/Dataset_Ground_Truth_Final.csv` (350 baris berlabel) dari tim Data Science, berasal dari log grup WhatsApp pemesanan Kantin Baiiq MBR yang telah dianonimkan (§2.2, §4). Data mentah ber-PII (`chat_mentah.txt`, `dataset_wa.csv`) **tidak** disertakan di repositori. Kolom `Kategori_Pesan` **tidak** dipakai sebagai fitur model karena bocor terhadap label dan tidak tersedia saat inferensi (admin hanya menempel teks). |
| **Model 1 — Stacked CRF (produksi)** | Dilatih **dari nol** oleh tim pada 279 baris `dev` ([`ae/fatiyya/6_model_crf.ipynb`](ae/fatiyya/6_model_crf.ipynb), [`ae/fatiyya/parser_crf.py`](ae/fatiyya/parser_crf.py)). Tidak memakai model pretrained. Artefak: [`ae/production/artifacts/stacked_crf_v1/`](ae/production/artifacts/stacked_crf_v1/) · **unduh di [Google Drive](https://drive.google.com/drive/folders/13D4U21Hz_LppGb7kRaFzvgh1gg0B84gD?usp=sharing)**. |
| **Model 2 — IndoBERT Two-Stage (pembanding)** | *Fine-tuning* model pretrained [`indobenchmark/indobert-base-p1`](https://huggingface.co/indobenchmark/indobert-base-p1) (IndoNLU) sebagai *sequence classifier* + *token classifier* ([`ae/naufal/4b_indobert_official_split_colab.ipynb`](ae/naufal/4b_indobert_official_split_colab.ipynb)). Hanya untuk perbandingan, tidak di-deploy. |
| **Library utama** | `sklearn-crfsuite` (CRF), `scikit-learn` (TF-IDF + LogisticRegression), `rapidfuzz` (pencocokan menu *fuzzy*), `pandas`/`numpy`/`scipy`, `fastapi` + `pydantic` v2 + `uvicorn` (serving), `pytest` (pengujian); `transformers`/`torch`/`seqeval` hanya untuk Model 2. Versi produksi dikunci di [`ae/production/requirements-prod.txt`](ae/production/requirements-prod.txt). |
| **API proprietary** | Google Gemini API (`google-genai`) khusus untuk fitur generatif ringkasan harian, **bukan** untuk ekstraksi pesanan (lihat §8.8). |

### 8.4 Penanganan *Class Imbalance*

Data berlabel tidak seimbang: **283 pesanan (80,86%)** berbanding **67 non-pesanan (19,14%)**, dan hanya **17** di antaranya *hard negative* (pesan yang mirip pesanan tetapi bukan pesanan). Model naif yang selalu menjawab "pesanan" sudah mendapat akurasi ±81% tanpa belajar apa pun, sehingga akurasi tidak dipakai sebagai acuan. Penanganannya dilakukan di tiga tempat:

1. **Split**: pembagian 80/20 **terstratifikasi 5 strata** (pesanan Mudah / Sedang / Sulit, basa-basi, *hard negative*) dan *group-aware* (teks identik selalu berada di bagian yang sama), `random_state=42`, sehingga proporsi kelas minoritas terjaga di `dev` (279 baris, 5-fold) maupun *locked test* (71 baris). Sumber tunggal: [`ae/fatiyya/data_ner/split.csv`](ae/fatiyya/data_ner/split.csv).
2. **Model**: classifier Tahap 1 (pesanan / bukan) memakai `LogisticRegression(class_weight='balanced')`, sehingga kesalahan pada kelas non-pesanan diberi bobot lebih besar sebanding dengan kelangkaannya.
3. **Metrik**: metrik utama adalah **`ITEM_F1`** (menu + porsi harus benar) dan `is_order` **F1**, bukan akurasi. Jumlah *hard negative* yang lolos dilaporkan terpisah (`2/14` di dev, `1/3` di test) agar kelemahan pada kelas tersulit tidak tertutup oleh skor rata-rata.

### 8.5 Riwayat Eksperimen & Dampak Tuning (Model 1, 5-Fold CV Dev)

Setiap perubahan diukur dengan evaluator dan split yang sama ([`ae/fatiyya/evaluasi.py`](ae/fatiyya/evaluasi.py), `ITEM_F1` *out-of-fold* pada 279 baris dev).

| Tahap | `ITEM_F1` dev | Dampak / Keputusan |
| :--- | :---: | :--- |
| Baseline *rule-based* (regex tim DS) | `0.774` | Titik awal; semua *hard negative* lolos, presisi item rendah (`0.712`). |
| CRF fitur dasar (kata ±2, bentuk, angka, kurung, kamus menu/catatan/logistik) | `0.935` | +0.161 dari baseline. |
| + perbaikan angka harga (`10k`, `20 rb`) & arah QTY → menu | `0.941` | +0.006. |
| + fitur posisi (`nomor_urut`, `nempel_huruf`, `awal_isi_baris`) & pemecahan span menu | `0.970` | +0.029; perbaikan terbesar setelah model dasar. |
| Tahap 1 varian A: TF-IDF saja | `0.968` | **Ditolak**: pesanan terlewat naik 6 → 11. |
| Tahap 1 varian B: TF-IDF + fitur keluaran CRF (*stacking* OOF) | `0.974 ± 0.012` | **Dipilih**: `is_order` F1 `0.982`, non-pesanan lolos 2/54. |
| *Grid search* `c1 × c2` CRF (5 × 4 kombinasi) | `0.965`–`0.971` | Selisih antarkombinasi lebih kecil dari simpangan antar-fold (±0.012) → tetap default `c1 = c2 = 0.1` untuk menghindari *overfitting* pada dev. |
| *Post-processing* hybrid `decode_hybrid()` (item dari CRF + lapisan kontrak produksi) | **`0.976 ± 0.011`** | **Konfigurasi produksi** (`stacked_crf_v1`). |

**Perbandingan *post-processing*** (tag BIO sama, hanya decoder berbeda; [`ae/fatiyya/hasil_eksperimen/banding_postprocessing.csv`](ae/fatiyya/hasil_eksperimen/banding_postprocessing.csv)): decoder `ke_json` `0.974` vs `decode_predictions_to_order` `0.957`. Selisih ini sebagian besar berasal dari satu *bug* normalisasi menu (`ayam goreng serundeng` tergandakan); setelah *bug* diperbaiki di `src/preprocess.py`, selisihnya menyusut menjadi `0.974` vs `0.968`, dan keduanya digabung menjadi `decode_hybrid()`.

> [!NOTE]
> Fitur dan kamus CRF diperbaiki berdasarkan analisis error pada data dev, sehingga skor dev Model 1 cenderung **optimistis**. Hal ini konsisten dengan hasil *locked test* yang dibuka sekali di akhir (§8.1B), di mana IndoBERT menggeneralisasi lebih baik (`0.953` vs `0.911`). Stacked CRF tetap dipilih untuk produksi karena alasan ukuran, latensi, dan kebutuhan CPU (§8.1).

### 8.6 Deployment (Docker CPU-only & AWS EC2)

Model produksi di-*serve* sebagai container Docker ringan tanpa `torch`/`transformers` ([`ae/production/Dockerfile`](ae/production/Dockerfile), dependensi di [`requirements-prod.txt`](ae/production/requirements-prod.txt)). Ukuran image ±769 MB di disk (±174 MB terkompresi); artefak model hanya ±296 KB.

```bash
cd ae/production
docker build -t kantin-ai:dev .
docker run --rm -p 8000:8000 --env-file .env kantin-ai:dev
# Swagger: http://localhost:8000/docs · Health: http://localhost:8000/health
```

- **Variabel lingkungan**: salin [`ae/production/.env.example`](ae/production/.env.example) menjadi `.env` (`GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`). Tanpa `GEMINI_API_KEY`, parser tetap berjalan dan fitur ringkasan memakai *fallback*.
- **Keamanan rahasia**: `.env` dikecualikan oleh `.gitignore` dan [`.dockerignore`](ae/production/.dockerignore), sehingga API key tidak masuk ke Git maupun ke image.
- **Integrasi (lokal/pengembangan)**: service `ai` didefinisikan di [`fs/backend/docker-compose.yml`](fs/backend/docker-compose.yml) dan dipanggil backend Express melalui `AI_SERVICE_URL` (`POST /api/v1/parse-order`).
- **Catatan hosting**: Hugging Face Spaces tidak dipakai karena Docker Space pada CPU gratis kini memerlukan langganan PRO, dan Render meminta verifikasi kartu pembayaran.

#### Lingkungan produksi (aktif sejak 18 Des 2026)

| Komponen | Keterangan |
| :--- | :--- |
| Server | AWS EC2, Amazon Linux 2023, 2 vCPU, RAM ±1 GB + swap 2 GB, disk 8 GB, Elastic IP |
| Orkestrasi | Docker Compose, 4 container dalam satu server |
| `web` | Caddy: menyajikan frontend React + HTTPS otomatis |
| `backend` | Express (memanggil service `ai` lewat jaringan internal Docker) |
| `ai` | FastAPI `stacked_crf_v1` (parser) + Gemini (`generate-summary`, dengan *fallback*) |
| `db` | PostgreSQL 16 |
| Domain | Web: `https://kantin-baiiq.duckdns.org` · API AI: `https://ai.kantin-baiiq.duckdns.org/docs` (login reviewer) |

- **Akses jaringan**: hanya port 80 dan 443 yang terbuka untuk umum; SSH dibatasi ke IP tertentu. Backend, AI, dan database tidak dapat diakses langsung dari internet. Swagger AI dibuka untuk reviewer melalui subdomain `ai.` di balik Caddy dengan autentikasi.
- **Rahasia**: kredensial database, `GEMINI_API_KEY`, dan login reviewer hanya ada di `.env` server, tidak di Git.
- **Pembaruan**: perubahan yang sudah di-*merge* ke `main` di-deploy ulang dengan menjalankan skrip setup di server (pull, build, lalu menyalakan ulang container).
- **Belum selesai**: uji alur lengkap di browser (login → menu → parse chat → konfirmasi → ringkasan AI), backup database berkala, dan pemantauan biaya AWS. Berkas compose produksi & `Caddyfile` masih berada di server dan belum dimasukkan ke repositori.

### 8.7 Keterbatasan

1. **Test set kecil**: *locked test* hanya 71 baris dengan 3 *hard negative*, sehingga satu kesalahan menggeser skor cukup besar; hasil test perlu dibaca bersama hasil 5-fold dev.
2. **Konteks lintas *bubble***: model membaca satu pesan (*single-turn*). Pesan yang merujuk pesan sebelumnya (mis. anafora tanpa nama menu, pesan staf tanpa tag nama) tidak dapat diselesaikan sepenuhnya dan ditandai `needs_review = true` untuk dicek admin (*human-in-the-loop*).
3. **Nama pemesan yang ditulis polos di baris pertama**: `nama_pemesan` ditentukan berurutan dari aturan format WhatsApp (`👆 Nama` di baris akhir, header `*Nama*` di baris awal), lalu label `NAME` dari model, dan terakhir nama akun pengirim. Di 225 pesanan dev, 173 (77%) tidak menulis nama di teks sama sekali (mis. langsung `bu mau pesen ...`), sehingga nama akun pengirim memang jawaban yang benar; 35 memakai `👆` dan 14 memakai `*Nama*`. Nama yang ditulis polos di baris pertama (mis. `Mia` tanpa tanda `*`) hanya muncul 1 kali, sehingga tidak dipelajari model (label `NAME` hanya 52 contoh latih) dan tidak tertangkap aturan; sistem memakai nama akun pengirim dan admin dapat mengoreksinya saat validasi. Aturan tambahan "baris pertama = nama" sengaja tidak dibuat karena baris pertama pesan sering berupa sapaan (`Bu`, `Pagi bu`, `Assalamualaikum`) yang akan salah terbaca sebagai nama.
4. **Skor dev Model 1 optimistis** karena perbaikan fitur berbasis error dev (lihat catatan §8.5).
5. **Cakupan data**: 350 pesan berlabel dari satu UMKM dengan gaya penulisan khas; penerapan ke UMKM lain memerlukan pelabelan tambahan dari data asli.

### 8.8 Fitur Generatif AI (`POST /api/v1/generate-summary`) & Mekanisme Fallback

Untuk memenuhi kebutuhan operasional dapur dan pemilik kantin sekaligus rubrik *Main Quest* fitur generatif AI, layanan [`ae/production/api/main.py`](ae/production/api/main.py) menyediakan endpoint terpisah `POST /api/v1/generate-summary` ([`ae/production/src/genai/summary.py`](ae/production/src/genai/summary.py)) menggunakan SDK resmi **`google-genai`** (**bukan** untuk ekstraksi pesanan, yang tetap sepenuhnya dijalankan oleh model latih sendiri `stacked_crf_v1`).

1. **Tujuan & Kontrak JSON**:
   - **Input (`GenerateSummaryRequest`)**: menerima payload dashboard harian dari backend Express (`tanggal`, `ringkasan_pesanan` dengan `total_confirmed`, `total_needs_review`, `total_porsi_terpesan`, serta `rekap_dapur_per_menu`) ditambah daftar opsional `catatan_khusus` (`nama_pemesan`, `nama_menu`, `jumlah_porsi`, `catatan_item`, `catatan_transaksi`, `metode_antar`) dan `forecast_besok`. UUID internal (`daily_menu_id`) maupun data sensitif (nomor HP/PII) tidak dikirim ke prompt LLM.
   - **Output (`GenerateSummaryResponse`)**: mengembalikan `tanggal`, `ringkasan_dapur` (fokus porsi masak & catatan khusus), `ringkasan_pemilik` (fokus performa pesanan, stok habis/menipis, antrean `needs_review`, dan forecast), `poin_penting` (daftar ringkas siap baca/kirim WhatsApp), serta metadata transparansi `source` (`"gemini"` | `"fallback"`), `model_used`, dan `fallback_reason`.
2. **Teknik Prompting Terstruktur & *Few-Shot***:
   - Memakai *system instruction* operasional Bahasa Indonesia, *temperature* rendah (`0.2`), mode keluaran JSON ketat (`response_mime_type="application/json"`), dan **2 contoh *few-shot*** (hari aktif dengan catatan khusus & stok menipis, serta hari kosong dengan antrean `needs_review`).
3. **Validasi Angka Anti-Halusinasi (`validate_summary_numbers`)**:
   - Seluruh bilangan bulat yang muncul pada keluaran Gemini (`ringkasan_dapur`, `ringkasan_pemilik`, `poin_penting`) dicocokkan terhadap himpunan angka valid dari payload input (`total_confirmed`, `total_porsi_terpesan`, `sisa_kuota`, `total_porsi_dipesan`, `jumlah_porsi`, angka tanggal/catatan/forecast). Bila muncul angka baru yang dikarang LLM atau total porsi/pesanan utama hilang pada hari aktif, keluaran Gemini otomatis ditolak (`validation_mismatch`).
4. **Mekanisme *Graceful Fallback* Template Deterministik**:
   - Sebelum integrasi LLM, `build_deterministic_summary()` selalu menyiapkan ringkasan berbasis template deterministik yang tetap informatif (termasuk untuk hari tanpa pesanan terkonfirmasi). Endpoint tetap mengembalikan **HTTP `200`** dengan `source="fallback"` dan `model_used="template-deterministik"` tanpa mengganggu alur admin saat terjadi kondisi berikut:
     - `missing_api_key`: `GEMINI_API_KEY` kosong (langsung fallback tanpa panggilan jaringan).
     - `timeout`: panggilan melewati batas `GEMINI_TIMEOUT_SECONDS` (default `10` detik, di bawah timeout 30 detik backend Express).
     - `quota_exceeded`: respons HTTP `429` / `RESOURCE_EXHAUSTED`.
     - `model_not_found`: model Gemini yang dikonfigurasi mengembalikan HTTP `404` (bila bukan model default, sistem otomatis mencoba ulang 1× ke `gemini-3.5-flash-lite` sebelum jatuh ke fallback).
     - `invalid_json` / `validation_mismatch` / `api_error`: JSON LLM rusak, gagal lolos validator angka, atau gangguan jaringan/API lainnya.
5. **Variabel Lingkungan**: dikonfigurasi lewat [`ae/production/.env.example`](ae/production/.env.example) (`GEMINI_API_KEY`, `GEMINI_MODEL` dengan default operasional `gemini-3.5-flash-lite`, `GEMINI_TIMEOUT_SECONDS=10`) dan diuji otomatis melalui 10 skenario *mock* di [`ae/production/tests/test_generate_summary.py`](ae/production/tests/test_generate_summary.py).

---

*Dokumentasi ini disusun berdasarkan verifikasi langsung terhadap seluruh berkas pipeline dan dataset pada direktori proyek Capstone Kantin Baiiq MBR.*