# Roadmap Kolaborasi & Konvensi Tim Applied AI (`ae/`)

> **Navigasi**: Kembali ke [`../ROADMAP.md`](../ROADMAP.md) | **Rubrik & Deadline Resmi**: [`../CHECKLIST_CAPSTONE.md`](../CHECKLIST_CAPSTONE.md) | Lihat juga: [`../ds/ROADMAP_DS.md`](../ds/ROADMAP_DS.md) · [`../fs/ROADMAP_FS.md`](../fs/ROADMAP_FS.md)

Dokumen ini mengatur pembagian ruang lingkup kerja, aturan kolaborasi Git, serta rencana integrasi bertahap antara anggota tim **Applied AI (Naufal & Fatiyya)** menuju layanan produksi **`ae/production/`** yang dikonsumsi oleh tim **Full-Stack Web (`fs/` — Samuel & Jelita)**.

---

## 1. Struktur Direktori `ae/`

```text
ae/
├── ROADMAP_AE.md             # Konvensi & roadmap kolaborasi tim AE (dokumen ini)
├── naufal/                   # Ruang eksperimen Naufal (IndoBERT Colab & laporan evaluasi)
│   ├── 4_modeling_and_evaluation_colab.ipynb     # Arsip eksperimen Fase 1 (split lama)
│   ├── 4b_indobert_official_split_colab.ipynb  # Notebook Colab self-contained Fase 2 (split resmi & decode_hybrid)
│   ├── indobert_official_dev_report.json         # Ringkasan 5-Fold CV Dev IndoBERT (279 baris)
│   ├── indobert_official_dev_errors.csv          # Log prediksi & error 5-Fold CV Dev IndoBERT
│   ├── indobert_official_test_report.json        # Evaluasi final 1x Locked Test IndoBERT (71 baris)
│   ├── indobert_official_test_errors.csv         # Log prediksi & error Locked Test IndoBERT
│   └── evaluation_report.json                    # Arsip laporan Fase 1 (split lama 281/69)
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
    │   ├── sync_split_resmi.py
    │   ├── export_stacked_crf.py
    │   ├── eval_hybrid_dev.py
    │   └── eval_final_locked_test.py             # Evaluasi final 1x Locked Test & laporan benchmark gabungan
    ├── tests/
    ├── data/splits/
    ├── artifacts/
    │   ├── order_parser_v1/                      # (di-ignore Git jika berisi bobot .safetensors > 100 MB)
    │   ├── indobert_official_v2/                 # (di-ignore Git: bobot IndoBERT ~947 MB)
    │   ├── stacked_crf_v1/                       # Model 1 produksi resmi (~296 KB, di-commit ke Git)
    │   ├── stacked_crf_test_errors.csv           # Log prediksi & error 1x Locked Test Model 1 (71 baris)
    │   └── final_benchmark_report.json           # Ringkasan resmi Fase 2 (5-Fold Dev & Locked Test)
    └── requirements.txt
```

---

## 2. Pembagian Ruang Lingkup Kerja (Tanpa Overlap)

| Anggota | Direktori Utama | Fokus & Tanggung Jawab Teknis | Aset Inti |
| :--- | :--- | :--- | :--- |
| **Naufal** | `ae/naufal/` & kontrak produksi di `ae/production/` | 1. Eksperimen **Deep Learning (Model 2: IndoBERT Two-Stage)** pada GPU Colab (`4_modeling_and_evaluation_colab.ipynb` arsip Fase 1; `4b_indobert_official_split_colab.ipynb` retrain resmi Fase 2).<br>2. **Skema Kontrak JSON Produksi (Pydantic v2)** & **Lapisan Kontrak Post-Processing Produksi** (`src/schema.py`, `src/postprocess.py`, serta terintegrasi di `src/postprocess_hybrid.py`): pemisahan `catatan_item` vs `catatan_transaksi`, `metode_antar_terdeteksi`, header `*Nama - Alamat*`, multi-tujuan `A./B.`, *fuzzy snap* ke `daily_active_menu`, resolusi `context_messages`, serta 5 pemicu `needs_review`.<br>3. Pendukung metrik pelengkap di `src/evaluate.py` (`item_note_f1`, `tx_logistic_f1`, `latensi P50`, *unseen menu recall*) yang melengkapi evaluator utama tunggal `ae/fatiyya/evaluasi.py` (`ITEM_F1`).<br>4. Infrastruktur serving FastAPI (`api/main.py`), test suite (`tests/`), serta catatan analisis awal di `ae/fatiyya/laporan_analisis_teknis.md`. | `4_modeling_and_evaluation_colab.ipynb`, `4b_indobert_official_split_colab.ipynb`, `evaluation_report.json`, `api/main.py`, `src/{schema,postprocess,evaluate}.py`, `ae/fatiyya/laporan_analisis_teknis.md` (analisis awal) |
| **Fatiyya** | `ae/fatiyya/` & integrasi `stacked_crf` di `ae/production/` | 1. **Single Split Resmi & Evaluator Utama Tunggal**: `ae/fatiyya/data_ner/split.csv` (279 dev 5-fold / 71 locked test, group-aware, `random_state=42`) disinkronkan via `scripts/sync_split_resmi.py`, dan `ae/fatiyya/evaluasi.py` (metrik utama `ITEM_F1`).<br>2. **Preprocessing & Fitur CRF Sadar-Posisi** (`parser_crf.py`: offset karakter, `nomor_urut`, `nempel`, `awal_isi`, `sebaris[-2..+2]`, serta pemecahan span menu `pecah_menu` & filter `SETELAH_HARGA`).<br>3. **Arsitektur Stacking Model 1 (`stacked_crf`) & Post-Processing Hybrid**: model ringan CPU (`model1_crf.joblib` ~296 KB), adapter `src/models/stacked_crf.py`, dan `src/postprocess_hybrid.py::decode_hybrid()` (`ITEM_F1` 5-fold dev hybrid **0.976 ± 0.011**, `ke_json` murni `0.974`, `is_order` F1 `0.982`, hard-negative lolos `2/14`).<br>4. **Eksperimen Model 2 Pembanding IndoBERT** (`7_model_indobert.ipynb`) dengan tokenisasi/post-processing yang sama dan evaluator `evaluasi.py`.<br>5. Pembuatan dataset BIO JSONL (`data_ner/`) dan analisis error rinci (`hasil_eksperimen/`). | `data_ner/split.csv`, `evaluasi.py`, `parser_crf.py`, `model/model1_crf.joblib`, `hasil_eksperimen/`, `4..7_*.ipynb` (`7_model_indobert.ipynb`), `production/src/{models/stacked_crf,postprocess_hybrid}.py` |

---

## 3. Aturan Kolaborasi Git & Tata Kelola Data

1. **Single Source of Truth Dataset, Split, Evaluator, & Post-Processing**:
   - Seluruh pekerjaan AE **wajib membaca dataset dari `ds/Dataset_Ground_Truth_Final.csv`** (sudah memuat perbaikan konsistensi 3 baris Excel 5, 123, 283).
   - **Dilarang** menyalin file `Dataset_Ground_Truth_Final.*` ke dalam `ae/naufal/`, `ae/fatiyya/`, atau `ae/production/`.
   - **Acuan split tunggal AE**: [`ae/fatiyya/data_ner/split.csv`](fatiyya/data_ner/split.csv) (**279 baris `dev`** terstratifikasi 5-fold untuk pengembangan/CV dan **71 baris `test`** yang dikunci untuk evaluasi final 1×).
   - **Evaluator utama tunggal AE**: [`ae/fatiyya/evaluasi.py`](fatiyya/evaluasi.py) dengan metrik utama **`ITEM_F1` (menu + porsi)**, dilengkapi metrik pelengkap **`notes F1`** dan **`latensi P50`** (serta metrik pendukung `is_order_f1` & `hard_negative_lolos`).
   - **Penyatuan post-processing**: kedua model (Stacking CRF dan IndoBERT) wajib disalurkan melalui post-processing hybrid terpadu [`ae/production/src/postprocess_hybrid.py`](production/src/postprocess_hybrid.py) (`decode_hybrid()`, menggabungkan `ke_json` Fatiyya + helper kontrak produksi [`ae/production/src/postprocess.py`](production/src/postprocess.py) Naufal) agar perbandingan *head-to-head* adil dan output sesuai kontrak JSON produksi.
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
1. **Sinkronisasi Split Resmi, Evaluator, & Post-Processing Hybrid**:
   - [x] **Split resmi = [`ae/fatiyya/data_ner/split.csv`](fatiyya/data_ner/split.csv)** (**279 dev 5-fold / 71 locked test**, group-aware, `random_state=42`) diterapkan ke `ae/production/data/splits/` via `python scripts/sync_split_resmi.py` (label dari `ds/Dataset_Ground_Truth_Final.csv` terbaru). `scripts/split_data.py` tidak dipakai lagi; split lama `281/69` hanya berbagi 11 baris test dan memuat label lama baris 5, 123, 283 sehingga seluruh skor & model dari split lama (`evaluation_report.json` dan `artifacts/order_parser_v1/`) tidak berlaku.
   - [x] **Evaluator utama = [`ae/fatiyya/evaluasi.py`](fatiyya/evaluasi.py)** dengan metrik utama **`ITEM_F1` (menu + porsi)**, dilengkapi metrik pelengkap dari `src/evaluate.py` (`item_note_f1`, `tx_logistic_f1`, `latensi P50`).
   - [x] **Post-processing bersama = hybrid** ([`ae/production/src/postprocess_hybrid.py`](production/src/postprocess_hybrid.py)`::decode_hybrid()`): `ke_json` (Fatiyya) untuk ekstraksi item, lalu helper [`ae/production/src/postprocess.py`](production/src/postprocess.py) (Naufal) untuk nama pemesan, normalisasi + snap `daily_active_menu`, catatan transaksi, multi-tujuan `A./B.`, `metode_antar_terdeteksi`, konteks, dan `needs_review` (dasar perbandingan: `ae/fatiyya/hasil_eksperimen/banding_postprocessing.py`).
2. **Adapter Model `stacked_crf` di `ae/production/`**:
   - [x] `src/models/parser_crf.py` (salinan persis `ae/fatiyya/parser_crf.py`, dijaga test) & `src/models/stacked_crf.py` (`StackedCRFOrderParser`, antarmuka `predict_one`/`predict_df`/`load`).
   - [x] Keluaran tag BIO disalurkan ke `src/postprocess_hybrid.py::decode_hybrid()` (bukan `decode_predictions_to_order()`, karena tokenizer & konvensi label CRF berbeda).
   - [x] `model_type == "stacked_crf"` di `load_parser_from_dir()` (`ae/production/api/main.py`) dengan *lazy import* agar container CPU bebas `torch`/`transformers`; default API: `artifacts/order_parser_v1` bila ada, selain itu `artifacts/stacked_crf_v1`.
   - [x] Artefak `artifacts/stacked_crf_v1/` (~296 KB, di-commit) via `scripts/export_stacked_crf.py`; evaluasi 5-fold dev via `scripts/eval_hybrid_dev.py`: **ITEM_F1 0.976 ± 0.011** (`ke_json` murni `0.974`), `is_order_f1` `0.982`, hard-negative lolos `2/14`, `nama_pemesan_acc` `0.956`, `item_note_f1` `0.840`, `tx_logistic_f1` `0.949`; lulus `tests/test_stacked_crf.py` & `tests/test_parser_edges.py`.
   - [ ] Eksperimen 5-fold opsional untuk penambahan fitur `AKUN_STAF` & anti-hard-negative dari `src/preprocess.py` ke CRF, serta **konfirmasi dengan tim FS (`fs/`)** apakah *payload* request dari Backend Express akan selalu mengirimkan metadata nama pengirim / status akun staf (`AKUN_STAF`) agar logika *proxy ordering* dan *fallback* `nama_pemesan` konsisten antara *training* dan inferensi produksi.
3. **Retrain IndoBERT pada 5-Fold Dev Resmi (Colab GPU)**:
   - [x] Notebook self-contained [`ae/naufal/4b_indobert_official_split_colab.ipynb`](naufal/4b_indobert_official_split_colab.ipynb) sudah dijalankan di Google Colab (Tesla T4 GPU) pada split resmi `dev.csv` (279 baris 5-fold) dengan 10 label BIO identik `dev.jsonl`, tokenisasi `parser_crf.tokenisasi`, dan `decode_hybrid()`, menghasilkan [`ae/naufal/indobert_official_dev_report.json`](naufal/indobert_official_dev_report.json) & [`indobert_official_dev_errors.csv`](naufal/indobert_official_dev_errors.csv).
4. **Perbandingan *Head-to-Head* di 5-Fold Dev & Evaluasi Final 1× di 71 Baris *Locked Test***:
   - [x] Perbandingan adil 5-Fold CV Dev (279 baris) dan evaluasi tepat **1 kali** pada 71 baris *Locked Test* (`test.csv`) untuk kedua model selesai dijalankan (Model 2 di Colab, Model 1 via [`ae/production/scripts/eval_final_locked_test.py`](production/scripts/eval_final_locked_test.py)) dan dirangkum di [`ae/production/artifacts/final_benchmark_report.json`](production/artifacts/final_benchmark_report.json).
   - [x] **Model Produksi Resmi Dikunci pada `stacked_crf_v1` (`Stacked CRF + decode_hybrid`)**:

   **Tabel A — Perbandingan 5-Fold CV Dev (279 Baris, Out-of-Fold)**
   | Model | `ITEM_F1` (Utama) | `ITEM_F1` per Fold | `is_order` F1 | HN Lolos | `menu_f1` | Pesanan Sempurna | Akurasi Nama | `item_note_f1` | `tx_logistic_f1` | Latensi P50 |
   | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
   | **Model 1: Stacked CRF (`decode_hybrid`, produksi)** | **`0.9756`** | **`0.976 ± 0.011`** | **`0.9821`** | **`2/14`** | **`0.9783`** | **`0.9200`** | `0.9556` | `0.8398` | **`0.9492`** | **`1.57 ms`** (CPU) |
   | Stacked CRF (`ke_json` murni, NB6) | `0.9743` | `0.974 ± 0.012` | `0.9821` | `2/14` | — | `0.9156` | `0.9422` | — | — | — |
   | Model 2: IndoBERT Two-Stage (`decode_hybrid`) | `0.9683` | `0.968 ± 0.010` | `0.9777` | `2/14` | `0.9710` | `0.8889` | `0.9600` | **`0.8448`** | `0.9180` | `17.67 ms` (T4) |
   | IndoBERT NER-Only (`decode_hybrid`) | `0.9645` | `0.965 ± 0.008` | `0.9759` | `3/14` | `0.9686` | `0.8933` | **`0.9778`** | `0.8412` | `0.9355` | `17.67 ms` (T4) |

   **Tabel B — Evaluasi Final 1× *Locked Test* (71 Baris, Zero-Leakage)**
   | Model | `ITEM_F1` (Utama) | `is_order` F1 | HN Lolos | `menu_f1` | Pesanan Sempurna | Akurasi Nama | `item_note_f1` | `tx_logistic_f1` | Edge2 `needs_review` | Latensi P50 | Ukuran Artefak |
   | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
   | **Model 1: Stacked CRF (`decode_hybrid`, produksi)** | `0.9106` | `0.9828` | `1/3` | `0.9106` | `0.8448` | `0.9655` | **`0.8718`** | **`1.0000`** | `N/A (0/0)`* | **`1.52 ms`** (CPU, P95 `2.26 ms`) | **`289.4 KB`** (`296.300 B`) |
   | **Model 2: IndoBERT Two-Stage (`decode_hybrid`)** | **`0.9529`** | **`0.9915`** | `1/3` | **`0.9640`** | **`0.8793`** | `0.9655` | `0.8500` | `0.8000` | `N/A (0/0)`* | `22.59 ms` (T4 GPU) | `~947 MB` |

   *\*Catatan Audit Edge Case 2*: Seluruh 7 sampel Edge Case 2 (nominal rupiah: baris 27, 316, 318; pesanan bersyarat: baris 153, 161, 292, 322) berada di `dev.csv`, sehingga `edge2_total = 0` di `test.csv`. Nilai `0.0` pada `indobert_official_test_report.json` merupakan artefak pembagian `0/max(0, 1)` (`N/A`), bukan kegagalan model (di `dev.csv`, `edge2_needs_review_recall` tercatat `0.7143` untuk Stacked CRF dan `0.4286` untuk IndoBERT Two-Stage).

   **Justifikasi Pemilihan Model Produksi (`stacked_crf_v1`)**:
   - Pada evaluasi **5-Fold CV Dev (279 baris)** yang lebih representatif, `Stacked CRF + decode_hybrid` unggul pada metrik utama `ITEM_F1` (`0.9756` vs `0.9683`), `is_order_f1` (`0.9821` vs `0.9777`), `pesanan_sempurna` (`0.9200` vs `0.8889`), dan `tx_logistic_f1` (`0.9492` vs `0.9180`).
   - Pada **Locked Test (71 baris)**, `IndoBERT Two-Stage` lebih unggul pada generalisasi variasi penulisan/singkatan (`ITEM_F1` `0.9529` vs `0.9106`), namun `Stacked CRF` unggul pada `item_note_f1` (`0.8718` vs `0.8500`), `tx_logistic_f1` (`1.0000` vs `0.8000`), dan akurasi 100% pada tingkat kesulitan `Mudah` & `Sedang`.
   - Secara infrastruktur *free-tier* CPU, `stacked_crf_v1` hanya berukuran **`289.4 KB`** (`> 3.200×` lebih kecil dari IndoBERT `~947 MB`), bebas dependensi `torch`/`transformers`, dan berjalan dengan latensi **`1.52 ms` P50** di CPU (opsi IndoBERT tetap didukung sebagai fallback GPU melalui `ORDER_PARSER_MODEL_DIR`).
5. **Keuntungan Deployment**: Bobot model CRF **< 1 MB** (dapat di-commit langsung tanpa LFS, bebas dependensi `torch`/`transformers` pada container CPU produksi, startup < 1 detik, latensi ~1.5 ms/pesan). Model IndoBERT tetap tersedia sebagai opsi *fallback* GPU melalui `ORDER_PARSER_MODEL_DIR`.

### Log Progres Fase 2 (10 Desember 2026)
- **Selesai**: Retrain Model 2 (`IndoBERT Two-Stage + decode_hybrid`) pada split resmi 279 dev / 71 test di Google Colab T4 GPU (`ae/naufal/4b_indobert_official_split_colab.ipynb`), evaluasi final 1× Locked Test Model 1 (`ae/production/scripts/eval_final_locked_test.py`), penyusunan laporan resmi [`ae/production/artifacts/final_benchmark_report.json`](production/artifacts/final_benchmark_report.json), penguncian model produksi `stacked_crf_v1`, serta kelulusan 15/15 unit & integration test (`pytest`).

### Fase 3 — Regression Testing & Serah Terima ke Tim FS (`fs/`)
- Konfirmasi format input payload `pengirim` / akun staf (`AKUN_STAF`) dengan tim Full-Stack (`fs/`) agar logika *proxy ordering* & fallback `nama_pemesan` konsisten saat integrasi Express ↔ FastAPI.
- Jalankan regresi penuh `.venv/bin/python -m pytest ae/production/tests/ -v` dan siapkan deployment FastAPI ringan (`stacked_crf_v1` CPU-only) ke environment *free-tier*.
- Sediakan konfigurasi `Dockerfile` / `requirements-prod.txt` ringan untuk tim Full-Stack (`fs/`) saat menghubungkan layanan Express ke `POST /api/v1/parse-order` dan `POST /api/v1/parse-batch`, serta susun kontribusi bagian AI pada **Project Brief** & materi presentasi akhir.

### Fase 4 — Penutupan Main Quest: Generatif AI, Deploy, & Dokumentasi (11–20 Desember 2026)
Disepakati 11 Des 2026 setelah sesi mentoring (fitur *Rekap Harian Dapur & Pemilik* via API proprietary + fallback **disetujui** advisor; parser utama tetap `stacked_crf_v1`).

**Prinsip pembagian: per file, satu file satu pemilik** (mencegah konflik *merge*). Bila perlu mengubah file milik rekan, minta pemiliknya atau sepakati dulu di PR.

| | **Naufal** — Jalur Generatif AI | **Fatiyya** — Jalur Deploy & Model |
| :--- | :--- | :--- |
| Alasan | Pemilik awal `schema.py` & `api/main.py`, sudah berkoordinasi dengan Samuel (FS) | Pemilik `model1_crf.joblib` & `parser_crf.py`; model yang di-deploy adalah CRF |
| File yang hanya ia sentuh | `api/main.py`, `src/schema.py`, `src/genai/` (baru), `tests/test_generate_summary.py` | `Dockerfile`, `.dockerignore`, `requirements-prod.txt`, `scripts/export_stacked_crf.py`, `artifacts/stacked_crf_v1/` |
| Bagian `README.md` | Fitur Generatif AI + mekanisme fallback | Sumber dataset & model pretrained, *class imbalance*, perbandingan model & tuning, deploy |
| Project Brief / slide | Fitur Generatif AI, arsitektur API | Metodologi, Stacked CRF vs IndoBERT, keterbatasan |

**Kontrak & konfigurasi bersama**
- Endpoint `POST /api/v1/generate-summary`: input memakai field `dashboard/summary` milik Samuel (`tanggal`, `ringkasan_pesanan`, `rekap_dapur_per_menu`) + opsional `catatan_khusus`, `forecast_besok`; output `ringkasan_dapur`, `ringkasan_pemilik`, `poin_penting`, `source` (`"gemini"` | `"fallback"`), `model_used`, `fallback_reason`.
- Variabel lingkungan (template: [`ae/production/.env.example`](production/.env.example)): `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-2.5-flash`), `GEMINI_TIMEOUT_SECONDS` (default `10`, harus < timeout `ai.service.js` Express 30 detik).
- **API key**: key production milik Fatiyya (free tier, tanpa billing), hanya dipasang di environment server produksi (`.env` server / dashboard env hosting) oleh Fatiyya sendiri, atau bila terpaksa dikirim lewat chat pribadi lalu pesannya dihapus; **tidak dikirim ke grup dan tidak di-commit** (`.env` sudah di `.gitignore` & `.dockerignore`). Di `docker-compose.yml` hanya rujukan `GEMINI_API_KEY: ${GEMINI_API_KEY}`. Tes lokal memakai key masing-masing; pytest memakai *mock*.
- Data yang dikirim ke Gemini seminimal mungkin (nama panggilan pemesan, tanpa nomor HP/alamat).

**Alur kerja**
1. [x] **11–13 Des — Bekukan kontrak**: skema `generate-summary` & env var disepakati dan selaras dengan `dashboard/summary` backend Express (`fs/`).
2. **12–13 Des — Kerja paralel**:
   - [x] Naufal (13 Des, branch `feat/ae-generate-summary`): `src/schema.py` (model Pydantic + contoh Swagger), `src/genai/summary.py` (template deterministik fallback → prompt terstruktur + 2 *few-shot* → panggilan `google-genai` dengan timeout terukur → validator angka anti-halusinasi), route `POST /api/v1/generate-summary` + optional `load_dotenv` di `api/main.py`, dan `tests/test_generate_summary.py` (8 skenario *mock* termasuk sukses, key kosong, timeout, 429/kuota habis, halusinasi angka, JSON rusak, dan hari kosong/forecast).
   - [x] Fatiyya (13 Des, branch `ae/fatiyya/deploy-hf`):
     - `Dockerfile` CPU-only & `requirements-prod.txt` ternyata sudah dibuat Samuel (commit `12cdbfc`, untuk service `ai` di `fs/backend/docker-compose.yml`); Fatiyya melanjutkan: tambah `google-genai==3.9.0` + `.dockerignore` (`.env`, `data/`, `tests/`, `scripts/` dikecualikan).
     - **Tidak perlu ekspor ulang `model1_crf.joblib`**: model dimuat tanpa *warning* di `scikit-learn==1.6.1` (versi yang dikunci = versi saat model disimpan); pytest 14 passed / 1 skipped.
     - `api/main.py` (file milik Naufal, perlu persetujuannya di PR): Swagger `/docs` memuat aset dari cdnjs karena `cdn.jsdelivr.net` diblokir DNS sebagian ISP Indonesia (halaman `/docs` putih).
     - Uji Docker lokal lulus: image ±769 MB (±174 MB terkompresi), `pip check` bersih, `.env` tidak ada di image, `/health` → `stacked_crf`, `parse-order` & non-pesanan benar.
3. [x] **13 Des — Merge & deploy** (rencana berubah):
   - **Hugging Face Spaces tidak bisa dipakai**: Docker Space di CPU gratis kini wajib langganan PRO (Space organisasi `kantin-baiiq` berstatus `PAUSED`, kuota `cpu-basic` = 0; Space perlu dihapus agar secret `GEMINI_API_KEY` di dalamnya ikut terhapus). **Render** meminta verifikasi kartu pembayaran (kartu ditolak).
   - **Sementara (uji e2e)**: container dijalankan di laptop Fatiyya + **Cloudflare Quick Tunnel** (`cloudflared tunnel --url http://localhost:8000`) → URL publik `*.trycloudflare.com` (berganti tiap restart, hidup selama laptop menyala). `/health`, `/docs`, `parse-order` terverifikasi lewat URL publik.
   - **Permanen (rencana)**: AI ikut di-deploy bersama backend lewat service `ai` pada `fs/backend/docker-compose.yml` (dipanggil internal `http://ai:8000`; port 8000 tetap dibuka agar `/docs` dapat diakses reviewer). Menunggu keputusan FS soal tempat hosting; Samuel diminta menambahkan `GEMINI_API_KEY: ${GEMINI_API_KEY}`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` di `environment:` service `ai`.
   - Urutan merge tetap: PR Fatiyya (`ae/fatiyya/deploy-hf`) → PR Generatif AI Naufal (pull `main` dulu karena sama-sama menyentuh `api/main.py`) → redeploy.
   - [x] **18 Des — Deploy permanen di AWS EC2** (Fatiyya): Amazon Linux 2023, 2 vCPU, RAM ±1 GB + swap 2 GB, Elastic IP. Docker Compose 4 container (`web` Caddy + frontend React & HTTPS otomatis, `backend` Express, `ai` FastAPI `stacked_crf_v1` + Gemini, `db` PostgreSQL 16). Domain DuckDNS: web `https://kantin-baiiq.duckdns.org`, Swagger AI `https://ai.kantin-baiiq.duckdns.org/docs` (login reviewer). Hanya port 80/443 terbuka; SSH dibatasi IP; backend/AI/DB tidak dibuka langsung. `GEMINI_API_KEY` & kredensial hanya di `.env` server. Redeploy dari `main` cukup dengan menjalankan skrip setup di server.
     - Kendala yang diatasi: SSH timeout (rule security group yang diedit bertipe IPv6 → buat rule IPv4), IPv4 gagal lewat hotspot (pakai alamat NAT64), username salah (`ec2-user`, bukan `ubuntu`), IP berubah setelah Elastic IP dipasang, DuckDNS sempat mengarah ke IP hotspot (diisi IP server manual).
     - Sisa: uji alur lengkap di browser, backup database, pantau biaya AWS (instance & public IPv4), masukkan compose produksi & `Caddyfile` ke repo (tanpa rahasia).
4. [ ] **13–14 Des — Uji end-to-end dengan FS**: tempel chat → `parse-order` → validasi admin → dashboard → `generate-summary` dari web Jelita/Samuel ke URL publik; uji juga sekali dengan key kosong (fallback tampil rapi). Bug diperbaiki pemilik file terkait. *Status 13 Des: URL tunnel sudah dikirim ke FS.*
5. **14–15 Des — README**:
   - [x] Fatiyya: README §8.3–8.7 (sumber data/model/library, *class imbalance*, riwayat eksperimen & tuning, deployment Docker, keterbatasan) di branch `ae/fatiyya/deploy-hf`.
   - [x] Naufal: README §8.8 fitur Generatif AI + mekanisme fallback.
   - [ ] *Review* silang README bagian AI.
   - [ ] Tim DS: rapikan penyebutan "LLM / structured output" di README baris ±16, 28, 332 agar tidak terkesan parser memakai LLM.
6. [ ] **15–20 Des — Final deliverables**: slide AE (15 Des), rekam segmen video (16 Des), review tautan/repo + unggah model ke Google Drive dengan akses `capstone@student.devacademy.id` (18–19 Des), kumpulkan sebelum **20 Des 23.59 WIB**.

**Definition of Done Fase 4**
- [x] `GET /health`, `POST /api/v1/parse-order`, `POST /api/v1/generate-summary`, dan Swagger `/docs` dapat diakses dari URL publik permanen. *(13 Des: `/health`, `parse-order`, `/docs` sudah publik via tunnel sementara. 18 Des: hosting permanen di AWS EC2 aktif di `https://ai.kantin-baiiq.duckdns.org`.)*
- [x] Image Docker tanpa `torch`; tidak ada *warning* versi `scikit-learn`.
- [x] Dev `ITEM_F1` tetap 0.976; seluruh pytest hijau termasuk 8 skenario `generate-summary` & fallback (`23/23 passed`).
- [ ] Tidak ada API key, data PII, atau file > 100 MB di Git.
- [ ] README memuat sumber data, model pretrained, library, Gemini API, penanganan imbalance, perbandingan model, dan fallback.
