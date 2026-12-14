# ERD & Kontrak API Backend — Kantin Baiiq MBR (A26-CS265)

Dokumen ini buat pegangan bareng antara **Backend** (Node.js + Express + PostgreSQL), **Frontend** (React.js), dan **AI Service** (Python) sebelum mulai ngoding.

> **Status:** kontrak final repo — revisi 10 Des 2026, ditambah `POST /dashboard/generate-summary` (13 Des 2026). Menggantikan draf lama yang masih memakai `menu_alias`. Perubahan dari lampiran dicatat di [`fs/docs/backend/MERGE_DECISIONS.md`](backend/MERGE_DECISIONS.md).

Acuan: `[Asah 2026] Project Plan - A26-CS265.pdf` & `Dataset-Kantin-Baiiq/README.md`.

**Base URL:** `http://localhost:3000/api/v1` (semua endpoint di dokumen ini memakai prefix `/api/v1`, kecuali alias healthcheck `/health` untuk Docker). Alias kompatibilitas FE: `http://localhost:3000/api` (deprecated).

---

## 1. Alur Komunikasi Antar Service

```mermaid
flowchart LR
    FE["Frontend (React.js)"] -->|"HTTP REST JSON + Bearer JWT"| BE["Backend API (Node.js + Express)"]
    BE -->|"SQL"| DB[("PostgreSQL")]
    BE -->|"POST /api/v1/parse-order & /api/v1/generate-summary (JSON)"| AI["AI Service (Python)"]
```

Alur kerjanya:
1. **Pagi hari:** Admin login, set status operasional dan input menu + kuota hari itu (`POST /api/v1/menus`).
2. **Parse chat WA:** Admin paste teks chat WA di Frontend → Frontend kirim ke Backend (`POST /api/v1/orders/parse`) → Backend lempar ke AI Service Python → hasil ekstraksi balik ke Frontend buat dicek admin. **Tahap parse bersifat read-only terhadap `daily_menus`; `sisa_kuota` belum berubah.**
3. **Konfirmasi pesanan:** Admin cek/edit hasil ekstraksi, lalu klik konfirmasi (`POST /api/v1/orders/confirm` atau `PUT /api/v1/orders/:id/confirm`) → Backend simpan ke PostgreSQL dan **baru pada tahap ini** memotong `sisa_kuota` di dalam satu DB transaction. Kalau stok kurang, seluruh transaksi di-rollback (`409 INSUFFICIENT_QUOTA`).
4. **Pantau dapur:** Frontend ambil data rekap porsi yang harus dimasak hari ini lewat `GET /api/v1/dashboard/summary`.
5. **Ringkasan harian (Gen AI):** Frontend panggil `POST /api/v1/dashboard/generate-summary` → Backend menyusun rekap + catatan khusus dari DB, kirim ke AI Service → AI membuat ringkasan untuk dapur & pemilik lewat Gemini, atau template **fallback** kalau Gemini gagal. Read-only terhadap DB.

> Catatan interpretasi Project Plan Minggu 3 ("langsung mengurangi sisa stok harian"): yang dimaksud "langsung" adalah end-to-end setelah admin menekan konfirmasi — bukan saat parse. Human-in-the-loop tetap ada.

---

## 2. ERD (Skema Database)

Karena menu di Kantin Baiiq ganti setiap hari (*rotating daily menu*), daftar menu tidak dibuat statis permanen tapi nempel ke `tanggal`. Selain itu ada dukungan menu *ad-hoc* (kalau AI nemu menu baru yang belum diinput admin pagi hari), *proxy ordering* (pesanan titipan staf atas nama pelanggan lain), dan antrean `needs_review`.

```mermaid
erDiagram
    USERS {
        uuid id PK
        varchar username
        varchar password_hash
        varchar nama_lengkap
        varchar role
        timestamp created_at
        timestamp updated_at
    }

    USERS ||--o{ ORDERS : "membuat"
    USERS |o--o{ AI_PARSE_LOGS : "memicu"
    DAILY_OPERATIONAL ||..o{ DAILY_MENUS : "mengatur_hari (LOGIS, tanpa FK)"
    DAILY_MENUS ||--o{ ORDER_ITEMS : "direferensikan_oleh"
    ORDERS ||--|{ ORDER_ITEMS : "memiliki"

    DAILY_OPERATIONAL {
        date tanggal PK
        varchar status_operasional
        text catatan_harian
        timestamp updated_at
    }

    DAILY_MENUS {
        uuid id PK
        date tanggal
        varchar nama_menu
        int kuota_awal
        int sisa_kuota
        int harga
        boolean is_ad_hoc
        timestamp created_at
        timestamp updated_at
    }

    ORDERS {
        uuid id PK
        uuid created_by_user_id FK
        date tanggal_pesan
        varchar pengirim_akun
        varchar nama_pemesan_aktual
        text raw_text_wa
        text catatan_transaksi
        varchar metode_antar
        varchar status
        varchar status_dapur
        text alasan_review
        timestamp created_at
        timestamp confirmed_at
        timestamp cancelled_at
    }

    ORDER_ITEMS {
        uuid id PK
        uuid order_id FK
        uuid daily_menu_id FK
        varchar nama_menu
        int jumlah_porsi
        text catatan_item
        int harga_satuan
    }

    AI_PARSE_LOGS {
        uuid id PK
        uuid user_id FK
        date tanggal
        varchar pengirim_akun
        text raw_text_wa
        varchar status
        jsonb response
        text error_message
        timestamp created_at
    }
```

> **Relasi `daily_operational` → `daily_menus` digambar putus-putus karena hanya LOGIS**, bukan FK: `daily_menus.tanggal` = `daily_operational.tanggal`, dan tidak ada baris `daily_operational` untuk tanggal X berarti `BUKA_REGULER`. Jangan menambahkan FK-nya saat scaffold.

Catatan singkat soal tabel:
- **`users`**: akun admin/owner internal. Di-seed saat startup (lihat [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §7); **register invite-gated opsional** (`POST /api/v1/auth/register`) untuk halaman Daftar FE. `username` = handle login (boleh email, `VARCHAR(150)`, dibandingkan case-insensitive). Kalau `INVITE_CODE` kosong, register selalu menolak. User tambahan tetap bisa dibuat manual via SQL/reseed.
- **`daily_operational`**: status buka/tutup kantin per tanggal (`BUKA_REGULER`, `MODE_RAMADAN_PO`, `PO_KHUSUS`, `LIBUR`). Tidak ada row = `BUKA_REGULER`. Status ini **informasional** — tidak memblokir parse/confirm (lihat §5 #21).
- **`daily_menus`**: menu & kuota per tanggal. Kolom `harga` boleh `NULL`. Menu dadakan → `is_ad_hoc = true`. Invariant: `sisa_kuota <= kuota_awal`.
- **`orders`**: `pengirim_akun` = akun pengirim WA (mis. `Pelanggan_5`), `nama_pemesan_aktual` = nama asli (mis. `Bu Lita`, `Melina`). **Status adalah satu-satunya sumber kebenaran**: `needs_review`, `confirmed`, `cancelled` — tidak ada kolom boolean `needs_review` terpisah. `status_dapur` (`diproses`/`selesai`) hanya progres dapur, bukan status pesanan.
- **`orders.created_by_user_id`**: user (admin/owner) yang **pertama kali menyimpan** order (lewat `POST /orders/confirm`, baik `confirmed` maupun `needs_review`). Immutable — `PUT /orders/:id/confirm` tidak menimpanya. **Nullable** untuk data lama/seed/test manual. Diisi backend dari JWT (`req.user.id`), **bukan** dari body request. Tidak diekspos di response API — internal audit only.
- **`order_items`**: `daily_menu_id` **nullable hanya untuk baris berstatus `needs_review`**. Saat pesanan dikonfirmasi, setiap item **wajib** punya `daily_menu_id` valid (lihat §5 edge case). `nama_menu` & `harga_satuan` adalah **snapshot yang diisi server** dari `daily_menus` (lihat §5 #19) — client tidak menentukan harga.
- **`ai_parse_logs`**: riwayat setiap panggilan layanan Gen AI dari `POST /orders/parse` (sukses maupun gagal). `status` = `success` | `failed`. `response` (JSONB) = hasil AI yang sudah dinormalisasi adapter, **sebelum** `daily_menu_id` dicocokkan; `NULL` kalau gagal. `error_message` terisi kalau gagal. `user_id` dari JWT, `ON DELETE SET NULL`. Tabel ini **bukan bagian `init.sql`** — ditambahkan lewat migrasi `002_ai_parse_logs.sql`. Hanya ditulis, belum ada endpoint untuk membacanya (query lewat SQL).

---

## 3. SQL PostgreSQL (versi logis)

> Blok ini = versi logis skema. **Sumber eksekusi final = `init.sql`**, yang juga memuat `CREATE EXTENSION pgcrypto`, function `set_updated_at()`, trigger `updated_at` untuk `users`/`daily_operational`/`daily_menus`, dan `COMMENT ON` untuk dokumentasi inline. Jangan duplicate trigger/extension di sini. Nama constraint di `init.sql` (`uq_daily_menu_per_date`, `uq_users_username_lower`, `chk_*`, `orders_created_by_user_id_fkey` — nama default Postgres untuk FK) dipakai `errorHandler` untuk mapping error; jangan di-rename tanpa update [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §5.4. Tabel `ai_parse_logs` (no. 5 di bawah) **tidak ada di `init.sql`**; ia dibuat oleh migrasi `fs/backend/migrations/002_ai_parse_logs.sql`.

```sql
-- 0. Akun Admin/Owner (seed via env; register invite opsional)
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(150) NOT NULL,   -- unik via uq_users_username_lower (case-insensitive)
    password_hash VARCHAR(255) NOT NULL,
    nama_lengkap VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'admin'
        CONSTRAINT chk_role CHECK (role IN ('admin', 'owner')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX uq_users_username_lower ON users (lower(username));

-- 1. Status Operasional Harian
CREATE TABLE daily_operational (
    tanggal DATE PRIMARY KEY,
    status_operasional VARCHAR(30) NOT NULL DEFAULT 'BUKA_REGULER'
        CHECK (status_operasional IN ('BUKA_REGULER', 'MODE_RAMADAN_PO', 'PO_KHUSUS', 'LIBUR')),
    catatan_harian TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Menu & Kuota Harian
CREATE TABLE daily_menus (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tanggal DATE NOT NULL,
    nama_menu VARCHAR(150) NOT NULL,
    kuota_awal INTEGER NOT NULL CHECK (kuota_awal >= 0),
    sisa_kuota INTEGER NOT NULL CHECK (sisa_kuota >= 0),
    harga INTEGER CHECK (harga IS NULL OR harga >= 0),
    is_ad_hoc BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_sisa_kuota_le_awal CHECK (sisa_kuota <= kuota_awal)
);

CREATE INDEX idx_daily_menus_tanggal ON daily_menus (tanggal);
-- Unik case-insensitive: 'Ayam' dan 'ayam' di tanggal sama = duplikat.
-- Nama index ini dipakai errorHandler (23505) → jangan di-rename.
CREATE UNIQUE INDEX uq_daily_menu_per_date ON daily_menus (tanggal, lower(nama_menu));

-- 3. Header Pesanan
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    tanggal_pesan DATE NOT NULL DEFAULT (NOW() AT TIME ZONE 'Asia/Jakarta')::date,
    pengirim_akun VARCHAR(100),
    nama_pemesan_aktual VARCHAR(100) NOT NULL,
    raw_text_wa TEXT NOT NULL,
    catatan_transaksi TEXT,
    metode_antar VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'confirmed'
        CHECK (status IN ('needs_review', 'confirmed', 'cancelled')),
    status_dapur VARCHAR(10) NOT NULL DEFAULT 'diproses'
        CONSTRAINT chk_status_dapur CHECK (status_dapur IN ('diproses', 'selesai')),
    alasan_review TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    confirmed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ
);

CREATE INDEX idx_orders_tanggal_status ON orders (tanggal_pesan, status);
CREATE INDEX idx_orders_nama_pemesan ON orders (nama_pemesan_aktual);

-- 4. Detail Item Pesanan
CREATE TABLE order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    daily_menu_id UUID REFERENCES daily_menus(id) ON DELETE SET NULL,
    nama_menu VARCHAR(150) NOT NULL,
    jumlah_porsi INTEGER NOT NULL CHECK (jumlah_porsi > 0),
    catatan_item TEXT,
    harga_satuan INTEGER CHECK (harga_satuan IS NULL OR harga_satuan >= 0)
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_menu_id ON order_items (daily_menu_id);

-- 5. Riwayat Panggilan Gen AI (migrasi 002 — BUKAN bagian init.sql)
CREATE TABLE ai_parse_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    tanggal DATE NOT NULL,
    pengirim_akun VARCHAR(100),
    raw_text_wa TEXT NOT NULL,
    status VARCHAR(10) NOT NULL CHECK (status IN ('success','failed')),
    response JSONB,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_parse_logs_created_at ON ai_parse_logs (created_at);
```

> **Catatan constraint aplikasi (bukan DB):**
> - `order_items.daily_menu_id` nullable di level DB, tapi **wajib non-null saat `orders.status = 'confirmed'`** — divalidasi di service + Joi.
> - **Tidak ada tabel `menu_alias`** — AI dikirimi daftar menu harian (`daily_active_menu`) per request, jadi output nama menu harus match kanonik. Kalau tidak match, itu kasus `needs_review` (lihat §5).
> - **Tidak ada unique constraint `(order_id, daily_menu_id)`** — satu order boleh punya 2 baris menu yang sama dengan `catatan_item` berbeda (mis. `Ayam 2 paha` + `Ayam 1 dada`). Service agregasi sum per `daily_menu_id` untuk cek kuota & decrement.

---

## 4. Kontrak REST API

**Base URL (Lokal):** `http://localhost:3000/api/v1`
**Alias kompatibilitas FE:** `http://localhost:3000/api` (router yang sama; dipakai FE `fs/jelita` yang sudah jadi, deprecated)
**Content-Type:** `application/json`
**Auth:** `Authorization: Bearer <jwt>` wajib untuk **semua endpoint kecuali**:
- `GET /api/v1/health` (plus alias `GET /health` dan `GET /api/health`)
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/register` (wajib kode undangan)

Setiap request ber-auth mengecek user di DB: user sudah dihapus → `401 INVALID_TOKEN`. Role yang berlaku adalah role di DB saat itu.

### Konvensi Umum (berlaku untuk SEMUA endpoint — jangan diulang per endpoint)

| Topik | Aturan |
| :--- | :--- |
| **Format tanggal** | String `YYYY-MM-DD`, harus tanggal kalender valid (`2026-02-30` → `400`). Selalu dikembalikan sebagai **string `YYYY-MM-DD`**, bukan ISO datetime. |
| **"Hari ini"** | Selalu WIB (`Asia/Jakarta`). Dipakai sebagai default `?tanggal` di semua `GET` dan default `tanggal_pesan` di confirm. |
| **Timestamp** | ISO 8601 UTC (`2026-12-05T09:16:00.000Z`). FE render ke WIB. |
| **Angka** | JSON number (integer), bukan string. Semua agregat (`COUNT`/`SUM`) dikembalikan sebagai number. |
| **String** | Di-trim server. String opsional kosong (`""`) disimpan sebagai `NULL`. |
| **Field tidak dikenal di body** | Di-strip diam-diam (bukan error). Contoh: `created_by_user_id` yang dikirim client diabaikan. |
| **Path param (`:id`, `:tanggal`)** | `:id` harus UUID, `:tanggal` harus `YYYY-MM-DD` valid. Format salah → `400 VALIDATION_ERROR` (bukan 404/500). |
| **Ukuran body** | Maks 1 MB. JSON rusak / terlalu besar → `400 VALIDATION_ERROR`. |
| **Route tidak dikenal** | `404 NOT_FOUND`. |
| **CORS** | Backend mengizinkan origin dari env `CORS_ORIGIN` (default dev `http://localhost:5173`). |
| **ID di contoh dokumen** | Hanya ilustrasi. Saat tes Postman pakai UUID asli dari response sebelumnya. |

### Batas nilai & panjang (divalidasi Joi)

Berlaku untuk **semua endpoint**. Di luar batas → `400 VALIDATION_ERROR`. Angka ini identik dengan skema Joi di [`BLUEPRINT_BACKEND.md §13`](BLUEPRINT_BACKEND.md) — kalau berubah, ubah di dua tempat.

| Field | Batas |
| :--- | :--- |
| `nama_menu` | 1–150 char (trim) |
| `kuota_awal`, `sisa_kuota` | integer `0`–`10000` |
| `harga` | integer `0`–`10000000`, atau `null` |
| `jumlah_porsi` (per item) | integer `1`–`1000` |
| `items[]` per pesanan | maks `50` baris |
| `menus[]` di `POST /menus/bulk` | `1`–`100` item |
| `catatan_item` | maks `500` char |
| `catatan_transaksi` | maks `1000` char |
| `catatan_harian` | maks `500` char |
| `nama_pemesan_aktual` | 1–100 char |
| `pengirim_akun`, `metode_antar` | maks `100` char |
| `alasan_review` | maks `500` char |
| `forecast_besok` (generate-summary) | string maks `1000` char, object bebas, atau `null` |
| `raw_text_wa` | 1–20000 char |
| `nama` (register) | 1–100 char |
| `email` (register) | format email valid, maks `150` char |
| `password` | login 1–200 char; register 8–200 char |
| `password_lama` (ganti password) | 1–200 char |
| `password_baru` (ganti password) | 8–200 char |

### Format Response

**Sukses:**
```json
{ "success": true, "data": {} }
```

**Error:**
```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_QUOTA",
    "message": "Sisa kuota untuk Ayam Penyet Cabe Ijo tidak mencukupi (tersisa 1, diminta 2).",
    "details": null
  }
}
```

| HTTP Status | Code | Kapan dipakai |
| :--- | :--- | :--- |
| `400` | `VALIDATION_ERROR` | Input kosong/invalid, kuota negatif, format tanggal salah, path param bukan UUID/tanggal, JSON body rusak, `daily_menu_id` kosong saat confirmed, items kosong saat confirmed, `alasan_review` diisi saat status bukan needs_review, transisi status tidak valid, menu bukan milik `tanggal_pesan` order, tidak ada menu untuk tanggal saat parse, invariant `sisa_kuota + confirmed_porsi > kuota_awal` dilanggar |
| `401` | `UNAUTHORIZED` | Tidak ada header Authorization / bukan format `Bearer <token>` |
| `401` | `INVALID_TOKEN` | Token expired / salah / user di token sudah tidak ada di DB (mis. setelah reseed) → FE logout & login ulang |
| `401` | `INVALID_CREDENTIALS` | Login salah (pesan sama untuk username/email salah maupun password salah) |
| `400` | `INVALID_PASSWORD` | `PUT /auth/password` dengan `password_lama` salah (sengaja bukan `401`, supaya FE tidak mengira sesi habis) |
| `403` | `FORBIDDEN` | Role tidak cukup (mis. admin mencoba aksi owner-only) |
| `404` | `NOT_FOUND` | ID menu/order tidak ketemu, `daily_menu_id` di items tidak ada, route tidak dikenal |
| `409` | `INSUFFICIENT_QUOTA` | Stok kurang saat konfirmasi |
| `409` | `DUPLICATE_MENU` | Nama menu dobel di tanggal yang sama |
| `409` | `DUPLICATE_USER` | Register dengan email/username yang sudah ada |
| `409` | `MENU_IN_USE` | Hapus menu yang sudah dipakai di order `confirmed` |
| `500` | `INTERNAL_ERROR` | Server error (fallback; pesan generik, detail hanya di log server) |
| `502` | `AI_SERVICE_ERROR` | Service AI Python down / timeout / balasan tidak sesuai kontrak |

### Objek Order (dipakai berulang)

Dipakai oleh response `POST /orders/confirm`, `PUT /orders/:id/confirm`, `GET /orders` (per elemen), dan `GET /orders/:id` (+ `raw_text_wa`). `created_by_user_id` **tidak pernah** diekspos.

```json
{
  "id": "99998888-7777-6666-5555-444433332222",
  "tanggal_pesan": "2026-12-05",
  "pengirim_akun": "Pelanggan_5",
  "nama_pemesan_aktual": "Melina",
  "catatan_transaksi": "alamat mbr f9/33",
  "metode_antar": "Antar MBR",
  "status": "confirmed",
  "status_dapur": "diproses",
  "alasan_review": null,
  "created_at": "2026-12-05T09:15:58.000Z",
  "confirmed_at": "2026-12-05T09:16:00.000Z",
  "cancelled_at": null,
  "items": [
    {
      "id": "aaaa1111-bbbb-2222-cccc-333344445555",
      "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
      "nama_menu": "Ayam Penyet Cabe Ijo",
      "jumlah_porsi": 2,
      "catatan_item": "paha",
      "harga_satuan": 18000
    }
  ]
}
```

Urutan `items`: `nama_menu ASC, id ASC` (deterministik, **bukan** urutan input — tabel tidak punya kolom urutan).

---

### 4.1 Healthcheck

#### `GET /api/v1/health`
Alias tanpa versi: `GET /health` (dipakai Docker healthcheck) dan `GET /api/health` (alias FE `/api`). Cek server & koneksi PostgreSQL (`SELECT 1`).

**`200 OK`:**
```json
{
  "success": true,
  "data": {
    "status": "ok",
    "database": "connected",
    "timestamp": "2026-12-05T13:35:00.000Z"
  }
}
```

**`503 Service Unavailable`** (DB tidak terjangkau; khusus endpoint health, satu-satunya pemakaian 503):
```json
{ "success": false, "error": { "code": "INTERNAL_ERROR", "message": "Database tidak terhubung", "details": null } }
```

---

### 4.2 Autentikasi

#### `POST /api/v1/auth/login`
Login admin/owner. Body menerima `username` **atau** `email` — keduanya diperlakukan sebagai handle login yang sama (`users.username`, dibandingkan case-insensitive). FE `fs/jelita` mengirim `email`.

**Request:**
```json
{ "email": "admin@kantin.test", "password": "admin123" }
```
> Bisa juga `{"username": "admin@kantin.test", "password": "admin123"}`. Seed default memakai username berformat email supaya bisa diketik di input `type="email"` FE.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "user": {
      "id": "0a1b2c3d-...",
      "username": "admin@kantin.test",
      "nama_lengkap": "Admin Kantin",
      "role": "owner"
    }
  }
}
```

Gagal → `401 INVALID_CREDENTIALS` (pesan identik untuk user tidak ada maupun password salah).

**JWT payload:** `{ id, role }`, expiry dari env `JWT_EXPIRES_IN` (default `7d`). **Validasi body:** `username` atau `email` wajib string non-kosong (salah satu), `password` wajib string non-kosong.

#### `POST /api/v1/auth/register`
Register akun staf dengan **kode undangan** (env `INVITE_CODE`). Dipakai halaman Daftar FE. Kalau `INVITE_CODE` kosong, endpoint selalu menolak.

**Request:**
```json
{ "nama": "Staf Kantin", "email": "staf@kantin.test", "password": "rahasia123", "kode_undangan": "BAIIQ2026" }
```

**Aturan:**
- `nama` wajib 1–100 char; `email` wajib valid maks 150; `password` wajib min 8 char; `kode_undangan` wajib.
- `username = lower(email)`, `nama_lengkap = nama`, `role = 'owner'` (FE belum punya UI role; tombol owner-only harus tetap jalan).
- Kode undangan salah / `INVITE_CODE` kosong → `400 VALIDATION_ERROR` ("Kode undangan salah.").
- Email/username sudah ada → `409 DUPLICATE_USER`.

**Response `201 Created`:** sama dengan login — `{ token, user }` (`user` tanpa `password_hash`).

#### `GET /api/v1/auth/me`
Ambil data user dari token (query DB by `req.user.id`). Response `200` berisi objek `user` (`id`, `username`, `nama_lengkap`, `role` — tanpa `password_hash`). User tidak ada di DB → `401 INVALID_TOKEN`.

#### `PUT /api/v1/auth/password`
Ganti password user yang sedang login. **Bukan** alur "lupa password": tidak ada reset lewat email, OTP, atau tautan. Wajib header `Authorization: Bearer <jwt>`; user diambil dari token (bukan dari body). Dipakai form Ganti Password di halaman Profile FE.

**Request:**
```json
{ "password_lama": "kantin123", "password_baru": "kantinBaru123" }
```

**Aturan:**
- `password_lama` wajib string 1–200 char; `password_baru` wajib string 8–200 char.
- `password_lama` diverifikasi dengan `bcrypt.compare` terhadap hash di DB. Salah → `400 INVALID_PASSWORD` (**bukan** `401`, supaya FE tidak menganggap sesi habis lalu logout).
- `password_baru` di-hash `bcrypt` (cost 10), lalu `users.password_hash` di-update. `updated_at` diperbarui trigger.
- User di token sudah tidak ada → `401 INVALID_TOKEN`. Token tidak ada/expired → `401 UNAUTHORIZED`/`INVALID_TOKEN`.
- Field lain di body di-strip; `role` dan `username` tidak berubah.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": { "message": "Password berhasil diubah." }
}
```

> JWT yang sudah terbit **tetap valid** sampai masa berlakunya habis (`JWT_EXPIRES_IN`, default `7d`) karena belum ada token blacklist/revoke. User tidak otomatis logout setelah ganti password; FE cukup menampilkan notifikasi sukses.

---

### 4.3 Status Operasional & Menu Harian

#### `PUT /api/v1/operational/:tanggal`
**Upsert** status kantin di tanggal tertentu (`YYYY-MM-DD`): kalau row untuk tanggal itu belum ada → dibuat; kalau sudah ada → di-update (`INSERT ... ON CONFLICT (tanggal) DO UPDATE`). Selalu balas `200 OK` (bukan 201), baik create maupun update. Admin & owner sama-sama boleh.

Semantik **replace penuh**: `catatan_harian` yang tidak dikirim → jadi `NULL`.

**Validasi Joi:** `status_operasional` wajib, salah satu `BUKA_REGULER`, `MODE_RAMADAN_PO`, `PO_KHUSUS`, `LIBUR`. `catatan_harian` opsional, string maks 500 atau `null`.

**Request:**
```json
{
  "status_operasional": "BUKA_REGULER",
  "catatan_harian": "PO dibuka sampai jam 11.00 WIB"
}
```

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-05",
    "status_operasional": "BUKA_REGULER",
    "catatan_harian": "PO dibuka sampai jam 11.00 WIB",
    "updated_at": "2026-12-05T08:00:00.000Z"
  }
}
```

---

#### `GET /api/v1/menus?tanggal=YYYY-MM-DD`
Ambil daftar menu & sisa kuota. Kalau `?tanggal` kosong → **hari ini WIB**, yaitu `(NOW() AT TIME ZONE 'Asia/Jakarta')::date` (konsisten dengan default `orders.tanggal_pesan`). `status_operasional` = `BUKA_REGULER` dan `catatan_harian` = `null` kalau tidak ada row di `daily_operational`. Menu diurutkan `created_at ASC, nama_menu ASC`. Tidak ada menu → `menus: []` (tetap `200`).

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-05",
    "status_operasional": "BUKA_REGULER",
    "catatan_harian": "PO dibuka sampai jam 11.00 WIB",
    "menus": [
      {
        "id": "b1a2c3d4-1111-2222-3333-444455556666",
        "tanggal": "2026-12-05",
        "nama_menu": "Ayam Penyet Cabe Ijo",
        "kuota_awal": 20,
        "sisa_kuota": 15,
        "harga": 18000,
        "is_ad_hoc": false
      }
    ]
  }
}
```

> **Tidak ada `GET /api/v1/menus/:id`.** List per tanggal sudah memuat semua field menu; FE tidak butuh endpoint detail.

---

#### `POST /api/v1/menus`
Tambah menu baru. `sisa_kuota` otomatis = `kuota_awal`. Admin & owner boleh.

**Validasi Joi:** `tanggal` wajib (`YYYY-MM-DD`); `nama_menu` wajib, trim, 1–150 char; `kuota_awal` wajib integer `0`–`10000`; `harga` opsional integer `0`–`10000000` atau `null` (default `null`); `is_ad_hoc` opsional boolean (default `false`). Batas lengkap: lihat tabel **Batas nilai & panjang** di §4.

**Request:**
```json
{
  "tanggal": "2026-12-05",
  "nama_menu": "Ayam Penyet Cabe Ijo",
  "kuota_awal": 20,
  "harga": 18000,
  "is_ad_hoc": false
}
```

**Response `201 Created`:** objek menu (`id`, `tanggal`, `nama_menu`, `kuota_awal`, `sisa_kuota`, `harga`, `is_ad_hoc`).

**Error:** kalau `(tanggal, lower(nama_menu))` sudah ada → `409 DUPLICATE_MENU` (catch pg error `23505` dengan `constraint = 'uq_daily_menu_per_date'`). Perbandingan nama **case-insensitive** setelah trim (`Ayam` = `ayam`) — index uniknya `(tanggal, lower(nama_menu))`, jadi selaras dengan pencocokan nama hasil AI yang juga case-insensitive.

---

#### `POST /api/v1/menus/bulk`
Simpan banyak menu sekaligus (dipakai halaman Input Menu Harian FE). Admin & owner boleh. **Satu transaksi: satu gagal = semua batal.**

**Validasi Joi:** `tanggal` wajib (`YYYY-MM-DD`); `menus` wajib array 1–100 item; tiap item memakai validasi `POST /menus` (`nama_menu`, `kuota_awal`, `harga`, `is_ad_hoc`). `sisa_kuota = kuota_awal`.

**Request:**
```json
{
  "tanggal": "2026-12-05",
  "menus": [
    { "nama_menu": "Ayam Penyet Cabe Ijo", "kuota_awal": 20, "harga": 18000 },
    { "nama_menu": "Sop Kimlo", "kuota_awal": 12, "harga": 10000 }
  ]
}
```

**Response `201 Created`:**
```json
{
  "success": true,
  "data": {
    "menus": [
      { "id": "b1a2c3d4-...", "tanggal": "2026-12-05", "nama_menu": "Ayam Penyet Cabe Ijo", "kuota_awal": 20, "sisa_kuota": 20, "harga": 18000, "is_ad_hoc": false }
    ]
  }
}
```

**Error:** ada nama dobel di tanggal itu → `409 DUPLICATE_MENU`, seluruh batch di-rollback (pesan menyebut nama menu).

---

#### `PUT /api/v1/menus/:id`
Edit menu / sesuaikan kuota manual. Admin & owner boleh, **kecuali** mengirim `kuota_awal` (owner-only).

**Field yang bisa diubah (hanya ini):**
- `kuota_awal` (owner-only — mengurangi/menambah kuota total; berlaku walau nilainya sama dengan yang lama, selama field-nya dikirim)
- `sisa_kuota`
- `harga` (mengubah harga **tidak** mengubah `harga_satuan` di order yang sudah tersimpan — itu snapshot)

**Field immutable (tidak bisa diubah, di-strip):**
- `nama_menu`, `tanggal`, `is_ad_hoc` — kalau salah input, `DELETE` + `POST` ulang.

**Validasi Joi (route-level):**
- Minimal salah satu dari `kuota_awal`, `sisa_kuota`, `harga` harus ada di body (`Joi.object().min(1)` setelah strip).
- `kuota_awal`/`sisa_kuota`: integer `0`–`10000`.
- `harga`: integer `0`–`10000000` atau `null` (`null` = hapus harga).

**Validasi wajib (di service, dalam transaction):**

Alur:
```
1. pool.connect() → BEGIN
2. row = menuRepo.findByIdForUpdate(id, client)       ← SELECT ... FOR UPDATE
   kalau null → throw 404 NOT_FOUND
3. Role check (owner-only untuk ubah kuota_awal):
   if (body.kuota_awal !== undefined && req.user.role !== 'owner')
     → throw 403 FORBIDDEN
4. Hitung state final:
   final_kuota_awal = body.kuota_awal ?? row.kuota_awal
   final_sisa_kuota = body.sisa_kuota ?? row.sisa_kuota
   final_harga      = body.harga !== undefined ? body.harga : row.harga
                      (null adalah nilai valid; JANGAN pakai ??)
5. Basic check:
   final_kuota_awal >= 0 && final_sisa_kuota >= 0
   final_sisa_kuota <= final_kuota_awal
   final_harga IS NULL OR final_harga >= 0
6. Invariant check (KRITIS — berlaku untuk state final, bukan hanya
   saat kuota_awal berubah):
   confirmed_porsi = menuRepo.sumConfirmedPorsi(id, client)
   if (final_sisa_kuota + confirmed_porsi > final_kuota_awal)
     → throw 400 VALIDATION_ERROR:
       "sisa_kuota (X) + confirmed_porsi (Y) melebihi kuota_awal (Z).
        Cancel order confirmed dulu sebelum menaikkan sisa_kuota
        atau menurunkan kuota_awal."
7. UPDATE daily_menus SET kuota_awal=..., sisa_kuota=..., harga=...
8. COMMIT
```

**Response `200 OK`:** objek menu terbaru.

---

#### `DELETE /api/v1/menus/:id`
Hapus menu harian. **Owner-only.**

**Validasi (di service, dalam transaction — lock dulu supaya tidak race dengan confirm):**
- `BEGIN` → `findByIdForUpdate(id)`; null → `404 NOT_FOUND`.
- Cek `COUNT(*) FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE oi.daily_menu_id = :id AND o.status = 'confirmed'`.
- Kalau **> 0** → `409 MENU_IN_USE` dengan message: *"Menu ini dipakai di N order confirmed. Cancel order tersebut dulu atau biarkan menunya."* (karena `ON DELETE SET NULL` akan melanggar invariant "confirmed items must have daily_menu_id").
- Order `needs_review` / `cancelled` **tidak** memblokir — `daily_menu_id` di sana boleh jadi `NULL`.
- Lolos → `DELETE` → `COMMIT`.

**Response `200 OK`:**
```json
{ "success": true, "data": { "deleted_id": "b1a2c3d4-..." } }
```

**Response `409 Conflict`:**
```json
{
  "success": false,
  "error": {
    "code": "MENU_IN_USE",
    "message": "Menu ini dipakai di 3 order confirmed. Cancel order tersebut dulu atau biarkan menunya.",
    "details": { "confirmed_order_count": 3 }
  }
}
```

---

### 4.4 AI Order Parser (Frontend ↔ Backend ↔ AI Python)

#### `POST /api/v1/orders/parse` *(Frontend → Backend)*
Backend terima teks WA mentah, ambil daftar menu hari itu, kirim ke AI Python, lalu **mencocokkan** nama menu hasil AI ke `daily_menu_id`. **Tidak mengubah kuota.** Admin & owner boleh.

**Validasi Joi:** `tanggal` wajib (`YYYY-MM-DD`); `raw_text_wa` wajib string non-kosong maks 20000 char; `pengirim_akun` opsional string maks 100 / `null`.

**Riwayat AI:** setiap panggilan ke layanan AI dicatat di `ai_parse_logs` — `success` (dengan hasil AI) atau `failed` (dengan pesan error, termasuk saat respons `502 AI_SERVICE_ERROR`). Pre-check menu kosong (`400`) tidak memanggil AI, jadi tidak dicatat. Kalau penyimpanan log gagal, parse tetap berjalan dan response ke FE tidak berubah.

**Pre-check:** kalau `daily_menus` untuk `tanggal` kosong → `400 VALIDATION_ERROR`:
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Belum ada menu untuk tanggal 2026-12-05. Input menu dulu via POST /api/v1/menus sebelum parse.",
    "details": null
  }
}
```

**Request FE → Backend (kalau pre-check lolos):**
```json
{
  "tanggal": "2026-12-05",
  "pengirim_akun": "Pelanggan_5",
  "raw_text_wa": "*Melina - MBR F9/33*\nAyam penyet cb ijo 2 paha\nKembung balado 2\nSop kimlo 1\nMartabak telor 3"
}
```

**Request Backend → AI Python (`POST {AI_SERVICE_URL}/api/v1/parse-order`):**
```json
{
  "pesan": "...",
  "pengirim": "Pelanggan_5",
  "daily_active_menu": ["Ayam Penyet Cabe Ijo", "Kembung Balado", "Sop Kimlo", "Martabak Telur"]
}
```
> Ini kontrak **aktual** `ae/production/api/main.py`. Lampiran lama menulis `POST {AI_SERVICE_URL}/parse` dengan `raw_text_wa`/`pengirim_akun`/`daily_menus`; adapter backend (`fs/backend/src/services/ai.service.js`) yang menerjemahkan. Field `tanggal`, `waktu`, dan `context_messages` opsional dan belum dipakai FE.

**Response AI Python → Backend** (kontrak untuk tim AI): HTTP `200` dengan JSON **polos tanpa pembungkus `success/data`**:
```json
{
  "is_order": true,
  "nama_pemesan": "Melina",
  "items": [
    { "nama_menu": "Ayam Penyet Cabe Ijo", "jumlah_porsi": 2, "catatan_item": "paha" }
  ],
  "catatan_transaksi": "alamat mbr f9/33",
  "metode_antar_terdeteksi": "Antar MBR",
  "needs_review": false,
  "alasan_review": null
}
```
Aturan untuk AI: `items[].nama_menu` sedapat mungkin memakai string dari `daily_active_menu` (AE melakukan *fuzzy snapping* + `norm_nama_menu()` yang menghasilkan Title Case). Kalau tidak ada yang cocok, isi teks asli dari chat (jangan ngarang nama kanonik); backend yang mencocokkan ke DB secara **case-insensitive**. Bukan pesanan → `is_order: false`, `items: []`, field lain `null`.

Aturan porsi untuk AI: `items[].jumlah_porsi` wajib integer `>= 1`. Untuk nominal rupiah (`"10k"`, `"20k"`), AE saat ini mempertahankan item dengan `jumlah_porsi: 1`, `catatan_item` berisi nominal, `needs_review: true`, dan `alasan_review: "nominal_rupiah"` — backend meneruskan perilaku ini (tidak membuang item). `alasan_review` bisa berisi beberapa alasan digabung koma (mis. `"nominal_rupiah, low_confidence"`).

**Penanganan di backend (axios timeout = `AI_TIMEOUT_MS`, default 30000):** error jaringan, timeout, status non-2xx, atau body tanpa `is_order` (boolean) / `items` (array berisi objek dengan `nama_menu` string dan `jumlah_porsi` integer `>= 1`) → `502 AI_SERVICE_ERROR`. Selain itu backend membungkus hasilnya:

**Response Backend → FE `200 OK`:**
```json
{
  "success": true,
  "data": {
    "is_order": true,
    "nama_pemesan": "Melina",
    "items": [
      { "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666", "nama_menu": "Ayam Penyet Cabe Ijo", "jumlah_porsi": 2, "catatan_item": "paha" },
      { "daily_menu_id": null, "nama_menu": "Gado gado", "jumlah_porsi": 1, "catatan_item": null }
    ],
    "catatan_transaksi": "alamat mbr f9/33",
    "metode_antar_terdeteksi": "Antar MBR",
    "needs_review": false,
    "alasan_review": null
  }
}
```

**Enrichment `daily_menu_id` (dilakukan backend, bukan FE):** backend mencocokkan `items[].nama_menu` ke `daily_menus` tanggal tsb secara **case-insensitive + trim** (bukan exact case-sensitive, karena AE menormalkan nama ke Title Case). Kalau cocok → `daily_menu_id` diisi dan `nama_menu` diganti nama kanonik DB; tidak ketemu → `null`. FE tidak perlu mencocokkan nama sendiri.

**Normalisasi `needs_review` (dilakukan backend):** setelah enrichment, kalau `is_order: true` dan (`items` kosong **atau** ada item dengan `daily_menu_id: null`) dan AI tidak men-set `needs_review`, backend men-set `needs_review: true` dan mengisi `alasan_review` default (`"Item tidak terbaca dari chat"` / `"Menu tidak ada di daftar hari ini"`). FE cukup memakai flag ini untuk pre-set status form.

> **Mapping ke DB:** `needs_review` & `alasan_review` di response parse **hanya dipakai FE** untuk pre-set form. Backend tidak menyimpan boolean terpisah — yang tersimpan hanya `orders.status` & `orders.alasan_review` dari payload `confirm`.

---

### 4.5 Simpan, Konfirmasi, Review, & Batal Pesanan

#### `POST /api/v1/orders/confirm`
- `status: "confirmed"`: DB transaction, agregasi sum `jumlah_porsi` per `daily_menu_id`, cek `sisa_kuota` per menu, kurang → rollback `409 INSUFFICIENT_QUOTA`. Kalau aman, decrement per menu sebesar total sum, lalu insert semua items.
- `status: "needs_review"`: simpan tanpa memotong kuota. `daily_menu_id` boleh `null`, items boleh kosong.

**Validasi Joi (route-level) — skema lengkap ada di [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §13:**

1. `status` **wajib** salah satu dari `'confirmed'` atau `'needs_review'`. `'cancelled'` **DITOLAK** di POST — pembatalan hanya via `POST /orders/:id/cancel`.
2. `nama_pemesan_aktual` **wajib** string non-kosong (maks 100) untuk **kedua** status. Kalau nama tidak terdeteksi, FE mengisi placeholder (mis. `"Tidak diketahui"`).
3. `raw_text_wa` wajib non-kosong. `tanggal_pesan` opsional — kalau kosong, server pakai **hari ini WIB**.
4. `items` wajib `min(1)` kalau `status = 'confirmed'`; boleh kosong (`[]`) kalau `status = 'needs_review'`. Maks 50 item.
5. Setiap `items[].daily_menu_id` wajib UUID valid kalau `status = 'confirmed'`; boleh `null`/`undefined` kalau `status = 'needs_review'`.
6. `items[].jumlah_porsi` integer `1`–`1000`.
7. **`items[].nama_menu`**: **opsional** kalau `daily_menu_id` terisi (server menimpa dengan nama kanonik dari DB — nilai dari client diabaikan). **Wajib** (non-kosong) kalau `daily_menu_id` `null` (hanya mungkin di `needs_review`).
8. `alasan_review` boleh string non-empty, `null`, atau tidak dikirim saat `status = 'needs_review'`; kalau kosong server mengisi default `"Dicek manual oleh admin"`. Wajib `null`, `""`, atau tidak dikirim kalau `status = 'confirmed'`.
9. **Tidak** ada `distinct()` pada `daily_menu_id` — duplikat diizinkan (lihat #10 di §5).
10. Field `needs_review` (boolean) yang masih dikirim FE **di-strip** — sumber kebenaran tetap `status`.

**Validasi bisnis di service (dalam transaction):**
- Setiap `daily_menu_id` harus ada → kalau tidak: `404 NOT_FOUND`.
- Setiap menu harus milik tanggal pesanan (`daily_menus.tanggal = tanggal_pesan`) → kalau tidak: `400 VALIDATION_ERROR` (lihat §5 #20). Berlaku juga untuk `needs_review` yang membawa `daily_menu_id`.
- `sisa_kuota < sum per menu` (hanya `confirmed`) → `409 INSUFFICIENT_QUOTA`.

**Pengisian snapshot item oleh server (lihat §5 #19):**
- Item dengan `daily_menu_id` → `order_items.nama_menu = daily_menus.nama_menu`, `order_items.harga_satuan = daily_menus.harga` (bisa `NULL`).
- Item tanpa `daily_menu_id` (hanya `needs_review`) → `nama_menu` dari client, `harga_satuan = NULL`.

**Request (`status: "confirmed"`):**
```json
{
  "tanggal_pesan": "2026-12-05",
  "pengirim_akun": "Pelanggan_5",
  "nama_pemesan_aktual": "Melina",
  "raw_text_wa": "...",
  "catatan_transaksi": "alamat mbr f9/33",
  "metode_antar": "Antar MBR",
  "status": "confirmed",
  "alasan_review": null,
  "items": [
    {
      "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
      "jumlah_porsi": 2,
      "catatan_item": "paha"
    }
  ]
}
```

**Request (`status: "needs_review"`, menu ad-hoc belum dibuat):**
```json
{
  "pengirim_akun": "Pelanggan_9",
  "nama_pemesan_aktual": "Bu Lita",
  "raw_text_wa": "...",
  "status": "needs_review",
  "alasan_review": "Pesanan nominal 20k, menu belum ditentukan",
  "items": [
    { "daily_menu_id": null, "nama_menu": "Gado gado", "jumlah_porsi": 1, "catatan_item": null }
  ]
}
```

> **`created_by_user_id` tidak ada di body request.** Backend mengambil user id dari JWT (`req.user.id`) lalu mengisi kolom `orders.created_by_user_id` saat insert. FE **tidak** perlu kirim field ini.

**Response `201 Created`:** **Objek Order** (lihat awal §4) — contoh `confirmed` ada di sana. Order baru selalu `status_dapur: "diproses"`. Untuk `needs_review`: `confirmed_at: null`, `alasan_review` terisi, item ad-hoc punya `daily_menu_id: null` & `harga_satuan: null`.

**Error cases di dalam transaction (semua rollback):**
- `daily_menu_id` di items tidak ada di `daily_menus` → `404 NOT_FOUND` ("Menu X tidak ditemukan").
- Menu beda tanggal dengan `tanggal_pesan` → `400 VALIDATION_ERROR`.
- `sisa_kuota < sum per menu` → `409 INSUFFICIENT_QUOTA` (`details`: `{ "nama_menu", "sisa_kuota", "diminta" }`).

> **Tidak ada idempotency key di MVP.** Klik ganda "Konfirmasi" akan membuat 2 order (dan memotong kuota 2×). **FE wajib** men-disable tombol saat request berjalan. Kalau terlanjur dobel → owner cancel salah satunya (kuota otomatis kembali; hanya selama belum ditandai selesai dimasak). Lihat [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §12.

---

#### `PUT /api/v1/orders/:id/confirm`
Konfirmasi pesanan dari antrean `needs_review` setelah admin koreksi.

**Aturan:**
- `orders.status` **harus** `needs_review` saat request masuk. Kalau bukan → `400 VALIDATION_ERROR` ("Pesanan sudah berstatus X, tidak bisa dikonfirmasi ulang").
- Body hanya berisi field yang bisa berubah (skema di [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §13): `nama_pemesan_aktual` (wajib), `catatan_transaksi`, `metode_antar`, `status` (wajib `"confirmed"` — kalau mau tetap `needs_review`, tidak perlu update), `alasan_review` (wajib `null`, `""`, atau tidak dikirim), `items` (min 1, semua `daily_menu_id` wajib UUID valid, aturan `nama_menu` sama seperti POST).
- Field immutable (`tanggal_pesan`, `pengirim_akun`, `raw_text_wa`, `created_by_user_id`) **di-strip** kalau dikirim — FE aman mengirim ulang seluruh payload form.
- Validasi bisnis sama dengan POST, dengan `tanggal_pesan` diambil dari **order yang tersimpan**.

**Field `orders` yang di-update (hanya ini):**
- `nama_pemesan_aktual`
- `catatan_transaksi`
- `metode_antar`
- `status` → `'confirmed'`
- `alasan_review` → `NULL`
- `confirmed_at` → `NOW()`

`catatan_transaksi` & `metode_antar` bersifat **replace penuh**: tidak dikirim, `null`, atau `""` → `NULL`.

**Strategi replace items:**
- `DELETE FROM order_items WHERE order_id = $1` lalu `INSERT` semua items dari payload (snapshot `nama_menu`/`harga_satuan` diisi ulang server dari menu saat ini).
- Di dalam transaction yang sama dengan decrement kuota.

**Response `200 OK`:** **Objek Order** `confirmed`.

---

#### `PATCH /api/v1/orders/:id/status-dapur`
Tandai pesanan selesai diproses dapur. Dipakai halaman Detail & Rekap FE. Admin & owner boleh. Satu arah: hanya `diproses → selesai`, hanya untuk order `status = 'confirmed'`.

**Request:**
```json
{ "status_dapur": "selesai" }
```

**Aturan:**
- Order tidak ada → `404 NOT_FOUND`.
- Order ada tapi bukan `confirmed` / sudah `selesai` → `400 VALIDATION_ERROR` ("Pesanan ini sudah selesai atau belum dikonfirmasi.").
- Sukses → `200 OK` `{ "id": "...", "status": "confirmed", "status_dapur": "selesai" }`.
- Tidak ada transisi balik ke `diproses`; tidak mengubah `status` pesanan/kuota.
- Setelah `selesai`, pesanan **tidak bisa dibatalkan** (`POST /orders/:id/cancel` → `400`), karena porsinya sudah dimasak.

---

#### `GET /api/v1/orders?tanggal=YYYY-MM-DD&status=confirmed`
Filter `tanggal` dan/atau `status` (`needs_review` | `confirmed` | `cancelled`), keduanya opsional:

| `tanggal` | `status` | Hasil |
| :--- | :--- | :--- |
| ada | ada/kosong | filter sesuai |
| kosong | kosong | **hari ini WIB**, semua status |
| kosong | ada | **semua tanggal** dengan status itu (mis. antrean `needs_review` lintas hari) |

Urutan `created_at DESC`, **maksimal 200 baris** (cukup untuk MVP; tidak ada pagination). `total` = jumlah baris yang dikembalikan.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "total": 1,
    "orders": [ { "...Objek Order tanpa raw_text_wa..." } ]
  }
}
```

---

#### `GET /api/v1/orders/:id`
Detail lengkap satu pesanan: **Objek Order + `raw_text_wa`**. Tidak ketemu → `404 NOT_FOUND`.

---

#### `POST /api/v1/orders/:id/cancel`
Batalkan pesanan. **Owner-only (semua status — confirmed maupun needs_review).** Tanpa body.

Alasan owner-only untuk semua status: cancel `confirmed` mengembalikan kuota (bisa disalahgunakan); cancel `needs_review` menghapus pesanan dari antrean (bisa menghilangkan pesanan yang seharusnya diproses). Satu aturan, tidak ada pengecualian.

**Aturan:**
- Kalau `orders.status` sudah `cancelled` → `400 VALIDATION_ERROR` ("Pesanan sudah dibatalkan").
- Kalau `orders.status_dapur = selesai` (sudah selesai dimasak) → `400 VALIDATION_ERROR` ("Pesanan sudah selesai dimasak, tidak bisa dibatalkan"). Status dan kuota tidak berubah.
- Kalau `orders.status = needs_review` → langsung `cancelled`, tidak restore kuota (belum pernah dipotong), set `cancelled_at = NOW()`. Response: `quota_restored: false`.
- Kalau `orders.status = confirmed` → restore kuota per menu (agregasi sum per `daily_menu_id` kalau ada duplikat), set `cancelled_at = NOW()`. Response: `quota_restored: true`.
- `alasan_review` & `order_items` **tidak dihapus** saat cancel (jejak audit).

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "id": "99998888-7777-6666-5555-444433332222",
    "status": "cancelled",
    "quota_restored": true
  }
}
```

---

### 4.6 Dashboard Ringkasan Dapur

#### `GET /api/v1/dashboard/summary?tanggal=YYYY-MM-DD`
Rekap untuk dapur. `tanggal` opsional (default **hari ini WIB**). Admin & owner boleh.

**Definisi:**
- `total_confirmed` = `COUNT` order `status='confirmed'` dengan `tanggal_pesan = tanggal`.
- `total_needs_review` = `COUNT` order `status='needs_review'` dengan `tanggal_pesan = tanggal`.
- `total_porsi_terpesan` = `SUM(jumlah_porsi)` seluruh item dari order `confirmed` di tanggal itu (`0` kalau kosong).
- `rekap_dapur_per_menu` = **semua menu** di `daily_menus` untuk tanggal itu (menu tanpa pesanan tetap muncul dengan `total_porsi_dipesan: 0`), diurutkan `nama_menu ASC`. Tidak ada menu → `[]`.
- Semua angka bertipe number (bukan string).

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-05",
    "ringkasan_pesanan": {
      "total_confirmed": 12,
      "total_needs_review": 2,
      "total_porsi_terpesan": 34
    },
    "rekap_dapur_per_menu": [
      {
        "daily_menu_id": "b1a2c3d4-...",
        "nama_menu": "Ayam Penyet Cabe Ijo",
        "total_porsi_dipesan": 5,
        "kuota_awal": 20,
        "sisa_kuota": 15
      }
    ]
  }
}
```

#### `POST /api/v1/dashboard/generate-summary`
Ringkasan harian untuk **dapur** dan **pemilik**, dibuat AI (Gemini) dengan **fallback template** kalau Gemini gagal. Admin & owner boleh. **Read-only**: tidak mengubah data apa pun dan tidak memotong kuota.

**Body (semua opsional):**
```json
{
  "tanggal": "2026-12-13",
  "forecast_besok": {
    "tanggal": "2026-12-14",
    "estimasi_pesanan": 15,
    "estimasi_porsi": 40,
    "catatan": "Hari Senin cenderung padat di jam 08.00-09.59 WIB."
  }
}
```
- `tanggal`: `YYYY-MM-DD`, default **hari ini WIB**.
- `forecast_besok`: prediksi permintaan besok dari tim DS. Boleh string (maks 1000 char), object bebas (bentuk yang dikenali AI: `tanggal`, `estimasi_pesanan`, `estimasi_porsi`, `catatan`), atau `null`/tidak dikirim.
- Field lain **di-strip**, termasuk `catatan_khusus` kiriman client: backend mengisinya sendiri dari DB supaya angka ringkasan selalu cocok dengan `GET /dashboard/summary`.

**Yang dikirim backend ke AI** (`POST {AI_SERVICE_URL}/api/v1/generate-summary`):

| Field | Isi |
| :--- | :--- |
| `tanggal` | sama dengan body / hari ini WIB |
| `ringkasan_pesanan` | sama persis dengan `GET /dashboard/summary` |
| `rekap_dapur_per_menu` | sama persis dengan `GET /dashboard/summary` (boleh `[]`) |
| `catatan_khusus` | array dari item order `confirmed` di tanggal itu: `nama_pemesan`, `nama_menu`, `jumlah_porsi`, `catatan_item`, `catatan_transaksi`, `metode_antar` (nilai kosong = `null`). Maks `500` baris, urut `created_at`. Tidak ada pesanan → `[]` |
| `forecast_besok` | dari body, default `null` |

`raw_text_wa`, `pengirim_akun`, dan harga **tidak** dikirim.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-13",
    "ringkasan_dapur": "Total 34 porsi dari 12 pesanan terkonfirmasi pada 2026-12-13: Ayam Penyet Cabe Ijo 18 porsi dan Sop Kimlo 16 porsi. Perhatian dapur untuk Melina: Ayam Penyet Cabe Ijo 2 porsi (paha, sambal dipisah, Antar MBR).",
    "ringkasan_pemilik": "Per 2026-12-13 tercatat 12 pesanan terkonfirmasi (34 porsi) dan 2 pesanan masih perlu review admin. Menu Sop Kimlo sudah habis (sisa 0) dan Ayam Penyet Cabe Ijo menipis (sisa 2).",
    "poin_penting": [
      "Total 34 porsi terpesan dari 12 pesanan terkonfirmasi.",
      "Menu habis: Sop Kimlo (sisa 0); menipis: Ayam Penyet Cabe Ijo (sisa 2).",
      "Ada 2 pesanan needs_review yang menunggu konfirmasi admin."
    ],
    "source": "gemini",
    "model_used": "gemini-2.5-flash",
    "fallback_reason": null
  }
}
```

| Field | Arti |
| :--- | :--- |
| `source` | `"gemini"` = ditulis Gemini dan lolos validasi angka; `"fallback"` = template deterministik |
| `model_used` | nama model Gemini, atau `"template-deterministik"` saat fallback |
| `fallback_reason` | `null` kalau `source = "gemini"`. Saat fallback: `missing_api_key`, `timeout`, `quota_exceeded`, `api_error`, `invalid_json`, atau `validation_mismatch` (angka keluaran Gemini tidak cocok dengan input). Diteruskan apa adanya dari AI |

**Gemini gagal bukan error.** Timeout (batas Gemini **10 detik** di AI, env `GEMINI_TIMEOUT_SECONDS`), kuota habis, atau key kosong → tetap `200` dengan `source: "fallback"`. Timeout backend ke AI = `AI_TIMEOUT_MS` (**30 detik**).

**Error:**
- `400 VALIDATION_ERROR` — `tanggal` bukan tanggal valid, `forecast_besok` bukan string/object/`null`, atau melebihi batas.
- `401` — tanpa/ salah token.
- `502 AI_SERVICE_ERROR` — service AI mati, tidak merespons dalam 30 detik, atau balasannya tidak sesuai bentuk di atas.

> Dashboard analitik/tren (Streamlit) **bukan** bagian kontrak ini. Tim DS mengonsumsi PostgreSQL langsung secara read-only (lihat [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §12).

---

## 5. Catatan Edge Case (Dari Data Aktual Kantin Baiiq)

1. **Pesanan nominal rupiah (`"10k"`, `"20k"`)** → AI set `needs_review: true`. AE mempertahankan item dengan `jumlah_porsi: 1` dan `catatan_item` berisi nominal; FE pre-set `status: "needs_review"` di form, admin tentukan porsi & menu sebelum confirm.
2. **Pesanan bersyarat (`"jika masih ada"`)** → AI set `needs_review: true`. Sama seperti #1.
3. **Paket bertanda `+`** (contoh `Nasi + Capcay + Perkedel`) → dihitung **1 item tunggal**, bukan dipecah jadi 3 item.
4. **Catatan item vs catatan transaksi** → `items[].catatan_item` vs `catatan_transaksi`.
5. **Menu ad-hoc** → boleh disimpan dengan `daily_menu_id: null` **hanya saat `status: "needs_review"`**. Sebelum dikonfirmasi, admin **wajib** membuat entri `daily_menus` baru (`POST /api/v1/menus`, `is_ad_hoc: true`) lalu memetakan `daily_menu_id`-nya di payload `confirm`. `PUT /api/v1/orders/:id/confirm` dengan item `daily_menu_id: null` → `400 VALIDATION_ERROR`.
6. **Parse tidak memotong kuota** → hanya `confirm` yang memotong, di dalam transaction.
7. **User & role** → user di-seed via env; **register invite-gated opsional** (`POST /auth/register`, `INVITE_CODE`). Akun hasil register dibuat `owner` karena FE belum punya UI role. Aksi owner-only: `DELETE /menus/:id`, `PUT /menus/:id` yang mengubah `kuota_awal`, `POST /orders/:id/cancel` (semua status).
8. **Timezone** → `tanggal_pesan` default WIB (`Asia/Jakarta`), bukan UTC. Kolom lain `TIMESTAMPTZ` (UTC-stored, WIB-rendered di FE).
9. **Audit trail minimal** → `orders.created_by_user_id` mencatat user yang confirm. Aksi yang **tidak** di-audit (belum ada): ubah/hapus menu, ubah status operasional, cancel order. Kalau butuh, tambah kolom serupa atau tabel `audit_log` di iterasi berikutnya (lihat [`BLUEPRINT_BACKEND.md`](BLUEPRINT_BACKEND.md) §12). Riwayat panggilan AI dicatat terpisah di `ai_parse_logs` (#35) — itu log pemakaian AI, bukan audit aksi pengguna.
10. **Duplikat `daily_menu_id` di items[]** → diizinkan. Contoh: satu order berisi `{ Ayam, 2, "paha" }` dan `{ Ayam, 1, "dada" }` → 2 baris `order_items` dengan `daily_menu_id` sama. Service **agregasi sum** per `daily_menu_id` (total 3) untuk cek kuota & decrement. Saat cancel, restore 3. Tidak ada unique constraint DB.
11. **Hapus menu yang sudah dipakai order confirmed** → ditolak `409 MENU_IN_USE`. Admin harus cancel order tersebut dulu (sehingga `daily_menu_id` bisa di-set null) atau biarkan menunya. Order yang sudah `status_dapur = selesai` tidak bisa di-cancel (#36), jadi menunya tidak bisa dihapus.
12. **Invariant `sisa_kuota + confirmed_porsi <= kuota_awal`** → dijaga di `PUT /menus/:id` untuk **state final** (bukan hanya saat `kuota_awal` berubah). Kalau dilanggar → `400 VALIDATION_ERROR`. Ini mencegah overflow saat cancel order confirmed di masa depan (yang akan melanggar `chk_sisa_kuota_le_awal` di DB).
13. **Parse saat `daily_menus` kosong untuk tanggal tsb** → `400 VALIDATION_ERROR` ("Belum ada menu untuk tanggal X"). Cegah AI call yang tidak berguna.
14. **`PUT /orders/:id/confirm` menghapus semua `order_items` lama** lalu insert dari payload baru. Tidak ada diff — kalau admin menambah 1 item, FE tetap kirim semua items, backend replace semua. Simpel, tidak ada edge case diff.
15. **`PUT /menus/:id` tidak bisa mengubah `nama_menu`/`tanggal`/`is_ad_hoc`** → immutable. Salah input = `DELETE` + `POST` ulang. Cegah order_items confirmed yang referensi menu pindah tanggal.
16. **`POST /orders/confirm` dengan `status: "cancelled"`** → ditolak Joi `400 VALIDATION_ERROR`. Pembatalan hanya lewat `POST /orders/:id/cancel` (yang punya aturan restore kuota + audit trail).
17. **`PUT /orders/:id/confirm` pada order yang bukan `needs_review`** → `400 VALIDATION_ERROR`. Mencegah konfirmasi ulang order `confirmed` (yang akan double-decrement kuota) atau `cancelled`.
18. **`daily_menu_id` di items tidak ada di DB saat confirm** → `404 NOT_FOUND` (bukan FK violation 500). Service cek `findByIdForUpdate` null → throw 404 sebelum INSERT.
19. **Snapshot `nama_menu` & `harga_satuan` diisi server.** Item dengan `daily_menu_id` → `order_items.nama_menu = daily_menus.nama_menu` dan `harga_satuan = daily_menus.harga` (nilai `nama_menu` kiriman client **diabaikan**, mencegah typo/inkonsistensi dengan dashboard). Item `daily_menu_id: null` (hanya `needs_review`) → `nama_menu` dari client, `harga_satuan = NULL`. Di `PUT /orders/:id/confirm` snapshot diisi ulang dari menu saat itu. Mengubah `harga` menu sesudahnya **tidak** mengubah order lama.
20. **Menu harus milik tanggal pesanan.** `daily_menus.tanggal` harus sama dengan `tanggal_pesan` (di `PUT`: `tanggal_pesan` order yang tersimpan). Beda → `400 VALIDATION_ERROR`. Mencegah kuota hari lain terpotong. Berlaku untuk `confirmed` dan `needs_review` yang membawa `daily_menu_id`.
21. **`LIBUR` / status operasional tidak memblokir apa pun.** Parse, confirm, dan input menu tetap jalan di hari `LIBUR`; status hanya informasi untuk FE (banner/peringatan).
22. **`PUT /operational/:tanggal` = upsert replace penuh** (lihat §4.3). Tidak ada `GET /operational/:tanggal` terpisah; FE baca `status_operasional` **dan `catatan_harian`** dari `GET /menus`.
23. **Default tanggal = hari ini WIB** untuk `GET /menus`, `GET /orders` (kalau `status` juga kosong), `GET /dashboard/summary`, `tanggal` di body `POST /dashboard/generate-summary`, dan `tanggal_pesan` di confirm. `tanggal` di body `POST /orders/parse`, `POST /menus`, dan `POST /menus/bulk` **wajib** eksplisit.
24. **Parse: AI mengembalikan JSON polos; backend yang membungkus & mengisi `daily_menu_id`** dengan pencocokan **case-insensitive + trim** ke nama kanonik DB (AE menormalkan nama ke Title Case). Backend juga menormalkan `needs_review` bila ada item tanpa `daily_menu_id`/items kosong. Balasan AI yang tidak sesuai bentuk → `502 AI_SERVICE_ERROR`.
25. **Tanggal sebagai string.** Kolom `DATE` dikembalikan `YYYY-MM-DD` apa adanya (type parser `pg` diatur di `config/db.js`) — tidak ada konversi timezone yang bisa menggeser tanggal sehari.
26. **`nama_pemesan_aktual` wajib non-kosong** bahkan untuk `needs_review` (kolom `NOT NULL`). FE isi placeholder kalau AI tidak menemukan nama.
27. **Token milik user yang sudah dihapus/di-reseed** → ditolak `401 INVALID_TOKEN` oleh middleware auth di semua endpoint ber-auth. Mapping FK `orders_created_by_user_id_fkey` tetap ada sebagai jaring pengaman. FE: logout & login ulang.
28. **Order `confirmed` tidak bisa diedit.** Salah input setelah confirm → owner `cancel` (hanya selama belum `status_dapur = selesai`) lalu input ulang. Order `needs_review` hanya bisa dikonfirmasi (`PUT`) atau dibatalkan (`cancel`) — tidak ada "simpan perubahan tetap needs_review".
29. **`GET /orders` dibatasi 200 baris**, urut terbaru dulu. Kalau nanti kurang, tambah pagination sebagai iterasi berikutnya (bukan MVP).
30. **Klik ganda konfirmasi → order dobel** (tidak ada idempotency key di MVP). Mitigasi: FE disable tombol selama request; remediasi: owner cancel (selama belum selesai dimasak).
31. **`status_dapur` satu arah.** Hanya `diproses → selesai` untuk order `confirmed`, lewat `PATCH /orders/:id/status-dapur`. Bukan pengganti `status`; tidak menyentuh kuota. Order yang belum/tidak confirmed → `400`.
32. **`alasan_review` kosong saat `needs_review`** → server mengisi `"Dicek manual oleh admin"`. FE boleh mengirim `null` (tombol "Simpan dulu, cek nanti") tanpa kena `400`.
33. **`username` = handle login (boleh email), case-insensitive.** Register menyimpan `lower(email)`; login membandingkan `lower(username)`. Register dengan email yang sudah ada → `409 DUPLICATE_USER`.
34. **Field `needs_review` (boolean) dari FE di-strip.** Yang disimpan hanya `orders.status` + `orders.alasan_review` dari payload confirm.
35. **Nama menu unik case-insensitive.** `uq_daily_menu_per_date` = `UNIQUE (tanggal, lower(nama_menu))`; input `Ayam` saat sudah ada `ayam` di tanggal yang sama → `409 DUPLICATE_MENU`.
35. **Riwayat Gen AI disimpan.** Setiap `POST /orders/parse` yang sampai ke layanan AI menulis satu baris `ai_parse_logs` (`success` + hasil AI, atau `failed` + pesan error). Penulisan log best-effort: gagal menulis tidak menggagalkan parse. Input (`raw_text_wa`) disimpan apa adanya, sama seperti `orders.raw_text_wa`.
36. **Order yang sudah selesai dimasak tidak bisa dibatalkan.** `POST /orders/:id/cancel` pada `status_dapur = selesai` → `400 VALIDATION_ERROR`; kuota tidak dikembalikan karena makanan sudah dibuat dan tetap terhitung di rekap. Cancel hanya untuk order yang belum selesai dimasak (atau `needs_review`).
37. **`generate-summary` read-only dan datanya dari DB.** Backend yang mengambil `ringkasan_pesanan`, `rekap_dapur_per_menu`, dan `catatan_khusus` (item order `confirmed` hari itu); FE hanya boleh menentukan `tanggal` dan `forecast_besok`. Hasilnya **tidak disimpan** dan **tidak dicatat** di `ai_parse_logs`; setiap panggilan memanggil AI (dan memakai kuota Gemini) lagi. Belum ada rate limiting atau cache.
38. **Gemini gagal ≠ error.** Key kosong, timeout, kuota habis, JSON rusak, atau angka keluaran tidak cocok dengan input → AI membalas `200` dengan `source: "fallback"` + `fallback_reason`. FE boleh menampilkan `source` (mis. label "template") supaya admin tahu ringkasan itu bukan dari Gemini. Hanya service AI yang mati/rusak yang menghasilkan `502 AI_SERVICE_ERROR`.
39. **Data ke pihak ketiga.** Kalau `GEMINI_API_KEY` terisi, isi `catatan_khusus` (nama panggilan pemesan dan teks bebas `catatan_item` / `catatan_transaksi` / `metode_antar`) bisa diteruskan AI ke Gemini. `raw_text_wa`, `pengirim_akun`, harga, dan UUID tidak ikut. Karena `catatan_transaksi` teks bebas, isinya bisa memuat alamat atau nomor HP yang diketik pelanggan; pemfilteran isi teks itu **belum ada** di backend maupun di AI (target roadmap AE: tanpa nomor HP/alamat). Keputusan tim sebelum deploy.
40. **Ganti password butuh password lama.** `PUT /auth/password` memverifikasi `password_lama` dulu; salah → `400 INVALID_PASSWORD` (bukan `401` agar tidak memicu logout di FE). Password baru minimal 8 char. JWT lama tetap berlaku sampai expired — belum ada pemutusan sesi/revoke token.