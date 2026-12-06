# CLAUDE.md — Capstone Asah 2026 · Tim A26-CS265 · AI Order Parser Kantin Baiiq MBR

Dokumen konteks untuk Claude Code. Dilanjutkan dari sesi Claude chat (5 Des 2026).
Pengguna: **Fatiyya Ilmi Zahra** — Next-Gen AI Engineer (Applied AI). Sedang **belajar** membangun
AI Order Parser secara mandiri, terpisah dari rekan (Naufal/AI) yang membuat versi sendiri.

## Konteks proyek
- UMKM: Kantin Baiiq MBR (katering harian, Bogor). Pesanan masuk lewat grup WhatsApp.
- Produk: mobile web untuk admin → tempel teks chat WA → AI mengekstrak pesanan → admin
  validasi → kuota menu berkurang → dashboard dapur.
- Tim: 2 DS (Gabriel, Aristya), 2 AI (Naufal, Fatiyya), 2 FS (Jelita, Samuel).
- Tenggat (ikuti Capstone Briefing): Laporan Kemajuan & logbook CP2 **6 Des**, mentoring advisor
  s.d. 13 Des, **Project Brief + final deliverables 20 Des**, 360 Feedback & CP3 20–22 Des,
  demo UMKM 24–31 Des. Target internal: model terevaluasi ±9 Des, FastAPI jalan ±11 Des.

## Aturan Main Quest Gen AI (Playbook) — WAJIB dipatuhi
- Parser utama harus **model yang dilatih sendiri**. DILARANG: memakai ChatGPT/Gemini API sebagai
  pengganti model, model siap pakai (TF Hub dsb.) sebagai model utama, AutoML, fork repo AI orang lain.
- Wajib: preprocessing, **bandingkan ≥2 model/konfigurasi dengan metrik yang sama** + tabel & alasan
  di README, fitur **generatif AI tambahan** via API proprietary (dipanggil lewat backend),
  serving via **FastAPI/Flask** yang diakses backend Express.
- [Menebak] Fine-tune IndoBERT kemungkinan dianggap "membangun model sendiri" tetapi abu-abu →
  konfirmasi ke advisor. CRF = opsi paling aman.

## Data (dari tim DS — lihat README.md untuk detail)
- `Dataset_Ground_Truth_Final.csv`: 350 baris berlabel (283 pesanan valid, 67 non-pesanan termasuk
  17 *hard negative*), 918 item, 274 menu unik, 142 singleton → wajib **open-vocabulary** (NER/span).
- `Dataset_Pesanan_Bersih_Full.csv`: 3.949 pesan tanpa label. **297 dari 349 teks unik GT ada di
  sini** → jika dipakai untuk latih (silver/semi-supervised), buang dulu teks yang ada di test.
- `chat_mentah.txt`, `dataset_wa.csv`: **PII — jangan dibaca kecuali perlu, jangan commit/share.**
- Label bermasalah (laporkan ke DS, catat di error analysis):
  - [DIPERBAIKI 5 Des] Baris 123 & 283 `Ayam bakar pedas (dada 2)` porsi 1 → 2, catatan `pedas, dada`
    (ikut aturan baris 87: angka dalam kurung = porsi, catatan = potongan tanpa angka).
  - [DIPERBAIKI 5 Des] Baris 5 catatan item terakhir → `diambil jam 11.30` (ikut gaya baris 6).
  - Baris 142, 163: porsi dijumlahkan anotator (`dada 1 paha 1` → 2).
  - Baris 10, 322: butuh konteks pesan sebelumnya (tak terselesaikan secara single-turn).
  - Label menu dinormalisasi (`ayam penyet` → `Ayam Penyet Cabe Ijo`), catatan kadang parafrase.
- README tim DS menyebut 12 nama titipan unik; data aktual 11.

## Keputusan yang sudah diambil
1. **Split 80/20** terstratifikasi (pesanan Mudah/Sedang/Sulit, basa-basi, hard negative),
   group-aware (teks identik di bagian sama), `random_state=42`. Dev 279 baris dibagi **5 fold**.
   **Test 71 baris DIKUNCI** — hanya dibuka sekali untuk tabel perbandingan final.
   Sumber tunggal: `data_ner/split.csv`. Semua model wajib memakai split ini.
2. **Label BIO 5 entitas**: `MENU`, `QTY`, `NOTE` (catatan masakan per item), `LOGISTIC`
   (antar/titip/bayar/waktu → `catatan_transaksi`), `NAME` (nama pemesan tertulis di teks).
3. **Evaluasi di level JSON** vs CSV ground truth lewat `evaluasi.py` (satu penggaris untuk semua
   model). Pencocokan item 1-ke-1 (Hungarian), menu cocok jika fuzzy `token_sort_ratio` ≥ 85
   setelah normalisasi kamus DS. **Metrik utama: ITEM_F1 (menu + porsi harus benar).**
4. **Kolom `Kategori_Pesan` DILARANG dipakai sebagai fitur model** — bocor terhadap label (50
   negatif GT dipilih berdasarkan kolom ini) dan tidak tersedia di aplikasi (admin hanya menempel teks).
5. Arsitektur yang dibandingkan:
   - **Model 1**: Tahap 1 TF-IDF (word 1–2 + char 3–5) + LogisticRegression `class_weight='balanced'`
     (is_order) → Tahap 2 **CRF** (`sklearn-crfsuite`) BIO tagging → Tahap 3 post-processing.
   - **Model 2**: IndoBERT (`indobenchmark/indobert-base-p1`) sequence classifier + token classifier,
     **post-processing identik** dengan Model 1. Latih di Colab/Kaggle GPU. Waspadai RAM free tier saat deploy.
   - Opsi LLM/Qwen/IndoBART fine-tune sebagai parser utama **ditolak** (risiko Main Quest & halusinasi).
6. Kontrak JSON keluaran: lihat README.md §5.1 (`is_order`, `nama_pemesan`, `items[]{nama_menu,
   jumlah_porsi, catatan_item}`, `catatan_transaksi`, `needs_review`, `alasan_review`).
   `needs_review=true` untuk nominal rupiah (`10k`, `20 rb`), pesanan bersyarat (`kalau masih ada`),
   anafora tanpa menu, pesan staf tanpa tag nama.

## File yang sudah dibuat (pipeline Applied AI)
| File | Fungsi |
|---|---|
| `4_konversi_ner_dan_split.ipynb` | GT → BIO via fuzzy alignment (914/918 menu cocok, 17 baris cek manual setelah fix 5 Des di `data_ner/cek_manual.csv`) + split 80/20 + 5 fold |
| `evaluasi.py` | `evaluasi(df_gt, prediksi)`, `gold_dari_baris`, `norm_menu`, `jenis_catatan` |
| `5_baseline_dan_evaluator.ipynb` | Baseline regex DS (`pre_label_baris`) dinilai dengan `evaluasi.py` |
| `data_ner/dev.jsonl`, `test.jsonl`, `split.csv` | Data BIO + peta split/fold |
| `6_model_crf.ipynb` | Model 1: fitur CRF, post-processing `ke_json` (dipakai ulang Model 2), 5-fold OOF, inspeksi bobot, error analysis |
| `hasil_eksperimen/tabel_perbandingan.csv` | Tabel skor semua model (tambahkan baris tiap model baru) |

(`data_ner/train.jsonl` & `val.jsonl` adalah sisa versi lama 70/15/15 — abaikan/hapus.)

## Angka baseline (dev, 279 baris) — harus dikalahkan (setelah perbaikan label 5 Des)
| Metrik | Mode adil (hanya teks) — **resmi** | Mode bocor (pakai Kategori_Pesan) |
|---|---|---|
| is_order F1 | 0.898 | 0.970 |
| hard negative lolos | 14/14 | 14/14 |
| **ITEM_F1 (menu+porsi)** | **0.774** | 0.796 |
| pesanan sempurna | 0.533 | 0.533 |
| nama pemesan acc | 0.916 | 0.916 |

Catatan: baseline diuntungkan karena label GT dibuat dari keluaran aturan ini lalu dikoreksi.
Kelemahan utama: semua hard negative lolos; presisi item 0.712, recall 0.848 (baris "terima kasih",
"mau diantar jam 1" ikut terbaca sebagai menu).

## Status & langkah berikutnya
- [x] Pelajaran 1: konversi BIO · [x] Pelajaran 2: split 80/20, evaluator, baseline
- [ ] Tugas pengguna yang belum dilaporkan: [x] jalankan notebook 4 & 5, jalankan ulang NB4 setelah fix converter, cek manual 17 baris,
      tulis 3 pola error baseline, jawab "kenapa F1 bukan akurasi?"
- [ ] **Pelajaran 3: Model 1** — `6_model_crf.ipynb` (dibuat 6 Des; CRF + post-processing + 5-fold sudah jalan)
      - Hasil dev 5-fold OOF (ITEM_F1, setelah fix pola error 2 & 3, 6 Des): batas atas dari tag emas 0.991 ·
        CRF fitur dasar 0.935 · **CRF fitur lengkap 0.970 (0.970 ± 0.012 per fold)** · CRF lengkap latih hanya
        pesanan 0.967. Hard negative lolos 2/14, non-pesanan lolos 8/54, pesanan sempurna 0.916 (baseline 0.533).
        Riwayat: 0.935 (awal) → 0.941 (fix harga & arah QTY) → 0.970 (fix pola 2 & 3).
      - Fix pola 2 & 3 (6 Des): fitur `nomor_urut`, `nempel_huruf`, `awal_isi_baris`; kamus ditambah kata dari
        error dev (→ skor dev agak optimistis); post-processing `pecah_menu` (tidak lintas baris, pecah di sama/dan,
        buang kata pengisi, rapikan `+`), abaikan nomor daftar & angka kata ulang, angka setelah kata potongan =
        sub-porsi. Regresi: baris 173 `Cap cay (1)` terlewat, baris 73 tidak terdeteksi pesanan.
        Tokenizer NB4 sengaja TIDAK diubah: `ijo2` (baris 237) = porsi 2, bukan kata ulang.
      - Fix post-processing 6 Des: QTY → menu terakhir SEBELUM angka di baris sama; angka diikuti k/rb/ribu = harga
        (bukan porsi); sub-porsi dijumlahkan hanya bila catatan menyebut potongan; needs_review untuk nominal
        rupiah & pesanan bersyarat.
      - [x] Tahap 2 CRF (fitur: kata ±2, bentuk, angka, dalam kurung, awal/akhir baris, kamus menu/catatan/logistik
        dari regex DS, satuan, simbol `👆 * +`). [x] Tahap 3 post-processing dasar (QTY ke menu terdekat sebaris,
        jumlahkan sub-porsi di NOTE, porsi default 1, NAME atau Pengirim_Bersih).
      - [ ] Tahap 1 classifier is_order (TF-IDF + LogReg) → non-pesanan lolos masih 10/54.
      - [ ] Tuning c1/c2; needs_review lanjutan (anafora tanpa menu, pesan staf tanpa tag nama); rapikan paket `+`;
        simpan model final untuk FastAPI.
      - [ ] Pengguna: jalankan NB6, tulis 3 pola error CRF.
- [ ] Pelajaran 4: Model 2 IndoBERT (fold sama, post-processing sama).
- [ ] Pelajaran 5: evaluasi final di test (sekali) → tabel perbandingan + alasan pemilihan di README.
- [ ] Pelajaran 6: FastAPI `POST /api/v1/parse-order` + `GET /health` + Swagger; kontrak disepakati
      dengan FS (Samuel/Jelita). Fitur generatif LLM via backend (mis. teks rekap/tagihan untuk grup WA).
- [ ] Dokumentasi README bagian AI; model diunggah ke Google Drive dengan akses
      capstone@student.devacademy.id.

## Dependensi
`pip install pandas numpy scikit-learn scipy rapidfuzz sklearn-crfsuite` (+ `transformers torch seqeval` untuk IndoBERT).
