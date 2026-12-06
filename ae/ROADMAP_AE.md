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
1. **Sinkronisasi Split Resmi**: Tetapkan satu skema split (`dev` vs `test`) dan satu evaluator standar di `ae/production/` menggunakan `ds/Dataset_Ground_Truth_Final.csv` terbaru.
2. **Adapter Model `stacked_crf` di `ae/production/`**:
   - Adaptasi arsitektur **Stacking CRF** dari `ae/fatiyya/parser_crf.py` (fitur `nomor_urut`, `nempel`, `awal_isi`, `sebaris` + Stage 1 stacking) yang diperkaya fitur peran `AKUN_STAF` dan fitur anti-hard-negative dari `ae/production/src/preprocess.py`.
   - Salurkan keluaran tag BIO-nya melalui mesin `decode_predictions_to_order()` di `ae/production/src/postprocess.py` agar tetap menghasilkan `catatan_item`, `catatan_transaksi`, `metode_antar_terdeteksi`, `daily_active_menu` snapping, `context_messages`, dan 5 alasan `needs_review`.
   - Tambahkan dukungan `model_type == "stacked_crf"` pada `load_parser_from_dir()` di `ae/production/api/main.py`.
3. **Keuntungan Deployment**: Bobot model CRF **< 1 MB** (dapat di-commit langsung tanpa LFS, bebas dependensi `torch`/`transformers` pada container CPU produksi, startup < 1 detik, latensi < 10 ms/pesan). Model IndoBERT tetap tersedia sebagai opsi *fallback* GPU melalui `ORDER_PARSER_MODEL_DIR`.

### Fase 3 — Regression Testing & Serah Terima ke Tim FS (`fs/`)
- Jalankan regresi penuh `pytest ae/production/tests/test_parser_edges.py -v` dan benchmark latensi CPU.
- Sediakan konfigurasi `Dockerfile` / `requirements-prod.txt` ringan untuk tim Full-Stack (`fs/`) saat menghubungkan layanan Express ke `POST /api/v1/parse-order` dan `POST /api/v1/parse-batch`.
