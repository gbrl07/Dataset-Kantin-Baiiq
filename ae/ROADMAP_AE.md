# Roadmap Kolaborasi & Konvensi Tim Applied AI (`ae/`)

> **Navigasi**: Kembali ke [`../ROADMAP.md`](../ROADMAP.md) | Lihat juga: [`../ds/ROADMAP_DS.md`](../ds/ROADMAP_DS.md) · [`../fs/ROADMAP_FS.md`](../fs/ROADMAP_FS.md)

Dokumen ini mengatur pembagian ruang lingkup kerja, aturan kolaborasi Git, serta rencana integrasi bertahap antara anggota tim **Applied AI (Naufal & Fatiyya)** menuju layanan produksi **`ae/production/`** yang dikonsumsi oleh tim **Full-Stack Web (`fs/` — Samuel & Jelita)**.

---

## 1. Struktur Direktori `ae/`

```text
ae/
├── ROADMAP_AE.md             # Konvensi & roadmap kolaborasi tim AE (dokumen ini)
├── naufal/                   # Ruang eksperimen Naufal (IndoBERT Colab & laporan evaluasi)
│   ├── 4_modeling_and_evaluation_colab.ipynb
│   └── evaluation_report.json
├── fatiyya/                  # Ruang eksperimen Fatiyya (Stacking CRF, BIO JSONL, analisis error)
│   ├── 4_konversi_ner_dan_split.ipynb
│   ├── 5_baseline_dan_evaluator.ipynb
│   ├── 6_model_crf.ipynb
│   ├── 7_model_indobert.ipynb
│   ├── parser_crf.py
│   ├── evaluasi.py
│   ├── data_ner/                 # BIO JSONL & split.csv (acuan split resmi AE: 279 dev 5-fold / 71 locked test)
│   ├── hasil_eksperimen/
│   ├── model/model1_crf.joblib
│   ├── Knowledge_Capstone_AI_Parser_A26-CS265.md
│   └── laporan_analisis_teknis.md   # Catatan analisis teknis awal buatan Naufal (disimpan sementara di ae/fatiyya/)
└── production/               # Kode produksi modular & FastAPI microservice untuk tim FS
    ├── api/main.py
    ├── src/
    ├── scripts/
    ├── tests/
    ├── data/splits/
    ├── artifacts/order_parser_v1/   # (di-ignore Git jika berisi bobot .safetensors > 100 MB)
    └── requirements.txt
```

---

## 2. Pembagian Ruang Lingkup Kerja (Tanpa Overlap)

| Anggota | Direktori Utama | Fokus & Tanggung Jawab Teknis | Aset Inti |
| :--- | :--- | :--- | :--- |
| **Naufal** | `ae/naufal/` & kontrak produksi di `ae/production/` | 1. Eksperimen **Deep Learning (Model 2: IndoBERT Two-Stage)** pada GPU Colab.<br>2. **Skema Kontrak JSON Produksi (Pydantic v2)** & **Post-Processing Produksi Terpadu** (`src/schema.py`, `ae/production/src/postprocess.py` — dipakai bersama oleh kedua model agar perbandingan adil): pemisahan `catatan_item` vs `catatan_transaksi`, `metode_antar_terdeteksi`, header `*Nama - Alamat*`, multi-tujuan `A./B.`, *fuzzy snap* ke `daily_active_menu`, resolusi `context_messages`, serta 5 pemicu `needs_review`.<br>3. Pendukung metrik pelengkap di `src/evaluate.py` (`notes F1`, `latensi P50`, *unseen menu recall*) yang melengkapi evaluator utama tunggal `ae/fatiyya/evaluasi.py` (`ITEM_F1`).<br>4. Infrastruktur serving FastAPI (`api/main.py`), test suite (`tests/`), serta catatan analisis awal di `ae/fatiyya/laporan_analisis_teknis.md`. | `4_modeling_and_evaluation_colab.ipynb`, `evaluation_report.json`, `api/main.py`, `src/{schema,postprocess,evaluate}.py`, `ae/fatiyya/laporan_analisis_teknis.md` (analisis awal) |
| **Fatiyya** | `ae/fatiyya/` | 1. **Single Split Resmi & Evaluator Utama Tunggal**: `ae/fatiyya/data_ner/split.csv` (279 dev 5-fold / 71 locked test) dan `ae/fatiyya/evaluasi.py` (metrik utama `ITEM_F1`).<br>2. **Preprocessing & Fitur CRF Sadar-Posisi** (`parser_crf.py`: offset karakter, `nomor_urut`, `nempel`, `awal_isi`, `sebaris[-2..+2]`, serta pemecahan span menu `pecah_menu` & filter `SETELAH_HARGA`).<br>3. **Arsitektur Stacking Model 1 (CRF → Gate Tahap 1 TF-IDF + Fitur CRF)** yang sangat ringan untuk CPU (`model1_crf.joblib` ~296 KB, `ITEM_F1` 5-fold CV dev `0.974 ± 0.012`, `is_order` F1 `0.982`, hard-negative lolos `2/14`).<br>4. **Eksperimen Model 2 Pembanding IndoBERT** (`7_model_indobert.ipynb`) dengan tokenisasi/post-processing `parser_crf.py` dan evaluator `evaluasi.py` yang sama.<br>5. Pembuatan dataset BIO JSONL (`data_ner/`) dan analisis error rinci (`hasil_eksperimen/`). | `data_ner/split.csv`, `evaluasi.py`, `parser_crf.py`, `model/model1_crf.joblib`, `hasil_eksperimen/`, `4..7_*.ipynb` (`7_model_indobert.ipynb`) |

---

## 3. Aturan Kolaborasi Git & Tata Kelola Data

1. **Single Source of Truth Dataset, Split, Evaluator, & Post-Processing**:
   - Seluruh pekerjaan AE **wajib membaca dataset dari `ds/Dataset_Ground_Truth_Final.csv`** (sudah memuat perbaikan konsistensi 3 baris Excel 5, 123, 283).
   - **Dilarang** menyalin file `Dataset_Ground_Truth_Final.*` ke dalam `ae/naufal/`, `ae/fatiyya/`, atau `ae/production/`.
   - **Acuan split tunggal AE**: [`ae/fatiyya/data_ner/split.csv`](fatiyya/data_ner/split.csv) (**279 baris `dev`** terstratifikasi 5-fold untuk pengembangan/CV dan **71 baris `test`** yang dikunci untuk evaluasi final 1×).
   - **Evaluator utama tunggal AE**: [`ae/fatiyya/evaluasi.py`](fatiyya/evaluasi.py) dengan metrik utama **`ITEM_F1` (menu + porsi)**, dilengkapi metrik pelengkap **`notes F1`** dan **`latensi P50`** (serta metrik pendukung `is_order_f1` & `hard_negative_lolos`).
   - **Penyatuan post-processing**: kedua model (Stacking CRF dan IndoBERT) wajib disalurkan melalui post-processing produksi terpadu [`ae/production/src/postprocess.py`](production/src/postprocess.py) agar perbandingan *head-to-head* adil dan output sesuai kontrak JSON produksi.
2. **Strategi Branching**:
   - Branch `main` adalah branch integrasi stabil yang selalu dapat dijalankan tim FS (`ae/production/`).
   - Pengembangan eksperimen dilakukan di branch masing-masing dengan penamaan terstruktur, misalnya `ae/naufal/<nama-fitur>` atau `ae/fatiyya/<nama-fitur>`, lalu di-*merge* ke `main` setelah lulus pengujian `pytest`.
3. **Isolasi Direktori Eksperimen**:
   - Perubahan kode eksperimen pribadi hanya dilakukan di folder pemiliknya (`ae/naufal/` atau `ae/fatiyya/`).
   - Perubahan pada `ae/production/` harus mempertahankan kontrak Pydantic `OrderParseRequest` dan `OrderParseResponse` di [`ae/production/src/schema.py`](production/src/schema.py) agar integrasi backend Express tim FS tidak terputus.
4. **Larangan Commit File Besar (> 100 MB) & Data PII**:
   - File bobot transformer (`*.safetensors`, `*.pt`, `*.bin`, `*.onnx`), arsip `*.zip`, `order_parser_v1/`, dan data mentah PII (`chat_mentah.txt`, `dataset_wa.csv`) **dilarang keras** di-commit ke Git dan dikelola melalui `.gitignore` di root.

---

## 4. Roadmap Integrasi ke `ae/production/`

### Fase 1 — Baseline Serving Aktif (Status: Selesai)
- Struktur monorepo `ds/`, `ae/`, `fs/` aktif pada `main`.
- FastAPI (`ae/production/api/main.py`) berjalan dengan model IndoBERT Two-Stage (`artifacts/order_parser_v1/`) dan lulus seluruh unit & integration test (`pytest`).

### Fase 2 — Integrasi Hybrid Best-of-Both-Worlds (Target Produksi CPU)
Menggabungkan keunggulan model ringan CPU milik Fatiyya dengan post-processing & kontrak JSON produksi milik Naufal melalui urutan kerja resmi yang telah disepakati:
1. **Standar Split, Evaluator, & Post-Processing Terpadu (Sudah Disepakati)**:
   - Kunci [`ae/fatiyya/data_ner/split.csv`](fatiyya/data_ner/split.csv) (**279 dev 5-fold / 71 locked test**) sebagai satu-satunya acuan split AE.
   - Kunci [`ae/fatiyya/evaluasi.py`](fatiyya/evaluasi.py) (**`ITEM_F1`**) sebagai evaluator utama bersama metrik pelengkap **`notes F1`** dan **`latensi P50`**.
   - Satukan keluaran kedua model melalui mesin post-processing produksi [`ae/production/src/postprocess.py`](production/src/postprocess.py) agar perbandingan *head-to-head* adil dan selaras dengan kontrak JSON produksi.
2. **Retrain IndoBERT pada 5-Fold Dev Fatiyya (Colab GPU)**:
   - Latih ulang Model 2 (IndoBERT) pada 5-fold `dev` (279 baris) dari `ae/fatiyya/data_ner/split.csv` dan salurkan prediksinya melalui `ae/production/src/postprocess.py`.
3. **Perbandingan *Head-to-Head* di 5-Fold Dev**:
   - Bandingkan Stacking CRF vs IndoBERT secara adil pada 5-fold `dev` menggunakan `ae/fatiyya/evaluasi.py` (`ITEM_F1` utama + `notes F1` & `latensi P50` pelengkap).
4. **Evaluasi Final 1× di 71 Baris *Locked Test***:
   - Setelah seluruh keputusan arsitektur & *hyperparameter* dikunci dari CV `dev`, jalankan evaluasi tepat **1 kali** pada 71 baris `test` (`fold == -1`) untuk laporan final.
5. **Adapter `stacked_crf` di FastAPI & Konfirmasi Input dengan Tim FS (`fs/`)**:
   - Implementasikan adapter `model_type == "stacked_crf"` pada `load_parser_from_dir()` di `ae/production/api/main.py` untuk menghubungkan arsitektur **Stacking CRF** (`ae/fatiyya/parser_crf.py`: fitur `nomor_urut`, `nempel`, `awal_isi`, `sebaris` + Stage 1 stacking, diperkaya fitur peran `AKUN_STAF` & anti-hard-negative dari `ae/production/src/preprocess.py`) ke `decode_predictions_to_order()` di `ae/production/src/postprocess.py` (tetap menghasilkan `catatan_item`, `catatan_transaksi`, `metode_antar_terdeteksi`, `daily_active_menu` snapping, `context_messages`, dan 5 alasan `needs_review`).
   - **Keuntungan Deployment**: Bobot model CRF **< 1 MB** (dapat di-commit langsung tanpa LFS, bebas dependensi `torch`/`transformers` pada container CPU produksi, startup < 1 detik, latensi < 10 ms/pesan). Model IndoBERT tetap tersedia sebagai opsi *fallback* GPU melalui `ORDER_PARSER_MODEL_DIR`.
   - **Konfirmasi Tim FS (`fs/`)**: Pastikan bersama tim Full-Stack apakah *payload* request dari Backend Express (`fs/`) akan selalu mengirimkan metadata nama pengirim / status akun staf (`AKUN_STAF`) agar logika *proxy ordering* dan *fallback* `nama_pemesan` konsisten antara *training* dan inferensi produksi.

### Fase 3 — Regression Testing & Serah Terima ke Tim FS (`fs/`)
- Jalankan regresi penuh `pytest ae/production/tests/test_parser_edges.py -v` dan benchmark latensi CPU.
- Sediakan konfigurasi `Dockerfile` / `requirements-prod.txt` ringan untuk tim Full-Stack (`fs/`) saat menghubungkan layanan Express ke `POST /api/v1/parse-order` dan `POST /api/v1/parse-batch`.
