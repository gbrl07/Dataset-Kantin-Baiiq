# Laporan Analisis Teknis — Pengembangan AI Order Parser Kantin Baiiq MBR

> **Status Mode**: *Read-Only / Analysis Only* (belum ada file yang dibuat, diubah, atau dihapus di repositori workspace).  
> **Sumber Verifikasi**: Inspeksi langsung terhadap [README.md](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/README.md), keempat notebook pipeline ([preprocessing_data.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/preprocessing_data.ipynb), [cleaning_dan_kategorisasi.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/cleaning_dan_kategorisasi.ipynb), [2b_prelabeling_ground_truth.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/2b_prelabeling_ground_truth.ipynb), [3_exploratory_data_analysis.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/3_exploratory_data_analysis.ipynb)), serta audit baris aktual pada [Dataset_Ground_Truth_Final.csv](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/Dataset_Ground_Truth_Final.csv) dan [Dataset_Pesanan_Bersih_Full.csv](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/Dataset_Pesanan_Bersih_Full.csv).

---

## 1. Ringkasan Arsitektur & Kondisi Dataset

### 1.1 Arsitektur Data Pipeline Eksisting (End-to-End)

```mermaid
flowchart TD
    A["chat_mentah.txt (67.830 baris, PRIVAT/PII)"] --> B["1. preprocessing_data.ipynb"]
    B --> C["dataset_wa.csv (13.736 baris x 4 kolom, PRIVAT/PII)"]
    C --> D["2. cleaning_dan_kategorisasi.ipynb"]
    D --> E["Dataset_Pesanan_Bersih_Full.csv (3.949 baris x 5 kolom)"]
    D --> F["Template_Ground_Truth_Aris.csv (350 baris terstratifikasi)"]
    F --> G["3. 2b_prelabeling_ground_truth.ipynb + Audit Manual 350/350"]
    G --> H["Dataset_Ground_Truth_Final.csv (350 baris x 10 kolom)"]
    E --> I["4. 3_exploratory_data_analysis.ipynb (EDA Q1-Q5)"]
    H --> I
```

Ringkasan logika inti pada keempat notebook:
1. **[preprocessing_data.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/preprocessing_data.ipynb)**: Mem-parsing log mentah WhatsApp dengan regex `pola_wa`, menyaring event sistem (`pola_sistem`), merekonstruksi pesan *multiline* (`\n`), dan melakukan pseudonimisasi awal nomor HP (`+62` / numerik) menjadi `Pelanggan_1` s.d. `Pelanggan_139`.
2. **[cleaning_dan_kategorisasi.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/cleaning_dan_kategorisasi.ipynb)**: Menyempurnakan anonimisasi (1 `NaN` → `Pelanggan_Anonim_Null`, mengunci 3 akun staf `['Afri Kantin Baiiq MBR', 'Pelanggan_5', 'Pelanggan_15']`, memetakan 10 kontak bernama → `Pelanggan_140+`), mengklasifikasi 13.736 pesan ke 8 kategori (`klasifikasi_pesan`, kesesuaian audit **98,70%** / 179 baris janggal), menyaring PII/URL/undangan/ucapan hari raya (`pola_filter_pii_non_order`), menghapus `<This message was edited>`, dan menggabungkan **264 pasangan** `Pesanan_Titipan_Staf` + `Tag_Nama_Titipan` (`👆`) via `shift(-1)` ke kolom `Pesan_Gabungan`.
3. **[2b_prelabeling_ground_truth.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/2b_prelabeling_ground_truth.ipynb)**: Menyediakan dua aset leksikal domain yang sangat berharga untuk tim Applied AI:
   - `kamus_normalisasi_menu`: **20 pola regex** standardisasi ejaan/singkatan/bahasa Sunda (`aym` → `ayam`, `grg` → `goreng`, `bkr` → `bakar`, `cb ijo` → `cabe ijo`, `ote2`/`bala2` → `bakwan udang`, `prekedel`/`perkadel` → `perkedel`, `telor` → `telur`, `sambel` → `sambal`, `serundeng` → `ayam goreng serundeng`, `penyet` → `ayam penyet cabe ijo`, `kwetiau` → `kwetiau goreng spesial`, `oreg` → `orek`, `baso` → `bakso`, `saos` → `saus`, `ikan kembung` → `kembung`, dll.).
   - `pola_catatan`: Regex terkompilasi untuk catatan dalam kurung `(...)`, potongan ayam (`paha atas/bawah`, `dada daging`, `sayap`, `kepala`), kuah, tingkat pedas, serta instruksi logistik (`titip`, `gantung`, `diambil`, `kirim`).
   - Melakukan *auto pre-labeling* & *triage* (`180 AMAN`, `170 WAJIB_CEK`), dilanjutkan audit manual 350/350 baris hingga menghasilkan [Dataset_Ground_Truth_Final.csv](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/Dataset_Ground_Truth_Final.csv) dengan **0 sel kosong**, **0 ketidaksejajaran `|`**, dan **0 porsi non-integer**.
4. **[3_exploratory_data_analysis.ipynb](file:///home/gif/projects/repos/Dataset-Kantin-Baiiq/3_exploratory_data_analysis.ipynb)**: Memvalidasi pola operasional kunci: jam puncak pagi `08:00–09:59 WIB` (`61,28%`), lonjakan Ramadan jam `15:00 WIB` (`43,35%` vs `0,03%`), Pareto Top 20 pelanggan (`63,37%` pesanan langsung), ukuran keranjang rata-rata (`3,24` jenis item & `6,41` porsi/order), catatan khusus (`129/283` order = `45,58%`, `168/918` slot = `18,30%`), serta fungsi pemetaan 8 kategori kuliner (`map_kategori_kuliner`, 0 *unmapped items*).

---

### 1.2 Kondisi Aktual Kedua Dataset CSV (Hasil Audit Langsung)

| Atribut | `Dataset_Pesanan_Bersih_Full.csv` | `Dataset_Ground_Truth_Final.csv` |
| :--- | :--- | :--- |
| **Dimensi** | `3.949 baris × 5 kolom` | `350 baris × 10 kolom` |
| **Sel Kosong (`NaN`/Empty)** | `0` | `0` |
| **Rentang Tanggal** | `7/29/25` s.d. `11/18/26` (325 hari aktif) | Sampel terstratifikasi lintas periode |
| **Pengirim Unik (`Pengirim_Bersih`)** | `119` (116 pelanggan + 3 akun staf) | `74` |
| **Teks Unik (`Pesan_Gabungan`)** | `3.920` (29 baris duplikat) | `349` (**1 pasang duplikat persis**: baris Excel `136` & `254`) |
| **Overlap GT ke Full** | — | **297 dari 349** teks unik GT ada di `Full` |
| **Karakter `\u202f` di `Waktu`** | **3.949 / 3.949 (100%)** | **350 / 350 (100%)** |

---

### 1.3 Distribusi Kelas Target (`Valid Order` vs `Negative` & `Hard Negative`)

Pada 350 baris `Dataset_Ground_Truth_Final.csv`:

| Sumber `Kategori_Pesan` | Pesanan Valid (`Target_Menu != '-'`) | Non-Pesanan (`Target_Menu == '-'`) | Total |
| :--- | ---: | ---: | ---: |
| `Pesanan_Pelanggan` | 237 | **13** (*Hard Negative*) | 250 (71,43%) |
| `Pesanan_Titipan_Staf` | 46 | **4** (*Hard Negative*) | 50 (14,29%) |
| `Basa_Basi_atau_Tanya` | 0 | 50 (*Standard Negative*) | 50 (14,29%) |
| **Total** | **283 (80,86%)** | **67 (19,14%)** | **350 (100%)** |

Distribusi `Tingkat_Kesulitan_Teks`:
- **`Sulit`**: **200 baris (57,14%)** — 190 pesanan valid, 10 non-pesanan (*hard negative*).
- **`Sedang`**: **81 baris (23,14%)** — 80 pesanan valid, 1 non-pesanan.
- **`Mudah`**: **69 baris (19,71%)** — 13 pesanan valid, 56 non-pesanan (50 `Basa_Basi_atau_Tanya` + 6 *hard negative*).

Profil **17 *Hard Negative*** yang lolos rule-based awal namun bukan pesanan valid:
- **List estafet sarapan berantai** (Excel `28`, `124`): Memuat angka & nama menu, tetapi berupa *copy-paste* daftar PO ramai-ramai (`Silahkan di lanjut`, `Mangga di lanjut`).
- **Ucapan Hari Raya Idul Fitri / doa** (Excel `94`, `298`): Mengandung angka tahun `1447 H` / `1 Syawal` sehingga memicu regex digit.
- **Klarifikasi/revisi tanpa pesanan baru** (Excel `7`, `9`, `25`, `188`, `210`, `264`, `351`): Misal `"Jd 3 ? Apa jadi 2 bu?"`, `"Mba ini maksudnya telornya 2 ya bukan 2 porsi"`, `"Jm 12.30 di siiha"`.
- **Tanya ketersediaan / pesanan belum konkret** (Excel `29`, `33`, `68`, `95`): Misal `"Tumis pare 1pack ada bu?"`, `"Mam , mau 2"` (tanpa nama menu).
- **Konfirmasi uang / perkenalan penghuni blok** (Excel `23`, `168`): Mengandung angka blok rumah (`Blok C15`) atau nominal (`uangnya 100rb ya`).

---

### 1.4 Karakteristik *Long-Tail / Rotating Daily Menu*

Dari **283 pesanan valid**, teridentifikasi **918 kemunculan item menu** (**1.813 total porsi**) dengan **274 variasi nama menu unik** (*exact-case* maupun *case-insensitive* sama-sama 274):
- **Singleton (muncul tepat 1×)**: **142 / 274 menu (51,82%)**.
- **Sangat jarang (muncul ≤ 2×)**: **187 / 274 menu (68,25%)**.
- **Top 5 berdasarkan frekuensi item**: `Opor Ayam` (28), `Ayam Goreng Serundeng` (26), `Perkedel Kentang` (24), `Sop Kimlo` (23), `Opor Tahu` (22).
- **Top 5 berdasarkan total porsi**: `Martabak Telur` (71), `Bakwan Jagung` (71), `Bakwan` (66), `Perkedel Kentang` (66), `Ayam Goreng Serundeng` (57).

> [!IMPORTANT]
> **Implikasi Arsitektural Utama**: Lebih dari separuh kosakata menu di *ground truth* hanya muncul sekali, dan pada produksi setiap hari bisa muncul masakan baru dari siaran `Katalog_Menu_Harian`. Oleh karena itu, pendekatan ***closed-set multi-class classification* tidak dapat digunakan**. Model **wajib berbasis ekstraksi entitas *open-vocabulary*** (ekstraksi *span* token atau *generative structured extraction*), yang dapat diperkaya secara opsional di tahap *post-processing* dengan *fuzzy matching* terhadap `Daily Active Menu` hari tersebut.

---

### 1.5 Karakter Khusus, Format Pesan, & Temuan Audit Tambahan

1. **Unicode *Narrow No-Break Space* (`\u202f`)**: Muncul pada **100% baris kolom `Waktu`** (`8:38\u202fAM`). Wajib dibersihkan dengan `.str.replace("\u202f", " ", regex=False)` sebelum parsing `datetime`.
2. **Delimiter Pipa (`|`)**: Seluruh 283 pesanan valid memiliki kesejajaran indeks 1-ke-1 (`len(menu) == len(porsi) == len(catatan)`). Nilai `-` dipakai sebagai *placeholder* kosong.
3. **Keragaman Struktur Teks Pesan Valid (283 baris)**:
   - `241` pesan *multiline* (`\n`), `25` pesan *single-line* dipisah koma (`,`), `7` pesan memakai pemisah `/` (misal Excel `318`), `16` pesan memakai header bertanda bintang (`*Melina*` / `*Melina - MBR F9/33*`), dan `43` pesan memuat emoji penunjuk `👆`.
4. **Temuan Audit Mikro Langsung dari CSV (Penting untuk Evaluasi & Pelatihan)**:
   - **Agregasi Sub-Porsi dalam 1 Baris**: Pada Excel `142` (`"Ayam bakar Padang dada 1 paha 1"`), ground truth menjumlahkan porsi menjadi `2` dengan catatan `dada 1, paha 1`. Regex porsi akhir sederhana akan salah mengekstrak `1`.
   - **Item Menu Duplikat dalam 1 Order**: Excel `59` (`Ayam Bakar` muncul 2× dengan catatan berbeda: `tidak pedas, paha` dan `tidak pedas, dada`) serta Excel `176` (`Nasi Putih` muncul 2× untuk tujuan antar berbeda). Evaluasi item **tidak boleh menggunakan `set()`** melainkan *multiset / 1-to-1 bipartite matching*.
   - **Perbedaan Minor Dokumentasi vs CSV**: README baris 73 menyebut `64 baris / 12 nama unik` penerima titipan, namun audit langsung CSV menunjukkan **64 baris / 11 nama unik** (`Bu Lita` 29, `Melina` 17, `Ma Naqvi` 7, `Bu Grace` 3, `Bu Anna Sevila` 2, serta 6 nama masing-masing 1×: `Bu Poppy`, `Bu Vika`, `Bunda Syifa`, `Ma Salsa`, `Teh Santi Bensi`, `Bu Juli`) — kemungkinan akibat penyeragaman ejaan `Melina` sebelumnya.
   - **Anomali Anotasi Minor**: Pada Excel `5` (`"Diambil jm 11.30"`), catatan waktu ambil tidak masuk ke `Target_Catatan_Khusus`, sementara baris sejenis lainnya masuk; pada Excel `123` (`"Ayam bakar pedas (dada 2)"`), `Target_Jumlah_Porsi` tercatat `1` dengan catatan `pedas, dada 2` (berbeda dari pola Excel `87` `"Ayam rica-rica (dada 2)"` yang tercatat `2` dan catatan `dada`). Anomali ini perlu dicatat saat analisis galat (*error analysis*).
   - **Konteks Perangkat Lokal**: Mesin kerja saat ini memiliki CPU AMD Ryzen 7 8845HS (16 core), RAM 6,2 GiB, dan **tanpa GPU NVIDIA lokal** (`nvidia-smi` tidak tersedia). Hal ini harus menjadi pertimbangan utama dalam merancang strategi training dan *serving* FastAPI.

---

## 2. Pemetaan Aturan & Edge Cases ke Kontrak JSON Produksi

### 2.1 Perbedaan Skema CSV Ground Truth vs Kontrak JSON Produksi FastAPI

| Aspek / Field | Format CSV Ground Truth (`Dataset_Ground_Truth_Final.csv`) | Kontrak JSON Produksi FastAPI (untuk Express Backend) | Transformasi / Aturan Pemetaan |
| :--- | :--- | :--- | :--- |
| **Deteksi Order** | Implisit: `Target_Menu != '-'` | `is_order: bool` (`true` / `false`) | `true` jika pesanan valid, `false` untuk 67 *negative samples*. |
| **Pemesan Aktual** | `Target_Nama_Pemesan` (`string`, `'-'` jika negatif) | `nama_pemesan: str \| null` | `null` jika `is_order=false`; nama titipan/header jika *proxy order* (64 baris GT), atau fallback `Pengirim_Bersih`. |
| **Daftar Item** | 3 kolom sejajar berdelimiter `' \| '` (`Target_Menu`, `Target_Jumlah_Porsi`, `Target_Catatan_Khusus`) | `items: list[{nama_menu: str, jumlah_porsi: int, catatan_item: str \| null}]` | Array kosong `[]` jika `is_order=false`. Setiap `jumlah_porsi` wajib integer `>= 1`. Slot `'-'` dipetakan ke `null`. |
| **Catatan Item vs Transaksi** | **Tercampur** di kolom `Target_Catatan_Khusus` (catatan logistik/bayar disisipkan ke slot item terakhir atau pertama) | **Terpisah**: `items[].catatan_item` (potongan, pedas, kuah, nominal) vs `catatan_transaksi: str \| null` (alamat, kurir, transfer, waktu ambil) | Model/post-processor wajib memisahkan catatan tingkat transaksi keluar dari `catatan_item` (kecuali pengiriman terpisah per sub-grup seperti Excel `176`). |
| **Metode Antar** | Tidak ada kolom eksplisit | `metode_antar_terdeteksi: str \| null` | Diekstrak dari `catatan_transaksi` via aturan deterministik (`Antar MBR`, `Antar Sevila`, `Titip Satpam`, `Titip Takeshi`, `Titip Bensi`, `Ambil Sendiri`, `Grab/Kurir`, `Multi-Tujuan`, atau `null`). |
| **Flag Human-in-the-Loop** | Tidak ada kolom eksplisit (`Status_Review` dihapus di final CSV) | `needs_review: bool` & `alasan_review: str \| null` | Wajib `true` saat mendeteksi nominal rupiah, pesanan bersyarat, anafora tanpa konteks, atau skor kepercayaan model rendah. |

**Implikasi untuk Evaluasi**: Saat mengevaluasi keluaran JSON produksi terhadap `Dataset_Ground_Truth_Final.csv`, kita memerlukan **Evaluation Adapter** yang menormalisasi kembali catatan logistik:
- Untuk evaluasi item (`nama_menu`, `jumlah_porsi`): evaluasi langsung terhadap array `items[]` tanpa terganggu catatan transaksi.
- Untuk evaluasi catatan: pisahkan evaluasi **`catatan_item`** (setelah menyaring frasa logistik dari GT menggunakan aturan 31 baris) dan evaluasi **`catatan_transaksi`** (membandingkan frasa logistik/bayar yang diekstrak terhadap 31 baris GT berlabel logistik).

---

### 2.2 Penanganan 4 Edge Case Kritis (Model + Post-Processing)

| # | Edge Case & Cakupan di GT | Contoh Aktual dari CSV | Strategi Penanganan Produksi (Model + Post-Processing) |
| :--- | :--- | :--- | :--- |
| **1** | **Pemisahan Catatan Logistik & Pembayaran** (**31 baris**: 26 slot akhir, 4 slot awal header `*Melina - MBR F9/33*`, 1 per-item multi-tujuan) | Excel `6`: `"Di titip pak satpam ya, uang ny d Tf.."`<br>Excel `125`: `"*Melina - MBR F9/33*\nAyam penyet..."`<br>Excel `176`: `"A. Antar ke Rumah ... B. Grab ke RS ..."` | • Ekstrak baris/klausa logistik (`titip satpam`, `transfer`/`tf`, `diambil`, `gantung pagar`, alamat `MBR`/`Sevila`/`Takeshi`/`Bensi`) ke `catatan_transaksi` dan petakan ke `metode_antar_terdeteksi`.<br>• Ekstrak header `*Nama - Alamat*` untuk mengisi `nama_pemesan` dan `catatan_transaksi` secara terpisah.<br>• Khusus format multi-bagian (`A. ...`, `B. ...` seperti Excel `176`), pertahankan label sub-tujuan pada masing-masing `items[].catatan_item` dan set `metode_antar_terdeteksi = "Multi-Tujuan"`. |
| **2** | **Pesanan Nominal Rupiah & Bersyarat** (**7 baris**: 3 nominal rupiah Excel `27, 316, 318` + 4 bersyarat Excel `153, 161, 292, 322`) | Excel `27`: `"pesen soto Bandung 20k"`<br>Excel `318`: `"Balado telor 10k / Opor tahu 10k / ..."`<br>Excel `153`: `"Kl ada, mau 3 ya yg ayam"` | • Deteksi pola nominal (`\b\d+\s*(?:k|rb|ribu)\b`) **sebelum** ekstraksi porsi agar `10k`/`20k` tidak pernah terbaca sebagai 10/20 porsi. Set `jumlah_porsi = 1`, simpan nominal di `catatan_item`, dan paksa `needs_review = true`, `alasan_review = "nominal_rupiah"`.<br>• Deteksi pola kondisional (`jika masih ada`, `kalo/kl ada`, `klo masih`, `kalau ada`), simpan di `catatan_item`, dan paksa `needs_review = true`, `alasan_review = "pesanan_bersyarat"`. |
| **3** | **Item Paket Gabungan Bertanda `+`** (**4 baris**: Excel `192, 221, 256, 293`) | Excel `192`: `"3. Nasi+tumis kacang pnjng+salem balado 2bks"`<br>Bandingkan dengan Excel `10`: `"...2 paha bu + sambelnya"` | • Terapkan aturan pelindung *compound bundle*: jika pola `nasi\s*\+` (atau beberapa komponen makanan dihubungkan `+` dengan satu kuantitas paket di akhir seperti `2bks`/`2 porsi`), jaga sebagai **1 entri `items[]` tunggal** (`Nasi + Tumis Kacang Panjang + Salem Balado`, `jumlah_porsi = 2`).<br>• Hanya pecah `+` jika berada **setelah** kuantitas item pertama dan mengawali pelengkap terpisah (seperti Excel `10`). |
| **4** | **Ketergantungan Konteks Lintas *Bubble*** (**2 baris utama**: Excel `10`, `322` + **1 kasus proxy tanpa `👆`**: Excel `103`) | Excel `10`: tanpa nama `Bu Anna Sevila` di teks.<br>Excel `322`: `"Mau ya kalau ada nanti diambil sama pergedel 1"` (merujuk `Dori Asam Manis`).<br>Excel `103`: staf `Pelanggan_5` tanpa tag `👆` (`Bu Lita`). | • Sediakan field opsional `context_messages: list[dict]` (2–3 pesan sebelumnya) pada payload FastAPI agar parser dapat meresolusi anafora bila backend mengirim riwayat chat.<br>• Bila inferensi *single-turn* mendeteksi anafora tanpa entitas menu (`mau ya`, `yg itu`, `sama`) atau pengirim adalah akun staf tanpa tag `👆`/header nama, paksa `needs_review = true`, `alasan_review = "butuh_konteks_bubble"`. |

---

## 3. Rekomendasi Konkret 2 Model / Konfigurasi untuk Dibandingkan

Mempertimbangkan 4 batasan nyata proyek: (a) syarat Main Quest membangun/melatih model sendiri (bukan memanggil API ChatGPT/Gemini mentah), (b) ukuran dataset teranotasi **350 baris** (283 valid, 67 negatif termasuk 17 *hard negative*), (c) **51,82% menu *singleton* (*open-vocabulary*)**, dan (d) *deployment* di FastAPI pada server CPU ringan, berikut **2 pendekatan NLP/AI yang paling realistis, kuat, dan layak dibandingkan secara *head-to-head***:

### Model 1 (Baseline Terlatih): Two-Stage `TF-IDF + Linear Classifier` & `BIO Sequence Tagging CRF` + Post-Processor Leksikal

- **Arsitektur**:
  1. **Stage 1 — Order Gatekeeper (`is_order`)**: Ekstraksi fitur gabungan `TF-IDF` (*word n-gram* 1–2 + *character n-gram* 3–5 untuk menangani typo/singkatan WA) + fitur rekayasa domain (jumlah digit non-jam/non-nominal, keberadaan kata kunci kuliner `kata_menu`, tanda `?`, pola estafet `lanjut`, ucapan hari raya, panjang karakter, indikator akun staf) → **Calibrated `LogisticRegression` / `LinearSVC`** dengan `class_weight='balanced'`.
  2. **Stage 2 — Open-Vocabulary Entity Extractor (`BIO-CRF`)**: Model **`Conditional Random Fields` (`sklearn-crfsuite`)** yang memberi tag token-per-token (`B-MENU`, `I-MENU`, `B-QTY`, `B-NOTE`, `I-NOTE`, `B-LOGISTIC`, `I-LOGISTIC`, `B-BUYER`, `I-BUYER`, `O`) menggunakan fitur konteks jendela ±2 token, posisi baris, fitur bentuk token (*digit*, *satuan*, *dalam kurung*, simbol `+`/`*`/`👆`), dan fitur kamus leksikal (`kamus_normalisasi_menu`, `pola_catatan`). Data latih BIO dibentuk secara otomatis hanya pada split `train` menggunakan *distant/silver span aligner*.
  3. **Stage 3 — Post-Processing Deterministik**: Menggabungkan span menjadi array `items[]`, menerapkan `norm_nama_menu()`, menjumlahkan sub-porsi (`dada 1 paha 1` → `2`), memisahkan `B/I-LOGISTIC` ke `catatan_transaksi`, serta mengevaluasi aturan `needs_review`.
- **Kelebihan**:
  - **100% *open-vocabulary*** (ekstraksi berbasis posisi & konteks span, bukan kelas menu tetap).
  - Sangat efisien pada dataset kecil (350 baris) tanpa risiko *overfitting* parah atau *hallucination* JSON.
  - Dapat dilatih langsung di CPU lokal dalam hitungan **detik**, RAM < 100 MB, latensi FastAPI **< 15 ms/pesan**.
- **Kekurangan**:
  - Bergantung pada kualitas *silver BIO alignment* saat membuat label latih dari CSV.
  - Representasi semantik dangkal sehingga lebih rentan salah pada *hard negative* pragmatis (misal Excel `188`: *"telornya 2 ya bukan 2 porsi"*) dan struktur pesan sangat acak (misal Excel `176`).

---

### Model 2 (Challenger Deep Learning): Fine-Tuned Pretrained Indonesian Transformer

Terdapat dua varian arsitektur neural yang sama-sama *self-hosted* dan *open-vocabulary*; **Opsi 2A direkomendasikan sebagai pilihan utama**, sementara **Opsi 2B menjadi alternatif unggulan** apabila Anda memiliki akses GPU gratis (Google Colab T4 / Kaggle GPU) untuk *fine-tuning*:

#### Opsi 2A (Rekomendasi Utama): Fine-Tuned `IndoBERT` (`indobenchmark/indobert-base-p1`) Two-Stage (`Sequence Classifier` + `BIO Token Classifier`) + Post-Processor
- **Arsitektur**:
  1. **Stage 1 (`IndoBERT-SequenceClassification`)**: *Fine-tuned* langsung pada 350 sampel untuk membedakan `Valid Order` vs `Negative / Hard Negative` secara kontekstual (memahami nuansa kalimat tanya, klarifikasi, dan ucapan hari raya Bahasa Indonesia/Sunda).
  2. **Stage 2 (`IndoBERT-TokenClassification` BIO-NER)**: *Fine-tuned* dengan tag BIO yang identik dengan Model 1 (termasuk opsi lapisan CRF di atas IndoBERT jika diperlukan), sehingga menghasilkan perbandingan eksperimental yang sangat bersih dan *apples-to-apples*: **fitur leksikal manual (CRF) vs representasi kontekstual Transformer (IndoBERT)**.
  3. **Stage 3**: Menggunakan **modul post-processing & normalisasi yang persis sama** dengan Model 1 agar seluruh perbedaan skor murni berasal dari kemampuan model AI.
- **Kelebihan**:
  - Pemahaman konteks bahasa Indonesia/informal jauh lebih kuat dibanding TF-IDF/CRF, khususnya untuk menangkap *hard negative* dan batas entitas menu baru (*zero-shot singleton menu*).
  - **Skema keluaran 100% terjamin valid** (tidak ada risiko syntax JSON rusak atau halusinasi menu fiktif).
  - Sangat ramah *deployment* FastAPI di CPU lokal: dapat diekspor ke **ONNX Runtime (INT8 quantized)** dengan ukuran ~120 MB dan latensi **~40–90 ms/pesan** di CPU Ryzen 7.
- **Kekurangan**:
  - Sama seperti CRF, tetap bergantung pada kualitas *silver BIO alignment* pada data latih; kasus kompleks yang memerlukan *reasoning* lintas-baris (seperti sebaran `A. Antar ke Rumah` ke 4 item pada Excel `176`) tetap dibantu oleh aturan post-processing.

#### Opsi 2B (Alternatif Unggulan jika Memakai Colab/Kaggle T4 GPU): Fine-Tuned Open-Weight Seq2Seq / SLM (`indobenchmark/indobart-v2` atau `Qwen2.5-0.5B/1.5B-Instruct` + LoRA)
- **Arsitektur**: Melatih model generatif *open-weight* secara *end-to-end* untuk memetakan `(Pengirim + Pesan_Gabungan)` langsung ke representasi terstruktur ringkas (JSON / format terstruktur `nama | menu | porsi | catatan | logistik`) menggunakan LoRA/Seq2Seq fine-tuning.
- **Kelebihan**:
  - **Bebas dari kebutuhan *BIO span alignment*** — langsung belajar dari pasangan CSV ground truth (termasuk translasi `bala2` → `Bakwan Udang`, penjumlahan `dada 1 paha 1` → `2`, dan multi-tujuan Excel `176`).
  - Paling mudah menerima konteks tambahan (*Daily Active Menu* & *sliding window context* 2–3 pesan) langsung di input prompt.
- **Kekurangan**:
  - Risiko *overfitting* atau *hallucination* pada data latih kecil (~245–280 baris) jika regularisasi tidak ketat.
  - Butuh GPU (Colab/Kaggle T4) untuk training dan kuantisasi (GGUF/ONNX INT8) untuk serving CPU (latensi ~0,3–1,5 detik/pesan, RAM ~0,6–1,5 GB).

> [!TIP]
> **Rekomendasi Praktis untuk Capstone**: Bandingkan **Model 1 (`TF-IDF+Linear` + `BIO-CRF`)** melawan **Model 2A (`Fine-Tuned IndoBERT` Two-Stage)** (atau **Model 2B `Fine-Tuned IndoBART / Qwen2.5-0.5B LoRA`** jika Anda nyaman melatih di Google Colab T4). Kedua pilihan sama-sama memenuhi Main Quest 100%, *open-vocabulary*, bebas API berbayar pihak ketiga, dan bisa langsung di-serve di FastAPI.

---

### 3.1 Strategi Anti-*Data Leakage* saat *Stratified Split*

Untuk menjamin evaluasi yang jujur secara ilmiah pada dataset 350 baris:
1. **Desain Partisi (`80% Dev` / `20% Locked Test` + `5-Fold StratifiedGroupKFold` di `Dev`)**:
   - **280 baris `Dev`** dipakai untuk *5-Fold Cross-Validation*, *hyperparameter tuning*, dan *error analysis*.
   - **70 baris `Locked Test`** disimpan terkunci dan hanya dievaluasi **sekali di akhir** untuk tabel perbandingan final di `README.md` (70 baris memuat ~57 pesanan valid dan ~13 negatif termasuk ~3–4 *hard negative*, jauh lebih stabil daripada 10% test).
2. **Stratifikasi Gabungan (`Stratified`)**:
   - Gunakan kunci stratifikasi gabungan `Kategori_Pesan + is_order + Tingkat_Kesulitan_Teks`.
   - Strata ultra-kecil (`< 5` baris, misal 4 baris `Pesanan_Titipan_Staf` non-order dan 1 baris `Pesanan_Pelanggan` non-order `Sedang`) digabung ke kunci induk `Kategori_Pesan + is_order` agar proporsi *hard negative* tetap seimbang di semua fold & test set.
3. **Pengelompokan Anti-Duplikat (`Group-Aware`)**:
   - Definisikan `group_id` berbasis teks ternormalisasi (`lowercase` + normalisasi spasi) dari `Pesan_Gabungan`. Ini menjamin pasangan duplikat persis (Excel `136` dan `254`: `'Ayam goreng serundeng dada 2'`) **tidak pernah terpecah** antara `train` dan `test`/`val`.
4. **Isolasi *Fit* Preprocessing & Korpus Unlabeled**:
   - `TfidfVectorizer`, kalibrasi probabilitas, *early stopping*, dan pemilihan *threshold* hanya di-*fit* pada fold `train`.
   - `kamus_normalisasi_menu` (20 aturan) diperlakukan sebagai *prior* domain tetap dari tahap *pre-labeling*; pembaruan aturan selama iterasi tidak boleh mengintip `test.csv`.
   - Jika suatu saat memanfaatkan `Dataset_Pesanan_Bersih_Full.csv` (3.949 baris) untuk *semi-supervised learning* atau *domain adaptation*, **wajib menghapus seluruh baris yang teksnya overlap dengan `val`/`test`** (ingat: 297 dari 349 pesan unik GT ada di `Full`).
5. **Pelaporan Transparan untuk 2 Baris Lintas *Bubble* (Excel `10` & `322`)**:
   - Jika Excel `10` atau `322` masuk ke `test`, laporkan metrik dalam dua angka: **All Test** dan **Single-Turn Resolvable Test** (tanpa membuang baris dari dataset, hanya memberi catatan diagnostik).

---

## 4. Rencana Kerja Teknis (Step-by-Step Implementation Plan)

### 4.1 Struktur Direktori Target yang Diusulkan (Setelah Konfirmasi)

```text
Dataset-Kantin-Baiiq/
├── data/
│   └── splits/                # Hasil split_data.py (dev.csv, test.csv, folds.json)
├── src/
│   ├── schema.py              # Kontrak Pydantic JSON produksi + GT adapter
│   ├── preprocess.py          # Normalisasi \u202f, teks WA, kamus_normalisasi_menu, pola_catatan
│   ├── bio_aligner.py         # Silver BIO span aligner (khusus training CRF/IndoBERT)
│   ├── postprocess.py         # Penyusunan items[], paket '+', sub-porsi, catatan_transaksi, needs_review
│   ├── evaluate.py            # Evaluator hibrida tunggal (bipartite matching + semua metrik)
│   └── models/
│       ├── baseline_crf.py    # Model 1: TF-IDF+Linear + BIO-CRF
│       └── neural_parser.py   # Model 2: Fine-Tuned IndoBERT (atau IndoBART/Qwen2.5 LoRA)
├── scripts/
│   ├── split_data.py          # Validasi GT + StratifiedGroup split anti-leakage
│   ├── train_eval.py          # Pipeline training CV, evaluasi test set, & export laporan komparasi
│   └── export_model.py        # Ekspor artefak pipeline terpilih (joblib / ONNX INT8)
├── api/
│   └── main.py                # FastAPI serving (/api/v1/parse-order, /health) siap Express
└── tests/
    └── test_parser_edges.py   # Unit & contract tests untuk 4 edge cases + hard negatives
```

---

### 4.2 Tahapan Implementasi Bertahap

1. **Tahap 1 — Validasi Data & Pembuatan `scripts/split_data.py`**
   - Jalankan validasi integritas 350 baris (`0 NaN`, kesejajaran `|`, porsi integer positif) dan normalisasi `\u202f` pada `Waktu`.
   - Buat partisi deterministik (`random_state=42`) 80% `dev.csv` (280 baris + indeks 5-fold `StratifiedGroupKFold`) dan 20% `test.csv` (70 baris terkunci) dengan `group_id` anti-duplikat.
   - Verifikasi otomatis bahwa `intersection(train_texts, test_texts) == 0` dan distribusi `is_order`, *hard negative*, serta `Tingkat_Kesulitan_Teks` seimbang.

2. **Tahap 2 — Modul Preprocessing & Kontrak Skema (`src/preprocess.py`, `src/schema.py`, `src/postprocess.py`)**
   - Pindahkan `kamus_normalisasi_menu` (20 aturan), `norm_nama_menu()`, `pola_catatan`, dan filter `pola_filter_pii_non_order` ke modul Python bersih yang dapat diuji (*unit-tested*).
   - Tambahkan normalisasi teks chat WA: `\u202f` → spasi, superscript `²` → `2` (`bala²` → `bala2`), normalisasi tanda baca/emoji berlebih sambil mempertahankan simbol bermakna (`👆`, `*`, `+`, `(`, `)`, `?`).
   - Definisikan skema Pydantic v2 untuk request/response FastAPI (`is_order`, `nama_pemesan`, `items[]`, `catatan_transaksi`, `metode_antar_terdeteksi`, `needs_review`, `alasan_review`) serta mesin *post-processing* untuk 4 *edge case* kritis dan *optional fuzzy snapping* ke `daily_active_menu`.

3. **Tahap 3 — Kerangka Evaluasi Hibrida Terpadu (`src/evaluate.py`)**
   - Implementasikan 1 *evaluator* standar yang mengukur seluruh metrik secara seragam untuk Model 1 dan Model 2 (lihat detail metrik di Bagian 4.3).
   - Pastikan pencocokan item menggunakan **1-to-1 optimal bipartite matching** (*Hungarian / greedy by similarity*) agar mendukung menu duplikat (Excel `59`, `176`) dan tidak terpengaruh urutan item.

4. **Tahap 4 — Implementasi & Evaluasi Model 1 (`src/models/baseline_crf.py` via `scripts/train_eval.py`)**
   - Bangun `src/bio_aligner.py` dan audit *alignment coverage* pada `dev.csv` (target > 92% item terpetakan bersih ke token teks).
   - Latih Stage 1 (`TF-IDF` + fitur struktural → `LogisticRegression`/`LinearSVC`) dan Stage 2 (`sklearn-crfsuite` CRF) dengan 5-Fold CV.
   - Lakukan *error analysis* pada fold validasi untuk mengidentifikasi titik lemah *baseline* (terutama *hard negative*, pemisahan catatan, dan format kurung/sub-porsi).

5. **Tahap 5 — Implementasi & Evaluasi Model 2 (`src/models/neural_parser.py` via `scripts/train_eval.py`)**
   - Latih Model 2 (IndoBERT Two-Stage sebagai pilihan utama, atau Seq2Seq/LoRA jika dipilih) pada fold CV yang persis sama dengan Model 1.
   - Lakukan *ablation* singkat (misal pengaruh `kamus_normalisasi_menu` dan *tuning threshold* `is_order` untuk menekan *false positive* pada *hard negative*).

6. **Tahap 6 — Uji Final di `Locked Test Set` & Dokumentasi di `README.md`**
   - Evaluasi kedua model pemenang CV sekali saja di `test.csv` (70 baris).
   - Susun tabel perbandingan objektif (metrik kualitas + *breakdown* `Mudah`/`Sedang`/`Sulit` + *singleton menu recall* + latensi CPU & ukuran model) dan dokumentasikan hasilnya pada bagian baru di `README.md`.

7. **Tahap 7 — Ekspor Model & Integrasi FastAPI (`scripts/export_model.py`, `api/main.py`, `tests/`)**
   - Kemas model terpilih + preprocessing + post-processing ke dalam satu artefak terversioning (`artifacts/order_parser_v1/`).
   - Implementasikan FastAPI microservice (`POST /api/v1/parse-order`, `POST /api/v1/parse-batch`, `GET /health`) dengan dukungan input opsional `daily_active_menu` & `context_messages`, lengkap dengan *automated tests* (`pytest`) untuk 4 *edge case* kritis dan kontrak JSON Express backend.

---

### 4.3 Spesifikasi Metrik Evaluasi Hibrida

Semua model wajib dievaluasi menggunakan himpunan metrik berikut:

| Dimensi Evaluasi | Metrik Utama | Definisi & Tujuan |
| :--- | :--- | :--- |
| **1. Deteksi Pesanan (`is_order`)** | **Binary Precision, Recall, F1-Score** + **Hard-Negative FPR** | Mengukur akurasi pemisahan pesanan valid vs non-pesanan; *Hard-Negative FPR* khusus mengukur seberapa sering 17 *hard negative* salah lolos sebagai order. |
| **2. Nama Pemesan (`nama_pemesan`)** | **Exact Match Accuracy** (Overall & *Proxy-Order Subset*) | Case-insensitive & whitespace-normalized exact match; memisahkan performa pesanan langsung vs 64 pesanan titipan/header (`Bu Lita`, `Melina`, dll.). |
| **3. Ekstraksi Nama Menu (*Open-Vocab*)** | **Normalized Exact Match F1**, **Fuzzy Match F1** (`token_set_ratio >= 85`), & **Unseen/Singleton Menu Recall** | Memasangkan item 1-ke-1; mengukur ketepatan ejaan pasca-normalisasi, toleransi variasi frasa bebas, dan daya generalisasi pada menu yang **tidak pernah muncul di data `train`**. |
| **4. Kuantitas Porsi (`jumlah_porsi`)** | **Exact Match Accuracy** (pada item yang cocok) & **Order-Level Total Porsi Exact Match** | Wajib presisi 100% integer (kesalahan porsi berdampak langsung pada kuota masakan & omzet kantin). |
| **5. Catatan & Flag Review** | **Item Note Token/Fuzzy F1**, **Transaction Note Detection F1**, & **`needs_review` Recall** | Memverifikasi pemisahan catatan item vs logistik/bayar serta memastikan 100% kasus rupiah (`10k`/`20k`) & kondisional memicu `needs_review = true`. |
| **6. Efisiensi Produksi (FastAPI)** | **P50/P95 Latency (ms/pesan)** & **Peak RAM (MB)** di CPU | Menjamin kesiapan integrasi *real-time* dengan Express backend pada jam puncak Senin pagi (`08:00–09:59 WIB`). |

---

## Keputusan yang Perlu Anda Konfirmasi Sebelum Penulisan Kode

Sebelum saya mulai membuat file/kode apa pun di workspace, mohon konfirmasi 2 hal singkat berikut:
1. **Pilihan Model 2 (Challenger)**: Apakah Anda ingin menggunakan **Opsi 2A (`Fine-Tuned IndoBERT` Two-Stage: Classification + BIO-NER)** yang paling stabil untuk 350 data & ringan di-serve di CPU lokal (ONNX), **atau Opsi 2B (`Fine-Tuned IndoBART / Qwen2.5-0.5B LoRA` End-to-End Seq2Seq)** (yang idealnya dilatih dengan GPU Colab/Kaggle)?
2. **Skema Pembagian Data**: Apakah Anda setuju dengan **80% Dev (280 baris, 5-Fold `StratifiedGroupKFold` CV) + 20% Locked Test (70 baris)**?