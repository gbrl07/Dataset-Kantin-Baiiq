# Knowledge Base — Capstone Asah 2026 · Tim A26-CS265 · AI Order Parser Kantin Baiiq MBR

> **Untuk apa dokumen ini.** Rangkuman lengkap satu sesi kerja (3–6 Des 2026) antara Fatiyya
> (AI Engineer) dan Claude tentang pengerjaan AI Order Parser. Unggah dokumen ini sebagai
> *knowledge* di sesi chat baru agar asisten langsung memahami konteks, keputusan, file, angka, dan
> langkah berikutnya tanpa perlu dijelaskan ulang.
>
> **Status per Minggu, 6 Des 2026 dini hari.** Semua angka di bawah sudah diverifikasi langsung ke file
> di repo. Label keyakinan: **[Pasti]** terverifikasi data/dokumen · **[Kemungkinan Besar]** analisis
> yang kuat tetapi belum diuji · **[Menebak]** perkiraan, perlu dikonfirmasi.

---

## 0. Instruksi untuk asisten di sesi baru

1. Anggap dokumen ini sebagai sumber konteks utama. Bila ada file repo yang lebih baru, **file repo
   menang** — cek ulang angka sebelum mengutipnya.
2. Patuhi aturan Main Quest Gen AI (§2.3). Jangan pernah menyarankan LLM API sebagai parser utama.
3. Patuhi keputusan di §6 kecuali pengguna secara eksplisit mengubahnya dengan alasan.
4. **Test set (71 baris) dikunci.** Jangan menjalankan evaluasi di test kecuali untuk tabel
   perbandingan final.
5. **Jangan baca/kirim `chat_mentah.txt` dan `dataset_wa.csv`** kecuali benar-benar perlu (berisi PII).
6. Gaya yang dipakai pada sesi asal (opsional untuk rekan): tutor objektif, langsung ke inti, tanpa
   basa-basi, koreksi kesalahan di awal (apa yang salah → konsep yang benar → dampaknya), beri label
   keyakinan, menuntun langkah demi langkah dan menjelaskan *kenapa*. Bahasa Indonesia.

---

## 1. Ringkasan eksekutif

- **[Pasti]** Tim AI tertinggal ±1 minggu dari Project Plan: Minggu 2 (26 Nov–3 Des) seharusnya
  pelatihan model, Minggu 3 (4–11 Des) integrasi. Per 6 Des, model AI parser **belum dilatih**.
- Yang sudah selesai di sisi AI (dibuat di sesi ini):
  1. Konversi ground truth tim DS ke format NER/BIO (5 entitas), 914/918 menu berhasil di-*align*.
  2. Split data 80/20 terstratifikasi + 5-fold di dev, bebas kebocoran.
  3. Evaluator bersama (`evaluasi.py`) dengan metrik utama **ITEM_F1 (menu + porsi)**.
  4. Baseline rule-based tim DS dinilai: **ITEM_F1 = 0,774** (mode adil) → angka yang harus dikalahkan.
- Rekan AI lain (Naufal, dibantu asisten AI-nya) mengerjakan modelling versi sendiri secara paralel
  (lihat §9). Fatiyya membangun versinya sendiri untuk belajar, **tidak berpacu** dengannya.
- **Langkah berikutnya:** Model 1 = TF-IDF + LogReg (deteksi pesanan) + **CRF** (ekstraksi span),
  divalidasi 5-fold dengan `evaluasi.py` (§10).
- **Tenggat terdekat:** Laporan Kemajuan individu & logbook Checkpoint 2 — **6 Des 23.59**.

---

## 2. Program & aturan Capstone Asah 2026

### 2.1 Tanggal (patokan: dokumen *Capstone Briefing*)
| Kegiatan | Tanggal |
|---|---|
| Email ke advisor | 23 Nov |
| Laporan Kemajuan individu | 4–6 Des |
| Logbook Checkpoint 2 | 6 Des |
| Batas sesi mentoring advisor | 13 Des |
| **Project Brief + final deliverables** | **20 Des** |
| 360 Feedback & Checkpoint 3 | 20–22 Des |
| Demo ke UMKM | 24–31 Des |

Catatan: Playbook mencantumkan beberapa tanggal berbeda (CP3 21 Des, 360 Feedback 18–21 Des, email
advisor 20 Nov). Tim memutuskan **mengikuti Capstone Briefing**.

### 2.2 Penilaian tim
- Project Plan 35% · Video 20% · **Project Brief 45%**.
- Di dalam Project Brief, **Pemenuhan Main Quest / indikator teknis berbobot 40%**.
- Repo GitHub wajib **private**. Model diunggah ke Google Drive dengan akses untuk
  `capstone@student.devacademy.id`.

### 2.3 Main Quest Gen AI (Playbook) — aturan keras
- Parser utama harus **model yang dibangun/dilatih sendiri oleh tim**.
- **DILARANG** sebagai model AI utama: memanggil ChatGPT/Gemini API (atau LLM API lain) sebagai
  pengganti model sendiri; memakai model siap pakai dari TF Hub dsb.; AutoML; fork repo AI orang lain.
- **WAJIB:** preprocessing data; **membandingkan ≥ 2 model/konfigurasi dengan metrik yang sama**,
  disajikan dalam tabel + alasan pemilihan di README; satu **fitur generatif AI tambahan** via API
  proprietary yang dipanggil **lewat backend**; model di-*serve* via **FastAPI/Flask** yang diakses
  backend (Express).
- **[Menebak]** Fine-tune IndoBERT kemungkinan dianggap "membangun model sendiri", tetapi abu-abu →
  **konfirmasi ke advisor sebelum 13 Des**. CRF dari nol = opsi paling aman.
- Side quest relevan: klasifikasi intent ≥ 4 kelas (bisa memakai 8 kategori pesan tim DS).

---

## 3. Proyek

### 3.1 UMKM & masalah
- **Kantin Baiiq MBR**, katering rumahan harian (Bogor). Pesanan masuk lewat **grup WhatsApp** dalam
  bahasa informal (Indonesia + sedikit Sunda), penuh singkatan/typo, format bebas, pesanan titipan staf
  untuk orang lain (tag nama `👆`), catatan pengiriman/pembayaran bercampur dengan menu.
- Admin saat ini menyalin pesanan manual → rawan salah porsi dan kuota.

### 3.2 Produk (mobile web)
Admin menempel teks chat WA → **AI Order Parser** mengekstrak pesanan terstruktur → admin
memvalidasi → kuota menu berkurang → **dashboard dapur**. Fitur pendukung: manajemen menu harian &
kuota. Fitur tambahan di Project Plan: dashboard tren penjualan (DS), rekap tagihan.
Di luar lingkup: penentuan jumlah masakan otomatis.

### 3.3 Tim A26-CS265
| Peran | Anggota |
|---|---|
| Data Science | Gabriel, Aristya |
| AI Engineer (Gen AI) | Naufal, **Fatiyya Ilmi Zahra** |
| Full-Stack | Jelita, Samuel |

### 3.4 Masalah di Project Plan yang sudah diidentifikasi
- **[Kemungkinan Besar]** Dokumen use case menyebut "pelatihan prompt parser" dan Project Plan menulis
  "model atau konfigurasi AI" → kalau parser utama = prompt LLM, **melanggar Main Quest**. Sudah
  diputuskan: parser utama = model sendiri (NER), LLM hanya fitur generatif tambahan.
- **[Pasti]** Indikator keberhasilan tidak konsisten: use case "≥ 85%" vs Project Plan "akurat" tanpa
  metrik. Sekarang didefinisikan: **ITEM_F1 (menu+porsi)** di test set berlabel manual.
- **[Kemungkinan Besar]** Rencana awal memakai data sintetis LLM. Bila data uji juga sintetis, skor
  tidak mengukur kemampuan membaca chat asli. Sekarang: test = **chat asli berlabel manual**.
- **[Pasti]** Minggu 4 di Project Plan memuat fitur baru (visualisasi tren DS) padahal Briefing meminta
  Minggu 4 untuk pengujian & dokumentasi.

---

## 4. Data & pekerjaan tim DS (sudah selesai)

Repo (folder lokal Fatiyya: `Capstone_KantinBaiiq - Copy`). Pipeline DS:

| Notebook | Isi |
|---|---|
| `preprocessing_data.ipynb` | Parsing ekspor chat WA (Jul 2025–Nov 2026) → **13.736 pesan**; buang pesan sistem, gabung pesan multi-baris, anonimkan nomor HP → `Pelanggan_N` |
| `cleaning_dan_kategorisasi.ipynb` | Anonimisasi lanjut; klasifikasi rule-based ke **8 kategori** (mis. `Pesanan_Pelanggan`, `Pesanan_Titipan_Staf`, `Katalog_Menu_Harian`, `Basa_Basi_atau_Tanya`), audit 98,7%; gabung titipan staf dengan tag `👆` → `Dataset_Pesanan_Bersih_Full.csv` (**3.949 pesan, tanpa label**) |
| `2b_prelabeling_ground_truth.ipynb` | Sampel 350 → pre-label otomatis dengan `pre_label_baris()` (regex + kamus normalisasi menu) → **diaudit manual 350 baris** → `Dataset_Ground_Truth_Final.csv` |
| `3_exploratory_data_analysis.ipynb` | EDA 5 pertanyaan bisnis |
| `README.md` | Dokumentasi DS + **kontrak JSON parser** (§5.1) + aturan kasus khusus |

### 4.1 Ground truth (`Dataset_Ground_Truth_Final.csv`) — [Pasti]
- 350 baris: **283 pesanan valid**, **67 non-pesanan** (50 basa-basi + **17 hard negative**: pesan
  mirip pesanan padahal bukan, mis. "Jd 3? Apa jadi 2 bu?", "Jm 12.30 di siiha").
- Kolom target: `Target_Nama_Pemesan`, `Target_Menu`, `Target_Jumlah_Porsi`, `Target_Catatan_Khusus`
  (multi-item dipisah `|`), plus `Kategori_Pesan`, `Tingkat_Kesulitan_Teks` (Mudah 13 / Sedang 80 /
  Sulit 190 pada pesanan valid).
- 918 item, 274 menu unik, **142 menu singleton** (muncul sekali) → masalah **open-vocabulary** →
  harus ekstraksi span (NER), bukan klasifikasi kelas menu.
- 64 pesanan titipan dengan **11** nama unik (README DS menulis 12 — README yang keliru).
- 349 teks unik; duplikat persis di baris Excel **136 & 254**.
- **297 dari 349 teks unik GT juga ada di `Dataset_Pesanan_Bersih_Full.csv`** → risiko kebocoran bila
  dataset Full dipakai untuk latih (silver/semi-supervised). Wajib buang teks test dulu.
- Label menu **sudah dinormalisasi** (`telor` → `Telur`, `ayam penyet` → `Ayam Penyet Cabe Ijo`);
  hanya 767/918 (83,6%) nama menu muncul persis di teks → butuh *fuzzy alignment*.

**Perbaikan label 5 Des (sudah diterapkan di CSV):**
- Baris 123 & 283: `Ayam bakar pedas (dada 2)` porsi 1 → **2**, catatan `pedas, dada` (konsisten
  dengan baris 87: angka dalam kurung = porsi).
- Baris 5: catatan item terakhir → `diambil jam 11.30`.

**Masalah label yang masih ada (dicatat untuk error analysis):**
- Baris 142, 163, 214: porsi dijumlahkan anotator (`dada 1 paha 1` → 2). Di level token kedua angka
  ditag QTY; backend menjumlahkan.
- Baris 6, 242, 284 dst.: catatan parafrase (teks `uang ny d Tf`, label `uangnya ditransfer`).
- Baris 10, 322: butuh konteks pesan sebelumnya → tidak bisa diselesaikan single-turn → `needs_review`.

### 4.2 Hasil EDA (tim DS)
- Q1 jam ramai 08.00–09.59 (61% pesanan); saat Ramadan bergeser ke sore.
- Q2 Top 20 pelanggan = 63% pesanan.
- Q3 rata-rata 3,2 jenis menu & 6,4 porsi per pesanan.
- Q4 retensi bulanan 72–88%.
- Q5 *market basket* menu.
- **[Kemungkinan Besar]** Q3 & Q5 dihitung dari sampel 283 GT yang sengaja memperbanyak titipan →
  belum tentu mewakili 3.949 pesanan. Tulis sebagai keterbatasan.

### 4.3 Data pribadi
`chat_mentah.txt` dan `dataset_wa.csv` berisi PII; alamat blok & nama titipan masih ada di dataset
"aman". Keduanya di `.gitignore`. **[Belum dicek]** apakah `chat_mentah.txt` pernah ter-commit
sebelum `.gitignore` dibuat → cek `git log --all -- chat_mentah.txt`.

### 4.4 Kontrak JSON keluaran parser (README DS §5.1)
```json
{
  "is_order": true,
  "nama_pemesan": "Bu Lita",
  "items": [{"nama_menu": "Opor Ayam", "jumlah_porsi": 5, "catatan_item": "paha"}],
  "catatan_transaksi": "diambil sore",
  "needs_review": false,
  "alasan_review": null
}
```
`needs_review = true` untuk: nominal rupiah (`10k`, `20 rb`), pesanan bersyarat (`jika masih ada`),
anafora tanpa menu ("yg no 9"), pesan staf tanpa tag nama, butuh konteks pesan sebelumnya.

---

## 5. Kronologi sesi (ringkas)

1. **3 Des** — Membaca Playbook, Briefing, Project Plan, template use case UMKM, worksheet (2 file
   worksheet identik). Mengidentifikasi risiko Main Quest, metrik kabur, data uji sintetis, jadwal
   Minggu 4, perbedaan tanggal antar-dokumen.
2. **5 Des siang** — Membaca folder DS; meringkas pekerjaan DS; menemukan masalah label & kebocoran;
   menyusun rencana 6 tahap AI.
3. **Pelajaran 1** — Notebook konversi GT → BIO (awalnya split 70/15/15).
4. **Saran teman (screenshot)** — Arsitektur 2 model: (1) TF-IDF+LogReg + CRF + post-processing,
   (2) IndoBERT two-stage + post-processing sama. Dievaluasi: struktur benar; CRF lebih cocok dari
   BiLSTM-CRF untuk data kecil; klaim angka performa belum terukur; label `LOGISTIC/BUYER` belum ada.
5. **Laporan teknis teman (`laporan_analisis_teknis.md`)** — Diverifikasi ke data (akurat). Diterima:
   80/20 + 5-fold, pencocokan Hungarian, evaluasi di level JSON. Ditolak: Opsi 2B (Qwen/IndoBART LLM
   fine-tune sebagai parser). Dikritik: lingkup terlalu besar, tidak ada metrik utama tunggal.
6. **Fatiyya memutuskan** membangun versi sendiri, split 80/20.
7. **Pelajaran 2** — Notebook 4 versi baru (80/20 + 5 fold + label LOGISTIC), `evaluasi.py`,
   notebook 5 (baseline). `CLAUDE.md` ditulis untuk Claude Code di VS Code.
8. **5 Des malam (via Claude Code)** — Label baris 5/123/283 diperbaiki; converter diperbaiki
   (`jm→jam`, catatan boleh diakhiri angka); notebook 4 & 5 dijalankan ulang → angka di §8.

---

## 6. Keputusan teknis (beserta alasannya)

| # | Keputusan | Alasan |
|---|---|---|
| D1 | Parser utama = model NER yang dilatih sendiri; LLM API hanya untuk fitur generatif tambahan | Main Quest melarang LLM API sebagai pengganti model; NER tidak bisa berhalusinasi menu karena hanya menandai token yang ada di teks |
| D2 | **Split 80/20** (dev 279 / test 71), stratifikasi 5 kelompok, group-aware, `random_state=42`; dev dibagi **5 fold** | Data kecil → satu set validasi 53 baris terlalu berisik; rata-rata 5 fold lebih stabil; test lebih besar |
| D3 | **Test dikunci**, dibuka sekali untuk tabel final | Mencegah *overfitting* ke test lewat tuning |
| D4 | **5 entitas BIO**: `MENU`, `QTY`, `NOTE`, `LOGISTIC`, `NAME` | `NOTE` vs `LOGISTIC` dipisah agar langsung cocok ke `catatan_item` vs `catatan_transaksi` |
| D5 | **Evaluasi di level JSON** vs CSV GT lewat `evaluasi.py` | Test tidak butuh label BIO; error aligner tidak mencemari skor; semua model dinilai dengan penggaris yang sama |
| D6 | **Metrik utama: ITEM_F1 (menu+porsi)** — item benar hanya jika menu cocok **dan** porsi tepat | Porsi salah = kuota dapur salah; F1 (bukan akurasi) karena jumlah item prediksi ≠ gold |
| D7 | Pencocokan item 1-ke-1 **Hungarian**; menu cocok jika `token_sort_ratio ≥ 85` setelah `norm_menu` (kamus DS) | Menangani menu duplikat dalam 1 pesanan (baris 59); `set()` salah hitung |
| D8 | **`Kategori_Pesan` dilarang jadi fitur model** | Bocor: 50 negatif GT dipilih berdasarkan kolom ini; tidak tersedia di aplikasi (admin hanya menempel teks) |
| D9 | **Model 1:** TF-IDF (word 1–2 + char 3–5) + LogisticRegression `class_weight='balanced'` → **CRF** (`sklearn-crfsuite`) → post-processing | CRF berbasis fitur stabil di data kecil (244 latih), cepat, aman dari sisi aturan |
| D10 | **Model 2:** IndoBERT (`indobenchmark/indobert-base-p1`) sequence classifier + token classifier, **post-processing identik** | Perbandingan *apples-to-apples*: selisih skor murni dari model |
| D11 | Opsi LLM open-weight (Qwen LoRA / IndoBART) sebagai parser **ditolak** | Paling dekat larangan Main Quest; risiko halusinasi; butuh GPU |
| D12 | Tanggal mengikuti Capstone Briefing | Keputusan pengguna |

---

## 7. Pipeline AI yang sudah dibuat

| File | Fungsi |
|---|---|
| `4_konversi_ner_dan_split.ipynb` | GT → BIO + split 80/20 + 5 fold |
| `evaluasi.py` | Evaluator bersama |
| `5_baseline_dan_evaluator.ipynb` | Baseline regex DS dinilai dengan evaluator |
| `data_ner/split.csv` | **Sumber tunggal** `baris_excel → split (dev/test) → fold (0–4) → strata` |
| `data_ner/dev.jsonl`, `data_ner/test.jsonl` | `{baris_excel, fold, tokens, tags, is_order, kategori, kesulitan, teks}` |
| `data_ner/cek_manual.csv` | 17 baris yang gagal di-*align* otomatis |
| `hasil_eksperimen/tabel_perbandingan.csv` | Tabel skor; tambah 1 baris per model baru |
| `hasil_eksperimen/error_baseline_dev.csv` | Detail per baris untuk error analysis |
| `CLAUDE.md` | Konteks untuk Claude Code (VS Code) — diperbarui 5 Des malam |
| `data_ner/train.jsonl`, `val.jsonl` | **Sisa versi lama 70/15/15 — abaikan/hapus** |

### 7.1 Algoritma konversi BIO (notebook 4)
1. **Tokenisasi** regex `[^\W\d_]+²|\d+|[^\W\d_]+(?:[-'][^\W\d_]+)*|[^\w\s]` + nomor baris per token.
2. **Normalisasi token** (kamus ringkas: `aym→ayam`, `grg→goreng`, `telor→telur`, `sambel→sambal`,
   `bala/ote→bakwan udang`, `jm→jam`, dst.) + kata ulang (`bala-bala`, `bala²` → `bala`).
3. **Cari span menu**: semua jendela token (panjang 1 s.d. panjang target + 2) dalam **satu baris**;
   skor = 0,5·`ratio` + 0,5·`token_set_ratio`; ambang 75; menu wajib diawali alfanumerik & diakhiri huruf.
4. **QTY**: angka bernilai sama dengan label di baris yang sama, terdekat ke menu; **nomor urut list**
   (`1.`, `2)` di awal baris) diabaikan; porsi 1 boleh implisit.
5. **Catatan**: dipecah per koma; dicari lintas baris (ambang 80; boleh diakhiri angka, mis. `jam 11.30`);
   label `LOGISTIC` bila cocok pola kata kunci (antar, titip, gantung, ambil, kirim, grab, transfer, tf,
   bayar, uang, alamat, rumah, satpam, jam/jm, dzuhur, sore, siang, sekarang, nanti, dll.), selain itu `NOTE`.
   Catatan identik untuk banyak item ditandai sekali.
6. **NAME**: hanya jika nama tertulis di teks (titipan `👆`/header `*Melina*`); ID `Pelanggan_N` tidak ditag.

**Hasil terkini [Pasti]:** menu ter-*align* **914/918 (99,6%)**; cek manual **17/350**;
distribusi tag: O 2203, B-MENU 914, I-MENU 1058, B-QTY 842, B-NOTE 136, I-NOTE 93, B-LOGISTIC 35,
I-LOGISTIC 107, B-NAME 62, I-NAME 47.
**[Kemungkinan Besar]** perubahan "catatan boleh diakhiri angka" (5 Des malam) menaikkan I-NOTE 76→93;
cek sekilas bahwa span NOTE tidak menelan angka porsi.

### 7.2 Split [Pasti]
| Strata | Dev | Test |
|---|---|---|
| non_basabasi | 40 | 10 |
| non_hardneg | 14 | 3 |
| order_Mudah | 10 | 3 |
| order_Sedang | 64 | 16 |
| order_Sulit | 151 | 39 |
| **Total** | **279** | **71** |
Fold 0–4 berisi 56/56/56/56/55 baris, strata merata. Split **tidak berubah** setelah perbaikan label.

### 7.3 `evaluasi.py` — API
- `norm_menu(teks)` — normalisasi kamus DS (regex) untuk label & prediksi.
- `jenis_catatan(teks)` → `"LOGISTIC"` / `"NOTE"` (pola sama dengan notebook 4).
- `gold_dari_baris(row)` → JSON emas dari 1 baris CSV (catatan logistik dipindah ke `catatan_transaksi`).
- `cocokkan_item(gold_items, pred_items)` → pasangan Hungarian dengan skor ≥ 85.
- `evaluasi(df_gt, prediksi)` → `(ringkasan_metrik, detail_per_baris)`.
  `df_gt` = baris CSV GT (index asli CSV dipertahankan: `baris_excel = index + 2`), `prediksi` = list
  JSON kontrak dengan urutan sama.
- Uji kewarasan: prediksi = gold → semua metrik 1,000 (sudah lolos).

---

## 8. Baseline (regex `pre_label_baris` tim DS) — angka yang harus dikalahkan

Dinilai di **dev 279 baris**, setelah perbaikan label 5 Des [Pasti]:

| Metrik | **Mode adil (hanya teks) — resmi** | Mode bocor (pakai `Kategori_Pesan`) |
|---|---|---|
| is_order precision / recall / F1 | 0,815 / 1,000 / **0,898** | 0,941 / 1,000 / 0,970 |
| Hard negative salah lolos | **14/14** | 14/14 |
| menu_f1 | 0,835 | 0,858 |
| **ITEM_F1 (menu+porsi)** | **0,774** | 0,796 |
| item precision / recall | 0,712 / 0,848 | 0,750 / 0,848 |
| Pesanan sempurna | 0,533 | 0,533 |
| Akurasi nama pemesan | 0,916 | 0,916 |

Mode adil: `Kategori_Pesan` diganti tebakan dari teks saja (`👆` → titipan, selain itu pesanan pelanggan).

**Pelajaran dari angka ini:**
- **[Pasti]** Baseline **diuntungkan**: label GT dibuat dari keluaran aturan ini lalu dikoreksi
  (bias jangkar), dan aturan ditulis sambil melihat data yang sama → 0,774 cenderung optimistis.
- **[Pasti]** Semua hard negative lolos (regex menganggap teks berangka = pesanan) → tugas classifier
  Tahap 1.
- **[Pasti]** Presisi item rendah: baris "terima kasih", "Mau diantarnya jam 1an", "Bu mau :" terbaca
  sebagai menu → tugas CRF (konteks kata).
- Per strata (pesanan valid): item_f1 Mudah ≈ 0,48 (hanya 10 pesanan, tidak stabil), Sedang ≈ 0,87,
  Sulit ≈ 0,81 (angka run 5 Des sore; bisa bergeser sedikit setelah perbaikan label).

---

## 9. Pekerjaan rekan (Naufal) — `laporan_analisis_teknis.md`

Laporan rencana dari asisten AI milik rekan, mencakup audit data, pemetaan kasus khusus ke kontrak
JSON, rekomendasi 2 model, strategi split, rencana implementasi 7 tahap, metrik 6 dimensi.
- **Akurat** (diverifikasi): 349 teks unik, 297 overlap, duplikat 136/254, 64 titipan/11 nama,
  baris 59/87/123/142.
- **Diadopsi:** 80/20 + 5-fold StratifiedGroupKFold; Hungarian matching; *evaluation adapter* JSON.
- **Ditolak/dikritik:** Opsi 2B (LLM fine-tune sebagai parser); klaim "kedua opsi memenuhi Main Quest
  100%"; angka latensi/ukuran (~120 MB, 40–90 ms) belum diukur [Menebak]; lingkup terlalu besar
  (ONNX INT8, parse-batch, context_messages, metode_antar) untuk tenggat; tidak ada satu metrik
  penentu; info perangkat (Ryzen, 6,2 GiB, tanpa GPU) adalah laptop rekan, tidak relevan untuk deploy.
- **Risiko koordinasi:** dua versi pipeline/split. Bila hasil kedua versi akan digabung atau
  dibandingkan di Project Brief, **sepakati satu `split.csv` dan satu evaluator**.

---

## 10. Rencana berikutnya (rinci)

Target internal: model terevaluasi ±9 Des, FastAPI jalan ±11 Des, Project Brief 20 Des.

### Tugas pengguna yang tertunda
- [x] Jalankan notebook 4 & 5 (sudah, termasuk run ulang setelah fix).
- [ ] Tinjau 17 baris `cek_manual.csv`: perbaiki tag manual / biarkan (butuh konteks) / laporkan ke DS.
- [ ] Tulis 3 pola kegagalan baseline dengan kata sendiri (bahan fitur CRF & README).
- [ ] Jawab: kenapa metrik utama F1, bukan akurasi?
- [ ] Laporan Kemajuan & logbook CP2 (**hari ini, 6 Des**).

### Pelajaran 3 — Model 1 (`6_model_crf.ipynb`)
- **Tahap 1 (is_order):** TF-IDF word 1–2 + char 3–5 (+ fitur sederhana: jumlah angka non-jam/
  non-nominal, ada `?`, panjang teks, ada kata menu dari kamus) → LogisticRegression
  `class_weight='balanced'`. Laporkan F1 & hard negative lolos per fold.
- **Tahap 2 (CRF, `sklearn-crfsuite`):** fitur per token — lowercase/normalized, `isdigit`, `istitle`,
  `isupper`, prefix/suffix 2–3, kata ±1/±2, awal/akhir baris, didahului nomor urut, di dalam kurung,
  simbol (`+ * 👆 ,`), ada di kamus menu, ada di pola catatan/logistik, satuan porsi (`pcs bks porsi
  bungkus`). Latih pada token dev fold latih; tuning `c1`, `c2` via fold.
- **Tahap 3 (post-processing → JSON):** satukan span MENU berurutan; pasangkan QTY terdekat di baris
  yang sama (default 1); NOTE → `catatan_item` item terdekat; LOGISTIC → `catatan_transaksi`;
  jumlahkan sub-porsi (`dada 1 paha 1`); `norm_menu`; nama = NAME span atau pengirim; aturan
  `needs_review`.
- **Validasi:** 5-fold di dev dengan `evaluasi.py`, laporkan **rata-rata ± std**; error analysis;
  simpan baris ke `tabel_perbandingan.csv`.

### Pelajaran 4 — Model 2 IndoBERT (`7_model_indobert.ipynb`)
Colab/Kaggle GPU; fold sama; post-processing sama; perhatikan alignment subword ↔ token (label hanya
di subword pertama). Bila 5 fold × 2 tahap terlalu lama: CV penuh untuk CRF, 1–2 fold untuk tuning
IndoBERT, lalu tetap diuji di test yang sama.

### Pelajaran 5 — Evaluasi final
Buka test **sekali** untuk Baseline, Model 1, Model 2 → tabel perbandingan + alasan pemilihan
(akurasi vs ukuran/latensi **yang diukur sendiri**). **[Kemungkinan Besar]** IndoBERT base ±440 MB
bisa gagal di free tier RAM 512 MB → siapkan CRF sebagai model yang di-*serve* bila perlu.

### Pelajaran 6 — Serving & fitur generatif
FastAPI `POST /api/v1/parse-order` (input: teks + pengirim opsional) + `GET /health` + Swagger;
sepakati kontrak dengan FS (Samuel/Jelita). Fitur generatif LLM via backend, mis. teks rekap
pesanan/tagihan untuk dikirim ke grup WA, atau parser cadangan hanya untuk kasus `needs_review`.

### Dokumentasi
README bagian AI: masalah, pengguna, sumber data, preprocessing, tabel perbandingan, alasan model
terpilih, keterbatasan (label parafrase, porsi dijumlah, konteks multi-pesan, sampel EDA). Unggah model
ke Google Drive (akses `capstone@student.devacademy.id`).

---

## 11. Pertanyaan terbuka & risiko

| Isu | Status / tindakan |
|---|---|
| Fine-tune IndoBERT = "model sendiri"? | Tanyakan advisor sebelum 13 Des |
| Input aplikasi: apakah nama pengirim ikut ditempel? | Sepakati dengan FS; menentukan `nama_pemesan` untuk pesanan langsung |
| Dua pipeline AI paralel (Fatiyya & Naufal) | Sepakati split/evaluator bersama bila hasil digabung |
| Batas RAM layanan deploy | Cek sebelum memilih model yang di-*serve* |
| `chat_mentah.txt` di riwayat git? | Cek `git log --all -- chat_mentah.txt` |
| Silver label dari 3.949 pesan | Opsional; buang teks test dulu (297 overlap) |

---

## 12. Glosarium singkat
- **NER / BIO** — Named Entity Recognition; tiap token diberi tag `B-X` (awal entitas X), `I-X`
  (lanjutan), `O` (bukan entitas).
- **Hard negative** — pesan yang mirip pesanan tetapi bukan pesanan.
- **Open-vocabulary** — menu baru/jarang tidak bisa dijadikan kelas tetap; harus diekstrak sebagai span.
- **Fuzzy alignment** — mencocokkan label ternormalisasi ke potongan teks asli memakai skor kemiripan.
- **Group-aware split** — teks identik tidak boleh terpecah di train dan test.
- **Leakage (kebocoran)** — informasi label/test bocor ke fitur/latih sehingga skor tampak lebih tinggi.
- **ITEM_F1** — F1 di level item; benar hanya jika nama menu cocok dan porsi tepat.
- **Hungarian matching** — penugasan 1-ke-1 optimal antara item gold dan prediksi.
- **CRF** — Conditional Random Fields; model pelabel urutan berbasis fitur yang mempelajari transisi tag.
