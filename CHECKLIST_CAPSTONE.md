# Checklist Rubrik Resmi Capstone Asah 2026 — Tim A26-CS265 (Kantin Baiiq MBR)

> **Navigasi**: [`ROADMAP.md`](ROADMAP.md) · [`README.md`](README.md) · [`ds/ROADMAP_DS.md`](ds/ROADMAP_DS.md) · [`ae/ROADMAP_AE.md`](ae/ROADMAP_AE.md) · [`fs/ROADMAP_FS.md`](fs/ROADMAP_FS.md)

> [!IMPORTANT]
> Dokumen ini merupakan **acuan tunggal rubrik resmi Capstone Asah 2026** (*Main Quest*, *Side Quest*, dan *Deadline Resmi*) bagi seluruh anggota tim **A26-CS265** serta seluruh *AI coding agent* (Antigravity, Claude Code, Cursor, Copilot, dan lainnya).
>
> - **Status Terakhir Diperbarui**: **11 Desember 2026**
> - **Konvensi Checkbox**: `[x]` = selesai & terverifikasi · `[ ]` = belum selesai / masih berjalan
> - **Aturan Agen & Tim**: Periksa dokumen ini sebelum memulai sesi kerja dan perbarui status checkbox segera setelah suatu item diselesaikan dan diverifikasi.

---

## 1. Identitas Tim & Ringkasan Status

- **ID Grup**: `A26-CS265`
- **Judul Proyek**: *Sistem Rekapitulasi Pesanan WhatsApp dan Monitoring Kuota Masakan Harian Berbasis Mobile Web untuk Kantin Baiiq MBR*
- **Advisor**: **Bernadetta Sri Endah Dwi P** (Expertise: **Gen AI**)
  - **Jadwal Mentoring Target**: **11 Desember 2026** (batas resmi **13 Desember 2026**)
- **Progres Keseluruhan Tim (per 11 Des 2026)**: **~60%** *(disepakati lintas tim)*

### Daftar Anggota Tim (6 Orang)

| No | Nama | ID Peserta | Peran / *Learning Path* | Folder Kerja |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Jelita Wahyuningtyas** | `FS001B6X0832` | AI Full-Stack Developer | `fs/` |
| 2 | **Samuel Christian** | `FS001B6Y1624` | AI Full-Stack Developer | `fs/` |
| 3 | **Gabriel Alfareslanda Riyadi** | `DS284B6Y0644` | Data Science Specialist | `ds/` |
| 4 | **I Made Bagus Aristya Sadewa** | `DS001B6Y0754` | Data Science Specialist | `ds/` |
| 5 | **Fatiyya Ilmi Zahra** | `AE001B6X0594` | Next-Gen AI Engineer | `ae/` |
| 6 | **Naufal Ghifari Afdhala** | `AE001B6Y1348` | Next-Gen AI Engineer | `ae/` |

---

## 2. Timeline & Action Items Wajib (Monitoring Aktivitas Asah 2026)

- [x] Menyusun Project Plan & Pakta Integritas (3–15 Nov 2026)
- [x] Pengisian Form Request Kebutuhan Advisor (3–15 Nov 2026)
- [x] Deadline Pengumpulan Project Plan & Pakta Integritas (15 Nov 2026)
- [x] Checkpoint 1: Logbook Individu (15 Nov 2026)
- [x] Pengisian Formulir Laporan Kemajuan Individu (4–6 Des 2026)
- [x] Checkpoint 2: Logbook Individu (6 Des 2026)
- [x] **Sesi Mentoring bersama Advisor** via Dicoding Mentoring Platform + kirim Form Feedback setelah sesi (batas **13 Des 2026**) — *Terlaksana 11 Des 2026, kehadiran lengkap 6/6; menunggu Gabriel submit Form Feedback di Platform Mentoring Dicoding*
- [ ] **Pengerjaan Capstone Project & Penyusunan Project Brief** (20 Nov–**20 Des 2026**)
- [ ] Menyusun Slide Presentasi Akhir (target internal **15 Des 2026**)
- [ ] Membuat Video Presentasi Proyek durasi 10 menit — seluruh anggota tampil wajah & upload YouTube (target internal **16 Des 2026**)
- [ ] Membuat Dokumen Panduan atau Video Tutorial Penggunaan Produk untuk UMKM (target internal **16 Des 2026**)
- [ ] Review Akhir Project Brief & Seluruh Final Deliverables: cek tautan, repo, akses publik, dokumentasi demo (target internal **18–19 Des 2026**)
- [ ] **Deadline Pengumpulan Project Brief & Seluruh Final Deliverables** (**20 Des 2026, 23.59 WIB**)
- [ ] Pengisian Formulir 360 Feedback Individu (20–**22 Des 2026, 23.59 WIB**)
- [ ] Checkpoint 3: Logbook Individu (**22 Des 2026, 23.59 WIB**)
- [ ] Demo/Presentasi Aplikasi kepada PIC UMKM Kantin Baiiq MBR + dokumentasi bukti (24–**31 Des 2026**)
- [ ] Pengisian Final Survey oleh PIC UMKM (24–**31 Des 2026**)

---

## 3. Checklist Rubrik Gen AI / Applied AI (`ae/` — Fatiyya & Naufal)

### A. Main Quest (WAJIB — Semua Harus `[x]` Sebelum 20 Des)

- [x] Menjelaskan permasalahan yang diselesaikan oleh model AI di `README.md`.
- [x] Membangun model AI sesuai kondisi data dari tim DS (`Stacked CRF` produksi & `IndoBERT Two-Stage` pembanding).
- [x] Menerapkan tahapan preprocessing data sebelum masuk model AI (`preprocess.py`, `tokenisasi()`, kamus normalisasi).
- [ ] **AUDIT `README.md`**: Mencantumkan secara eksplisit daftar sumber setiap dataset, model pre-trained (`indobenchmark/indobert-base-p1`), library (`sklearn-crfsuite`, `scikit-learn`, `rapidfuzz`, `FastAPI`, dll.), serta API generatif yang digunakan.
- [x] **PRIORITAS KRITIS — Fitur Tambahan Generatif AI (API Proprietary: Gemini / OpenAI)**: Merancang dan membangun endpoint generatif AI (`POST /api/v1/generate-summary` — *Rekap Harian Dapur & Pemilik* menggunakan `google-genai` dengan input rekap porsi, sisa kuota, catatan khusus, dan forecast opsional menjadi ringkasan siap baca/kirim WA; selesai di branch `feat/ae-generate-summary`, siap merge & integrasi ke Express FS).
- [x] Membandingkan minimal 2 model dengan metrik yang sama (`ITEM_F1` pada 5-Fold Dev 279 baris & 1× Locked Test 71 baris) serta menuliskan tabel perbandingan & alasan pemilihan model terbaik di `README.md`.
- [x] **Deploy & Integrasi REST API FastAPI Online**: Deploy layanan `ae/production/` (CPU-only dengan `stacked_crf_v1` 289.4 KB + endpoint generatif AI baru) ke layanan publik gratis agar dapat diakses online oleh backend Express tim FS. *(18 Des 2026: AWS EC2, Swagger reviewer `https://ai.kantin-baiiq.duckdns.org/docs`.)*

### B. Side Quest / Nilai Tambah Gen AI (Prioritaskan yang *High Impact / Easy Win*)

- [ ] *(Easy Win — Dokumentasi `README.md`)* Menjelaskan pemeriksaan & penanganan ketidakseimbangan kelas (`class_weight='balanced'`, 5-strata stratified split, 17 hard-negative) secara eksplisit di `README.md`.
- [ ] *(Easy Win — Dokumentasi `README.md`)* Menuliskan pengaruh teknik peningkatan performa / eksperimen (perbandingan 9 konfigurasi CRF NB6, `ke_json` vs `decode_hybrid`, `NER-Only` vs `Two-Stage`) di `README.md`.
- [x] Menguji model pada data uji yang disisihkan (*71 baris Locked Test*, `ITEM_F1`, `is_order_f1`) dan menuliskan hasilnya di `README.md`.
- [x] *(Easy Win — Terkait Fitur Generatif)* Menyusun **prompt terstruktur (template / few-shot)** agar gaya bahasa ringkasan konsisten dengan operasional Kantin Baiiq MBR (`ae/production/src/genai/summary.py`, 2 contoh *few-shot* + instruksi anti-halusinasi).
- [x] Menyepakati kontrak API bersama tim FS (`POST /api/v1/parse-order` + `POST /api/v1/generate-summary`, schema request/response, kode error).
- [x] *(Easy Win — Wajib Rapi)* Menangani input tidak valid dan kegagalan layanan AI (termasuk saat API generatif kosong key / lambat timeout / mencapai batas kuota 429 / halusinasi angka / JSON rusak) dengan pesan jelas + mekanisme *graceful fallback* template deterministik (`test_generate_summary.py`).
- [ ] *(Easy Win — Bawaan FastAPI)* Menyediakan dokumentasi **Swagger / OpenAPI (`/docs`)** yang lengkap dengan contoh payload dan dapat dicoba langsung secara online.
- [ ] *(Opsional / Di Luar Scope MVP Kecuali Diminta Advisor)* Model pendukung tambahan (misal sentimen), sistem RAG + vector DB, klasifikasi ≥4 intent + routing RAG, pengujian 10 pertanyaan out-of-context chatbot, integrasi WhatsApp Cloud API / Telegram.

---

## 4. Checklist Rubrik Data Science (`ds/` — Gabriel & Aristya)

### A. Main Quest (WAJIB)

- [x] Mengidentifikasi & menganalisis masalah UMKM serta peran data.
- [x] Merumuskan pertanyaan bisnis yang dapat dijawab melalui analisis data (Q1–Q5).
- [x] Melakukan seluruh tahapan pengolahan data (*data wrangling* 13k chat → 3.949 pesanan bersih & anonimisasi PII).
- [x] Mengolah & menganalisis data untuk menjawab pertanyaan bisnis beserta proses & hasilnya.
- [x] Menyajikan temuan & rekomendasi yang mudah dipahami.
- [x] Menyediakan data/hasil analisis dalam bentuk siap pakai bagi tim lain (`Dataset_Ground_Truth_Final.csv`, `kpi_referensi_fs.json`).
- [ ] Memeriksa ketepatan data & hasil analisis sebelum digunakan dalam solusi akhir (final cross-check bersama FS & AE).

### B. Side Quest / Nilai Tambah DS

- [x] Mengembangkan dasbor interaktif (Streamlit), menampilkan indikator bisnis + filter, mendukung pembaruan data, memprioritaskan data primer UMKM.
- [x] Menyepakati kebutuhan & format data dengan tim AE, melakukan pelabelan/feature engineering, menyusun kamus data, dan menyiapkan data untuk split bebas kebocoran.
- [x] Mengembangkan model forecasting pesanan harian, feature engineering, evaluasi pada data uji, dan membandingkan model beserta keterbatasannya.
- [ ] Mengintegrasikan dasbor ke aplikasi web bersama tim Full-Stack.
- [ ] Mengintegrasikan hasil prediksi (*forecast* harian) ke aplikasi web bersama tim Full-Stack (bisa sekaligus dikonsumsi oleh fitur Rekap Harian Generatif AE + Dashboard FS).

---

## 5. Checklist Rubrik Full-Stack Web (`fs/` — Samuel & Jelita)

### A. Main Quest (WAJIB)

- [ ] Menyelesaikan 1 masalah UMKM jelas untuk pengguna spesifik (admin/pemilik Kantin Baiiq MBR).
- [ ] Memiliki minimal 2 fitur utama (kelola menu & kuota harian, tempel chat WA + validasi HITL hasil AI, dashboard rekap dapur).
- [ ] Memberikan hasil sesuai aksi/input pengguna.
- [ ] Memberi tanda jelas saat aksi berhasil, gagal, atau sedang diproses (*loading/toast/error state*).
- [ ] Mudah digunakan pelaku UMKM dengan panduan jelas.
- [ ] Dapat diakses publik secara online melalui browser, termasuk di ponsel (*responsive mobile web*).

### B. Side Quest / Nilai Tambah FS (Catat Progres Berjalan)

- [ ] Arsitektur decoupled FE & BE (Vite/React + Express `/api/v1/...` + CSS framework modern + Axios) — *Catatan: Backend Express + PostgreSQL + JWT + CRUD + Docker sudah mulai terbangun*.
- [ ] Integrasi & Data: persistensi PostgreSQL, layanan Gen AI diakses lewat Backend (bukan langsung dari Frontend), hasil DS (dasbor/prediksi/KPI) tampil di web, riwayat hasil AI tersimpan di DB, validasi skema (Joi/Zod), dan penanganan kegagalan layanan AI/DS dengan pesan jelas.
- [ ] Pengalaman Pengguna: mockup sebelum pengembangan, antarmuka responsif dengan keputusan desain jelas.
- [x] Kolaborasi & Distribusi: dikelola dengan Git/GitHub, kontrak API disepakati bersama AE & DS.
- [x] Deployment aplikasi ke layanan gratis (*free tier* seperti Netlify/Vercel/Cloudflare Pages + Render/Neon). *(18 Des 2026: AWS EC2 + DuckDNS, `https://kantin-baiiq.duckdns.org`.)*

---

## 6. Catatan Mentoring Advisor (11 Des 2026) & Hal yang Perlu Disinkronkan Antar Tim

### Daftar Pertanyaan Mentoring untuk Advisor (Bernadetta Sri Endah Dwi P — Gen AI)

1. Model utama kami **Stacked CRF** yang dilatih sendiri, dengan **IndoBERT** hasil *fine-tuning* sebagai pembanding. Apakah *fine-tuning* IndoBERT dihitung "membangun model sendiri"? Apakah CRF sebagai model utama sudah memenuhi syarat?
2. Test set kami kecil (71 baris, hanya 3 *hard negative*), dan ada pesan yang butuh konteks dari pesan sebelumnya. Apakah cukup dilaporkan sebagai keterbatasan, dengan pesan seperti itu ditandai "perlu dicek admin"?
3. Apakah model prediksi permintaan (*forecast*) dari tim DS perlu masuk ke aplikasi atau cukup sebagai deliverable DS?
4. *(Usulan tambahan untuk Advisor Gen AI)* Untuk memenuhi syarat fitur **Generatif AI** (API proprietary seperti Gemini/OpenAI), kami berencana membuat fitur **Rekap Harian Dapur & Pemilik** (merangkum total porsi, sisa kuota, catatan khusus, dan prediksi pesanan besok dari tim DS) dengan prompt terstruktur dan *fallback* jika kuota API habis. Apakah skema ini sudah memenuhi kriteria Main Quest & cukup berdampak untuk UMKM?

### Catatan & Action Items Hasil Mentoring

- **Tanggal & Waktu Sesi**: **11 Desember 2026** (kehadiran lengkap **6/6** anggota bersama Advisor **Bernadetta Sri Endah Dwi P / Kak Tita**).
- **Ringkasan Jawaban & Arahan Advisor**:
  1. **Validasi Model Utama & Pembanding**: *Fine-tuning* IndoBERT tetap dihitung "membangun model sendiri" dan pemilihan `Stacked CRF` sebagai model produksi utama disetujui/sah secara rubrik (karena ada perbandingan adil dengan metrik sama dan justifikasi teknis/*resource*).
  2. **Keterbatasan Test Set & HITL**: Alur menandai pesan ambigu/lintas *bubble* dengan `needs_review` untuk dicek admin UMKM sudah tepat. Saran opsional (jika waktu cukup): tambah beberapa sampel *hard negative* dari data asli WA untuk uji ketahanan.
  3. **Dataset Asli vs Sintetis (DS)**: Advisor sepakat tetap gunakan data asli WA (jangan pakai data sintetis agar konteks bahasa tidak melenceng). 350 data berlabel asli dinilai cukup untuk `Stacked CRF`; jika perlu peningkatan akurasi di masa depan, tambah pelabelan dari data asli.
  4. **Integrasi Forecast DS**: Karena timeline mepet, model prediksi permintaan tim DS tidak wajib diintegrasikan ke aplikasi web — cukup menjadi deliverable analisis tren DS di laporan akhir (namun tetap menjadi nilai tambah jika ikut ditampilkan/diringkas).
  5. **Persetujuan Fitur Generatif AI (Main Quest AE)**: Rencana fitur *Rekap Harian Dapur & Pemilik* (summary total porsi, sisa kuota, dan catatan khusus pelanggan) menggunakan API proprietary (Gemini / OpenAI) dengan prompt terstruktur dan mekanisme *fallback* saat kuota habis **disetujui** untuk langsung dieksekusi tim AE. Fitur ekstraksi pesanan utama tetap murni memakai model latih sendiri (CRF) tanpa bergantung pada LLM agar sesuai ketentuan *Main Quest*.
  6. **Status Integrasi & Follow-up**: FS melaporkan uji integrasi awal FE + BE + FastAPI sudah dicoba dan berjalan; fokus lanjut penyempurnaan FE, *smoke test* BE, fitur Generatif AI, dan *deployment* online. Kak Tita membuka *follow-up* via email/Meet jika diperlukan tanpa booking ulang.
- **Action Items Segera**:
  - [ ] Gabriel mengisi Formulir Feedback di Platform Mentoring Dicoding.
  - [ ] Tim menyalin ringkasan hasil mentoring ke kolom *Notes & Action Items* pada Google Sheet worksheet tim.
  - [x] Tim AE segera membangun endpoint Generatif AI (`POST /api/v1/generate-summary`) & melakukan *deployment* FastAPI secara online.

### Catatan Teknis & Sinkronisasi Pra-Deploy

- [ ] **Konfirmasi kontrak input tim FS**: Pastikan apakah payload input chat WA dari Backend Express menyertakan nama pengirim (`AKUN_STAF`) dan daftar `daily_active_menu`.
- [ ] **Sinkronisasi versi `scikit-learn`**: Selaraskan versi `scikit-learn` pada `model1_crf.joblib` (dan `stacked_crf_v1`) dengan environment produksi agar tidak muncul `InconsistentVersionWarning` di server.
- [ ] **Sinkronisasi Google Sheet Worksheet Tim**: Perbarui status checkbox `TRUE/FALSE` pada Google Sheet worksheet tim agar selalu konsisten dengan `CHECKLIST_CAPSTONE.md`.
