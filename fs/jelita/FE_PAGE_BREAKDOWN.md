# Breakdown Halaman Frontend — Kantin Baiiq MBR (A26-CS265)

Dokumen kerja FE (Jelita). Dasar: mockup raw, `ERD_AND_API_CONTRACT.md`, `fs/ROADMAP_FS.md`, `ae/production/` (FastAPI parser), `ds/aris/` (KPI, forecasting, Streamlit).
Status: draf untuk didiskusikan dengan BE, AE, DS. Tanda **[BE?]** = butuh konfirmasi atau perubahan dari BE.

---

## 1. Ringkasan: 10 halaman + 1 komponen bersama

| # | Halaman | Rute | Prioritas | Mockup |
|---|---|---|---|---|
| 1 | Landing | `/` | P2 | Ada |
| 2 | Login | `/login` | P2 | Belum |
| 3 | Daftar | `/register` | P2 | Belum |
| 4 | Beranda (Dashboard) | `/beranda` | P1 | Ada |
| 5 | Katalog Menu | `/menu` | P1 | Ada (sebagian) |
| 6 | Input Menu Harian | `/menu/input` | P1 | Ada (perlu diubah) |
| 7 | Pesanan (tab Baru / Perlu Dicek / Semua) | `/pesanan` | P1 | Ada (sebagian) |
| 8 | Review Pesanan (form bersama) | `/pesanan/baru/review`, `/pesanan/:id/review` | P1 | Ada |
| 9 | Detail Pesanan | `/pesanan/:id` | P1 | Ada |
| 10 | Rekap Dapur & Pesanan | `/rekap` | P1 | Ada |
| 11 | Analitik (mingguan, bulanan) | `/analitik` | P3 | Ada (kotak kosong) |

P1 = wajib, dikerjakan dulu (alur utama target 11 Des). P2 = auth, dipasang setelah alur utama jalan. P3 = tambahan di project plan.

Navigasi utama: **bottom tab bar** 4 tab: Beranda, Pesanan (badge jumlah "Perlu Dicek"), Rekap, Analitik. Katalog Menu dibuka dari Beranda. Profil dan Logout ada di ikon hamburger.

---

## 2. Detail per halaman

### 1. Landing `/`
- **Konten:** judul "Selamat Datang di Kantin Baiiq", ilustrasi atau logo, tombol **Masuk**, teks link "atau daftar akun".
- **Data:** statis. Kalau token valid, langsung redirect ke `/beranda`.
- **Tim lain:** tidak ada.

### 2. Login `/login`
- **Konten:** input email atau username, input password (toggle lihat), tombol Masuk, link ke Daftar.
- **State:** loading tombol, error "akun atau password salah", error jaringan.
- **BE:** `POST /auth/login` mengembalikan JWT. **[BE?]** belum ada di kontrak. Perlu tabel `users`.
- **FE:** simpan token, pasang header `Authorization: Bearer ...` di semua request, redirect ke login saat `401`.

### 3. Daftar `/register`
- **Konten:** nama, email atau username, password, konfirmasi password, **kode undangan** (usulan), tombol Daftar.
- **BE:** `POST /auth/register`. **[BE?]** putuskan: signup terbuka atau pakai kode undangan atau disetujui owner. Aplikasi ini internal, jadi signup terbuka berisiko membuka data kantin ke siapa saja.

### 4. Beranda `/beranda`
- **Konten (urut dari atas):**
  1. Header: nama kantin, tanggal hari ini, **chip status operasional** (Buka / Libur / PO). Chip bisa diketuk untuk mengubah.
  2. **Carousel katalog menu hari ini**: kartu menu berisi nama, sisa/kuota awal, progress bar stok. Kartu stok < 20% berwarna peringatan. Tombol `+` menuju halaman Input Menu.
  3. **Kartu "Perlu Dicek"**: jumlah pesanan antrean, ketuk untuk ke tab Perlu Dicek. Ini tambahan, karena fitur utama alurnya.
  4. **Total pendapatan**: dua kartu, Minggu ini dan Bulan ini.
  5. **Menu favorit** top 3 dengan nomor urut.
- **State:** kosong ("Belum ada menu hari ini, tambahkan sekarang"), loading skeleton, error.
- **Status default:** kalau tidak ada baris `daily_operational` untuk hari itu, anggap `BUKA_REGULER` (aturan di `init.sql`). Tanggal selalu WIB.
- **BE:** `GET /menus?tanggal=` (sudah ada). `GET /dashboard/summary` (sudah ada). Pendapatan dan menu favorit **tidak ada endpoint** **[BE?]**. Untuk MVP, FE menghitung dari `GET /orders` (butuh `harga_satuan` di item).
- **Catatan:** `harga` di ERD boleh `NULL`. Kalau kosong, tampilkan "-", jangan Rp 0.
- **DS:** tidak ada data live. Jangan campur dengan `kpi_referensi_fs.json` (itu data historis).

### 5. Katalog Menu `/menu`
- **Konten:** pemilih tanggal (default hari ini), daftar kartu menu (nama, sisa/kuota, harga, badge **Ad-hoc** kalau `is_ad_hoc`), menu overflow di tiap kartu (**Edit**, **Hapus**), tombol `+` mengambang.
- **Edit kartu:** bottom sheet berisi nama, kuota awal, sisa kuota, harga. Validasi di FE (mengikuti constraint DB): kuota dan harga tidak boleh negatif, nama tidak boleh kosong, dan **sisa kuota tidak boleh lebih besar dari kuota awal** (`chk_sisa_kuota_le_awal`). Kalau kuota awal diturunkan di bawah sisa, minta admin menurunkan sisa juga. Konfirmasi sebelum hapus.
- **BE:** `GET /menus`, `PUT /menus/:id`, `DELETE /menus/:id` (sudah ada). Error `409 DUPLICATE_MENU` ditampilkan di bawah input nama.
- **Catatan:** menghapus menu yang sudah punya pesanan membuat `daily_menu_id` di order jadi `NULL` (`ON DELETE SET NULL`). Beri peringatan di dialog hapus.

### 6. Input Menu Harian `/menu/input`
- **Konten:** pemilih tanggal, **kotak tempel teks** (broadcast menu harian), tombol **Proses**, lalu **tabel preview yang bisa diedit** (nama, stok, harga, hapus baris), tombol **+ Tambah baris manual**, tombol **Batal** dan **Simpan**.
- **Alur:** tempel teks, FE memecah per baris dengan aturan sederhana (contoh `Ayam Goreng - 20 - 15000`), admin merapikan di tabel, Simpan.
- **Penting:** parser AE **tidak bisa** dipakai untuk daftar menu, karena dia dilatih untuk pesanan. Pemecahan baris dilakukan di FE tanpa AI. Perlu contoh asli broadcast menu untuk membuat aturannya **[minta ke tim DS/owner]**.
- **BE:** `POST /menus/bulk` (satu transaksi, array menu). **[BE?]** belum ada. Alternatif sementara: FE memanggil `POST /menus` per baris.
- **Hint dari DS (opsional):** teks kecil di bawah tanggal "Rata-rata hari Senin ±97 porsi" dari `estimasi_kuota_harian_awal` di `kpi_referensi_fs.json`. Hanya saran, **tidak mengisi otomatis**, sesuai batasan project plan (kuota tidak ditentukan otomatis tanpa konfirmasi owner). Label kuncinya nama hari berbahasa Indonesia.
- **Status operasional:** pilihan Buka / Mode Ramadan PO / PO Khusus / Libur dengan catatan harian, memanggil `PUT /operational/:tanggal`.

### 7. Pesanan `/pesanan`
Tiga tab: **Baru**, **Perlu Dicek**, **Semua**.

**Tab Baru ("Pesanan Masuk")**
- **Konten:** kotak tempel chat WA (besar), input **pengirim akun** (opsional), pemilih tanggal, tombol **Proses dengan AI**, tombol Batal.
- **State:** loading dengan teks "AI sedang membaca pesanan...", error `502 AI_SERVICE_ERROR` dengan tombol Coba Lagi dan pilihan "Isi manual", hasil `is_order: false` ("Pesan ini bukan pesanan. Lanjut isi manual atau hapus?").
- **BE:** `POST /orders/parse`.
- **AE:** FastAPI `POST /api/v1/parse-order`. Respons yang dikembalikan lewat BE: `is_order`, `nama_pemesan`, `items[]`, `catatan_transaksi`, `metode_antar_terdeteksi`, `needs_review`, `alasan_review`.
- Setelah parse berhasil, pindah ke halaman 8 (Review).

**Tab Perlu Dicek**
- **Konten:** daftar kartu (nama pemesan, ringkasan item, **alasan review** berlabel bahasa manusia). Ketuk kartu ke halaman 8 mode antrean.
- **BE:** `GET /orders?status=needs_review`.
- **Peta label alasan** (dari AE, semua harus ditangani FE):

| `alasan_review` | Label di UI |
|---|---|
| `nominal_rupiah` | Pakai nominal rupiah, tentukan jumlah porsinya |
| `pesanan_bersyarat` | Bersyarat ("kalau ada"), cek stok dulu |
| `butuh_konteks_bubble` | Butuh pesan sebelumnya untuk dipahami |
| `item_kosong_perlu_cek` | Item kosong, cek kembali teksnya |
| `low_confidence` | AI kurang yakin, mohon dicek |

**Tab Semua**
- **Konten:** filter tanggal dan status (confirmed, needs_review, cancelled), daftar kartu pesanan, ketuk ke Detail.
- **BE:** `GET /orders?tanggal=&status=`.

### 8. Review Pesanan (form bersama)
Satu komponen dipakai dua alur: pesanan baru (diisi hasil AI) dan pesanan antrean (diisi dari database).

- **Konten:**
  - Banner kuning kalau `needs_review`, berisi alasan.
  - Panel teks WA asli (bisa dilipat) sebagai pembanding.
  - **Nama pemesan** (`nama_pemesan_aktual`).
  - **Dikirim oleh (akun WA)** (`pengirim_akun`), untuk pesanan titipan staf. Selalu dikirim ke BE (AE butuh ini untuk logika proxy ordering). Beri pilihan cepat untuk akun staf yang sering dipakai.
  - **Tabel item:** dropdown menu (dari menu hari itu, mengisi `daily_menu_id`), jumlah porsi (stepper), catatan item, hapus baris, **+ Tambah item**. Item yang tidak ada di menu hari ini ditandai **Ad-hoc** (`daily_menu_id` kosong). Item yang jumlahnya melebihi sisa kuota ditandai merah. Harga satuan tampil read-only.
  - **Aturan DB `uq_order_item_per_menu`:** satu menu hari itu hanya boleh **sekali** per pesanan. Kalau AI atau admin membuat dua baris untuk menu yang sama, FE menggabungkannya (jumlah dijumlahkan, catatan digabung) dan memberi tahu admin. Item ad-hoc boleh lebih dari satu.
  - **Nama dari AI tidak cocok dengan menu hari ini:** BE mencoba mencocokkan lewat tabel `menu_alias`. Kalau tetap tidak cocok, tampilkan sebagai Ad-hoc dengan dropdown "Pilih menu yang benar". Fitur "ingat pilihan ini" (menyimpan alias) opsional, tunggu endpoint dari BE.
  - **Catatan pengantaran** (`catatan_transaksi`) dan dropdown **Metode antar** (`metode_antar`: Titip Satpam, Antar MBR, Grab/Kurir, bisa diketik bebas).
  - **Total Rp** (hitung dari item).
- **Aksi:**
  - Normal: tombol utama **Simpan & Konfirmasi** (`POST /orders/confirm`, status `confirmed`, kuota berkurang).
  - `needs_review: true`: tombol utama berubah jadi **Simpan ke Antrean Cek** (status `needs_review`, kuota belum berkurang).
  - Link kecil "Simpan dulu, cek nanti" untuk kasus lain.
  - Mode antrean: **Konfirmasi** (`PUT /orders/:id/confirm`) dan **Batalkan** (`POST /orders/:id/cancel`).
- **Error:** `409 INSUFFICIENT_QUOTA` tampil sebagai pesan "Stok X tersisa N, diminta M" (pesan dari BE). `400` ditampilkan per field.
- **Sukses:** modal "Pesanan berhasil disimpan" (sesuai mockup) dengan tombol Lihat Pesanan dan Tambah Lagi.
- **AE:** catatan item bisa berisi `20k` kalau alasannya nominal. Tampilkan apa adanya, admin yang mengubah jadi porsi.

### 9. Detail Pesanan `/pesanan/:id`
- **Konten:** pemesan, dikirim oleh, daftar item bernomor (menu, jumlah, catatan), **Total Rp**, catatan pengantaran, metode antar, **status pesanan** (badge), **status dapur** (dropdown), teks WA asli (bisa dilipat), tombol **Batalkan pesanan** (dengan konfirmasi, memberi tahu kuota akan dikembalikan).
- **Dropdown status dapur:** `diproses` lalu `selesai`. Setelah `selesai`, dropdown dikunci (tidak bisa kembali), sesuai catatan mockup.
- **BE:** `GET /orders/:id`. `PATCH /orders/:id/status-dapur` **[BE?]** baru, sudah akan diminta. `POST /orders/:id/cancel`.
- **Catatan:** kolom `harga_satuan` sudah ada di DB (snapshot dari harga menu, kosong kalau ad-hoc), tapi contoh respons API di kontrak belum memuatnya **[BE?]**. Kalau harga kosong, tampilkan "-" dan total hanya menghitung item berharga.
- **Pesanan dibatalkan:** tampilkan waktu pembatalan (`cancelled_at`), nonaktifkan semua aksi.

### 10. Rekap Dapur & Pesanan `/rekap`
- **Konten:**
  - Pemilih tanggal (default hari ini).
  - **Rekap Dapur:** daftar bernomor, tiap baris berisi nama menu, total porsi dipesan, **sisa kuota**. Baris dengan sisa 0 diberi badge "Habis".
  - **Catatan khusus untuk pengemasan** (daftar `catatan_item` per menu, contoh "paha", "tidak pedas"). Roadmap FS meminta ini. **[BE?]** `dashboard/summary` belum memuatnya, alternatifnya FE ambil dari `GET /orders`.
  - **Rekap Pesanan Hari Ini:** daftar kartu (nomor, pemesan, ringkasan, dropdown status dapur langsung di kartu, tombol Lihat ke halaman 9).
- **State kosong:** "Belum ada pesanan hari ini" dengan tata letak tetap rapi (ada di rencana pengujian).
- **BE:** `GET /dashboard/summary?tanggal=`, `GET /orders?tanggal=&status=confirmed`.
- **Catatan:** ringkasan hanya menghitung status `confirmed`. Pesanan antrean tidak ikut, tampilkan jumlah `total_needs_review` sebagai peringatan terpisah.
- **Beban puncak:** 08:00–09:59 WIB (61% order). Auto-refresh (polling ringan tiap 30 detik) dan tombol besar.

### 11. Analitik `/analitik`
- **Konten (sesuai mockup):** **Rekap Mingguan** (grafik porsi atau pendapatan per hari) dan **Rekap Bulanan**, masing-masing satu kartu grafik.
- **Dua sumber data, jangan dicampur:**
  1. **Data live aplikasi** (dari order yang tersimpan): hitung dari `GET /orders` per rentang. **[BE?]** lebih baik ada endpoint agregat.
  2. **Referensi historis DS** (`ds/aris/kpi_referensi_fs.json`): 8 kategori, top 5 menu per kategori, jam puncak, estimasi porsi per hari. Ini data lama dari chat WA 2025–2026, bukan data transaksi aplikasi. Beri label **"Referensi historis"**.
- **Forecasting DS:** model terbaiknya baseline rata-rata per hari (MAE 2,65 transaksi/hari), hasil di `forecasting/hasil_prediksi.json`. Cukup tampilkan sebagai garis estimasi atau kartu "Perkiraan hari ini". Tidak perlu model hidup di backend untuk MVP.
- **Library grafik:** Recharts (cocok dengan React). Ide tab dan grafik bisa meniru `ds/aris/dashboard_streamlit/app.py`.
- **Prioritas:** P3 (tambahan). Tapi jadwal minggu 4 menyebut "grafik dasbor analitik tampil", jadi sisakan waktu setelah alur utama.

---

## 3. Komponen bersama (dibuat sekali, dipakai di banyak halaman)

| Komponen | Dipakai di | Catatan |
|---|---|---|
| `BottomNav` + badge | semua halaman utama | 4 tab, badge dari `total_needs_review` |
| `PageHeader` | semua | judul, tombol kembali, aksi |
| `DatePicker` | 4, 5, 6, 7, 10 | default hari ini, format `YYYY-MM-DD` |
| `MenuCard` | 4, 5 | nama, sisa/kuota, progress bar, badge Ad-hoc |
| `OrderCard` | 7, 10 | pemesan, ringkasan, badge status, alasan review |
| `OrderForm` | 8 | satu komponen, dua mode (baru, antrean) |
| `ItemRow` | 8 | dropdown menu, stepper jumlah, catatan |
| `StatusBadge` | 7, 9, 10 | confirmed, needs_review, cancelled |
| `KitchenStatusSelect` | 9, 10 | `diproses` → `selesai`, satu arah |
| `ReviewReasonBanner` | 8 | peta label `alasan_review` |
| `StatCard` | 4 | pendapatan, jumlah antrean |
| `ConfirmDialog` | 5, 9 | hapus menu, batalkan pesanan |
| `Toast` / `ModalSuccess` | 6, 8 | sukses dan error |
| `EmptyState`, `Skeleton`, `ErrorState` | semua | tiap halaman wajib punya tiga state ini |
| `api.js` (wrapper fetch) | semua | tambah token, unwrap `{success,data}`, petakan kode error |

---

## 4. Ketergantungan lintas tim

### Ke BE (Samuel)
1. Auth: tabel `users`, `/auth/register`, `/auth/login`, proteksi token.
2. `POST /menus/bulk`.
3. `status_dapur` di `orders` + `PATCH /orders/:id/status-dapur` (hanya `diproses → selesai`).
4. `harga_satuan` di item pada respons `GET /orders` dan `GET /orders/:id`.
5. Endpoint agregat pendapatan dan menu terlaris (atau FE hitung sendiri).
6. `catatan_item` per menu di `dashboard/summary`.
7. **Adapter AI:** kontrak BE menulis `POST {AI}/parse` dengan `raw_text_wa`, `pengirim_akun`, `daily_menus`. Kontrak AE sebenarnya `POST /api/v1/parse-order` dengan `pesan`, `pengirim`, `daily_active_menu`. BE perlu menerjemahkan.
8. CORS aktif untuk origin frontend.
9. **Kontrak ketinggalan dari `init.sql`:** `init.sql` menghapus kolom boolean `needs_review` (cukup `status`), tapi `ERD_AND_API_CONTRACT.md` masih memuatnya di ERD, SQL, dan contoh request/response. Putuskan: apakah API masih mengirim/menerima `needs_review`? FE memakai `status === 'needs_review'` sebagai patokan. Dokumen kontrak juga belum memuat tabel `menu_alias`, `cancelled_at`, dan constraint baru.
10. **`menu_alias`:** apakah akan ada endpoint (misal `POST /menu-alias`) agar admin bisa menyimpan pilihan nama menu dari halaman review?
11. **Jawab pertanyaan AE:** ya, `pengirim_akun` akan selalu dikirim dari FE lewat BE ke parser (lihat halaman 8). Sampaikan ini ke Naufal dan Fatiyya.

### Ke AE (Naufal, Fatiyya)
1. Folder model `artifacts/order_parser_v1` memang **sengaja di-gitignore** (aturan repo: bobot model tidak boleh di-push). Minta file model langsung ke AE, atau tunggu adapter `stacked_crf` (< 1 MB, bisa di-commit) di Fase 2 AE. Pastikan layanan bisa dideploy (free-tier, risiko latensi sudah tercatat di project plan).
2. Konfirmasi daftar `alasan_review` final (5 nilai di atas) dan daftar `metode_antar_terdeteksi` yang mungkin.
3. Jangan mengubah nama field tanpa kabar ke BE dan FE.
4. AE bertanya apakah request selalu membawa nama pengirim/akun staf (`AKUN_STAF`). Jawabannya perlu disepakati dengan BE (lihat BE no. 11).

### Ke DS (Aristya, Gabriel)
1. Minta **contoh asli broadcast menu harian** untuk aturan pemecah teks di halaman 6.
2. Konfirmasi `kpi_referensi_fs.json` boleh dipakai sebagai referensi historis di halaman 11, dan apakah ada ekspor agregat mingguan atau bulanan dalam format JSON untuk grafik.
3. Masukan untuk desain grafik halaman 11 (jenis grafik yang paling informatif bagi owner).

---

## 5. Urutan kerja FE (menyesuaikan jadwal)

| Waktu | Target |
|---|---|
| Sekarang sampai 10 Des | Setup React + Tailwind, `api.js` dengan mock JSON, komponen bersama, halaman 5 dan 6 |
| Sampai 11 Des | Halaman 7, 8, 9, 10, sambungkan ke BE asli (alur utama jalan) |
| 12–16 Des | Halaman 4 (Beranda), 11 (Analitik), 2 dan 3 (Auth), semua state kosong dan error, responsif HP |
| 15–20 Des | Pengujian lintas ukuran layar, perbaikan bug, bantu dokumentasi dan panduan pengguna |

Pakai mock JSON dari `fs/ROADMAP_FS.md` bagian 2 selama BE atau AE belum siap, jadi tidak ada yang menunggu.

---

## 6. Pertanyaan terbuka

1. Signup terbuka atau pakai kode undangan?
2. Format asli broadcast menu harian seperti apa?
3. Siapa yang menghitung pendapatan dan menu favorit, BE atau FE?
4. Satu owner atau beberapa akun dengan peran berbeda (owner, staf)?
5. Apakah pesanan berstatus `cancelled` ditampilkan di tab Semua, atau disembunyikan secara default?
6. Apakah API masih mengirim field `needs_review`, atau hanya `status`? (lihat BE no. 9)

---

## 7. Usulan item checklist FE untuk `fs/ROADMAP_FS.md`

Bagian "Frontend (React Mobile Web)" di ROADMAP hanya punya 4 item. Usulan pengganti (tempel kalau tim setuju):

```markdown
- **Frontend (React Mobile Web)**
  - [ ] Setup React + Tailwind, routing, `api.js` (token, unwrap response, peta error), mock JSON AI parser
  - [ ] Komponen bersama: BottomNav, MenuCard, OrderCard, OrderForm, StatusBadge, state kosong/loading/error
  - [ ] Auth: halaman Login & Daftar, simpan token, proteksi rute (menunggu endpoint BE)
  - [ ] Katalog menu: daftar, tambah, edit, hapus, chip status operasional
  - [ ] Input menu harian: tempel teks, preview tabel yang bisa diedit, simpan sekaligus (menunggu `POST /menus/bulk`)
  - [ ] Form paste chat WA → hasil parse AI → review & koreksi HITL (gabung item duplikat, tandai ad-hoc)
  - [ ] Antrean `needs_review` (tab Perlu Dicek) + label `alasan_review` + konfirmasi/batalkan
  - [ ] Detail pesanan + dropdown status dapur diproses → selesai (menunggu endpoint BE)
  - [ ] Rekap dapur real-time: total porsi per menu, sisa kuota, catatan khusus, rekap pesanan hari ini
  - [ ] Beranda: ringkasan stok, pendapatan, menu favorit
  - [ ] Analitik: rekap mingguan/bulanan + referensi historis DS (`kpi_referensi_fs.json`)
  - [ ] Uji responsif HP (beberapa ukuran layar) & bantu panduan pengguna
```
