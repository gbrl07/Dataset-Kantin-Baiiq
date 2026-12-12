# Merge Backend — Keputusan & Delta Integrasi

> **Kontrak final:** [`fs/docs/ERD_AND_API_CONTRACT.md`](../ERD_AND_API_CONTRACT.md), [`fs/docs/init.sql`](../init.sql), [`fs/docs/schema.dbml`](../schema.dbml). Ketiganya sudah disinkronkan dari lampiran `CAPSTONE 1/docs/` + revisi integrasi FE di dokumen ini.
> **Dokumen ini:** catatan **keputusan & alasan** delta terhadap lampiran — bukan sumber skema/ kontrak terpisah. Kalau dokumen ini dan `fs/docs/*` berbeda, `fs/docs/*` yang menang dan dokumen ini yang harus diperbaiki.
> **Pembanding:** `fs/jelita/backend-tambahan/` + `fs/jelita/frontend/` (FE yang sudah jadi) dan `ae/production/` (AI Order Parser).
>
> **Prinsip merge:** tidak ada tabel baru, tidak ada `menu_alias`, tidak ada endpoint agregat baru, dan semua transaksi/validasi inti tetap milik lampiran. Tambahan hanya yang benar-benar dipanggil FE.

**Isi & lokasi**

| File | Lokasi | Isi |
|---|---|---|
| `MERGE_DECISIONS.md` (ini) | `fs/docs/backend/` | keputusan, delta kontrak, delta skema, adapter AI, matriks FE, checklist |
| `BLUEPRINT_BACKEND.md` | `fs/docs/` | cara implementasi backend: layout, middleware, transaction, repo method, env, Docker, §13 Joi |
| `ai.service.js` | `fs/backend/src/services/` | adapter AI (dipakai `order.service.js`) |
| `FE_OPTIONAL_PATCHES.md` | `fs/docs/backend/` | patch FE opsional (tidak wajib) |

---

## 0. TL;DR

| # | Temuan | Tindakan |
|---|---|---|
| 1 | FE memanggil `/api/...`, lampiran memakai `/api/v1/...` | tetap `/api/v1` + **alias** `/api` (2 baris di `app.js`). FE tidak diubah. |
| 2 | FE login `{email, password}`, lampiran `{username, password}` | login menerima **salah satu** (`username` atau `email`). Tabel `users` tidak dirombak. |
| 3 | FE punya halaman Daftar + kode undangan | **dipertahankan** `POST /auth/register` (kode undangan, role `owner`). |
| 4 | FE butuh simpan banyak menu sekaligus | tambah `POST /api/v1/menus/bulk`. |
| 5 | FE butuh status dapur | tambah `orders.status_dapur` + `PATCH /api/v1/orders/:id/status-dapur`. |
| 6 | Lampiran memanggil AI `POST /parse` + field lama | adapter wajib ke **`POST /api/v1/parse-order`** + `pesan/pengirim/daily_active_menu`. Response sudah sama. |
| 7 | FE tidak mengimplementasikan aturan pre-set `needs_review` | backend menormalkan hasil parse (item tanpa `daily_menu_id` → `needs_review: true`). |
| 8 | FE bisa kirim `alasan_review: null` saat `needs_review` | server mengisi default `"Dicek manual oleh admin"`. |
| 9 | `fs/docs/*` sudah disinkronkan dari lampiran + revisi ini (`users`, `status_dapur`, tanpa `menu_alias`) | pakai `fs/docs/init.sql` sebagai skema final. Migrasi lewat node-pg-migrate: `001_init.sql` = `init.sql`, `002_ai_parse_logs.sql` menambah tabel riwayat AI. |
| 10 | Hasil Gen AI perlu disimpan | tabel `ai_parse_logs`, ditulis tiap `POST /orders/parse` (sukses & gagal); gagal menulis log tidak menggagalkan parse. |
| 11 | Order yang sudah dimasak tidak boleh dibatalkan | `POST /orders/:id/cancel` → `400` kalau `status_dapur = selesai`; kuota tidak kembali. |

Hasil akhir: **0 perubahan wajib di FE**, **0 perubahan di AE**, dan backend hanya menambah 4 area di atas lampiran (path alias, auth, bulk, status dapur) + 2 normalisasi perilaku. Setelah itu ditambah riwayat AI (`ai_parse_logs`) dan blokir cancel untuk pesanan yang sudah dimasak.

---

## 1. Sumber & wilayah wewenang

| Sumber | Isi | Status |
|---|---|---|
| `CAPSTONE 1/docs/*` (lampiran) | Kontrak API & DB terbaru (users, `status` sebagai SSOT, tanpa `menu_alias`, tanpa unique item) | **Basis awal** |
| `fs/jelita/frontend/` | FE React yang sudah jalan (mock + API client) | **Kontrak nyata yang harus dipenuhi** |
| `fs/jelita/backend-tambahan/` | Modul auth/bulk/status-dapur milik FE | **Diambil idenya, disesuaikan ke skema lampiran** |
| `fs/jelita/FE_PAGE_BREAKDOWN.md` | Daftar kebutuhan FE → BE | Referensi |
| `ae/production/api/main.py` + `src/schema.py` | Kontrak AI yang aktif | **Wajib dipakai apa adanya** |
| `fs/docs/*` | **Kontrak final di repo** (salinan lampiran + revisi integrasi) | **Sumber kebenaran** |

Yang diambil dari Jelita **hanya 3 fitur** yang benar-benar dipanggil FE: register/login email, `menus/bulk`, dan `status_dapur`. Sisanya (tabel `users` terpisah, `INVALID_STATE`, token 12 jam, `/api` tanpa versi) tidak diadopsi.

> [!WARNING]
> **Jangan jalankan `fs/jelita/backend-tambahan/migrations/002_tambahan_fe.sql` di atas skema `fs/docs/init.sql`.**
> File itu berisi `CREATE TABLE IF NOT EXISTS users (...)` — karena `users` sudah ada di skema, statement itu di-skip — lalu `CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email ON users (lower(email))` **gagal** (`column "email" does not exist`). Perhatikan: `IF NOT EXISTS` di situ **tidak menolong**, karena yang gagal bukan "index sudah ada" (SQLSTATE `42P07`) melainkan kolom `email` memang tidak ada (`42703`). Nama index-nya juga beda dari `uq_users_username_lower` di `fs/docs/init.sql`. Akibatnya `ALTER TABLE orders ADD COLUMN ... status_dapur` di baris setelahnya tidak pernah tereksekusi (walau di skema sekarang kolom itu sudah ada). `src/auth.js` juga query `users(nama, email, password_hash)` yang tidak ada di skema sekarang. Ambil **idenya**, bukan file SQL/JS-nya mentah-mentah.

### 1.1 Yang bisa/tidak bisa dipakai langsung dari `backend-tambahan/`

| File | Bisa dipakai? | Catatan |
|---|---|---|
| `src/menusBulk.js` | ⚠️ logika saja | query `daily_menus` cocok; pindahkan ke service/repository + Joi, jangan `handle()` sendiri |
| `src/statusDapur.js` | ⚠️ logika saja | cocok setelah kolom `status_dapur` ada; pindahkan ke repository/service |
| `src/auth.js` | ❌ | skema users beda, JWT `{sub}`, tanpa `role`, bcryptjs; pakai §3.2 |
| `src/http.js` | ❌ | blueprint sudah punya `utils/response.js` + `AppError` + `errorHandler` |
| `migrations/002_tambahan_fe.sql` | ❌ | lihat warning di atas. Jangan tertukar dengan `fs/backend/migrations/002_ai_parse_logs.sql` (migrasi resmi, isinya beda) |
| `test/api.test.js` | ⚠️ referensi | memakai PGlite; bisa jadi contoh, bukan test resmi |

---

## 2. Matriks konflik & keputusan

| # | Topik | Lampiran | FE / Jelita | Keputusan | Alasan |
|---|---|---|---|---|---|
| 1 | Base path | `/api/v1` | `/api` (`VITE_API_URL`, mock) | `/api/v1` **+ alias** `/api` | FE jalan tanpa edit; alias ditandai deprecated |
| 2 | Login | `{username,password}` | `{email,password}` | terima `username` **atau** `email` | satu field login untuk dua kontrak |
| 3 | Register | Tidak ada (ditolak §12) | `POST /auth/register` + invite | **dipertahankan**, invite-gated | halaman Daftar sudah ada; internal, bukan publik; bisa dimatikan |
| 4 | Skema users | `username`, `nama_lengkap`, `role` | `nama`, `email`, `password_hash` | tetap tabel lampiran; `username` = handle (boleh email), `nama_lengkap` = nama; `username` dilebarkan ke 150 | hindari tabel/kolom baru |
| 5 | Role | `admin`/`owner`, aksi destruktif owner-only | FE tanpa konsep role | akun register = `owner`; seed default `owner` | semua tombol FE (hapus menu, batal pesanan) harus jalan |
| 6 | Umur token | 7 hari (env) | 12 jam | 7 hari | kontrak |
| 7 | `status_dapur` | Tidak ada | Detail & Rekap memakainya | kolom + endpoint `PATCH` | fitur FE yang sudah jadi |
| 8 | Menu massal | Hanya `POST /menus` | `POST /menus/bulk` | tambah endpoint bulk | Input Menu Harian menyimpan sekali klik |
| 9 | Order object | Tanpa `status_dapur` | Membaca `status_dapur` | tambah field | - |
| 10 | Boolean `needs_review` | Dihapus, pakai `status` | FE masih mengirim field itu | di-strip diam-diam | sudah aman |
| 11 | Duplikat item | **Diizinkan** (tanpa unique) | FE menggabungkan duplikat | ikut lampiran | FE merge tetap valid; API tetap boleh duplikat |
| 12 | `menu_alias` | Tidak ada | FE tidak memakai | tidak ditambah | kesederhanaan |
| 13 | `alasan_review` | Wajib saat `needs_review` | bisa `null` ("Simpan dulu") | default server | tombol FE tidak 400 |
| 14 | Endpoint AI | `POST /parse` + `raw_text_wa/pengirim_akun/daily_menus` | - | `POST /api/v1/parse-order` + `pesan/pengirim/daily_active_menu` | kontrak AE aktual |
| 15 | Cocokkan nama menu AI | exact match | FE cocokkan lowercase | exact **case-insensitive** + nama kanonik | AE `norm_nama_menu()` mengubah Title Case |
| 16 | Pre-set `needs_review` | Aturan di FE | FE tidak implementasi | dinormalkan di BE saat parse | hindari perubahan FE |
| 17 | Konfirmasi item ad-hoc | `400` (wajib `daily_menu_id`) | FE mengizinkan pilih "Ad-hoc" lalu konfirmasi | tetap `400` + pesan jelas | tidak menambah auto-create menu (kompleks & race) |
| 18 | Rename menu | Immutable (`nama_menu` di-strip) | Form edit punya field nama | tetap immutable; patch FE opsional | cegah item confirmed pindah referensi |
| 19 | Hapus menu | `409 MENU_IN_USE` | Copy FE bilang tetap tersimpan | ikut lampiran; FE menampilkan toast error | konsistensi kuota |
| 20 | Analitik/pendapatan | Bukan tanggung jawab BE | FE hitung dari `GET /orders` | tidak ada endpoint baru | hindari kompleksitas |
| 21 | `GET /orders` | Maks 200 baris | Dipakai untuk 7/30 hari | tetap 200 | batas MVP |
| 22 | Kode error | daftar §5.2 | mock pakai `INVALID_STATE` | pakai daftar lampiran + `DUPLICATE_USER` | FE hanya menampilkan pesan, tidak bercabang kode |
| 23 | Unik nama menu | case-sensitive | - | **case-insensitive**: `uq_daily_menu_per_date` = `(tanggal, lower(nama_menu))` | selaras dengan pencocokan nama hasil AI yang case-insensitive |
| 24 | `catatan_harian` | bisa ditulis, tidak pernah dibaca | - | dikembalikan di `GET /menus` | FE bisa menampilkan catatan hari itu tanpa endpoint baru |

---

## 3. Delta kontrak API (final)

### 3.1 Base URL & alias

- **Canonical:** `http://localhost:3000/api/v1` (semua di lampiran).
- **Alias kompatibilitas FE:** `http://localhost:3000/api` → router yang sama.

```js
// src/app.js — urutan tetap seperti blueprint §5.7
app.use('/api/v1', apiRouter);
app.use('/api', apiRouter); // DEPRECATED: hanya untuk FE fs/jelita yang sudah jadi
```

Kalau nanti FE diubah, alias ini boleh dihapus (satu baris).

### 3.2 Auth (login + register)

**`POST /api/v1/auth/login`** — publik.

Body menerima `username` **atau** `email` (FE mengirim `email`):

```js
// validators/auth.schema.js
const loginSchema = Joi.object({
  username: Joi.string().trim().min(1).max(150),
  email:    Joi.string().trim().min(1).max(150), // alias kompatibilitas FE
  password: Joi.string().min(1).max(200).required(),
}).or('username', 'email');
```

```js
// auth.service.js
const handle = body.username ?? body.email;
// method yang sudah ada di blueprint §4, SQL-nya diubah jadi lower(username) = lower($1)
const { rows } = await userRepo.findByUsername(handle);
if (!rows[0] || !(await bcrypt.compare(body.password, rows[0].password_hash))) {
  throw new AppError(401, 'INVALID_CREDENTIALS', 'Username/email atau password salah.');
}
const user = rows[0];
const token = jwt.sign({ id: user.id, role: user.role }, JWT_SECRET, {
  expiresIn: JWT_EXPIRES_IN,
});
// user object TANPA password_hash (bentuk persis lampiran §4.2)
return {
  token,
  user: { id: user.id, username: user.username, nama_lengkap: user.nama_lengkap, role: user.role },
};
```

**`POST /api/v1/auth/register`** — publik, **wajib kode undangan**.

Request (persis yang dikirim FE):

```json
{ "nama": "Staf Kantin", "email": "staf@kantin.test", "password": "rahasia123", "kode_undangan": "BAIIQ2026" }
```

Aturan:

- `INVITE_CODE` dari env. Kalau env kosong **atau** kode tidak sama → `400 VALIDATION_ERROR` ("Kode undangan salah."). Jadi register otomatis mati kalau env tidak diisi.
- `nama` 1–100, `email` valid maks 150, `password` min 8, `kode_undangan` wajib.
- `username = lower(email)`; `nama_lengkap = nama`; `role = 'owner'`.
- Duplikat (`lower(username)` sudah ada) → `409 DUPLICATE_USER`.
- Sukses → `201 { success:true, data:{ token, user } }` (bentuk sama dengan login).

> **Kenapa `owner`, bukan `admin`?** FE belum punya UI role, tetapi tombolnya memanggil aksi owner-only (`DELETE /menus/:id`, `POST /orders/:id/cancel`, ubah `kuota_awal`). Kalau akun baru dibuat `admin`, tombol-tombol itu jadi `403` dan FE terlihat rusak. Semua akun aplikasi = `owner`; role `admin` tetap tersedia untuk kebutuhan lain di masa depan.

**Konsekuensi skema:** `users.username` menyimpan email/handle. Karena email bisa > 50 karakter, `fs/docs/init.sql` memakai `username VARCHAR(150)` + unique index `lower(username)`. **Tidak ada kolom `email` baru.**

**Seed default berubah** (supaya browser bisa login — input FE `type="email"`):

| Var | Default baru |
|---|---|
| `SEED_ADMIN_USERNAME` | `admin@kantin.test` |
| `SEED_ADMIN_PASSWORD` | `admin123` |
| `SEED_ADMIN_NAMA_LENGKAP` | `Admin Kantin` |
| `SEED_ADMIN_ROLE` | `owner` |

> Kalau tim tetap ingin `SEED_ADMIN_USERNAME=admin`, ubah input login FE menjadi `type="text"` (lihat `FE_OPTIONAL_PATCHES.md` #6) **dan** samakan contoh `curl` di [`BLUEPRINT_BACKEND.md`](../BLUEPRINT_BACKEND.md) §11 (sekarang sudah memakai `admin@kantin.test`).

### 3.3 `POST /api/v1/menus/bulk` (baru)

Auth: admin & owner. Satu transaksi: satu gagal = semua batal (sesuai copy FE).

Request:

```json
{
  "tanggal": "2026-12-10",
  "menus": [
    { "nama_menu": "Ayam Bakar Madu", "kuota_awal": 10, "harga": 13000 },
    { "nama_menu": "Sop Kimlo", "kuota_awal": 12, "harga": 10000 }
  ]
}
```

- `tanggal` wajib `YYYY-MM-DD` valid; `menus` 1–100 item; tiap item memakai validasi `createMenuSchema` (`is_ad_hoc` opsional, default `false`).
- `sisa_kuota = kuota_awal`.
- Duplikat `(tanggal, nama_menu)` → `409 DUPLICATE_MENU`, rollback semua (pesan menyebut nama menu).
- Sukses → `201 { success:true, data:{ menus:[...] } }`, tiap menu berisi `id, tanggal, nama_menu, kuota_awal, sisa_kuota, harga, is_ad_hoc`.

Implementasi: loop `INSERT ... RETURNING` dalam satu `BEGIN/COMMIT`; tangkap `23505` + `constraint === 'uq_daily_menu_per_date'`.

### 3.4 `PATCH /api/v1/orders/:id/status-dapur` (baru)

Auth: admin & owner (tanpa role khusus). Body:

```json
{ "status_dapur": "selesai" }
```

Aturan satu arah:

- Hanya boleh `diproses → selesai`, hanya untuk order `status = 'confirmed'`.
- Order tidak ada → `404 NOT_FOUND`.
- Order ada tapi bukan `confirmed` / sudah `selesai` → `400 VALIDATION_ERROR` ("Pesanan ini sudah selesai atau belum dikonfirmasi.").
- Sukses → `200 { success:true, data:{ id, status, status_dapur } }`.

Implementasi atomik (tanpa transaction tambahan):

```sql
UPDATE orders
   SET status_dapur = 'selesai'
 WHERE id = $1 AND status = 'confirmed' AND status_dapur = 'diproses'
RETURNING id, status, status_dapur;
```

`rowCount === 0` → cek `SELECT 1 FROM orders WHERE id=$1` untuk membedakan `404` vs `400`.

### 3.5 Objek Order — tambah `status_dapur`

Semua response order (`POST /orders/confirm`, `PUT /orders/:id/confirm`, `GET /orders`, `GET /orders/:id`) menambah satu field:

```json
{
  "id": "…",
  "tanggal_pesan": "2026-12-10",
  "status": "confirmed",
  "status_dapur": "diproses",
  "alasan_review": null,
  "items": [ … ]
}
```

Aturan: order baru selalu `diproses` (default DB); `cancelled` tidak mengubah nilainya; field ini **tidak** menggantikan `status`.

### 3.6 Normalisasi hasil parse (backend, bukan FE)

FE **tidak** mengimplementasikan aturan lampiran §4.4: pre-set `needs_review` kalau ada item `daily_menu_id: null` atau `items` kosong. Supaya alur FE tidak salah tombol, backend menormalkan **setelah** enrichment:

```js
const byName = new Map(menus.map((m) => [m.nama_menu.trim().toLowerCase(), m]));

ai.items = ai.items.map((i) => {
  const menu = byName.get(i.nama_menu.trim().toLowerCase()); // case-insensitive!
  return {
    ...i,
    daily_menu_id: menu?.id ?? null,
    nama_menu: menu?.nama_menu ?? i.nama_menu, // pakai nama kanonik DB kalau cocok
  };
});

if (ai.is_order && !ai.needs_review && (ai.items.length === 0 || ai.items.some((i) => !i.daily_menu_id))) {
  ai.needs_review = true;
  ai.alasan_review =
    ai.alasan_review ??
    (ai.items.length ? 'Menu tidak ada di daftar hari ini' : 'Item tidak terbaca dari chat');
}
```

Pencocokan **case-insensitive + trim** (bukan exact case-sensitive) karena AE `norm_nama_menu()` mengembalikan Title Case hasil normalisasi, sehingga menu yang diinput admin dengan kapitalisasi lain bisa gagal match. `daily_menu_id` dan `nama_menu` tetap diambil dari DB (kanonik).

### 3.7 `alasan_review` default

Di Joi `confirmSchema` / `confirmExistingSchema`:

```js
alasan_review: Joi.when('status', {
  is: 'needs_review',
  then: Joi.string().trim().max(500).allow(null, ''), // FE boleh null
  otherwise: Joi.valid(null, '').optional(),
}),
```

Di service:

```js
const alasan = blankToNull(body.alasan_review) ?? (body.status === 'needs_review' ? 'Dicek manual oleh admin' : null);
```

Ini menjaga tombol FE **"Simpan dulu, cek nanti"** tidak gagal `400`.

### 3.8 Tambahan kode error

| HTTP | Code | Kapan |
|---|---|---|
| `409` | `DUPLICATE_USER` | Register dengan email/username yang sudah ada |

Kode lain tetap persis daftar lampiran §5.2. Jangan menambah `INVALID_STATE` (mock FE memakainya, tapi FE hanya menampilkan pesan).

### 3.9 Daftar endpoint final

| Method | Path | Auth | Role | Status |
|---|---|---|---|---|
| GET | `/health`, `/api/v1/health` | publik | - | lampiran |
| GET | `/api/health` (alias) | publik | - | alias |
| POST | `/api/v1/auth/login` | publik | - | diperluas (§3.2) |
| POST | `/api/v1/auth/register` | publik + invite | - | **baru** |
| GET | `/api/v1/auth/me` | ya | - | lampiran |
| PUT | `/api/v1/operational/:tanggal` | ya | admin/owner | lampiran |
| GET | `/api/v1/menus` | ya | admin/owner | lampiran |
| POST | `/api/v1/menus` | ya | admin/owner | lampiran |
| POST | `/api/v1/menus/bulk` | ya | admin/owner | **baru** |
| PUT | `/api/v1/menus/:id` | ya | admin (owner jika `kuota_awal`) | lampiran |
| DELETE | `/api/v1/menus/:id` | ya | owner | lampiran |
| POST | `/api/v1/orders/parse` | ya | admin/owner | lampiran + §3.6 |
| POST | `/api/v1/orders/confirm` | ya | admin/owner | lampiran + §3.7 |
| PUT | `/api/v1/orders/:id/confirm` | ya | admin/owner | lampiran |
| GET | `/api/v1/orders` | ya | admin/owner | lampiran + `status_dapur` |
| GET | `/api/v1/orders/:id` | ya | admin/owner | lampiran + `status_dapur` |
| POST | `/api/v1/orders/:id/cancel` | ya | owner | lampiran |
| PATCH | `/api/v1/orders/:id/status-dapur` | ya | admin/owner | **baru** |
| GET | `/api/v1/dashboard/summary` | ya | admin/owner | lampiran |

---

## 4. Skema DB final

Skema final ada di [`fs/docs/init.sql`](../init.sql) dan [`fs/docs/schema.dbml`](../schema.dbml) — keduanya sudah memuat revisi ini:

1. `users.username VARCHAR(150)` + **hanya** unique index `lower(username)` (tanpa `UNIQUE` di kolom — satu sumber aturan).
2. `orders.status_dapur VARCHAR(10) NOT NULL DEFAULT 'diproses'` + `CHECK (status_dapur IN ('diproses','selesai'))`.
3. `uq_daily_menu_per_date` = unique `(tanggal, lower(nama_menu))` — nama menu **case-insensitive**.

Tidak ada tabel/kolom lain di `init.sql`. Satu tabel tambahan lewat migrasi `002_ai_parse_logs.sql`: `ai_parse_logs` (riwayat panggilan AI, lihat kontrak §3). `created_by_user_id`, `alasan_review`, `cancelled_at`, `harga_satuan`, dan `status` tetap seperti lampiran.

> **Migrasi.** Skema dibuat lewat node-pg-migrate (`npm run migrate`, otomatis saat backend start). `fs/backend/migrations/001_init.sql` = salinan apa adanya `fs/docs/init.sql`; `002_ai_parse_logs.sql` menambah tabel riwayat AI. Perubahan skema berikutnya = file migrasi baru (lihat `BLUEPRINT_BACKEND.md` §8.3).

---

## 5. Adapter AI (bagian paling rawan)

### 5.1 Kontrak AE yang aktual (sudah diverifikasi di `ae/production/api/main.py` & `src/schema.py`)

| Aspek | Lampiran | AE aktual |
|---|---|---|
| Path | `POST {AI_SERVICE_URL}/parse` | **`POST /api/v1/parse-order`** |
| Teks | `raw_text_wa` | `pesan` |
| Pengirim | `pengirim_akun` | `pengirim` |
| Daftar menu | `daily_menus` (array nama) | `daily_active_menu` (array nama) |
| Respons | `is_order`, `nama_pemesan`, `items[{nama_menu, jumlah_porsi, catatan_item}]`, `catatan_transaksi`, `metode_antar_terdeteksi`, `needs_review`, `alasan_review` | **sama persis** |

Field AE lain (`tanggal`, `waktu`, `context_messages`) opsional dan **belum dipakai FE**; jangan dikirim untuk MVP (tidak ada efeknya di `predict_one`). Endpoint `POST /api/v1/parse-batch` tersedia di AE tetapi tidak dipakai (FE memproses satu chat per request).

### 5.2 Pemetaan request (wajib)

```
POST ${AI_SERVICE_URL}/api/v1/parse-order
{
  "pesan": "<raw_text_wa>",
  "pengirim": "<pengirim_akun | null>",
  "daily_active_menu": ["Ayam Penyet Cabe Ijo", "Sop Kimlo", ...]
}
```

`AI_SERVICE_URL` default `http://ai:8000` (Docker) — jangan tambahkan `/parse` lagi.

### 5.3 Validasi response & error

- `is_order` harus boolean, `items` array, tiap item `nama_menu` string non-kosong + `jumlah_porsi` integer ≥ 1, field teks lain string/`null`.
- Jaringan/timeout/non-2xx (termasuk **503** kalau artefak model belum ada) → `502 AI_SERVICE_ERROR`.
- JSON di luar bentuk → `502 AI_SERVICE_ERROR` (bukan `500`).
- Timeout `AI_TIMEOUT_MS` (default 30000).

Implementasi referensi: [`ai.service.js`](../../backend/src/services/ai.service.js) — sudah diletakkan di struktur backend (`src/services/ai.service.js`).

### 5.4 Penyelarasan nama menu

AE melakukan *fuzzy snapping* dan `norm_nama_menu()` (Title Case). Jadi `items[].nama_menu` bisa berbeda kapitalisasi dari `daily_menus.nama_menu`. Karena itu enrichment di §3.6 memakai **lowercase + trim**, bukan exact case-sensitive. Kalau tidak, semua item yang di-snap akan tampil sebagai ad-hoc.

### 5.5 Perbedaan perilaku AE vs teks lampiran (diterima, jangan ubah AE)

| Hal | Lampiran | AE | Sikap |
|---|---|---|---|
| Porsi nominal (`20k`) | "jangan menebak, keluarkan item" | item tetap ada, `jumlah_porsi: 1`, catatan `20k`, `needs_review: true` | **ikuti AE**; FE menampilkan antrean cek |
| `alasan_review` | satu alasan | bisa gabungan koma (`nominal_rupiah, low_confidence`) | simpan apa adanya; FE menampilkan teks mentah untuk gabungan (patch opsional #4) |
| `metode_antar_terdeteksi` | 4 nilai FE | bisa `Titip Takeshi`, `Titip Bensi`, `Antar Sevila`, `Antar Alamat`, `Multi-Tujuan` | aman: input FE bebas teks |
| `nama_pemesan` | selalu ada | bisa `null` (pengirim staf tanpa konteks) | FE meminta admin mengisi (kontrak sudah begitu) |

### 5.6 Docker/health

- Healthcheck AE `GET /health` selalu `200` (walau `status: "model_missing"`), jadi `depends_on: condition: service_healthy` tetap jalan. Parse pertama bisa `503` → backend `502` → FE menampilkan tombol "Isi manual". Ini perilaku yang sudah dirancang FE.
- Backend **tidak boleh** gagal start hanya karena AI belum siap.

---

## 6. Kompatibilitas FE (dicek per pemanggilan)

### 6.1 Matriks

| Fungsi FE (`src/api/index.js`) | Endpoint | Status |
|---|---|---|
| `login` | `POST /auth/login` | ✅ (terima `email`) |
| `register` | `POST /auth/register` | ✅ (baru) |
| `getMenus` | `GET /menus` | ✅ |
| `createMenusBulk` | `POST /menus/bulk` | ✅ (baru) |
| `createMenu` | `POST /menus` | ✅ (tidak dipakai FE) |
| `updateMenu` | `PUT /menus/:id` | ⚠️ `nama_menu` diabaikan (immutable). Body FE **selalu** memuat `kuota_awal` → owner-only, jadi akun `admin` akan `403` di **setiap** simpan (bukan hanya saat mengganti nama). Lihat §6.2 #7 |
| `deleteMenu` | `DELETE /menus/:id` | ⚠️ owner + bisa `409 MENU_IN_USE` |
| `setOperational` | `PUT /operational/:tanggal` | ✅ |
| `parseOrder` | `POST /orders/parse` | ✅ (+ normalisasi §3.6) |
| `createOrder` | `POST /orders/confirm` | ✅ (`needs_review` ekstra di-strip) |
| `confirmOrder` | `PUT /orders/:id/confirm` | ✅ |
| `getOrders` | `GET /orders` | ✅ (+ `status_dapur`) |
| `getOrder` | `GET /orders/:id` | ✅ (+ `status_dapur`, `raw_text_wa`) |
| `cancelOrder` | `POST /orders/:id/cancel` | ✅ owner |
| `setStatusDapur` | `PATCH /orders/:id/status-dapur` | ✅ (baru) |
| `getSummary` | `GET /dashboard/summary` | ✅ |

### 6.2 Perilaku FE yang perlu diketahui (tidak memutus alur)

1. **Edit nama menu** tidak tersimpan (di-strip). Perbaikan: patch FE #1 atau terima apa adanya.
2. **Item ad-hoc + "Konfirmasi"** → `400` dengan pesan. Admin harus memilih menu, atau "Simpan ke Antrean Cek" dulu. Tidak ada auto-create menu (sesuai lampiran §5 #5). Perbaikan umpan balik: patch FE #3.
3. **Hapus menu yang dipakai order confirmed** → `409 MENU_IN_USE`; copy dialog FE perlu disesuaikan (patch #2).
4. **`alasan_review` gabungan** (`nominal_rupiah, low_confidence`) tampil mentah; patch FE #4 memecah per koma.
5. **`GET /orders` maks 200 baris**: pendapatan 30 hari di Beranda bisa terpotong kalau order > 200. Batas MVP, bukan bug.
6. FE masih default **mock** (`VITE_USE_MOCK=true`). Saat uji integrasi set `false` dan `VITE_API_URL=http://localhost:3000/api` (alias) atau `/api/v1`.
7. **Edit `sisa_kuota` bisa `400`** kalau `sisa_kuota + confirmed_porsi > kuota_awal` (lihat [`ERD_AND_API_CONTRACT.md`](../ERD_AND_API_CONTRACT.md) §4.3 langkah 6) — mis. menaikkan sisa stok padahal sudah ada order `confirmed`. Bukan bug dan bukan `409`: aturannya menjaga kuota, FE cukup menampilkan pesan dari server.

### 6.3 Patch FE opsional

Lihat [`FE_OPTIONAL_PATCHES.md`](FE_OPTIONAL_PATCHES.md). Semua opsional; tidak ada yang wajib untuk alur utama.

---

## 7. Risiko & batasan (tetap MVP)

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Register dengan kode undangan | menambah permukaan auth | `INVITE_CODE` kuat, bisa dikosongkan; belum ada rate limit |
| `username` = email | semantic sedikit tidak lazim | didokumentasikan; bisa dipisah ke kolom `email` di iterasi berikutnya |
| Semua akun `owner` | tidak ada pemisahan hak akses nyata | sesuai FE saat ini; role `admin` belum dipakai |
| Item ad-hoc tidak bisa langsung confirm | admin harus buat menu dulu | pesan error jelas; antrean cek tetap bisa |
| Klik ganda konfirmasi | order dobel | FE men-disable tombol saat loading (sudah) |
| `AI` artefak model tidak ada | parse 502 | FE punya fallback "Isi manual" |
| AI CPU/free-tier lambat | parse > 30 dtk | `AI_TIMEOUT_MS`; naikkan kalau perlu |

---

## 8. Checklist implementasi & uji

**Setup**

1. `docker compose up -d --build` — backend menjalankan migrasi otomatis (`001_init.sql` = `fs/docs/init.sql`, lalu `002_ai_parse_logs.sql`). DB lama dari sebelum ada node-pg-migrate: jalankan dulu `docker compose run --rm backend npm run migrate -- 1 --fake`.
2. `.env`: `JWT_SECRET`, `AI_SERVICE_URL=http://ai:8000`, `CORS_ORIGIN=http://localhost:5173`, `INVITE_CODE=BAIIQ2026`, `SEED_ADMIN_USERNAME=admin@kantin.test`, `SEED_ADMIN_PASSWORD=admin123`, `SEED_ADMIN_ROLE=owner`.
3. Seed user; jalankan AE (`uvicorn api.main:app --port 8000`) dan backend.

**Smoke test (urut)**

```bash
# 1. health
curl http://localhost:3000/health
curl http://localhost:3000/api/health

# 2. login (dua bentuk harus jalan)
curl -X POST http://localhost:3000/api/v1/auth/login -H "Content-Type: application/json" \
  -d '{"email":"admin@kantin.test","password":"admin123"}'
curl -X POST http://localhost:3000/api/v1/auth/login -H "Content-Type: application/json" \
  -d '{"username":"admin@kantin.test","password":"admin123"}'

# 3. bulk menu (pakai token)
curl -X POST http://localhost:3000/api/v1/menus/bulk -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tanggal":"2026-12-10","menus":[{"nama_menu":"Ayam Penyet Cabe Ijo","kuota_awal":20,"harga":18000}]}'

# 4. parse (AI hidup)
curl -X POST http://localhost:3000/api/v1/orders/parse -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tanggal":"2026-12-10","pengirim_akun":"Pelanggan_5","raw_text_wa":"*Melina - MBR F9/33*\nAyam penyet cb ijo 2 paha"}'

# 5. confirm + cek kuota
# 6. PATCH status-dapur → 200; ulangi → 400
# 7. GET /orders?status=confirmed (harus ada status_dapur)
# 8. GET /dashboard/summary
```

**Uji kompatibilitas FE**

- `VITE_USE_MOCK=false`, `VITE_API_URL=http://localhost:3000/api`, buka halaman: Login → Beranda → Katalog → Input Menu → Pesanan Baru (parse) → Review → Detail → Rekap → Analitik.
- Cek 5 error path: login salah, parse saat menu kosong (`400`), confirm kuota kurang (`409`), edit `sisa_kuota` yang melanggar `sisa_kuota + confirmed_porsi > kuota_awal` (`400`), cancel owner-only (`403` — buat satu user `admin` manual lewat `INSERT` di §7 blueprint untuk mengujinya).

---

## 9. Yang sengaja TIDAK ditambahkan

- ❌ `menu_alias` / endpoint alias menu (kontrak terbaru sudah menghapus).
- ❌ `unique (order_id, daily_menu_id)` (kontrak membolehkan duplikat; FE sudah merge sendiri).
- ❌ Auto-create menu ad-hoc saat confirm.
- ❌ Endpoint agregat pendapatan/menu favorit (FE hitung dari `GET /orders`).
- ❌ Pagination, refresh token, audit log, rate limit, CRUD user.
- ❌ Endpoint `GET /menus/:id`.
- ❌ Perubahan pada AE (`ae/production/`).

Kalau salah satu di atas dibutuhkan, update lampiran dulu — bukan ditambahkan diam-diam.

---

## Lampiran A — Environment tambahan

| Var | Wajib | Default | Catatan |
|---|---|---|---|
| `INVITE_CODE` | Tidak (register mati kalau kosong) | - | dipakai `POST /auth/register` |
| `SEED_ADMIN_USERNAME` | Ya | `admin@kantin.test` | harus format email agar bisa login lewat browser |
| `SEED_ADMIN_PASSWORD` | Ya | `admin123` | min 8 karakter untuk register; seed tidak divalidasi |
| `AI_SERVICE_URL` | Ya | `http://ai:8000` | adapter menambahkan `/api/v1/parse-order` |
| `AI_TIMEOUT_MS` | Tidak | `30000` | lewat = `502` |

`.env.example` wajib memuat `INVITE_CODE` dan `SEED_ADMIN_USERNAME=admin@kantin.test` pada PR yang sama.

---

## Lampiran B — Status sinkronisasi dokumen

**Sudah diperbarui di repo (`fs/docs/`)**

- `ERD_AND_API_CONTRACT.md`: disalin dari lampiran terbaru, lalu ditambah alias `/api` + `/api/health`, login `username|email`, register invite, `POST /menus/bulk`, kontrak AI `POST /api/v1/parse-order`, `status_dapur` + `PATCH`, normalisasi parse, `DUPLICATE_USER`, `catatan_harian` di `GET /menus`, tabel batas nilai, unique nama menu case-insensitive, edge case baru.
- `schema.dbml`: `users.username varchar(150)` + index `lower(username)` (tanpa `UNIQUE` kolom), `orders.status_dapur` + check, `uq_daily_menu_per_date` = `(tanggal, lower(nama_menu))`.
- `init.sql`: `username VARCHAR(150)` + `uq_users_username_lower`, `orders.status_dapur` + `chk_status_dapur`, `uq_daily_menu_per_date` case-insensitive, komentar kolom.
- `BLUEPRINT_BACKEND.md`: **disalin ke repo (`fs/docs/`) dan diselaraskan** dengan kontrak final — layout repo (`fs/backend`, `ae/production`), alias `/api`, login `username|email`, register invite, `POST /menus/bulk`, `PATCH /orders/:id/status-dapur`, adapter AI `/api/v1/parse-order` + normalisasi parse, seed `admin@kantin.test`, `INVITE_CODE`, `catatan_harian` di `GET /menus`, §12 & §13 diperbarui. **Versi di `CAPSTONE 1/docs/` tidak berlaku lagi.**
- Revisi berikutnya (`ERD_AND_API_CONTRACT.md`, `BLUEPRINT_BACKEND.md`): tabel `ai_parse_logs` + riwayat parse AI, blokir cancel untuk `status_dapur = selesai`, dan migrasi lewat node-pg-migrate (`001`, `002`).
- **Belum disinkronkan:** `schema.dbml` masih belum memuat tabel `ai_parse_logs` — tambahkan supaya ERD yang di-generate dari DBML ikut berubah.

**Perlu diketahui**

- Diagram ERD tidak disimpan sebagai PNG di repo. Acuan skema = `schema.dbml` + `init.sql`; kalau butuh gambar untuk laporan, generate ulang dari DBML (`npx @dbml/cli dbml2sql ...` atau dbdiagram.io), jangan pakai screenshot lama.