# Backend — Kantin Baiiq MBR (`fs/backend/`)

REST API untuk pencatatan pesanan Kantin Baiiq: Express + PostgreSQL, dengan layanan AI (`ae/production`) untuk mem-parse chat WhatsApp jadi pesanan terstruktur.

Kontrak & skema **tidak ditulis di folder ini**:

- Kontrak API: [`fs/docs/ERD_AND_API_CONTRACT.md`](../docs/ERD_AND_API_CONTRACT.md)
- Skema DB: [`fs/docs/init.sql`](../docs/init.sql) + [`fs/docs/schema.dbml`](../docs/schema.dbml)
- Keputusan integrasi: [`fs/docs/backend/MERGE_DECISIONS.md`](../docs/backend/MERGE_DECISIONS.md)
- Blueprint implementasi: [`fs/docs/BLUEPRINT_BACKEND.md`](../docs/BLUEPRINT_BACKEND.md)

> **Wajib Docker.** `docker compose up -d --build` dari folder ini harus jalan tanpa setup manual tambahan.

## Menjalankan

```bash
cp .env.example .env        # lalu isi nilainya
docker compose up -d --build
```

Backend di `http://localhost:3000`, health check di `GET /health`, API di `/api/v1` (alias `/api`). Saat start, backend menjalankan migrasi otomatis (`npm run migrate`) lalu seed akun admin dari env.

Service di `docker-compose.yml`:

| Service | Image / build | Catatan |
|---|---|---|
| `db` | `postgres:16-alpine` | port 5432, volume `pgdata`, healthcheck `pg_isready` |
| `backend` | build `.` | port 3000, jalan setelah `db` healthy, mount `./src` dan `./migrations`, dev pakai `nodemon` |
| `ai` | build `../../ae/production` | port 8000, butuh `ORDER_PARSER_MODEL_DIR` berisi artefak model; env `GEMINI_*` untuk fitur ringkasan |

Catatan:

- Port `db` dan `ai` dibuka untuk dev. Tutup di compose production.
- Bobot model AI di-gitignore. `GET /health` AI tetap `200` walau model belum ada (`status: "model_missing"`), jadi backend tetap bisa start; `POST /orders/parse` akan `502` dan FE menawarkan isi manual.

## Env

Lihat `.env.example`.

| Variabel | Fungsi |
|---|---|
| `PORT`, `NODE_ENV` | port server dan mode |
| `DATABASE_URL` | koneksi PostgreSQL |
| `JWT_SECRET`, `JWT_EXPIRES_IN` | token login |
| `AI_SERVICE_URL`, `AI_TIMEOUT_MS` | alamat dan timeout layanan AI (`http://ai:8000` di Docker) |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` | dipakai service `ai` untuk `generate-summary`. Key kosong = ringkasan fallback. Timeout harus lebih kecil dari `AI_TIMEOUT_MS` |
| `CORS_ORIGIN` | origin FE, pisahkan dengan koma |
| `SEED_ADMIN_*` | akun admin awal |
| `INVITE_CODE` | kode register; kosong = register selalu ditolak |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | kredensial container `db` |

Ganti password seed, `JWT_SECRET`, dan `INVITE_CODE` dari nilai contoh sebelum deploy.

## Migrasi database

Pakai [node-pg-migrate](https://github.com/salsita/node-pg-migrate). File SQL di `migrations/` dijalankan berurutan dan tercatat di tabel `pgmigrations`.

```bash
npm run migrate        # terapkan migrasi yang belum jalan
npm run migrate:down   # rollback 1 migrasi terakhir
```

Di Docker: `docker compose run --rm backend npm run migrate`.

- `001_init.sql` adalah salinan `fs/docs/init.sql`. Jangan diedit, dan tidak punya rollback.
- `002_ai_parse_logs.sql` menambah tabel `ai_parse_logs` (riwayat panggilan AI).
- Migrasi baru: buat `003_nama.sql` dengan blok `-- Up Migration` dan `-- Down Migration`.
- DB lama yang dibuat sebelum ada tool ini: tandai 001 sudah jalan dulu, lalu migrate.

  ```bash
  docker compose run --rm backend npm run migrate -- 1 --fake
  docker compose run --rm backend npm run migrate
  ```

## Endpoint

Semua di bawah `/api/v1`, kecuali login dan register wajib header `Authorization: Bearer <token>`.

| Area | Endpoint |
|---|---|
| Auth | `POST /auth/login`, `POST /auth/register`, `GET /auth/me`, `PUT /auth/password` |
| Menu | `GET /menus`, `POST /menus`, `POST /menus/bulk`, `PUT /menus/:id`, `DELETE /menus/:id` (owner) |
| Operasional | `PUT /operational/:tanggal` |
| Pesanan | `GET /orders`, `GET /orders/:id`, `POST /orders/parse`, `POST /orders/confirm`, `PUT /orders/:id/confirm`, `POST /orders/:id/cancel` (owner), `PATCH /orders/:id/status-dapur` |
| Dashboard | `GET /dashboard/summary`, `POST /dashboard/generate-summary` |

`POST /dashboard/generate-summary` — body opsional `{ tanggal, forecast_besok }`. Backend mengambil sendiri dari DB: `ringkasan_pesanan`, `rekap_dapur_per_menu` (sama dengan `GET /dashboard/summary`) dan `catatan_khusus` (item pesanan `confirmed` hari itu: `nama_pemesan`, `nama_menu`, `jumlah_porsi`, `catatan_item`, `catatan_transaksi`, `metode_antar`, maks 500 baris). Semua diteruskan ke `ai` (`/api/v1/generate-summary`), lalu balasannya dikembalikan: `tanggal`, `ringkasan_dapur`, `ringkasan_pemilik`, `poin_penting`, `source` (`gemini` | `fallback`), `model_used`, `fallback_reason`. Gemini timeout/kuota habis = AI sendiri yang membalas `source: "fallback"` (tetap 200). Timeout Gemini di AI 10 detik, timeout backend ke AI 30 detik (`AI_TIMEOUT_MS`). `502 AI_SERVICE_ERROR` hanya kalau service `ai` mati atau balasannya rusak.

Aturan penting:

- Pesanan yang sudah selesai dimasak (`status_dapur = selesai`) tidak bisa dibatalkan.
- Setiap `POST /orders/parse` dicatat di `ai_parse_logs`, sukses maupun gagal. Kegagalan mencatat tidak menggagalkan parse.
- Format error seragam: `{ success: false, error: { code, message, details } }`.

## Struktur

```
fs/backend/
├── docker-compose.yml, Dockerfile, .env.example
├── migrations/               ← 001_init.sql, 002_ai_parse_logs.sql
└── src/
    ├── index.js              ← entry point (listen + seed)
    ├── app.js                ← express, mount /api/v1 + alias /api
    ├── config/               ← db, seed
    ├── middleware/           ← auth, requireRole, validate, errorHandler, notFound
    ├── validators/           ← skema Joi
    └── routes/, controllers/, services/, repositories/, utils/
```

## Aturan

- **Jangan menyalin SQL dari `fs/jelita/backend-tambahan/`** — skemanya beda (detail di `MERGE_DECISIONS.md` §1).
- **Jangan mengubah `ae/production/`** dari sini.
- **Jangan mengubah kontrak/skema dari sini** — edit di `fs/docs/`, lalu sesuaikan backend.