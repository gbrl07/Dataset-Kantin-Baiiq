# Roadmap Lintas Tim — Capstone A26-CS265 (Kantin Baiiq MBR)

> **Rubrik & Deadline Resmi Asah 2026**: [`CHECKLIST_CAPSTONE.md`](CHECKLIST_CAPSTONE.md) | **Dokumentasi Utama**: [`README.md`](README.md)

> [!NOTE]
> **Living Document / Draf Terbuka**: Dokumen ini merupakan panduan kolaborasi bersama bagi seluruh anggota tim **A26-CS265** (**Data Science**: Gabriel & Aristya; **Applied AI**: Naufal & Fatiyya; **Full-Stack Web**: Samuel & Jelita). Seluruh anggota tim **bebas memperbarui, mengoreksi, dan menyesuaikan** rencana kerja di dokumen ini serta roadmap per *learning path* sesuai perkembangan di lapangan.

---

## 1. Tujuan MVP (Minimum Viable Product)

Membangun **Sistem Rekapitulasi Pesanan WhatsApp & Monitoring Kuota Masakan Harian** untuk UMKM **Kantin Baiiq MBR** guna menggantikan pencatatan manual grup WhatsApp dengan alur terstruktur:
1. **Dukungan *Rotating Daily Menu***: Mengelola menu aktif harian yang berubah tiap pagi (tidak terkunci pada katalog statis).
2. **Ekstraksi Pesanan Otomatis Berbasis AI**: Mengubah teks pesan WhatsApp tidak terstruktur (campuran Indonesia/Sunda, multi-baris, singkatan, *proxy ordering* staf) menjadi JSON terstruktur (`nama_pemesan`, `items`, `catatan_item`, `catatan_transaksi`, `metode_antar_terdeteksi`).
3. ***Human-in-the-Loop* & Antrean Verifikasi (`needs_review`)**: Memungkinkan staf kantin meninjau cepat pesanan ambigu (misal nominal rupiah `10k`/`20k` atau pesanan bersyarat `kalau masih ada`).
4. **Monitoring Kuota Masakan Harian & Rekap Dapur**: Memantau total porsi terpesan per menu secara *real-time* melalui antarmuka web responsif (*mobile-friendly*).

---

## 2. Alur Integrasi Lintas Tim (`ds/` → `ae/` → `fs/`)

```mermaid
flowchart LR
    subgraph DS["ds/ — Data Science (Gabriel & Aristya)"]
        D1["Dataset Bersih 3.949 baris\n& Ground Truth 350 baris (SSOT)"]
        D2["Insight EDA Q1-Q5\n(Jam Puncak, Kategori, Kuota)"]
    end

    subgraph AE["ae/production/ — Applied AI (Naufal & Fatiyya)"]
        A1["Preprocessing & Model Parser\n(IndoBERT / Stacking CRF)"]
        A2["FastAPI Microservice\nPOST /api/v1/parse-order\nPOST /api/v1/parse-batch"]
    end

    subgraph FS["fs/ — Full-Stack Web (Samuel & Jelita)"]
        F1["Backend Express + Database\n(Daily Active Menu & Transaksi)"]
        F2["Frontend Mobile Web\n(Konfirmasi HITL, Needs Review,\n& Dashboard Rekap Dapur)"]
    end

    D1 -->|"Data latih & evaluasi"| A1
    D2 -->|"Kebutuhan KPI & fitur UI"| F2
    A1 --> A2
    A2 -->|"JSON terstruktur & flag needs_review"| F1
    F1 --> F2
    F1 -.->|"Kirim daily_active_menu\n& context_messages"| A2
```

---

## 3. Timeline Program (Desember 2026)

| Tanggal | Tonggak Pencapaian (*Milestone*) | Fokus Lintas Tim |
| :--- | :--- | :--- |
| **6 Des 2026** | **Checkpoint 2 & Laporan Kemajuan Individu** | Penataan struktur monorepo (`ds/`, `ae/`, `fs/`), finalisasi dataset GT, & baseline serving FastAPI siap uji. |
| **s.d. 13 Des 2026** | **Mentoring Wajib dengan Advisor & Integrasi Penuh MVP** | Review arsitektur bersama Advisor; integrasi *end-to-end* Backend Express (`fs/`) ↔ FastAPI (`ae/production/`) + finalisasi model CPU ringan. |
| **15–16 Des 2026** | **Target Internal: Slide Presentasi, Video 10 Menit, & Panduan Pengguna** | Finalisasi aset presentasi lintas tim, rekaman demo alur lengkap sistem, dan buku panduan pengguna (*user guide*) untuk UMKM. |
| **18–19 Des 2026** | **Deployment, Testing Menyeluruh, *Bug Fixing*, & Review Akhir** | ✅ **18 Des: aplikasi ter-deploy di AWS EC2** (`https://kantin-baiiq.duckdns.org`). Sisa: uji *end-to-end* di lingkungan produksi, validasi edge cases, & perbaikan bug terakhir. |
| **20 Des 2026** | **Deadline Project Brief & Final Deliverables** | Pengumpulan seluruh *deliverables* resmi program Capstone ASAH tepat waktu. |
| **24–31 Des 2026** | **Demo ke PIC UMKM (Kantin Baiiq MBR) & Final Survey UMKM** | Demonstrasi sistem ke pemilik/staf Kantin Baiiq MBR & pengisian survei evaluasi dampak dari mitra UMKM. |

### Progres Terkini Lintas Tim
- **Data Science (`ds/`)**: Dasbor interaktif Streamlit ([`ds/aris/dashboard_streamlit/app.py`](ds/aris/dashboard_streamlit/app.py)), model *forecasting* permintaan harian ([`ds/aris/forecasting/train_demand_model.py`](ds/aris/forecasting/train_demand_model.py)), dan KPI referensi siap pakai untuk tim FS ([`ds/aris/kpi_referensi_fs.json`](ds/aris/kpi_referensi_fs.json)) sudah di-*merge* ke `main`.
- **Applied AI (`ae/`)**: **Fase 2 tuntas (10 Des 2026)** — evaluasi adil 5-Fold CV Dev (279 baris) dan 1× *Locked Test* (71 baris) selesai dijalankan untuk `Stacked CRF` dan `IndoBERT Two-Stage` dengan *post-processing* hybrid ([`ae/production/artifacts/final_benchmark_report.json`](ae/production/artifacts/final_benchmark_report.json)). Model produksi resmi dikunci pada **`Stacked CRF + decode_hybrid`** ([`ae/production/artifacts/stacked_crf_v1/`](ae/production/artifacts/stacked_crf_v1/), `289.4 KB`, latensi CPU `1.52 ms` P50, bebas `torch`/`transformers`, lulus 15/15 `pytest`), siap masuk tahap integrasi & *deployment* bersama tim FS.
- **Full-Stack Web (`fs/`)**: Penyelarasan kontrak database & API backend berjalan di branch fitur, termasuk konfirmasi input nama pengirim / `AKUN_STAF` bersama tim AE.
- **Deployment (18 Des 2026)**: Seluruh sistem berjalan di satu server **AWS EC2** dengan Docker Compose (4 container: Caddy + frontend React, backend Express, FastAPI `stacked_crf_v1` + Gemini, PostgreSQL 16). Web: [`https://kantin-baiiq.duckdns.org`](https://kantin-baiiq.duckdns.org); Swagger AI untuk reviewer: [`https://ai.kantin-baiiq.duckdns.org/docs`](https://ai.kantin-baiiq.duckdns.org/docs) (login). Hanya port 80/443 terbuka untuk umum. **Belum terkonfirmasi**: alur lengkap di browser (login → menu → parse chat → konfirmasi → ringkasan AI), backup database, dan biaya AWS. Detail: [`README.md` §8.6](README.md).

---

## 4. Aturan Kolaborasi Git Monorepo

1. **Isolasi Folder & Branch per *Learning Path***:
   - Setiap *learning path* bekerja pada folder masing-masing (`ds/`, `ae/naufal/`, `ae/fatiyya/`, `ae/production/`, `fs/`) dan menggunakan branch fitur tersendiri sebelum di-*merge* ke `main`.
2. **Single Source of Truth (SSOT) Dataset & Split Resmi**:
   - Dataset ground truth resmi hanya berada di [`ds/Dataset_Ground_Truth_Final.csv`](ds/Dataset_Ground_Truth_Final.csv) (beserta salinan `.xlsx`-nya). Jangan menduplikasi file dataset ke dalam folder `ae/` atau `fs/`.
   - Untuk eksperimen dan evaluasi tim Applied AI (`ae/`), **acuan split resmi tunggal** adalah [`ae/fatiyya/data_ner/split.csv`](ae/fatiyya/data_ner/split.csv) (**279 baris `dev`** terstratifikasi 5-fold dan **71 baris `test`** yang dikunci).
3. **Larangan Commit File Besar (> 100 MB)**:
   - File bobot model (`*.safetensors`, `*.pt`, `*.bin`, `*.onnx`), arsip `*.zip`, dan folder `**/order_parser_v1/` serta `**/artifacts/models/` **dilarang keras** di-push ke GitHub dan sudah dikecualikan di [`.gitignore`](.gitignore).
4. **Perlindungan Data PII**:
   - Berkas log mentah yang memuat nomor telepon/kontak asli (`chat_mentah.txt`, `dataset_wa.csv`) wajib tetap lokal dan tidak pernah di-commit (sudah dikecualikan di [`.gitignore`](.gitignore)).

---

## 5. Protokol Kolaborasi AI Agent & Human-in-the-Loop

1. **Wajib Baca Sebelum Eksekusi & Update Progres**:
   - Setiap *AI coding agent* (Antigravity, Cursor, Claude, Copilot, dan lainnya) **wajib membaca** [`CHECKLIST_CAPSTONE.md`](CHECKLIST_CAPSTONE.md), [`ROADMAP.md`](ROADMAP.md) ini, serta `ROADMAP_<TIM>.md` yang relevan sebelum menulis atau mengubah kode apa pun, lalu **memperbarui status progres** di berkas `.md` tersebut setelah tugas selesai.
2. **Batas Wilayah Kerja & Persetujuan Aset Bersama (*Human-in-the-Loop*)**:
   - *Agent* hanya diperbolehkan memodifikasi berkas di dalam folder pemilik tugas masing-masing (`ds/`, `ae/naufal/`, `ae/fatiyya/`, atau `fs/`).
   - Setiap perubahan pada aset bersama lintas tim — khususnya [`ds/Dataset_Ground_Truth_Final.csv`](ds/Dataset_Ground_Truth_Final.csv) serta kontrak JSON & API di `ae/production/` (`schema.py`, `api/main.py`) — **wajib melalui persetujuan tim (*human-in-the-loop*)** sebelum diterapkan.
3. **Sinkronisasi `git pull` & Pemeriksaan Pra-Push**:
   - Selalu jalankan `git pull` secara berkala sebelum memulai sesi kerja agar perubahan lintas tim tetap sinkron.
   - Setiap pengembang wajib memeriksa `git status` sebelum melakukan `git push` untuk memastikan tidak ada file berukuran besar (`> 100 MB`) maupun data PII (`chat_mentah.txt`, `dataset_wa.csv`) yang terbawa ke repositori.

---

## 6. Peta Roadmap per *Learning Path*

- **Checklist Rubrik Resmi Asah 2026 (Main Quest, Side Quest & Deadline)**: [`CHECKLIST_CAPSTONE.md`](CHECKLIST_CAPSTONE.md)
- **Data Science (Gabriel & Aristya)**: [`ds/ROADMAP_DS.md`](ds/ROADMAP_DS.md)
- **Applied AI (Naufal & Fatiyya)**: [`ae/ROADMAP_AE.md`](ae/ROADMAP_AE.md)
- **Full-Stack Web (Samuel & Jelita)**: [`fs/ROADMAP_FS.md`](fs/ROADMAP_FS.md)
- **Dokumentasi Teknis Utama**: [`README.md`](README.md)
