# Dokumentasi Teknis & Serah Terima Data — Sistem Manajemen & Ekstraksi Pesanan Otomatis UMKM Kantin Baiiq MBR

> **Program Capstone ASAH** | **Dokumentasi Serah Terima Lintas Tim (Data Science, Applied AI, dan Full-Stack Web)**

Dokumen ini merupakan referensi teknis utama (*Single Source of Truth*) untuk ekosistem data proyek **Sistem Manajemen & Ekstraksi Pesanan Otomatis UMKM Kantin Baiiq MBR**. Seluruh skema kolom, metrik statistik, alur *pipeline*, aturan *edge case*, serta kontrak integrasi di dalam dokumen ini telah diverifikasi langsung terhadap berkas aktual pada direktori utama (*root*) repositori.

---

## 1. Ringkasan Proyek & Konteks Domain Bisnis

### 1.1 Tujuan Proyek
Proyek ini bertujuan mengotomatiskan proses pencatatan pesanan pelanggan yang masuk melalui grup WhatsApp operasional **UMKM Kantin Baiiq MBR** menjadi data transaksi terstruktur. Data terstruktur tersebut selanjutnya digunakan untuk:
1. **Analisis Data & Pemodelan (Data Science)**: Eksplorasi pola permintaan harian, jam puncak transaksi, retensi pelanggan, asosiasi kategori menu, serta penyusunan dataset *ground truth* dan *knowledge base* operasional.
2. **Ekstraksi Pesanan Berbasis NLP/LLM (Applied AI)**: Mengurai pesan percakapan bebas (*unstructured Indonesian/Sundanese-mixed WhatsApp text*) menjadi entitas terstruktur (`nama_pemesan`, `nama_menu`, `jumlah_porsi`, `catatan_item`, `catatan_transaksi`, serta penanda *review*) dan mengklasifikasikan intensi pesan pengguna.
3. **Integrasi Aplikasi & Dasbor Admin (Full-Stack Web)**: Menyajikan antarmuka pencatatan pesanan otomatis, manajemen menu harian, pencatatan pesanan titipan (*proxy ordering*), serta antrean verifikasi manual (*needs review*).

### 1.2 Karakteristik Domain Data: *Rotating Daily Menu*
Berbeda dengan restoran cepat saji yang memiliki daftar menu tetap, **Kantin Baiiq MBR menerapkan model bisnis menu harian berganti (*rotating daily menu*)** yang disiarkan setiap pagi oleh staf melalui pesan *broadcast* WhatsApp (`Katalog_Menu_Harian`).

Berdasarkan hasil audit pada 350 sampel *ground truth* (`Dataset_Ground_Truth_Final.csv`), ditemukan karakteristik leksikal sebagai berikut:
- **918 total kemunculan item pesanan** (akumulasi **1.813 porsi**) pada **283 baris transaksi valid**.
- **279 variasi nama menu unik** hasil normalisasi (*case-insensitive*).
- **145 nama menu (51,97% dari seluruh menu unik) hanya muncul satu kali (*singleton*)** di dalam sampel *ground truth*.

Implikasi arsitektural lintas tim dari karakteristik *long-tail* tersebut:
- **Tim Applied AI**: Model ekstraksi **tidak boleh** bergantung pada klasifikasi multi-kelas terhadap daftar menu statis (*closed-set classification*). Pendekatan wajib menggunakan **ekstraksi entitas berbasis *open-vocabulary*** (misalnya *prompted LLM / structured output* atau *sequence-to-sequence / NER*), dan dapat diperkaya dengan konteks *broadcast* `Katalog_Menu_Harian` pada tanggal terkait serta kamus alias di `Referensi_Menu_Populer_KantinBaiiq.csv`.
- **Tim Full-Stack Web**: Basis data dan antarmuka admin tidak boleh mengunci input pada satu katalog permanen saja, melainkan harus menyediakan skema ***Daily Active Menu*** (menu aktif per tanggal transaksi) sekaligus mendukung penambahan/pencocokan item dinamis (*ad-hoc item*) saat ekstraksi AI menemukan variasi menu baru.

---

## 2. Struktur Direktori Root & Tata Kelola Privasi Data

### 2.1 Struktur Direktori Root
Direktori utama repositori dikelompokkan berdasarkan peran masing-masing berkas aktual yang siap digunakan lintas tim:

```text
Capstone_KantinBaiiq/
│
├── # [1] Dataset Final Siap Distribusi (Aman untuk Tim Internal)
├── Dataset_Pesanan_Bersih_Full.csv          # 3.949 baris × 5 kolom (transaksi bersih untuk EDA)
├── Dataset_Ground_Truth_Final.csv           # 350 baris × 10 kolom (benchmark teranotasi untuk Tim AI)
├── train_ground_truth.csv                   # 280 baris × 10 kolom (split latih 80% zero-leakage)
├── test_ground_truth.csv                    # 70 baris × 10 kolom (split uji 20% zero-leakage)
├── Dataset_Intent_4Kelas.csv                # 300 baris × 5 kolom (dataset klasifikasi intent 4 kelas)
├── Referensi_Menu_Populer_KantinBaiiq.csv   # 50 baris × 6 kolom (kamus 50 menu populer, estimasi harga, & alias WA)
│
├── # [2] Notebook Pipeline Pemrosesan & Skrip Utilitas (End-to-End)
├── preprocessing_data.ipynb                 # Tahap 1: Parsing log mentah WA -> dataset_wa.csv
├── cleaning_dan_kategorisasi.ipynb          # Tahap 2: Anonimisasi lanjutan, klasifikasi 8 kelas, merging bubble
├── 2b_prelabeling_ground_truth.ipynb        # Tahap 3: Sampling terstratifikasi, auto pre-labeling, audit skema
├── 3_exploratory_data_analysis.ipynb        # Tahap 4: EDA komprehensif Q1–Q5, retensi MoM, & market basket analysis
├── split_ground_truth.py                    # Utilitas group-aware stratified 80:20 split (zero data leakage)
│
├── # [3] Basis Pengetahuan & Dokumentasi Teknis
├── KB_Operasional_KantinBaiiq.md            # Knowledge Base aturan bisnis, jadwal operasional, & edge cases untuk LLM
├── README.md                                # Dokumentasi serah terima teknis lintas tim (dokumen ini)
├── .gitignore                               # Pengecualian berkas sensitif lokal & artefak sementara
│
└── # [4] Data Sensitif Lokal (DILARANG PUSH / SHARE — Dikecualikan via .gitignore)
    ├── chat_mentah.txt                      # Log ekspor chat WhatsApp mentah (memuat nomor HP & nama asli)
    └── dataset_wa.csv                       # 13.736 baris × 4 kolom (masih memuat sisa kontak bernama & 1 NaN)
```

### 2.2 Peringatan Kepatuhan Privasi Data (Standar Program ASAH)
> [!CAUTION]
> **KEWAJIBAN PERLINDUNGAN PII (*PERSONALLY IDENTIFIABLE INFORMATION*):**
> 1. **`chat_mentah.txt`** memuat seluruh log ekspor WhatsApp mentah termasuk **nomor telepon pelanggan (`+62 ...`)**, **nama asli kontak**, dan **alamat blok perumahan** secara terbuka.
> 2. **`dataset_wa.csv`** meskipun telah memetakan nomor telepon menjadi `Pelanggan_1` s.d. `Pelanggan_139`, **masih memuat 10 identitas kontak bernama non-numerik** pada kolom `Pengirim_Anonim` yang mengandung nama asli pelanggan dan kode blok rumah (misalnya `D6/8`, `E5/19`), serta 1 baris bernilai `NaN`.
> 3. **Kedua berkas tersebut (`chat_mentah.txt` dan `dataset_wa.csv`) DILARANG KERAS untuk di-commit/di-push ke GitHub, diunggah ke penyimpanan publik, maupun dibagikan ke luar tim inti proyek.**
> 4. File **`.gitignore`** di root repositori harus memastikan `chat_mentah.txt`, `dataset_wa.csv`, serta artefak perantara (`Template_Ground_Truth_*.csv`, `Draft_Ground_Truth_*.*`) tidak ikut terunggah ke Git.
> 5. Tim Data Science, Applied AI, dan Full-Stack **hanya diperkenankan** menggunakan berkas pada kelompok `[1]` dan `[3]` sebagai bahan kerja bersama.

> [!NOTE]
> **Catatan Masking Alamat Blok pada Kolom `Pesan_Gabungan`:**
> Pada `Dataset_Pesanan_Bersih_Full.csv` dan `Dataset_Ground_Truth_Final.csv`, seluruh nomor telepon telah disensor (0 kemunculan nomor HP) dan identitas pengirim telah dipseudonimisasi menjadi `Pelanggan_N`. Namun, terdapat keterangan lokasi antar internal klaster perumahan di dalam isi chat (seperti `MBR F9/33`, `Sevila C8/1`, `Takeshi`, `Bensi`) yang dipertahankan agar model AI dapat mengekstrak `catatan_transaksi` dan lokasi antar. Apabila repositori akan dipublikasikan secara terbuka di luar kebutuhan internal proyek, disarankan menjalankan skrip *masking* token lokasi blok terlebih dahulu.

---

## 3. Alur Data Wrangling Pipeline (End-to-End)

Seluruh proses transformasi hingga analisis data dikerjakan secara berurutan melalui empat *Jupyter Notebook* dan skrip split data berikut:

```text
chat_mentah.txt (Log ekspor chat WhatsApp mentah — LOKAL/PRIVAT)
   │
   ▼ [1] preprocessing_data.ipynb
dataset_wa.csv (13.736 baris pesan × 4 kolom — LOKAL/PRIVAT)
   │
   ▼ [2] cleaning_dan_kategorisasi.ipynb
   ├──► Dataset_Pesanan_Bersih_Full.csv (3.949 baris transaksi × 5 kolom)
   └──► Template_Ground_Truth_Aris.csv (artefak perantara: 350 baris terstratifikasi)
           │
           ▼ [3] 2b_prelabeling_ground_truth.ipynb + Audit Manual 350/350 Baris
           ├──► Draft_Ground_Truth_PreLabeled.csv & .xlsx (artefak draf review)
           └──► Dataset_Ground_Truth_Final.csv (350 baris × 10 kolom)
                   │
                   ├──► split_ground_truth.py ──► train_ground_truth.csv (280) & test_ground_truth.csv (70)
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

### Tahap 3 — `2b_prelabeling_ground_truth.ipynb` & `split_ground_truth.py`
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
  4. **Audit Skema Otomatis & Group-Aware Stratified Split (`split_ground_truth.py`)**:
     - Memvalidasi dimensi `(350, 10)`, **0 sel `NaN`**, **0 ketidaksejajaran pemisah `|`**, dan **0 nilai porsi non-bilangan bulat**.
     - Membagi dataset menjadi `train_ground_truth.csv` (**280 baris / 80%**) dan `test_ground_truth.csv` (**70 baris / 20%**) secara terstratifikasi berdasarkan `Kategori_Pesan`, `Tingkat_Kesulitan_Teks`, dan validitas order dengan **0 kebocoran teks `Pesan_Gabungan`**.
- **Output Utama**: `Dataset_Ground_Truth_Final.csv` (**350 baris × 10 kolom**), `train_ground_truth.csv` (**280 baris × 10 kolom**), dan `test_ground_truth.csv` (**70 baris × 10 kolom**).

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

### 4.2 Tabel Skema `Dataset_Ground_Truth_Final.csv`, `train_ground_truth.csv`, & `test_ground_truth.csv` (10 kolom)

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

### 4.3 Tabel Skema Dataset Pendukung

#### A. `Dataset_Intent_4Kelas.csv` (300 baris × 5 kolom)
Digunakan untuk melatih atau mengevaluasi komponen klasifikasi intensi (*Intent Router*) sebelum ekstraksi entitas:
- `Tanggal` (`string`): Tanggal pesan.
- `Waktu` (`string`): Waktu pesan (mengandung `\u202f`).
- `Pengirim_Bersih` (`string`): Identitas teranonimisasi (`Pelanggan_N` / akun staf).
- `Pesan_Bersih` (`string`): Teks pesan bersih.
- `Intent_4Kelas` (`string`): Label kelas intensi (`Order_Harian`, `Order_Titipan_Staf`, `Katalog_atau_Info_Staf`, `Basa_Basi_atau_Tanya`).

#### B. `Referensi_Menu_Populer_KantinBaiiq.csv` (50 baris × 6 kolom)
Kamus referensi 50 menu populer Kantin Baiiq MBR sebagai *lookup* pencocokan nama menu dan estimasi harga:
- `Kode_Menu` (`string`): Kode unik menu (`MN-001` s.d. `MN-050`).
- `Nama_Menu_Baku` (`string`): Nama menu standar sesuai konvensi *ground truth*.
- `Kategori_Menu` (`string`): Kategori kuliner menu.
- `Estimasi_Harga_IDR` (`int`): Estimasi harga satuan dalam Rupiah berdasarkan katalog harian.
- `Frekuensi_di_GT` (`int`): Jumlah kemunculan menu pada `Dataset_Ground_Truth_Final.csv`.
- `Variasi_Alias_WhatsApp` (`string`): Variasi singkatan/typo yang sering ditulis pelanggan di grup WhatsApp.

### 4.4 Konvensi Delimiter Pipa (`|`) pada Ground Truth
1. **Kesejajaran Indeks 1-ke-1 (*One-to-One Positional Alignment*)**: Jika sebuah transaksi memiliki $k$ item menu, maka `Target_Menu.split('|')`, `Target_Jumlah_Porsi.split('|')`, dan `Target_Catatan_Khusus.split('|')` **harus tepat memiliki $k$ elemen**, di mana elemen ke-$i$ pada ketiga kolom merujuk pada item yang sama.
2. **Representasi Slot Kosong**: Tidak diperbolehkan ada sel kosong (`NaN` atau string kosong `""`). Item tanpa catatan maupun baris non-pesanan (*negative sample*) wajib diisi karakter tunggal `-`.
3. **Integritas Tipe Porsi**: Pada seluruh baris pesanan valid (`Target_Menu != '-'`), setiap elemen dalam `Target_Jumlah_Porsi` dipastikan merupakan **bilangan bulat positif murni** (tanpa satuan seperti `pcs`/`porsi`/`bungkus` dan tanpa nominal rupiah seperti `10k`).

### 4.5 Statistik Distribusi Terverifikasi (`Dataset_Ground_Truth_Final.csv`)
Seluruh metrik berikut diverifikasi langsung dari berkas `Dataset_Ground_Truth_Final.csv` (350 baris, 0 sel `NaN`, 0 ketidaksesuaian `|`):

- **Distribusi Kelas Target**:
  - **Pesanan Valid (`Target_Menu != '-'`)**: **283 baris (80,86%)**, memuat total **918 kemunculan item pesanan** (**1.813 porsi**) dengan **279 variasi nama menu unik** (145 menu hanya muncul 1 kali).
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
Saat melatih maupun mengevaluasi model terhadap `Dataset_Ground_Truth_Final.csv` (serta aturan lengkap di `KB_Operasional_KantinBaiiq.md`), Tim AI dan Full-Stack wajib memperhitungkan 4 pola *edge case* berikut (nomor baris merujuk pada **nomor baris Excel**, yaitu indeks DataFrame + 2):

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
1. **Gunakan Split Resmi Zero-Leakage**: Gunakan langsung `train_ground_truth.csv` (280 baris) dan `test_ground_truth.csv` (70 baris) yang dihasilkan oleh `split_ground_truth.py` agar seluruh eksperimen memiliki tolok ukur (*benchmark*) yang seragam dan bebas kebocoran data.
2. **Metrik Evaluasi Hibrida**:
   - **Deteksi Transaksi (*Order vs Non-Order*)**: Precision, Recall, dan F1-Score biner (mengukur ketahanan terhadap 17 *hard negative*).
   - **Kuantitas Porsi & Nama Pemesan**: *Exact Match* (nilai integer porsi harus presisi 100%).
   - **Ekstraksi Nama Menu (*Open-Vocabulary*)**: Kombinasi *Normalized Exact Match* + *Fuzzy Matching* (misal *Levenshtein / Token Set Ratio*) dan/atau *Semantic Embedding Similarity*, mengingat variasi ejaan seperti `Oreg Tempe` vs `Orek Tempe` atau `Cap Cay` vs `Capcay` dapat muncul pada data produksi.

#### Untuk Tim Full-Stack Web
1. **Modul *Daily Active Menu* & Jadwal Operasional**: Admin dapat menginput atau mem-parsing pesan *broadcast* `Katalog_Menu_Harian` tiap pagi untuk menjadi daftar referensi/autocompletion harian tanpa membatasi parser untuk membuat item *ad-hoc*, dilengkapi pengaturan status operasional (`Buka Reguler 08:00–14:00`, `Mode Ramadan PO 15:00`, `PO Paket Khusus`, dan `Libur`).
2. **Fitur *Proxy Ordering* (Pesanan Titipan)**: Sediakan kolom terpisah antara **Akun Pengirim/Penerus** (`Pengirim_Bersih`, misal staf kantin) dan **Nama Pemesan Aktual** (`nama_pemesan`), dilengkapi daftar pilihan cepat/autocomplete pelanggan titipan rutin yang teridentifikasi di data (seperti `Bu Lita`, `Melina`, `Ma Naqvi`, `Bu Grace`, `Bu Anna Sevila`).
3. **Pilihan Cepat Titik Antar & Metode Logistik**: Sediakan *tag/chip* pilihan cepat untuk lokasi pengiriman dan catatan logistik berulang di klaster perumahan & sekolah sekitar: `MBR` (termasuk format blok seperti `MBR F9/33`), `Sevila`, `Takeshi`, `Bensi`, `Titip Satpam`, `Gantung Pagar`, dan `Diambil Sore`.
4. **Antrean *Needs Review* (Human-in-the-Loop)**: Halaman khusus bagi admin untuk memvalidasi pesanan berbendera `"needs_review": true` (pesanan nominal rupiah seperti `10k`/`20k`, pesanan kondisional `jika masih ada`, atau pesan dengan referensi lintas *bubble*) sebelum masuk ke rekap omzet/dapur.

---

## 6. Panduan Memuat & Memvalidasi Dataset (Python)

Skrip berikut telah diuji langsung terhadap berkas aktual pada repositori ini untuk memuat dataset utama beserta split latih/uji, membersihkan karakter Unicode `\u202f` pada kolom `Waktu`, memvalidasi integritas pemisah `|`, serta mengonversi setiap baris *ground truth* menjadi struktur *dictionary*/JSON terstandardisasi.

```python
import json
import pandas as pd

# 1. Memuat dataset bersih penuh, ground truth final, dan split latih/uji
df_full = pd.read_csv("Dataset_Pesanan_Bersih_Full.csv", dtype=str)
df_gt = pd.read_csv("Dataset_Ground_Truth_Final.csv", dtype=str)
df_train = pd.read_csv("train_ground_truth.csv", dtype=str)
df_test = pd.read_csv("test_ground_truth.csv", dtype=str)

# 2. Normalisasi karakter Narrow No-Break Space (\u202f) sebelum konversi datetime
for df_target in (df_full, df_gt, df_train, df_test):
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
    validate_ground_truth(df_train, expected_rows=280)
    validate_ground_truth(df_test, expected_rows=70)
    assert len(set(df_train["Pesan_Gabungan"]) & set(df_test["Pesan_Gabungan"])) == 0
    print(f"Dataset_Pesanan_Bersih_Full : {len(df_full)} baris dimuat.")
    print(f"Dataset_Ground_Truth_Final  : {len(df_gt)} baris tervalidasi (Train: {len(df_train)}, Test: {len(df_test)}).")
    print(json.dumps(parse_gt_row(df_gt.iloc[3]), indent=2, ensure_ascii=False))
```

---

*Dokumentasi ini disusun berdasarkan verifikasi langsung terhadap seluruh berkas pipeline dan dataset pada direktori utama proyek Capstone Kantin Baiiq MBR.*