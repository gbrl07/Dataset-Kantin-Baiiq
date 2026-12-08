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
│   ├── data_ner/
│   ├── hasil_eksperimen/
│   ├── model/model1_crf.joblib
│   ├── Knowledge_Capstone_AI_Parser_A26-CS265.md
│   └── laporan_analisis_teknis.md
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
| **Naufal** | `ae/naufal/` & kontrak produksi di `ae/production/` | 1. Eksperimen **Deep Learning (Model 2: IndoBERT Two-Stage)** pada GPU Colab.<br>2. Desain **Evaluator Hibrida Terpadu** (`src/evaluate.py`: Hungarian matching, *unseen menu recall*, metrik per tingkat kesulitan).<br>3. Desain **Skema Kontrak JSON Produksi (Pydantic v2)** & **Post-Processing Produksi** (`src/schema.py`, `src/postprocess.py`): pemisahan `catatan_item` vs `catatan_transaksi`, `metode_antar_terdeteksi`, header `*Nama - Alamat*`, multi-tujuan `A./B.`, *fuzzy snap* ke `daily_active_menu`, resolusi `context_messages`, serta 5 pemicu `needs_review`.<br>4. Infrastruktur serving FastAPI (`api/main.py`) & test suite (`tests/`). | `4_modeling_and_evaluation_colab.ipynb`, `evaluation_report.json`, `api/main.py`, `src/{schema,postprocess,evaluate}.py` |
| **Fatiyya** | `ae/fatiyya/` | 1. **Preprocessing & Fitur CRF Sadar-Posisi** (`parser_crf.py`: offset karakter, `nomor_urut`, `nempel`, `awal_isi`, `sebaris[-2..+2]`, serta pemecahan span menu `pecah_menu` & filter `SETELAH_HARGA`).<br>2. **Arsitektur Stacking Model 1 (CRF → Gate Tahap 1 TF-IDF + Fitur CRF)** yang sangat ringan untuk CPU (`model1_crf.joblib` ~296 KB, `ITEM_F1` 5-fold CV dev `0.974 ± 0.012`, `is_order` F1 `0.982`, hard-negative lolos `2/14`).<br>3. Pembuatan dataset BIO JSONL (`data_ner/`) dan analisis error rinci (`hasil_eksperimen/`, `laporan_analisis_teknis.md`). | `parser_crf.py`, `evaluasi.py`, `model/model1_crf.joblib`, `hasil_eksperimen/`, `4..7_*.ipynb` |

---

## 3. Aturan Kolaborasi Git & Tata Kelola Data

1. **Single Source of Truth Dataset**:
   - Seluruh pekerjaan AE **wajib membaca dataset dari `ds/Dataset_Ground_Truth_Final.csv`** (sudah memuat perbaikan konsistensi 3 baris Excel 5, 123, 283).
   - **Dilarang** menyalin file `Dataset_Ground_Truth_Final.*` ke dalam `ae/naufal/`, `ae/fatiyya/`, atau `ae/production/`.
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
Menggabungkan keunggulan model ringan CPU milik Fatiyya dengan post-processing & kontrak JSON produksi milik Naufal:
1. **Sinkronisasi Split Resmi** — *split disepakati 9 Des 2026; evaluator standar belum*:
   - **Split resmi = `ae/fatiyya/data_ner/split.csv`** (dev 279 / test 71, 5 fold di dev, group-aware, `random_state=42`). Alasan: test belum pernah dibuka, dan dibuat dari label GT terbaru. Split lama `production/` (281/69) hanya berbagi 11 baris test, testnya sudah dibuka untuk pemilihan model, dan memuat label lama baris 5, 123, 283.
   - `ae/production/data/splits/` dibuat ulang dengan `python scripts/sync_split_resmi.py` (label dari `ds/` terbaru). `scripts/split_data.py` tidak dipakai lagi.
   - **Konsekuensi**: semua skor & model final yang dilatih dengan split lama (termasuk `evaluation_report.json` dan `artifacts/order_parser_v1/`) tidak berlaku. IndoBERT harus dilatih ulang 5-fold dengan `cv_fold` baru sebelum dibandingkan dengan CRF. Test 71 baris dibuka **sekali** untuk tabel final.
   - **Metrik utama = `ITEM_F1` (menu + porsi harus benar)**, dihitung dengan `ae/fatiyya/evaluasi.py` (disepakati 9 Des 2026). Metrik Naufal lain (item note F1, tx logistic F1, latensi) dilaporkan sebagai pelengkap.
   - **Post-processing bersama = hybrid** (`src/postprocess_hybrid.py`, usulan 9 Des 2026, menunggu persetujuan Naufal): `ke_json` (Fatiyya) untuk ekstraksi item, lalu helper `src/postprocess.py` (Naufal) untuk nama pemesan, normalisasi + snap menu harian, catatan transaksi, multi-tujuan, metode antar, konteks, dan `needs_review`. Dasar: `ae/fatiyya/hasil_eksperimen/banding_postprocessing.py`.
2. **Adapter Model `stacked_crf` di `ae/production/`** — *dibuat 9 Des 2026 (belum di-merge)*:
   - [x] `src/models/parser_crf.py` = salinan persis `ae/fatiyya/parser_crf.py` (dijaga test). `src/models/stacked_crf.py` (`StackedCRFOrderParser`, antarmuka `predict_one`/`predict_df`/`load` sama dengan model lain).
   - [x] Keluaran tag BIO disalurkan ke `src/postprocess_hybrid.py::decode_hybrid()` (bukan `decode_predictions_to_order()`, karena tokenizer & konvensi label CRF berbeda).
   - [x] `model_type == "stacked_crf"` di `load_parser_from_dir()`; import model dibuat *lazy* (container CRF tidak butuh torch). Default API: `artifacts/order_parser_v1` bila ada, selain itu `artifacts/stacked_crf_v1`.
   - [x] Artefak `artifacts/stacked_crf_v1/` (296 KB, di-commit) via `scripts/export_stacked_crf.py`; evaluasi dev via `scripts/eval_hybrid_dev.py`: **ITEM_F1 0.976 ± 0.011** (ke_json murni 0.974), is_order F1 0.982, HN lolos 2/14, nama pemesan 0.956, item note F1 0.840, tx logistic F1 0.949. Test: `tests/test_stacked_crf.py`.
   - [ ] Fitur `AKUN_STAF` & anti-hard-negative dari `src/preprocess.py` belum ditambahkan ke CRF (perlu eksperimen 5-fold terpisah).
   - [ ] IndoBERT memakai post-processing yang sama: latih ulang di `ae/fatiyya/data_ner/dev.jsonl` (token `parser_crf.tokenisasi`, fold resmi), lalu panggil `decode_hybrid()` dengan tag per token.
3. **Keuntungan Deployment**: Bobot model CRF **< 1 MB** (dapat di-commit langsung tanpa LFS, bebas dependensi `torch`/`transformers` pada container CPU produksi, startup < 1 detik, latensi < 10 ms/pesan). Model IndoBERT tetap tersedia sebagai opsi *fallback* GPU melalui `ORDER_PARSER_MODEL_DIR`.

### Fase 3 — Regression Testing & Serah Terima ke Tim FS (`fs/`)
- Jalankan regresi penuh `pytest ae/production/tests/test_parser_edges.py -v` dan benchmark latensi CPU.
- Sediakan konfigurasi `Dockerfile` / `requirements-prod.txt` ringan untuk tim Full-Stack (`fs/`) saat menghubungkan layanan Express ke `POST /api/v1/parse-order` dan `POST /api/v1/parse-batch`.
