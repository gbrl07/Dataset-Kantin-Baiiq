# BLUEPRINT_BACKEND.md — Kantin Baiiq MBR (A26-CS265)

> **Dokumen ini = cara implementasi.** Yang mengikat tetap kontrak & skema: [`ERD_AND_API_CONTRACT.md`](ERD_AND_API_CONTRACT.md), [`init.sql`](init.sql), [`schema.dbml`](schema.dbml). Kalau ada keputusan arsitektural baru, **update dokumen ini dulu**, baru kode.
---

## 0. TL;DR

- **Stack:** Node.js 20 + Express + PostgreSQL 16 + Python (AI Service, dipisah)
- **Arsitektur:** Modular Monolith + Layered (Routes → Controllers → Services → Repositories)
- **Base path:** `/api/v1` + **alias `/api`** (untuk FE `fs/jelita` yang sudah jadi; deprecated) serta alias healthcheck `/health` & `/api/health`
- **Deployment:** Docker Compose (dev), Render + Neon (production nanti)
- **Auth:** JWT Bearer, `bcrypt` untuk hash password, `role` = `admin` | `owner`. User di-seed via env **plus register invite-gated opsional** (`POST /auth/register`, digerbangi `INVITE_CODE`)
- **Validasi:** Joi di layer route
- **Response format:** `{ success, data }` atau `{ success: false, error: { code, message, details } }`
- **Semua SQL wajib di `repositories/`**, **semua transaction di `services/`**, **controller wajib tipis**
- **Wajib Docker.** `docker compose up -d --build` dari `fs/backend` harus jalan tanpa setup manual tambahan.
- **Tiga jebakan `pg` yang WAJIB ditangani di `config/db.js`** (§5.7): kolom `DATE` → string, `COUNT/SUM` → number, dan semua tanggal dari client divalidasi sebagai **string** (bukan `Joi.date()`).
- **Delta di luar lampiran** (detail & alasan di [`backend/MERGE_DECISIONS.md`](backend/MERGE_DECISIONS.md)): alias `/api`, login `username|email`, register invite-gated, `POST /menus/bulk`, `orders.status_dapur` + `PATCH /orders/:id/status-dapur`, normalisasi hasil parse, `catatan_harian` di `GET /menus`, unique nama menu **case-insensitive**, dan `POST /dashboard/generate-summary` (ringkasan harian Gen AI: Gemini + fallback template).

---

## 1. Scope & Konteks

### 1.1 Apa yang dibangun
Backend untuk aplikasi **internal admin** Kantin Baiiq MBR — sistem rekapitulasi pesanan WhatsApp + monitoring kuota masakan harian. Penggunanya **admin/pemilik kantin**, bukan pelanggan akhir.

### 1.2 Apa yang **bukan** tanggung jawab backend ini
- ❌ Frontend UI (React) → tim FS/FE
- ❌ Model NLP/AI training → tim AI
- ❌ WhatsApp Business API berbayar → **out of scope**
- ❌ Payment gateway → **out of scope**

Backend cuma **orkestrator**: terima HTTP, validasi, panggil AI service, simpan ke Postgres, kembalikan JSON.

### 1.3 Dokumen acuan (urutan prioritas kalau ada konflik)
1. [`ERD_AND_API_CONTRACT.md`](ERD_AND_API_CONTRACT.md) + [`init.sql`](init.sql) + [`schema.dbml`](schema.dbml) — kontrak API & skema DB **final**
2. `[Asah 2026] Project Plan - A26-CS265.pdf` — scope & jadwal (di luar repo)
3. **Dokumen ini** — cara implementasi
4. Kode itu sendiri

Kalau kode bertentangan dengan #1, **kode yang salah**. Kontrak dulu, implementasi belakangan. Kalau dokumen ini bertentangan dengan #1, **dokumen ini yang salah** — perbaiki di sini, bukan di kode.

---

## 2. Tech Stack (dan alasannya)

| Layer | Pilihan | Alasan | Alternatif yang **ditolak** |
|---|---|---|---|
| Runtime | **Node.js 20 (LTS)** | Tim FS sudah pegang JS. | Bun, Deno |
| Framework | **Express 4** | Familiar tim. | Fastify, NestJS |
| DB | **PostgreSQL 16** | Relasional — kuota harus atomic, `FOR UPDATE` wajib. | MongoDB, MySQL |
| DB Driver | **`pg`** | Kontrol penuh `Pool` & `client`. | Prisma, Sequelize |
| Auth | **`jsonwebtoken` + `bcrypt`** | Tanpa session store, cukup 2 role internal. | Passport, session cookie |
| Validasi | **Joi** | Sesuai checklist Tech Stack. | Zod |
| HTTP Client (ke AI) | **`axios`** | Familiar tim FE. | `fetch` native |
| Logging | **`morgan`** (dev) | Minimalis. | Winston/Pino |
| CORS | **`cors`** | FE React beda origin dengan backend. | Proxy dev FE |
| Container | **Docker + Docker Compose** | Parity dev↔prod. | Podman |
| AI Service | **Python 3.11 + FastAPI** | Tim AI pegang Python. | Flask |

**Aturan stack:** kalau mau ganti salah satu, **wajib** PR ke dokumen ini dulu + diskusi tim.

---

## 3. Arsitektur

### 3.1 Pilihan: **Modular Monolith + Layered**

**Bukan microservices.** Alasan:
- Timeline 4 minggu realistis.
- Transaksi kuota atomic di satu DB.
- Tim 6 orang, 2 backend cukup.
- **AI Service tetap dipisah** karena runtime berbeda (Python vs Node) dan tim berbeda — pemisahan wajib, bukan pilihan.

### 3.2 Diagram sistem

```
┌──────────────────────────────────────────────────────────┐
│                     Docker Network                       │
│  ┌─────────┐    HTTP     ┌──────────────┐   HTTP   ┌────┐│
│  │Frontend │ ──────────▶ │Backend (Node)│ ───────▶ │ AI ││
│  │(React)  │             │              │          │ Py ││
│  └─────────┘             └──────┬───────┘          └────┘│
│                                 │ SQL                    │
│                                 ▼                        │
│                          ┌────────────┐                  │
│                          │ PostgreSQL │                  │
│                          └────────────┘                  │
└──────────────────────────────────────────────────────────┘
```

### 3.3 Layer di dalam backend

```
HTTP Request
    │
    ▼
┌─────────────────────────────────────────────────┐
│  ROUTE          — URL + middleware auth/validate│   src/routes/
└──────────────────┬──────────────────────────────┘
                   ▼
┌─────────────────────────────────────────────────┐
│  CONTROLLER     — terima req, panggil Service,  │   src/controllers/
│                   kirim response. NO SQL.       │
└──────────────────┬──────────────────────────────┘
                   ▼
┌─────────────────────────────────────────────────┐
│  SERVICE        — logika bisnis, transaction,   │   src/services/
│                   panggil AI. NO SQL langsung.  │
└──────────────────┬──────────────────────────────┘
                   ▼
┌─────────────────────────────────────────────────┐
│  REPOSITORY     — SQL query ke Postgres.        │   src/repositories/
│                   Terima `client` opsional.     │
└──────────────────┬──────────────────────────────┘
                   ▼
                PostgreSQL
```

**Aturan keras antar-layer:**
- Route → Controller: boleh
- Controller → Service: boleh
- Service → Repository: boleh
- Service → Service lain: boleh (jarang)
- Controller → Repository: ❌ **DILARANG**
- Repository → Service: ❌ **DILARANG**
- Repository manggil AI: ❌ **DILARANG**
- Service nulis SQL mentah: ⚠️ hindari

Kalau reviewer buka `controllers/foo.controller.js` dan nemu `.query(` atau `SELECT`, itu **code smell**.

### 3.4 Kenapa layered, bukan "semua di controller"?

1. Transaction handling.
2. Testability.
3. Kolaborasi tim.
4. Code review.

**Jangan over-engineer.** Cukup 4 layer ini. **Jangan** tambah `domain/`, `usecase/`, `dto/`, `mapper/`, `entity/`.

---

## 4. Struktur Folder (final)

```
Dataset-Kantin-Baiiq/
├── fs/
│   ├── docs/                          ← kontrak & skema (SUMBER KEBENARAN)
│   │   ├── ERD_AND_API_CONTRACT.md
│   │   ├── BLUEPRINT_BACKEND.md        ← dokumen ini
│   │   ├── init.sql                    ← skema final (sumber eksekusi)
│   │   ├── schema.dbml
│   │   └── backend/
│   │       ├── MERGE_DECISIONS.md      ← keputusan delta terhadap lampiran
│   │       └── FE_OPTIONAL_PATCHES.md
│   ├── backend/                        ← dibangun di sini
│   │   ├── docker-compose.yml
│   │   ├── Dockerfile
│   │   ├── .dockerignore
│   │   ├── .env.example
│   │   ├── package.json                ← scripts: start, dev, migrate, migrate:down
│   │   ├── migrations/
│   │   │   ├── 001_init.sql           ← salinan apa adanya dari fs/docs/init.sql (jangan diedit)
│   │   │   └── 002_ai_parse_logs.sql  ← riwayat panggilan AI (Up/Down Migration)
│   │   └── src/
│   │       ├── index.js                ← entry point (app.listen + seed)
│   │       ├── app.js                  ← express setup, mount /api/v1 + alias /api
│   │       ├── config/
│   │       │   ├── db.js               ← pg Pool + type parser DATE (OID 1082)
│   │       │   └── seed.js             ← seed user dari env (idempotent)
│   │       ├── middleware/
│   │       │   ├── auth.js             ← verifikasi JWT + cek user di DB, isi req.user = { id, role }
│   │       │   ├── requireRole.js      ← cek req.user.role (owner-only statis)
│   │       │   ├── errorHandler.js     ← mapping AppError + pg error + body-parser error
│   │       │   ├── notFound.js         ← 404 NOT_FOUND untuk route tak dikenal
│   │       │   └── validate.js         ← validate({ body, query, params })
│   │       ├── validators/             ← skema Joi (referensi: §13)
│   │       │   ├── common.js           ← uuid, dateString, idParam, tanggalParam
│   │       │   ├── auth.schema.js      ← login (username|email), register (invite)
│   │       │   ├── operational.schema.js
│   │       │   ├── menu.schema.js      ← create, update, bulk, list query
│   │       │   ├── order.schema.js     ← confirm, confirmExisting, parse, list, status-dapur
│   │       │   └── dashboard.schema.js ← dashboardQuery, generateSummarySchema
│   │       ├── routes/
│   │       │   ├── auth.routes.js
│   │       │   ├── operational.routes.js
│   │       │   ├── menu.routes.js
│   │       │   ├── order.routes.js
│   │       │   └── dashboard.routes.js
│   │       ├── controllers/            ← auth, operational, menu, order, dashboard
│   │       ├── services/
│   │       │   ├── auth.service.js     ← login (username|email) + register invite
│   │       │   ├── operational.service.js
│   │       │   ├── menu.service.js     ← create, bulkCreate, update (invariant kuota), delete
│   │       │   ├── order.service.js    ← confirm, confirmExisting, cancel, markKitchenDone, parse
│   │       │   ├── dashboard.service.js ← summary, generateSummary
│   │       │   └── ai.service.js       ← adapter AI: parse, generateSummary (SUDAH ADA di repo)
│   │       ├── repositories/
│   │       │   ├── user.repository.js  ← findByUsername (case-insensitive), findById, create, count
│   │       │   ├── menu.repository.js
│   │       │   ├── order.repository.js
│   │       │   ├── operational.repository.js
│   │       │   └── ai-log.repository.js ← create() riwayat parse AI
│   │       └── utils/
│   │           ├── response.js         ← success() / error()
│   │           ├── errors.js           ← class AppError(status, code, message, details)
│   │           ├── date.js             ← todayWIB() → 'YYYY-MM-DD'
│   │           └── text.js             ← blankToNull()
│   └── jelita/
│       └── frontend/                   ← FE React (sudah jadi, tim FE)
├── ae/
│   └── production/                     ← AI Order Parser (FastAPI) — JANGAN diubah dari sini
└── ds/                                 ← data science (bukan tanggung jawab backend)
```

**Aturan penamaan file:**
- `<domain>.<layer>.js` — misal `menu.service.js`, `order.repository.js`
- Satu domain = satu file per layer. `operational` **domain terpisah** dari `menu` karena resource-nya beda endpoint (`/operational/:tanggal` vs `/menus`).

**Method repository lengkap** (semua parameter terakhir `client = pool`):

| Repo | Method | Dipakai di |
|---|---|---|
| `user.repository` | `findByUsername(username, client)` | POST /auth/login (bandingkan `lower(username) = lower($1)`) |
| `user.repository` | `findById(id, client)` | middleware auth, GET /auth/me (`id, username, nama_lengkap, role`) |
| `user.repository` | `findByIdWithPassword(id, client)` | PUT /auth/password (ambil `id, password_hash` untuk verifikasi password lama) |
| `user.repository` | `updatePassword(id, password_hash, client)` | PUT /auth/password (update `users.password_hash`, trigger mengisi `updated_at`) |
| `user.repository` | `create(payload, client)` | seed + POST /auth/register |
| `user.repository` | `count(client)` | seed (cek kosong) |
| `menu.repository` | `findByIdForUpdate(id, client)` | PUT /menus, DELETE /menus, confirm, cancel |
| `menu.repository` | `findByIds(ids, client)` | confirm `needs_review` (baca tanpa lock; `WHERE id = ANY($1::uuid[])`) |
| `menu.repository` | `findAllByTanggal(tanggal, client)` | GET /menus, POST /orders/parse |
| `menu.repository` | `create(payload, client)` | POST /menus **dan** POST /menus/bulk (dipanggil loop di dalam satu transaction) |
| `menu.repository` | `update(id, payload, client)` | PUT /menus |
| `menu.repository` | `delete(id, client)` | DELETE /menus |
| `menu.repository` | `sumConfirmedPorsi(menuId, client)` | PUT /menus (invariant cek) |
| `menu.repository` | `countConfirmedOrders(menuId, client)` | DELETE /menus (`MENU_IN_USE`) |
| `menu.repository` | `decrementQuota(id, qty, client)` | confirm |
| `menu.repository` | `incrementQuota(id, qty, client)` | cancel |
| `order.repository` | `findById(id, client)` | GET /orders/:id, return setelah confirm (header + `raw_text_wa` + items, tanpa `created_by_user_id`) |
| `order.repository` | `findByIdForUpdate(id, client)` | PUT /orders/:id/confirm, cancel (header saja) |
| `order.repository` | `findAllByFilter({tanggal, status}, client)` | GET /orders (LIMIT 200, `created_at DESC`) |
| `order.repository` | `create(payload, client)` | POST /orders/confirm (set `confirmed_at = NOW()` hanya jika status `confirmed`) |
| `order.repository` | `update(id, payload, client)` | PUT /orders/:id/confirm, cancel |
| `order.repository` | `markKitchenDone(id, client)` | PATCH /orders/:id/status-dapur (`UPDATE ... WHERE status='confirmed' AND status_dapur='diproses' RETURNING`) |
| `order.repository` | `bulkCreateItems(orderId, rows, client)` | confirm (satu `INSERT` multi-VALUES; `rows` kosong → langsung return tanpa query) |
| `order.repository` | `deleteItemsByOrderId(orderId, client)` | PUT /orders/:id/confirm |
| `order.repository` | `findItemsByOrderId(orderId, client)` | cancel (restore), GET /orders/:id |
| `order.repository` | `findItemsByOrderIds(orderIds, client)` | GET /orders (anti N+1, `WHERE order_id = ANY($1)`) |
| `order.repository` | `getSummaryByTanggal(tanggal, client)` | GET /dashboard/summary |
| `order.repository` | `findConfirmedItemNotes(tanggal, client)` | POST /dashboard/generate-summary (bahan `catatan_khusus`; item order `confirmed`, `LIMIT 500`) |
| `operational.repository` | `findByTanggal(tanggal, client)` | GET /menus (`status_operasional` + `catatan_harian`) |
| `operational.repository` | `upsert(tanggal, payload, client)` | PUT /operational |
| `ai-log.repository` | `create(log, client)` | POST /orders/parse (riwayat AI; gagal simpan tidak menggagalkan request) |

> **Tidak ada `GET /menus/:id`** dan tidak ada `menu.repository.findById`. List per tanggal sudah cukup untuk FE. Kalau suatu saat dibutuhkan → tambah ke ERD dulu.
>
> `menu.repository.create`, `update`, dan `findAllByTanggal` mengembalikan kolom yang sama: `id, tanggal, nama_menu, kuota_awal, sisa_kuota, harga, is_ad_hoc` (`create`/`update` lewat `RETURNING`).
>
> `order.repository.findById` dan `findAllByFilter` wajib menyertakan **`status_dapur`** di kolom header (Objek Order kontrak). `findById` juga mengembalikan `raw_text_wa`; list **tidak**.

Catatan: `getSummaryByTanggal` untuk dashboard bisa di `order.repository.js` (karena query-nya order + order_items + daily_menus) — tidak perlu file `dashboard.repository.js` terpisah.

---

## 5. Konvensi Kode

### 5.1 Response format (WAJIB konsisten)

**Sukses:** `{ "success": true, "data": { } }`
**Error:** `{ "success": false, "error": { "code": "...", "message": "...", "details": null } }`

Helper di `src/utils/response.js`:
```js
const success = (res, data, status = 200) => res.status(status).json({ success: true, data });
const error = (res, code, message, status = 400, details = null) =>
  res.status(status).json({ success: false, error: { code, message, details } });
module.exports = { success, error };
```

### 5.2 Error codes (final, jangan bikin baru tanpa update dokumen)

| HTTP | Code | Kapan |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Input invalid, path param bukan UUID/tanggal, JSON rusak/terlalu besar, `daily_menu_id` kosong saat confirmed, items kosong saat confirmed, `alasan_review` diisi saat status bukan needs_review, transisi status invalid, menu bukan milik `tanggal_pesan`, tidak ada menu untuk tanggal saat parse, invariant `sisa_kuota + confirmed_porsi > kuota_awal` |
| 401 | `UNAUTHORIZED` | Tidak ada header Authorization |
| 401 | `INVALID_TOKEN` | Token expired / salah / user di token sudah tidak ada di DB |
| 401 | `INVALID_CREDENTIALS` | Login salah |
| 400 | `INVALID_PASSWORD` | `PUT /auth/password` dengan `password_lama` salah (sengaja bukan `401`) |
| 403 | `FORBIDDEN` | Role tidak cukup (aksi owner-only) |
| 404 | `NOT_FOUND` | ID menu/order tidak ketemu, `daily_menu_id` di items tidak ada saat confirm, route tak dikenal |
| 409 | `DUPLICATE_MENU` | Menu dobel di tanggal sama (**case-insensitive**: `Ayam` = `ayam`) |
| 409 | `DUPLICATE_USER` | Register dengan email/username yang sudah ada |
| 409 | `INSUFFICIENT_QUOTA` | Stok kurang saat konfirmasi |
| 409 | `MENU_IN_USE` | Hapus menu yang sudah dipakai di order confirmed |
| 500 | `INTERNAL_ERROR` | Server error (fallback) |
| 502 | `AI_SERVICE_ERROR` | AI service down/timeout/balasan tidak sesuai kontrak (parse **dan** generate-summary). Gemini gagal **bukan** 502: AI membalas `200` `source: "fallback"` |
| 503 | `INTERNAL_ERROR` | **Hanya** `GET /health` saat PostgreSQL tidak terjangkau (satu-satunya pemakaian 503) |

### 5.3 Middleware chain

```js
router.post('/menus', auth, validate({ body: createMenuSchema }), controller.createMenu);
//                   ↑     ↑
//                   |     validasi Joi: validate({ body?, query?, params? })
//                   verifikasi JWT + cek user, isi req.user
```

**Urutan WAJIB:** `auth` dulu, baru `validate`.

**`validate.js`:** untuk tiap bagian (`body`/`query`/`params`) yang diberikan, jalankan `schema.validate(value, { abortEarly: false, stripUnknown: true, convert: true })`. Hasil (yang sudah di-strip & di-normalisasi trim) **menggantikan** `req.body`/`req.query`/`req.params`. Gagal → `AppError(400, 'VALIDATION_ERROR', <pesan ringkas>, details = [{ field, message }])`.

**`auth.js`:** header harus `Bearer <token>`. Tidak ada/format salah → `401 UNAUTHORIZED`. `jwt.verify` gagal/expired → `401 INVALID_TOKEN`. Lalu `userRepo.findById(payload.id)`: user tidak ada → `401 INVALID_TOKEN`. Sukses → `req.user = { id, role }` dengan **`role` dari DB**, bukan dari payload, supaya user terhapus atau perubahan role langsung berlaku di semua endpoint. Middleware ini `async`: bungkus `try/catch` → `next(err)` (Express 4 tidak menangkap promise reject).

**Owner-only statis (semua request owner):**
```js
router.delete('/menus/:id', auth, validate({ params: idParam }), requireRole('owner'), controller.deleteMenu);
router.post('/orders/:id/cancel', auth, validate({ params: idParam }), requireRole('owner'), controller.cancelOrder);
```
`requireRole` gagal → `403 FORBIDDEN`.

**Owner-only kondisional (cek di service, karena tergantung body):**
- `PUT /menus/:id` — owner-only **kalau** `body.kuota_awal !== undefined`. Controller meneruskan `req.user` ke service; service cek `user.role`. Route tetap `auth, validate`.

**Endpoint publik (tanpa `auth`):** `GET /health`, `GET /api/health`, `GET /api/v1/health`, `POST /api/v1/auth/login`, `POST /api/v1/auth/register` (invite-gated). Semua lainnya wajib `auth`.

**Alias path:** router yang sama di-mount dua kali di `app.js` — `app.use('/api/v1', apiRouter)` dan `app.use('/api', apiRouter)` (alias deprecated, hanya untuk FE `fs/jelita` yang sudah jadi). Karena itu `/api/health` dan `/api/auth/login` ikut hidup tanpa menulis route tambahan.

---

### 5.4 Error handling pattern

**Service melempar `AppError`** (`src/utils/errors.js`):
```js
class AppError extends Error {
  constructor(status, code, message, details = null) {
    super(message);
    this.status = status; this.code = code; this.details = details;
  }
}
// pemakaian
throw new AppError(404, 'NOT_FOUND', 'Menu tidak ditemukan');
```
> `err.code` pada `AppError` berisi **kode aplikasi** (`'NOT_FOUND'`), sedangkan error dari `pg` punya `err.code` berisi **SQLSTATE** (`'23505'`). `errorHandler` WAJIB cek `err instanceof AppError` lebih dulu.

**Controller selalu `try/catch` → `next(err)`.** `errorHandler.js` global yang bikin response JSON. Urutan mapping:

| Sumber error | Kondisi | Hasil |
|---|---|---|
| `AppError` | — | `err.status` + `err.code` + `err.message` + `err.details` |
| body-parser | `err.type === 'entity.parse.failed'` / `'entity.too.large'` | `400 VALIDATION_ERROR` ("JSON tidak valid" / "Body terlalu besar") |
| pg `23505` | `err.constraint === 'uq_daily_menu_per_date'` | `409 DUPLICATE_MENU` |
| pg `23505` | `err.constraint === 'uq_users_username_lower'` | `409 DUPLICATE_USER` |
| pg `23503` | `err.constraint === 'orders_created_by_user_id_fkey'` | `401 INVALID_TOKEN` ("User tidak ditemukan, login ulang") |
| pg `23503` | lainnya | `404 NOT_FOUND` (referensi tidak ada) |
| pg `22P02` | invalid input syntax (mis. UUID rusak yang lolos) | `400 VALIDATION_ERROR` |
| pg `23514` | check violation | `400 VALIDATION_ERROR` (jaring pengaman; seharusnya sudah tertangkap service) |
| lainnya | — | `500 INTERNAL_ERROR`, message generik `"Terjadi kesalahan pada server"`; `console.error(err)` untuk detail. **Jangan bocorkan stack/SQL ke client.** |

Route tak dikenal ditangani `notFound.js` (dipasang setelah semua router, sebelum `errorHandler`): `404 NOT_FOUND`.

> `uq_daily_menu_per_date` dan `uq_users_username_lower` adalah **unique index** (bukan `CONSTRAINT`), tetapi PostgreSQL tetap mengisi `err.constraint` dengan nama index-nya saat `23505`, jadi mapping di atas bekerja. Jangan rename index tanpa memperbarui tabel ini dan [`init.sql`](init.sql).

---

### 5.5 Transaction pattern (WAJIB)

```js
const client = await pool.connect();
try {
  await client.query('BEGIN');
  // ... semua query pakai `client`
  await client.query('COMMIT');
} catch (err) {
  await client.query('ROLLBACK');
  throw err;
} finally {
  client.release();
}
```

Semua fungsi repository **harus terima `client` opsional** (default `pool`). Method yang berjalan di dalam transaction **wajib** dipanggil dengan `client` yang sama — jangan campur `pool` di tengah transaction:
```js
const create = async (data, client = pool) => { /* ... */ };
```

### 5.6 SQL style

- **Named import table**, jangan `SELECT *` di production code.
- **Parameterized query** — `pool.query('... WHERE id = $1', [id])`. **ZERO tolerance SQL injection.**
- **Snake_case end-to-end**.
- **Semua `COUNT(*)` / `SUM(...)` WAJIB di-cast `::int`** di SQL (Postgres mengembalikan `bigint` → `pg` memberi **string**). Contoh: `COALESCE(SUM(oi.jumlah_porsi), 0)::int AS total_porsi`.

### 5.7 Setup infrastruktur (WAJIB)

**`config/db.js`:**
```js
const { Pool, types } = require('pg');
// DATE (OID 1082) → kembalikan string 'YYYY-MM-DD' apa adanya.
// Tanpa ini pg membuat Date lokal → JSON jadi ISO UTC → tanggal bisa mundur sehari.
types.setTypeParser(1082, (v) => v);
const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 10 });
module.exports = pool;
```

**`utils/text.js`:**
```js
// Dipakai service untuk SEMUA string opsional sebelum ke DB
const blankToNull = (v) => (v == null || v.trim() === '' ? null : v);
module.exports = { blankToNull };
```

**`utils/date.js`:**
```js
// 'YYYY-MM-DD' di zona WIB (en-CA memformat yyyy-mm-dd)
const todayWIB = () =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Jakarta' }).format(new Date());
module.exports = { todayWIB };
```

**`app.js` urutan middleware:**
```
cors({ origin: process.env.CORS_ORIGIN.split(',') })
→ express.json({ limit: '1mb' })
→ morgan('dev')            (hanya NODE_ENV !== 'production')
→ GET /health              (alias Docker, publik)
→ /api/v1  (semua router; /api/v1/health publik)
→ /api     (ALIAS deprecated — router yang sama, untuk FE fs/jelita)
→ notFound
→ errorHandler
```

**`index.js` urutan startup (fail fast):**
1. Validasi env: `DATABASE_URL`, `JWT_SECRET`, `AI_SERVICE_URL`, `CORS_ORIGIN`, `SEED_ADMIN_*` harus ada; `SEED_ADMIN_ROLE ∈ {admin, owner}`; kalau `NODE_ENV=production` → `JWT_SECRET` min 32 char dan bukan nilai default. `INVITE_CODE` **opsional** (kosong = register selalu menolak). Gagal → log jelas + `process.exit(1)`.
2. `config/seed.js` (idempotent).
3. `app.listen(PORT)`.

**Password:** `bcrypt` cost 10. Login: user tidak ada **dan** password salah → keduanya `401 INVALID_CREDENTIALS` dengan pesan identik. Ganti password (`PUT /auth/password`): password lama salah → `400 INVALID_PASSWORD` (bukan `401`); password baru di-hash dengan cost 10. Tidak ada alur lupa password/email reset, dan token JWT lama tidak di-revoke.

---

## 6. Request Lifecycle

> Pseudocode di bawah adalah **spesifikasi perilaku**. Semua query di dalam transaction memakai `client` yang sama. Fungsi `todayWIB()` dari `utils/date.js`.

### 6.0 Helper bersama di `order.service.js` (dipakai §6.1, §6.2)

Satu fungsi privat supaya `POST` dan `PUT` confirm **tidak bisa divergen**:

```
prepareItems(items, status, tanggal, client) → { rows, totals }

  ids = unique non-null items[].daily_menu_id, DIURUTKAN ASC (string compare)
        ← urutan lock yang konsisten = anti-deadlock antar request paralel

  if status === 'confirmed':
      untuk tiap id (urut): menu = menuRepo.findByIdForUpdate(id, client)   // lock
  else:  // needs_review: baca saja, tanpa lock
      list = menuRepo.findByIds(ids, client)

  untuk tiap id:
      menu tidak ada            → throw 404 NOT_FOUND  ("Menu <id> tidak ditemukan")
      menu.tanggal !== tanggal  → throw 400 VALIDATION_ERROR
                                  ("Menu <nama> bukan milik tanggal <tanggal>")

  totals = Map<daily_menu_id, SUM(jumlah_porsi)>  (iterasi ASC id)

  if status === 'confirmed':
      untuk tiap (id, total) di totals:
          menu.sisa_kuota < total → throw 409 INSUFFICIENT_QUOTA
            message: "Sisa kuota untuk <nama_menu> tidak mencukupi (tersisa <a>, diminta <b>)."
            details: { nama_menu, sisa_kuota: a, diminta: b }

  rows = items.map(i =>
      i.daily_menu_id
        ? { daily_menu_id, nama_menu: menu.nama_menu,        // OVERWRITE kanonik
            harga_satuan: menu.harga,                         // snapshot, bisa null
            jumlah_porsi, catatan_item }
        : { daily_menu_id: null, nama_menu: i.nama_menu,      // client-sent (needs_review)
            harga_satuan: null, jumlah_porsi, catatan_item })
  // semua baris dipertahankan, termasuk duplikat daily_menu_id

  return { rows, totals }
```

`menuRepo.decrementQuota(id, qty)`: `UPDATE daily_menus SET sisa_kuota = sisa_kuota - $2 WHERE id = $1 AND sisa_kuota >= $2`; `rowCount === 0` → throw `409 INSUFFICIENT_QUOTA` (jaring pengaman; seharusnya tak tercapai karena sudah di-lock).
`menuRepo.incrementQuota(id, qty)`: `UPDATE ... SET sisa_kuota = sisa_kuota + $2 WHERE id = $1`.

### 6.1 `POST /api/v1/orders/confirm`

```
1. Client POST /api/v1/orders/confirm + Bearer token
   │
2. middleware/auth.js — verifikasi JWT → req.user = { id, role }
   │
3. middleware/validate.js — Joi confirmSchema (§13). Gagal → 400 VALIDATION_ERROR
   │
4. controllers/order.controller.js → svc.confirmOrder(req.body, req.user.id)
   │
5. services/order.service.js
   │   tanggal = body.tanggal_pesan ?? todayWIB()
   │   pool.connect() → BEGIN
   │   { rows, totals } = prepareItems(body.items, body.status, tanggal, client)
   │   order = orderRepo.create({
   │       tanggal_pesan: tanggal, pengirim_akun, nama_pemesan_aktual, raw_text_wa,
   │       catatan_transaksi, metode_antar, status, alasan_review,
   │       created_by_user_id: userId
   │     }, client)                       // confirmed_at = NOW() hanya jika status='confirmed'
   │   orderRepo.bulkCreateItems(order.id, rows, client)
   │   if status === 'confirmed':
   │       untuk tiap (id, total) di totals (urut ASC id):
   │           menuRepo.decrementQuota(id, total, client)
   │   COMMIT          (error apa pun → ROLLBACK, lihat §5.5)
   │   result = orderRepo.findById(order.id)
   │   delete result.raw_text_wa; return result   // Objek Order
   │
6. controller balikin success(res, order, 201)
```
String opsional (`pengirim_akun`, `catatan_transaksi`, `metode_antar`, `alasan_review`, `items[].catatan_item`) dilewatkan `blankToNull()` sebelum insert; `catatan_item` dinormalisasi di `prepareItems`.

`alasan_review` final: `blankToNull(body.alasan_review) ?? (status === 'needs_review' ? 'Dicek manual oleh admin' : null)`. Tombol FE "Simpan dulu, cek nanti" mengirim `null` dan **tidak boleh** gagal `400`.

### 6.2 `PUT /api/v1/orders/:id/confirm`

```
route: auth, validate({ params: idParam, body: confirmExistingSchema })
service.confirmExistingOrder(id, body):
  pool.connect() → BEGIN
  order = orderRepo.findByIdForUpdate(id, client)
    null                       → throw 404 NOT_FOUND
    status !== 'needs_review'  → throw 400 VALIDATION_ERROR
                                 ("Pesanan sudah berstatus X, tidak bisa dikonfirmasi ulang")
  tanggal = order.tanggal_pesan            // dari DB, BUKAN dari body
  { rows, totals } = prepareItems(body.items, 'confirmed', tanggal, client)
  orderRepo.deleteItemsByOrderId(id, client)
  orderRepo.bulkCreateItems(id, rows, client)
  untuk tiap (menuId, total) di totals: menuRepo.decrementQuota(menuId, total, client)
  orderRepo.update(id, {
      nama_pemesan_aktual,
      catatan_transaksi: blankToNull(body.catatan_transaksi),
      metode_antar: blankToNull(body.metode_antar),     // tidak dikirim → NULL
      status: 'confirmed', alasan_review: null, confirmed_at: NOW()
    }, client)
  COMMIT
  result = orderRepo.findById(id)
  delete result.raw_text_wa; return result   // 200
immutable: tanggal_pesan, pengirim_akun, raw_text_wa, created_by_user_id
```
Semantik **replace penuh** untuk `catatan_transaksi` & `metode_antar`: tidak dikirim, `null`, atau `""` → `NULL`. FE wajib mengirim ulang nilai lama yang mau dipertahankan.

### 6.3 `POST /api/v1/orders/:id/cancel` (owner-only, semua status)

```
route: auth, validate({ params: idParam }), requireRole('owner')
service:
  pool.connect() → BEGIN
  order = orderRepo.findByIdForUpdate(id, client)
    null                    → throw 404 NOT_FOUND
    status='cancelled'      → throw 400 VALIDATION_ERROR ("Pesanan sudah dibatalkan")
    status_dapur='selesai'  → throw 400 VALIDATION_ERROR ("Pesanan sudah selesai dimasak,
                              tidak bisa dibatalkan") — cek SEBELUM restore kuota
    status='needs_review'   → orderRepo.update(id, { status:'cancelled', cancelled_at: NOW() })
                              COMMIT → { id, status:'cancelled', quota_restored:false }
    status='confirmed'      → items = orderRepo.findItemsByOrderId(id, client)
                              totals = Map<daily_menu_id, SUM(jumlah_porsi)>, iterasi ASC id
                              untuk tiap (menuId, sum):
                                row = menuRepo.findByIdForUpdate(menuId, client)
                                kalau row === null → skip (defensive; tak mungkin
                                                     karena guard MENU_IN_USE)
                                menuRepo.incrementQuota(menuId, sum, client)
                              orderRepo.update(id, { status:'cancelled', cancelled_at: NOW() })
                              COMMIT → { id, status:'cancelled', quota_restored:true }
  (item dengan daily_menu_id NULL dilewati saat agregasi restore)
```

### 6.4 `PUT /api/v1/menus/:id`

```
route: auth, validate({ params: idParam, body: updateMenuSchema })
service.updateMenu(id, body, user):
  pool.connect() → BEGIN
  if (body.kuota_awal === undefined && body.sisa_kuota === undefined && body.harga === undefined)
    → throw 400 VALIDATION_ERROR   // jaring pengaman selain Joi .min(1)
  row = menuRepo.findByIdForUpdate(id, client)
    null → throw 404 NOT_FOUND
  if (body.kuota_awal !== undefined && user.role !== 'owner')
    → throw 403 FORBIDDEN
  final_kuota_awal = body.kuota_awal ?? row.kuota_awal
  final_sisa_kuota = body.sisa_kuota ?? row.sisa_kuota
  final_harga      = body.harga !== undefined ? body.harga : row.harga   // null valid, JANGAN ??
  basic check:
    final_kuota_awal >= 0 && final_sisa_kuota >= 0
    final_sisa_kuota <= final_kuota_awal
    final_harga IS NULL OR final_harga >= 0
    → else throw 400 VALIDATION_ERROR
  invariant (KRITIS — berlaku untuk state final, bukan hanya saat kuota_awal berubah):
    confirmed_porsi = menuRepo.sumConfirmedPorsi(id, client)
    if (final_sisa_kuota + confirmed_porsi > final_kuota_awal)
      → throw 400 VALIDATION_ERROR:
        "sisa_kuota (X) + confirmed_porsi (Y) melebihi kuota_awal (Z).
         Cancel order confirmed dulu sebelum menaikkan sisa_kuota
         atau menurunkan kuota_awal."
  menu = menuRepo.update(id, { kuota_awal: final_kuota_awal, sisa_kuota: final_sisa_kuota, harga: final_harga }, client)
  COMMIT
  return menu (200)               // row dari RETURNING
```
`sumConfirmedPorsi`: `SELECT COALESCE(SUM(oi.jumlah_porsi),0)::int FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE oi.daily_menu_id = $1 AND o.status = 'confirmed'`.

### 6.5 `POST /api/v1/menus`

```
route: auth, validate({ body: createMenuSchema })
service:
  try {
    menu = menuRepo.create({ ...payload, sisa_kuota: payload.kuota_awal }, pool)
  } catch (err) {
    if (err.code === '23505' && err.constraint === 'uq_daily_menu_per_date')
      throw 409 DUPLICATE_MENU ("Menu X sudah ada di tanggal Y")
    throw err
  }
  return menu (201)
```
`uq_daily_menu_per_date` sekarang **`UNIQUE (tanggal, lower(nama_menu))`** → `Ayam` dan `ayam` di tanggal yang sama dianggap duplikat (`409 DUPLICATE_MENU`). Ini juga menyelaraskan unique index dengan pencocokan nama hasil AI yang case-insensitive (§6.7).

### 6.6 `DELETE /api/v1/menus/:id` (owner-only)

```
route: auth, validate({ params: idParam }), requireRole('owner')
service:
  pool.connect() → BEGIN
  row = menuRepo.findByIdForUpdate(id, client)     // lock → tidak race dengan confirm
    null → throw 404 NOT_FOUND
  confirmedCount = menuRepo.countConfirmedOrders(id, client)
  kalau > 0 → throw 409 MENU_IN_USE (details: { confirmed_order_count: confirmedCount })
  menuRepo.delete(id, client)
  COMMIT
  return { deleted_id: id }
```
`countConfirmedOrders`: `SELECT COUNT(DISTINCT o.id)::int FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE oi.daily_menu_id = $1 AND o.status = 'confirmed'` — **COUNT DISTINCT order**, sehingga `confirmed_order_count` = jumlah order, bukan jumlah baris item.

### 6.7 `POST /api/v1/orders/parse` (+ adapter AI)

```
route: auth, validate({ body: parseSchema })
service:
  tanggal = body.tanggal                        // WAJIB eksplisit, bukan default
  menus   = menuRepo.findAllByTanggal(tanggal, pool)
  kalau menus.length === 0 → throw 400 VALIDATION_ERROR
    ("Belum ada menu untuk tanggal X. Input menu dulu via POST /api/v1/menus
     sebelum parse.")
  input = { raw_text_wa: body.raw_text_wa, pengirim_akun: blankToNull(body.pengirim_akun) }
  try   { ai = await aiService.parse({ ...input, daily_menus: menus.map(m => m.nama_menu) }) }
  catch (err) { await logParse({ user_id, tanggal, ...input, status: 'failed', error_message: err.message })
                throw err }
  await logParse({ user_id, tanggal, ...input, status: 'success', response: ai })  // sebelum enrichment
  // enrichment daily_menu_id: CASE-INSENSITIVE + trim, nama diganti kanonik DB
  byName = Map(menus.map(m => [m.nama_menu.trim().toLowerCase(), m]))
  ai.items = ai.items.map(i => {
    const menu = byName.get(i.nama_menu.trim().toLowerCase())
    return { ...i, daily_menu_id: menu?.id ?? null,
                   nama_menu:     menu?.nama_menu ?? i.nama_menu }
  })
  // normalisasi needs_review — FE TIDAK mengimplementasikan aturan lampiran
  if (ai.is_order && !ai.needs_review
      && (ai.items.length === 0 || ai.items.some(i => !i.daily_menu_id))) {
    ai.needs_review = true
    ai.alasan_review ??= ai.items.length ? 'Menu tidak ada di daftar hari ini'
                                         : 'Item tidak terbaca dari chat'
  }
  return ai    // controller: success(res, ai) — bentuk final di ERD §4.4
```

`src/services/ai.service.js` (**sudah ada di repo**, satu-satunya tempat backend memanggil AI). **Path AE bukan `/parse`:**

```
parse({ raw_text_wa, pengirim_akun, daily_menus }):
  try {
    res = await axios.post(`${AI_SERVICE_URL}/api/v1/parse-order`, {
      pesan:             raw_text_wa,
      pengirim:          pengirim_akun ?? null,         // nama field AE, bukan pengirim_akun
      daily_active_menu: daily_menus.length ? daily_menus : null,
    }, { timeout: Number(AI_TIMEOUT_MS) || 30000 })
  } catch (err) → throw 502 AI_SERVICE_ERROR
    // jaringan, timeout, non-2xx — termasuk 503 "artefak model belum ada"
  ai = res.data
  validasi bentuk: is_order boolean; items array; tiap item nama_menu string non-kosong,
                   jumlah_porsi integer >= 1, catatan_item string|null;
                   nama_pemesan / catatan_transaksi / metode_antar_terdeteksi / alasan_review
                   string|null
  bentuk lain → throw 502 AI_SERVICE_ERROR (BUKAN 500)
  normalize: buang field di luar kontrak; is_order=false → items []
  return ai
```

Kontrak AE diverifikasi langsung di `ae/production/api/main.py` + `src/schema.py` (field `pesan`/`pengirim`/`daily_active_menu`, response 7 field). `tanggal`, `waktu`, `context_messages` ada di AE tapi **belum dipakai** backend.

`POST /api/v1/orders/parse` **tidak** menyentuh `daily_menus` (read-only — `sisa_kuota` belum berubah).

**Riwayat AI (`ai_parse_logs`):** `logParse` = `aiLogRepo.create(...)` dibungkus `try/catch` — gagal menyimpan hanya `console.error`, parse tetap lanjut. `user_id` = `req.user.id` (controller meneruskannya ke service). `response` = hasil adapter yang sudah dinormalisasi, **sebelum** `daily_menu_id` dicocokkan. Pre-check menu kosong (400) tidak memanggil AI → tidak dicatat. Ini log pemakaian AI, bukan audit aksi pengguna.

Catatan: `created_by_user_id` diisi dari `req.user.id` (JWT), **bukan** dari body request. Ini satu-satunya audit trail di MVP; aksi lain (ubah menu, cancel) belum di-audit.

### 6.8 `PUT /api/v1/operational/:tanggal` — UPSERT

```
route: auth, validate({ params: tanggalParam, body: operationalSchema })
service:
  row = operationalRepo.upsert(tanggal, { status_operasional, catatan_harian: blankToNull(catatan_harian) }, pool)
  return row   // selalu 200
repo SQL:
  INSERT INTO daily_operational (tanggal, status_operasional, catatan_harian)
  VALUES ($1, $2, $3)
  ON CONFLICT (tanggal) DO UPDATE
    SET status_operasional = EXCLUDED.status_operasional,
        catatan_harian     = EXCLUDED.catatan_harian,
        updated_at         = NOW()
  RETURNING tanggal, status_operasional, catatan_harian, updated_at
```
Row belum ada → dibuat; sudah ada → di-update. **Bukan UPDATE-only.** Replace penuh (`catatan_harian` tak dikirim → `NULL`).

### 6.9 `GET /api/v1/menus`

```
route: auth, validate({ query: listMenusQuery })
service:
  tanggal = query.tanggal ?? todayWIB()
  menus = menuRepo.findAllByTanggal(tanggal, pool)      // ORDER BY created_at ASC, nama_menu ASC
  op    = operationalRepo.findByTanggal(tanggal, pool)  // null kalau belum ada row
  return {
    tanggal,
    status_operasional: op?.status_operasional ?? 'BUKA_REGULER',
    catatan_harian:     op?.catatan_harian ?? null,     // null kalau belum ada row
    menus,
  }
```
`catatan_harian` ikut dikembalikan supaya field yang bisa ditulis lewat `PUT /operational/:tanggal` juga bisa dibaca FE (tanpa endpoint baru).

### 6.10 `GET /api/v1/orders` & `GET /api/v1/orders/:id`

```
GET /orders
route: auth, validate({ query: listOrdersQuery })
service:
  tanggal = query.tanggal ?? (query.status ? null : todayWIB())
  orders  = orderRepo.findAllByFilter({ tanggal, status: query.status ?? null }, pool)
            // WHERE ($1::date IS NULL OR tanggal_pesan = $1)
            //   AND ($2::text IS NULL OR status = $2)
            // ORDER BY created_at DESC LIMIT 200      (SELECT tanpa raw_text_wa)
  items   = orderRepo.findItemsByOrderIds(orders.map(o => o.id), pool)
  gabungkan items ke order (urut nama_menu ASC, id ASC)
  return { total: orders.length, orders }

GET /orders/:id
route: auth, validate({ params: idParam })
service: order = orderRepo.findById(id, pool) (header + raw_text_wa + items); null → 404 NOT_FOUND
```
Properti `created_by_user_id` **dibuang** dari semua response.

### 6.11 `GET /api/v1/dashboard/summary`

```
route: auth, validate({ query: dashboardQuery })
service:
  tanggal = query.tanggal ?? todayWIB()
  s = orderRepo.getSummaryByTanggal(tanggal, pool)
  return {
    tanggal,
    ringkasan_pesanan: { total_confirmed, total_needs_review, total_porsi_terpesan },
    rekap_dapur_per_menu: [...]
  }
repo (3 query berurutan, semua ::int):
  1) SELECT COUNT(*) FILTER (WHERE status='confirmed')::int      AS total_confirmed,
            COUNT(*) FILTER (WHERE status='needs_review')::int   AS total_needs_review
     FROM orders WHERE tanggal_pesan = $1
  2) SELECT COALESCE(SUM(oi.jumlah_porsi),0)::int AS total_porsi_terpesan
     FROM order_items oi JOIN orders o ON o.id = oi.order_id
     WHERE o.tanggal_pesan = $1 AND o.status = 'confirmed'
  3) SELECT m.id AS daily_menu_id, m.nama_menu, m.kuota_awal, m.sisa_kuota,
            COALESCE(SUM(oi.jumlah_porsi) FILTER (WHERE o.status = 'confirmed'), 0)::int
              AS total_porsi_dipesan
     FROM daily_menus m
     LEFT JOIN order_items oi ON oi.daily_menu_id = m.id
     LEFT JOIN orders o ON o.id = oi.order_id
     WHERE m.tanggal = $1
     GROUP BY m.id ORDER BY m.nama_menu ASC
```

### 6.12 Auth & Health

```
POST /auth/login   (publik)  route: validate({ body: loginSchema })
  handle = body.username ?? body.email            // FE fs/jelita mengirim `email`
  user   = userRepo.findByUsername(handle)        // SQL: WHERE lower(username) = lower($1)
  if (!user || !(await bcrypt.compare(body.password, user.password_hash)))
    throw 401 INVALID_CREDENTIALS                 // pesan identik di kedua kasus
  token = jwt.sign({ id: user.id, role: user.role }, JWT_SECRET, { expiresIn: JWT_EXPIRES_IN })
  return { token, user: { id, username, nama_lengkap, role } }   // tanpa password_hash

POST /auth/register  (publik, INVITE_CODE)  route: validate({ body: registerSchema })
  kalau !process.env.INVITE_CODE || body.kode_undangan !== INVITE_CODE
    → throw 400 VALIDATION_ERROR ("Kode undangan salah.")
  payload = {
    username:     body.email.trim().toLowerCase(),   // handle = email
    password_hash: await bcrypt.hash(body.password, 10),
    nama_lengkap: body.nama.trim(),
    role:         'owner',                            // FE belum punya UI role
  }
  try { user = userRepo.create(payload, pool) }
  catch (err) { err.code === '23505' && err.constraint === 'uq_users_username_lower'
                  ? throw 409 DUPLICATE_USER : throw err }
  token = jwt.sign({ id: user.id, role: user.role }, ...)
  return 201 { token, user: { id, username, nama_lengkap, role } }

GET /auth/me       route: auth
  user = userRepo.findById(req.user.id); null → throw 401 INVALID_TOKEN
  return { id, username, nama_lengkap, role }       // tanpa password_hash
  // Query kedua disengaja: req.user dari middleware hanya { id, role }

PUT /auth/password  route: auth, validate({ body: changePasswordSchema })
  // user id dari token (req.user.id), bukan dari body
  user = userRepo.findByIdWithPassword(req.user.id)
  if (!user) → throw 401 INVALID_TOKEN
  if (!(await bcrypt.compare(body.password_lama, user.password_hash)))
    → throw 400 INVALID_PASSWORD ("Password lama salah.")   // sengaja bukan 401
  await userRepo.updatePassword(req.user.id, await bcrypt.hash(body.password_baru, 10))
  return { message: 'Password berhasil diubah.' }
  // token lama tetap valid sampai JWT_EXPIRES_IN habis (belum ada revoke/blacklist)

GET /health & /api/v1/health & /api/health   (publik)
  pool.query('SELECT 1') ok  → success(res, { status:'ok', database:'connected', timestamp: ISO })
  gagal                      → 503 { success:false, error:{ code:'INTERNAL_ERROR',
                                     message:'Database tidak terhubung', details:null } }
```

> **Kenapa akun register = `owner`?** FE belum punya UI role, tetapi tombolnya memanggil aksi owner-only (`DELETE /menus/:id`, `POST /orders/:id/cancel`, ubah `kuota_awal`). Kalau akun baru `admin`, tombol-tombol itu jadi `403`. Role `admin` tetap tersedia untuk kebutuhan lain (mis. akun kasir yang dibuat manual via SQL).

---

### 6.13 `POST /api/v1/menus/bulk`

Dipakai halaman Input Menu Harian FE: simpan banyak menu sekali klik. **Satu transaction — satu gagal = semua batal.**

```
route: auth, validate({ body: bulkMenusSchema })
service:
  pool.connect() → BEGIN
  created = []
  for (const m of body.menus) {            // urutan dipertahankan
    try {
      created.push(menuRepo.create(
        { tanggal: body.tanggal, ...m, sisa_kuota: m.kuota_awal }, client))
    } catch (err) {
      if (err.code === '23505' && err.constraint === 'uq_daily_menu_per_date')
        throw 409 DUPLICATE_MENU (`Menu "${m.nama_menu}" sudah ada di tanggal ${body.tanggal}.`)
      throw err
    }
  }
  COMMIT
  return { menus: created }                // controller: success(res, ..., 201)
```
`menus` 1–100 item; `sisa_kuota = kuota_awal`; `is_ad_hoc` default `false`. Duplikat **case-insensitive** ikut tertangkap index `uq_daily_menu_per_date`. Rollback total: tidak ada baris yang tersisa kalau satu gagal.

---

### 6.14 `PATCH /api/v1/orders/:id/status-dapur`

```
route: auth, validate({ params: idParam, body: statusDapurSchema })
service (satu statement atomik, tanpa transaction tambahan):
  row = orderRepo.markKitchenDone(id, pool)
    // UPDATE orders SET status_dapur = 'selesai'
    //  WHERE id = $1 AND status = 'confirmed' AND status_dapur = 'diproses'
    //  RETURNING id, status, status_dapur
  kalau row null:
    ada order dengan id itu?  → tidak: throw 404 NOT_FOUND
                                ya   : throw 400 VALIDATION_ERROR
                                       ("Pesanan ini sudah selesai atau belum dikonfirmasi.")
  return row                              // 200 { id, status, status_dapur }
```
Satu arah: hanya `diproses → selesai`, hanya untuk order `confirmed`. Tidak menyentuh `status` pesanan maupun kuota.

### 6.15 `POST /api/v1/dashboard/generate-summary`

```
route: auth, validate({ body: generateSummarySchema })     // tanggal?, forecast_besok? (catatan_khusus dari client di-strip)
service (dashboard.service.generateSummary):
  tanggal = body.tanggal ?? todayWIB()
  [rekap, catatan_khusus] = await Promise.all([
    summary(tanggal),                                      // = §6.11 → { tanggal, ringkasan_pesanan, rekap_dapur_per_menu }
    orderRepo.findConfirmedItemNotes(tanggal, pool),
  ])
  return aiService.generateSummary({ ...rekap, catatan_khusus, forecast_besok: body.forecast_besok ?? null })
repo findConfirmedItemNotes:
  SELECT o.nama_pemesan_aktual AS nama_pemesan, oi.nama_menu, oi.jumlah_porsi, oi.catatan_item,
         o.catatan_transaksi, o.metode_antar
  FROM orders o JOIN order_items oi ON oi.order_id = o.id
  WHERE o.tanggal_pesan = $1 AND o.status = 'confirmed'
  ORDER BY o.created_at, oi.nama_menu, oi.id
  LIMIT 500
```

`ai.service.generateSummary` (memakai helper `callAi` yang sama dengan `parse`):
```
  res = await axios.post(`${AI_SERVICE_URL}/api/v1/generate-summary`,
          { tanggal, ringkasan_pesanan, rekap_dapur_per_menu, catatan_khusus: [], forecast_besok: null },
          { timeout: Number(AI_TIMEOUT_MS) || 30000 })
  catch → throw 502 AI_SERVICE_ERROR              // jaringan, timeout, non-2xx
  validasi: ringkasan_dapur & ringkasan_pemilik string; poin_penting string[];
            source ∈ { 'gemini', 'fallback' }; tanggal / model_used / fallback_reason string|null
  bentuk lain → throw 502 AI_SERVICE_ERROR
  return { tanggal, ringkasan_dapur, ringkasan_pemilik, poin_penting, source, model_used, fallback_reason }
```

- Kontrak AE diverifikasi di `ae/production/src/schema.py` (`GenerateSummaryRequest` / `GenerateSummaryResponse`) dan `src/genai/summary.py`.
- **Dua timeout berlapis:** Gemini 10 detik (`GEMINI_TIMEOUT_SECONDS`, di AI) < `AI_TIMEOUT_MS` 30 detik (di backend). Gemini timeout/kuota habis/key kosong ditangani AI sendiri → `200` `source: "fallback"`, backend tidak ikut campur.
- Read-only: tidak menulis ke DB dan **tidak** ke `ai_parse_logs`.
- `catatan_khusus` berisi teks bebas pelanggan dan bisa diteruskan AI ke Gemini; lihat ERD §5 #39.

---

## 7. Environment Variables

| Var | Dipakai | Default dev | Catatan |
|---|---|---|---|
| `PORT` | backend | `3000` | |
| `DATABASE_URL` | backend | `postgres://postgres:postgres@db:5432/kantin_baiiq` | **Di Docker pakai `db`** |
| `JWT_SECRET` | backend | `dev-secret-change-me` | **Wajib ganti di prod**, min 32 char (dicek saat startup kalau `NODE_ENV=production`) |
| `JWT_EXPIRES_IN` | backend | `7d` | |
| `AI_SERVICE_URL` | backend | `http://ai:8000` | **Di Docker pakai `ai`** |
| `AI_TIMEOUT_MS` | backend | `30000` | Timeout axios ke AI → lewat = `502 AI_SERVICE_ERROR` |
| `GEMINI_API_KEY` | ai | *(kosong)* | Secret Google AI Studio (dipegang Fatiyya). **Jangan commit.** Kosong = ringkasan fallback (`missing_api_key`). Dibaca container `ai`, bukan backend; diteruskan lewat `docker-compose.yml` (`${GEMINI_API_KEY:-}`) |
| `GEMINI_MODEL` | ai | `gemini-2.5-flash` | |
| `GEMINI_TIMEOUT_SECONDS` | ai | `10` | Batas panggilan Gemini. **Harus lebih kecil** dari `AI_TIMEOUT_MS` (30 detik) |
| `CORS_ORIGIN` | backend | `http://localhost:5173` | Origin FE; boleh beberapa, pisah koma |
| `NODE_ENV` | backend | `development` | |
| `SEED_ADMIN_USERNAME` | backend | `admin@kantin.test` | Handle login (`users.username`). **Wajib format email** agar bisa diketik di input `type="email"` FE |
| `SEED_ADMIN_PASSWORD` | backend | `admin123` | Di-hash `bcrypt`, **wajib ganti di prod** |
| `SEED_ADMIN_NAMA_LENGKAP` | backend | `Admin Kantin` | |
| `SEED_ADMIN_ROLE` | backend | `owner` | `admin` atau `owner`; nilai lain → backend gagal start |
| `INVITE_CODE` | backend | *(kosong)* | Kode undangan `POST /auth/register`. **Kosong = register selalu menolak** (400) |
| `POSTGRES_USER` | db | `postgres` | |
| `POSTGRES_PASSWORD` | db | `postgres` | |
| `POSTGRES_DB` | db | `kantin_baiiq` | |

**`.env.example` (salin apa adanya):**
```
PORT=3000
DATABASE_URL=postgres://postgres:postgres@db:5432/kantin_baiiq
JWT_SECRET=dev-secret-change-me
JWT_EXPIRES_IN=7d
AI_SERVICE_URL=http://ai:8000
AI_TIMEOUT_MS=30000
CORS_ORIGIN=http://localhost:5173
NODE_ENV=development
SEED_ADMIN_USERNAME=admin@kantin.test
SEED_ADMIN_PASSWORD=admin123
SEED_ADMIN_NAMA_LENGKAP=Admin Kantin
SEED_ADMIN_ROLE=owner
INVITE_CODE=BAIIQ2026
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=kantin_baiiq

# --- AI generatif (dipakai service `ai`, bukan backend) ---
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
GEMINI_TIMEOUT_SECONDS=10
```

**Seed:** `config/seed.js` dijalankan sekali saat startup. Kalau `users` kosong → buat dari `SEED_ADMIN_*`. Kalau sudah ada → **skip** (idempotent). Register **bukan** jalur utama: `POST /auth/register` hanya hidup kalau `INVITE_CODE` diisi, dan akun hasil register dibuat `owner`.

**Menambah user kedua (mis. kasir ber-role `admin`)** — satu perintah SQL, hash bcrypt dibuat Postgres (`pgcrypto`; hasil `$2a$` kompatibel dengan `bcrypt.compare`):
```sql
INSERT INTO users (username, password_hash, nama_lengkap, role)
VALUES ('kasir1', crypt('PasswordKuat123', gen_salt('bf', 10)), 'Kasir Satu', 'admin');
```
Jalankan: `docker compose exec db psql -U postgres -d kantin_baiiq`. Kalau user lama dihapus lalu di-seed ulang, token lama otomatis ditolak `401 INVALID_TOKEN` (ERD §5 #27).

**Aturan:** setiap var baru **wajib** ditambahkan ke `.env.example` di PR yang sama.

---

## 8. Docker Setup

### 8.1 Command harian

```bash
docker compose up -d              # start semua
docker compose logs -f backend    # log backend
docker compose up -d --build backend  # rebuild backend
docker compose down               # stop (data tetap)
docker compose down -v            # stop + hapus data (HATI-HATI)
docker compose exec backend sh
docker compose exec db psql -U postgres -d kantin_baiiq
```

> `backend` menunggu `ai` berstatus healthy, bukan sebaliknya. Service AI = `ae/production` (FastAPI); kontraknya `GET /health` dan **`POST /api/v1/parse-order`** (bukan `/parse`). Selama artefak model belum ada, `GET /health` AE tetap `200` (`status: "model_missing"`) sehingga backend tetap bisa start; parse akan `503` di AE → `502 AI_SERVICE_ERROR` di backend.

### 8.2 Gotcha

| Masalah | Solusi |
|---|---|
| `password authentication failed` | Volume lama punya password beda → `docker compose down -v` |
| Backend crash start sebelum DB siap | `depends_on: condition: service_healthy` |
| Migrasi baru belum diterapkan | `docker compose run --rm backend npm run migrate` (backend juga menjalankannya otomatis saat start) |
| Backend langsung exit saat start di DB lama (error `already exists`) | DB dibuat sebelum ada node-pg-migrate. Tandai 001 sudah jalan: `docker compose run --rm backend npm run migrate -- 1 --fake`, lalu `... npm run migrate`, lalu `docker compose up -d` |
| Ubah `package.json` nggak kebaca | `docker compose up -d --build backend` |
| Port 5432 bentrok | Ubah ke `"5433:5432"` |
| Healthcheck backend gagal | Pakai alias `GET /health` (bukan `/api/v1/health`) di `docker-compose.yml` |

### 8.3 Aturan Docker

- **Semua development WAJIB lewat Docker.**
- Volume `./src` untuk hot-reload (nodemon).
- `node_modules` **jangan** di-mount.
- Skema dikelola **node-pg-migrate**: file SQL berurutan di `migrations/`, tercatat di tabel `pgmigrations`. Backend menjalankan `npm run migrate` otomatis sebelum start (compose dev dan `Dockerfile`). Rollback satu langkah: `npm run migrate:down`.
- `001_init.sql` = salinan `fs/docs/init.sql` (jangan diedit, tanpa rollback). Ubah skema → buat file baru (`003_nama.sql`) dengan blok `-- Up Migration` dan `-- Down Migration`; jangan edit file yang sudah pernah dijalankan. Tidak perlu `docker compose down -v`.

### 8.4 Referensi `docker-compose.yml`

```yaml
# fs/backend/docker-compose.yml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    ports: ["5432:5432"]
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 10

  ai:                                           # = ae/production (FastAPI)
    build: ../../ae/production                  # Dockerfile AE BELUM ADA → tambahkan saat integrasi
    ports: ["8000:8000"]
    environment:
      ORDER_PARSER_MODEL_DIR: /app/artifacts/order_parser_v1
      GEMINI_API_KEY: ${GEMINI_API_KEY:-}               # secret, isi di .env server (jangan hardcode)
      GEMINI_MODEL: ${GEMINI_MODEL:-gemini-2.5-flash}
      GEMINI_TIMEOUT_SECONDS: ${GEMINI_TIMEOUT_SECONDS:-10}
    volumes:
      - ../../ae/production/artifacts:/app/artifacts:ro   # bobot model di-gitignore
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
      interval: 10s
      timeout: 3s
      retries: 10

  backend:
    build: .
    env_file: .env
    ports: ["3000:3000"]
    depends_on:
      db: { condition: service_healthy }
      ai: { condition: service_healthy }
    volumes:
      - ./src:/app/src
      - ./migrations:/app/migrations
    command: sh -c "npm run migrate && npx nodemon src/index.js"
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://localhost:3000/health || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10

volumes:
  pgdata:
```
`docker compose up -d --build` dijalankan **dari `fs/backend/`**. `ai` di-build dari `ae/production` apa adanya — backend **tidak boleh** gagal start hanya karena model AI belum tersedia.
`backend/Dockerfile`: base `node:20-alpine`, `WORKDIR /app`, `COPY package*.json`, `RUN npm ci`, `COPY . .`, `CMD ["sh", "-c", "npm run migrate && node src/index.js"]`. Dependencies: `express`, `pg`, `jsonwebtoken`, `bcrypt`, `joi`, `axios`, `cors`, `morgan`, `node-pg-migrate`; dev: `nodemon`.

---

## 9. Git Workflow

### 9.1 Branch strategy

```
main         ← production-ready, di-protect
  └── dev    ← integrasi harian, target PR
       └── feat/<nama>/<topik>
       └── fix/<nama>/<topik>
```

**Aturan:**
- `main` tidak boleh push langsung.
- `dev` di-push langsung hanya oleh integrator.
- Semua fitur lewat PR ke `dev`, minimal 1 approval backend dev lain.
- PR harus hijau: `docker compose up` jalan, test Postman sukses.

### 9.2 Commit message (Conventional Commits)

```
feat(menu): tambah endpoint PUT /api/v1/menus/:id
fix(order): rollback transaction saat kuota kurang
docs(blueprint): update arsitektur transaction
refactor(auth): pindah SQL ke user.repository
```

### 9.3 PR checklist

```
- [ ] `docker compose up -d` jalan tanpa error
- [ ] `/health` OK, `/api/health` OK, `/api/v1/health` OK
- [ ] Endpoint yang diubah di-test di Postman, screenshot di PR
- [ ] Tidak ada SQL di controller
- [ ] Tidak ada query string interpolation
- [ ] Error mengikuti format { success: false, error: { code, message } }
- [ ] Semua endpoint baru memakai prefix /api/v1
- [ ] `.env.example` di-update kalau nambah var
- [ ] `BLUEPRINT_BACKEND.md` di-update kalau nambah error code / ubah arsitektur
```

---

## 10. Definition of Done (per fitur)

1. ✅ Endpoint bisa diakses lewat Postman, response sesuai kontrak `ERD_AND_API_CONTRACT.md`
2. ✅ Happy path **dan** minimal 2 error path di-tes
3. ✅ SQL di repository, transaction di service, controller tipis
4. ✅ Validasi Joi di route
5. ✅ Auth middleware terpasang (kecuali `/health`, `/api/health`, `/api/v1/health`, `/api/v1/auth/login`, `/api/v1/auth/register`)

---

## 11. Panduan Onboarding Orang Baru (5 menit)

```bash
# 1. Clone repo
git clone <repo-url> && cd Dataset-Kantin-Baiiq/fs/backend

# 2. Copy env
cp .env.example .env

# 3. Baca dokumen ini (dari fs/docs/)
cat ../docs/BLUEPRINT_BACKEND.md

# 4. Nyalakan (seed user otomatis dari SEED_ADMIN_*)
docker compose up -d --build

# 5. Cek
curl http://localhost:3000/health            # alias Docker
curl http://localhost:3000/api/health        # alias FE (deprecated)
curl http://localhost:3000/api/v1/health
# → {"success":true,"data":{"status":"ok","database":"connected",...}}

curl http://localhost:8000/health
# → {"status":"ok"}  (atau "model_missing" kalau artefak model belum ada)

# 6. Login — dua bentuk sama-sama valid
curl -X POST http://localhost:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@kantin.test","password":"admin123"}'
curl -X POST http://localhost:3000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin@kantin.test","password":"admin123"}'
# → simpan token
```

Register **tidak wajib**: halaman Daftar FE memanggil `POST /api/v1/auth/register` dengan kode undangan (`INVITE_CODE`, default dev `BAIIQ2026`). Kalau env itu dikosongkan, endpoint selalu menolak dan user tambahan dibuat manual lewat `INSERT` di §7.

---

## 12. Yang **Belum** Ada (dan kenapa)

| Fitur | Status | Kenapa |
|---|---|---|
| Nginx / reverse proxy | ❌ Belum | Render/VPS handle |
| Frontend container | ❌ Belum | Tim FE urus |
| Migration tool (`node-pg-migrate`) | ✅ Ada | `npm run migrate` / `migrate:down`; jalan otomatis saat start (§8.3) |
| CI/CD (GitHub Actions) | ❌ Belum | Manual deploy cukup |
| Rate limiting | ❌ Belum | Internal admin, low traffic |
| Refresh token | ❌ Belum | JWT 7d cukup |
| Register | ✅ Ada (opsional) | `POST /api/v1/auth/register`, digerbangi `INVITE_CODE`; akun hasil register = `owner`. Kosongkan env → endpoint selalu menolak |
| Ganti password | ✅ Ada | `PUT /api/v1/auth/password` (auth, body `password_lama` & `password_baru`); password lama salah → `400 INVALID_PASSWORD`. Bukan alur lupa password; token lama tetap berlaku sampai expired |
| Manajemen user (CRUD) | ⚠️ Manual SQL / register | 2–6 user internal, belum perlu UI. Role `admin`/`owner` diatur manual |
| RBAC penuh | ⚠️ Minimal | 2 role (admin, owner). Owner-only: hapus menu, ubah `kuota_awal`, **cancel pesanan (semua status)**. |
| Dashboard analitik/tren (Streamlit) | ⚠️ Opsional, terpisah | Tim DS konsumsi PostgreSQL **read-only** langsung; bukan lewat API. Tidak dihitung dalam MVP backend. |
| Riwayat Gen AI | ✅ Ada | Tabel `ai_parse_logs` (migrasi 002): input, hasil AI, status sukses/gagal, user. Belum ada endpoint untuk membacanya — query lewat SQL |
| Ringkasan harian Gen AI | ✅ Ada | `POST /dashboard/generate-summary` (Gemini + fallback template). Read-only; hasil **tidak disimpan** dan tidak masuk `ai_parse_logs`. Belum ada rate limiting/cache, jadi tiap panggilan memakai kuota Gemini |
| Audit trail penuh | ⚠️ Minimal | Hanya `orders.created_by_user_id` (confirm order). Ubah/hapus menu, cancel, ubah status operasional **belum** di-audit. Kalau butuh, tambah tabel `audit_log` di iterasi berikutnya. |
| Unit test | ⚠️ Opsional | Prioritas manual Postman |
| Swagger / OpenAPI | ⚠️ Opsional | Kontrak ERD sudah acuan |
| Soft delete menu | ❌ Ditolak | DELETE menu yang masih dipakai order confirmed diblokir (`MENU_IN_USE`). Cukup untuk MVP. |
| Idempotency key (anti klik ganda) | ❌ Belum | Klik ganda konfirmasi → order dobel. **FE wajib disable tombol saat request berjalan**; remediasi = owner cancel. |
| Edit order `confirmed` | ❌ Ditolak | Salah input → owner cancel + input ulang. Menjaga logika kuota tetap sederhana. |
| Pagination `GET /orders` | ⚠️ Batas 200 baris | Cukup untuk volume 1 kantin; tambah pagination kalau perlu. |
| `GET /menus/:id` | ❌ Tidak ada | List per tanggal sudah memuat semua field. |
| Case-insensitive unik nama menu | ✅ Selesai | `uq_daily_menu_per_date` = `UNIQUE (tanggal, lower(nama_menu))` — `Ayam` = `ayam`, sejalan dengan pencocokan hasil AI |
| Alias `/api` | ⚠️ Deprecated | Router yang sama dengan `/api/v1`; hanya untuk FE `fs/jelita` yang sudah jadi. Boleh dihapus kalau FE pindah ke `/api/v1` |

Kalau ada orang baru nanya "kok nggak ada X?", jawab: **"lihat §12"**. Kalau mau tambah X, **PR ke dokumen ini dulu**.

> "Kami pakai JWT untuk semua endpoint admin. User utama di-seed dari env saat startup; register hanya hidup dengan kode undangan (`INVITE_CODE`) dan akun hasilnya `owner`, jadi tidak ada pendaftaran publik terbuka. RBAC dibatasi 2 role (admin, owner); aksi destruktif owner-only: hapus menu, ubah `kuota_awal`, dan cancel pesanan (semua status). Endpoint operasional harian setara untuk admin dan owner."

---

## 13. Referensi Validator Joi (final — salin, jangan reinterpretasi)

> Semua tanggal divalidasi sebagai **string**, BUKAN `Joi.date()` (yang mengubahnya jadi objek `Date` dan memunculkan bug timezone).

```js
// validators/common.js
const Joi = require('joi');

const uuid = Joi.string().lowercase()
  .pattern(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i)
  .messages({ 'string.pattern.base': '{{#label}} harus UUID' });

const dateString = Joi.string()
  .pattern(/^\d{4}-\d{2}-\d{2}$/)
  .custom((v, helpers) => {
    const d = new Date(`${v}T00:00:00Z`);
    return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== v
      ? helpers.error('any.invalid') : v;           // tolak 2026-02-30
  })
  .messages({ 'string.pattern.base': '{{#label}} harus YYYY-MM-DD', 'any.invalid': '{{#label}} bukan tanggal valid' });

const idParam      = Joi.object({ id: uuid.required() });
const tanggalParam = Joi.object({ tanggal: dateString.required() });
module.exports = { uuid, dateString, idParam, tanggalParam };
```

```js
// validators/order.schema.js
const Joi = require('joi');
const { uuid, dateString } = require('./common');

const optText = (max) => Joi.string().trim().max(max).allow(null, '').optional();

const itemConfirmed = Joi.object({
  daily_menu_id: uuid.required(),
  nama_menu:     Joi.string().trim().max(150).optional(),   // diabaikan server (di-overwrite)
  jumlah_porsi:  Joi.number().integer().min(1).max(1000).required(),
  catatan_item:  optText(500),
});

const itemReview = Joi.object({
  daily_menu_id: uuid.allow(null).optional(),
  nama_menu: Joi.string().trim().max(150).when('daily_menu_id', {
    is: Joi.string().required(),      // terisi → opsional (di-overwrite)
    then: Joi.optional(),
    otherwise: Joi.required(),        // null/undefined → wajib
  }),
  jumlah_porsi:  Joi.number().integer().min(1).max(1000).required(),
  catatan_item:  optText(500),
});

// POST /orders/confirm
const confirmSchema = Joi.object({
  tanggal_pesan:       dateString.optional(),               // default todayWIB() di service
  pengirim_akun:       optText(100),
  nama_pemesan_aktual: Joi.string().trim().min(1).max(100).required(),
  raw_text_wa:         Joi.string().min(1).max(20000).required(),
  catatan_transaksi:   optText(1000),
  metode_antar:        optText(100),
  status:              Joi.string().valid('confirmed', 'needs_review').required(),
  alasan_review: Joi.when('status', {
    is: 'needs_review',
    // FE boleh kosong ("Simpan dulu, cek nanti") → service mengisi default
    // "Dicek manual oleh admin". Jangan .required() di sini.
    then: Joi.string().trim().max(500).allow(null, '').optional(),
    otherwise: Joi.valid(null, '').optional(),
  }),
  items: Joi.when('status', {
    is: 'confirmed',
    then: Joi.array().items(itemConfirmed).min(1).max(50).required(),
    otherwise: Joi.array().items(itemReview).max(50).default([]),
  }),
});   // TIDAK ada .unique()/distinct pada daily_menu_id

// PUT /orders/:id/confirm  (field immutable otomatis ter-strip oleh stripUnknown)
const confirmExistingSchema = Joi.object({
  nama_pemesan_aktual: Joi.string().trim().min(1).max(100).required(),
  catatan_transaksi:   optText(1000),
  metode_antar:        optText(100),
  status:              Joi.string().valid('confirmed').required(),
  alasan_review:       Joi.valid(null, '').optional(),
  items:               Joi.array().items(itemConfirmed).min(1).max(50).required(),
});

const parseSchema = Joi.object({
  tanggal:       dateString.required(),
  pengirim_akun: optText(100),
  raw_text_wa:   Joi.string().min(1).max(20000).required(),
});

const listOrdersQuery = Joi.object({
  tanggal: dateString.optional(),
  status:  Joi.string().valid('needs_review', 'confirmed', 'cancelled').optional(),
});

// PATCH /orders/:id/status-dapur — satu arah, hanya diproses → selesai
const statusDapurSchema = Joi.object({
  status_dapur: Joi.string().valid('selesai').required(),
});

module.exports = {
  confirmSchema, confirmExistingSchema, parseSchema, listOrdersQuery, statusDapurSchema,
};
```

```js
// validators/menu.schema.js
const Joi = require('joi');
const { dateString } = require('./common');

const createMenuSchema = Joi.object({
  tanggal:    dateString.required(),
  nama_menu:  Joi.string().trim().min(1).max(150).required(),
  kuota_awal: Joi.number().integer().min(0).max(10000).required(),
  harga:      Joi.number().integer().min(0).max(10000000).allow(null).default(null),
  is_ad_hoc:  Joi.boolean().default(false),
});
const updateMenuSchema = Joi.object({           // nama_menu/tanggal/is_ad_hoc → ter-strip
  kuota_awal: Joi.number().integer().min(0).max(10000),
  sisa_kuota: Joi.number().integer().min(0).max(10000),
  harga:      Joi.number().integer().min(0).max(10000000).allow(null),
}).min(1);   // ← .min(1) dihitung SETELAH strip; body hanya field immutable → 400

// POST /menus/bulk — satu transaction, satu gagal = semua batal
const bulkMenusSchema = Joi.object({
  tanggal: dateString.required(),
  menus: Joi.array().items(Joi.object({
    nama_menu:  Joi.string().trim().min(1).max(150).required(),
    kuota_awal: Joi.number().integer().min(0).max(10000).required(),
    harga:      Joi.number().integer().min(0).max(10000000).allow(null).default(null),
    is_ad_hoc:  Joi.boolean().default(false),
  })).min(1).max(100).required(),
});

const listMenusQuery = Joi.object({ tanggal: dateString.optional() });
module.exports = { createMenuSchema, bulkMenusSchema, updateMenuSchema, listMenusQuery };
```

```js
// validators/operational.schema.js
const Joi = require('joi');

const operationalSchema = Joi.object({
  status_operasional: Joi.string().valid('BUKA_REGULER','MODE_RAMADAN_PO','PO_KHUSUS','LIBUR').required(),
  catatan_harian:     Joi.string().trim().max(500).allow(null, '').optional(),
});
module.exports = { operationalSchema };
```

```js
// validators/auth.schema.js
const Joi = require('joi');

// Login menerima `username` ATAU `email` — keduanya handle yang sama (users.username).
// FE fs/jelita mengirim `email`; curl/Postman boleh `username`.
const loginSchema = Joi.object({
  username: Joi.string().trim().min(1).max(150),
  email:    Joi.string().trim().min(1).max(150),
  password: Joi.string().min(1).max(200).required(),
}).or('username', 'email');

// Register invite-gated — hanya hidup kalau INVITE_CODE diisi.
// tlds allow:false karena seed memakai domain contoh `@kantin.test`.
const registerSchema = Joi.object({
  nama:          Joi.string().trim().min(1).max(100).required(),
  email:         Joi.string().trim().email({ tlds: { allow: false } }).max(150).required(),
  password:      Joi.string().min(8).max(200).required(),
  kode_undangan: Joi.string().trim().min(1).max(100).required(),
});

// Ganti password (butuh token). Bukan reset via email/lupa password.
// password_lama salah TIDAK dibalas 401 — service melempar 400 INVALID_PASSWORD.
const changePasswordSchema = Joi.object({
  password_lama: Joi.string().min(1).max(200).required(),
  password_baru: Joi.string().min(8).max(200).required(),
});

module.exports = { loginSchema, registerSchema, changePasswordSchema };
```

```js
// validators/dashboard.schema.js
const Joi = require('joi');
const { dateString } = require('./common');

const dashboardQuery = Joi.object({ tanggal: dateString.optional() });

// catatan_khusus sengaja tidak diterima dari FE: diambil dari pesanan confirmed di DB.
// forecast_besok: teks pendek atau object apa adanya (bentuk dari modul forecasting DS).
const generateSummarySchema = Joi.object({
  tanggal: dateString.optional(),
  forecast_besok: Joi.alternatives()
    .try(Joi.string().trim().max(1000), Joi.object().unknown(true))
    .allow(null)
    .optional(),
});

module.exports = { dashboardQuery, generateSummarySchema };
```

> Catatan implementasi `updateMenuSchema`: Joi menjalankan `stripUnknown` sebelum `.min(1)`, jadi body `{ "nama_menu": "x" }` menjadi `{}` lalu ditolak `400`. Itu perilaku yang diinginkan.

> **Batas nilai di blok ini adalah sumber implementasi** dan dicerminkan di [`ERD_AND_API_CONTRACT.md`](ERD_AND_API_CONTRACT.md) §4 (tabel "Batas nilai & panjang"): `kuota_awal`/`sisa_kuota` 0–10000, `jumlah_porsi` 1–1000, `harga` 0–10.000.000, `catatan_item` ≤500, `catatan_transaksi` ≤1000, `nama_menu` ≤150, `nama_pemesan_aktual` ≤100, `pengirim_akun`/`metode_antar` ≤100, `raw_text_wa` ≤20000, `alasan_review` ≤500, `forecast_besok` (string) ≤1000. Kalau berubah, ubah di dua tempat sekaligus.