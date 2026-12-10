# Roadmap Kolaborasi & Konvensi Tim Applied AI (`ae/`)

> **Navigasi**: Kembali ke [`../ROADMAP.md`](../ROADMAP.md) | Lihat juga: [`../ds/ROADMAP_DS.md`](../ds/ROADMAP_DS.md) · [`../fs/ROADMAP_FS.md`](../fs/ROADMAP_FS.md)

Dokumen ini mengatur pembagian ruang lingkup kerja, aturan kolaborasi Git, serta rencana integrasi bertahap antara anggota tim **Applied AI (Naufal & Fatiyya)** menuju layanan produksi **`ae/production/`** yang dikonsumsi oleh tim **Full-Stack Web (`fs/` — Samuel & Jelita)**.

---

## 1. Struktur Direktori `ae/`

```text
ae/
├── ROADMAP_AE.md             # Konvensi & roadmap kolaborasi tim AE (dokumen ini)
├── naufal/                   # Ruang eksperimen Naufal (IndoBERT Colab & laporan evaluasi)
│   ├── 4_modeling_and_evaluation_colab.ipynb     # Arsip eksperimen Fase 1 (split lama)
│   ├── 4b_indobert_official_split_colab.ipynb  # Notebook Colab self-contained Fase 2 (split resmi & decode_hybrid)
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
    ├── artifacts/
    │   ├── order_parser_v1/          # (di-ignore Git jika berisi bobot .safetensors > 100 MB)
    │   └── stacked_crf_v1/           # Model 1 produksi (~296 KB, di-commit ke Git)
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
   - [x] Notebook self-contained [`ae/naufal/4b_indobert_official_split_colab.ipynb`](naufal/4b_indobert_official_split_colab.ipynb) sudah disiapkan dan tervalidasi (`ast.parse` & dry-run non-training): membaca split resmi `dev.csv` (279 baris 5-fold) dengan 10 label BIO identik `dev.jsonl`, tokenisasi `parser_crf.tokenisasi`, post-processing `decode_hybrid()`, evaluator `ITEM_F1` + metrik pelengkap (`item_note_f1`, `tx_logistic_f1`, `latensi P50`), tabel komparasi vs `stacked_crf`, serta guard `RUN_LOCKED_TEST = False`.
   - [ ] Eksekusi training 5-fold CV IndoBERT di Google Colab T4 GPU memakai `4b_indobert_official_split_colab.ipynb` dan simpan `indobert_official_dev_report.json`.
4. **Perbandingan *Head-to-Head* di 5-Fold Dev & Evaluasi Final 1× di 71 Baris *Locked Test***:
   - [ ] Bandingkan Stacking CRF vs IndoBERT secara adil pada 5-fold `dev` (`ITEM_F1` utama + `item_note_f1`, `tx_logistic_f1`, `latensi P50`), lalu setelah seluruh keputusan arsitektur & *hyperparameter* dikunci, buka 71 baris *locked test* (`fold == -1`) tepat **1 kali** untuk tabel laporan final.
5. **Keuntungan Deployment**: Bobot model CRF **< 1 MB** (dapat di-commit langsung tanpa LFS, bebas dependensi `torch`/`transformers` pada container CPU produksi, startup < 1 detik, latensi < 10 ms/pesan). Model IndoBERT tetap tersedia sebagai opsi *fallback* GPU melalui `ORDER_PARSER_MODEL_DIR`.

### Fase 3 — Regression Testing & Serah Terima ke Tim FS (`fs/`)
- Jalankan regresi penuh `pytest ae/production/tests/test_parser_edges.py -v` dan benchmark latensi CPU.
- Sediakan konfigurasi `Dockerfile` / `requirements-prod.txt` ringan untuk tim Full-Stack (`fs/`) saat menghubungkan layanan Express ke `POST /api/v1/parse-order` dan `POST /api/v1/parse-batch`.
