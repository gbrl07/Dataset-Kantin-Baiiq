# Backend — Kantin Baiiq MBR (`fs/backend/`)

Status: **kerangka awal**. Server Express belum dibuat; folder ini sudah berisi dua artefak final:
- [`migrations/002_fe_extensions.sql`](migrations/002_fe_extensions.sql) — migration **opsional** untuk DB lama (dibuat dari `init.sql` lampiran sebelum revisi). DB baru cukup `fs/docs/init.sql`.
- [`src/services/ai.service.js`](src/services/ai.service.js) — adapter ke AI Order Parser (`POST /api/v1/parse-order`).

Keputusan kontrak & delta lengkap: [`fs/docs/backend/MERGE_DECISIONS.md`](../docs/backend/MERGE_DECISIONS.md).
Kontrak & skema final: [`fs/docs/ERD_AND_API_CONTRACT.md`](../docs/ERD_AND_API_CONTRACT.md) + [`fs/docs/init.sql`](../docs/init.sql).
Blueprint arsitektur: `CAPSTONE 1/docs/BLUEPRINT_BACKEND.md` (di luar repo, belum disalin).

> **Wajib Docker.** Target akhir: `docker compose up -d --build` dari folder ini jalan tanpa setup manual tambahan (blueprint §8).

---

## Struktur target (blueprint §4, disesuaikan ke `fs/backend/`)

```
fs/backend/
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── package.json
├── migrations/
│   ├── 001_init.sql              ← salin dari fs/docs/init.sql (final) saat scaffold
│   └── 002_fe_extensions.sql     ← OPSIONAL (DB lama); sudah ada
└── src/
    ├── index.js                  ← entry point (listen + seed)
    ├── app.js                    ← express, mount /api/v1 + alias /api
    ├── config/{db,seed}.js
    ├── middleware/{auth,requireRole,errorHandler,notFound,validate}.js
    ├── validators/{common,auth,operational,menu,order,dashboard}.schema.js
    ├── routes/, controllers/, services/, repositories/, utils/
    └── services/ai.service.js    ← SUDAH ADA (butuh utils/errors.js)
```

## Docker (blueprint §8)

`docker-compose.yml` nanti berisi 3 service:

| Service | Image / build | Catatan |
|---|---|---|
| `db` | `postgres:16-alpine` | mount `./migrations/001_init.sql` (salinan `fs/docs/init.sql`) ke `/docker-entrypoint-initdb.d/`; healthcheck `pg_isready`. `002_fe_extensions.sql` hanya untuk volume lama. |
| `ai` | build `../../ae/production` | port 8000; **Dockerfile AE belum ada** — tambahkan saat integrasi |
| `backend` | build `.` | port 3000; `depends_on` db & ai healthy; volume `./src:/app/src`; healthcheck `GET /health` |

Env backend (blueprint §7 + delta): `DATABASE_URL`, `JWT_SECRET`, `JWT_EXPIRES_IN`, `AI_SERVICE_URL=http://ai:8000`, `AI_TIMEOUT_MS`, `CORS_ORIGIN`, `SEED_ADMIN_*`, `INVITE_CODE`.

Catatan Docker:
- `001_init.sql` hanya jalan saat volume data masih kosong. Ubah skema → `docker compose down -v` (data hilang) atau jalankan migration manual.
- Bobot model AI di-gitignore; `ai` butuh `ORDER_PARSER_MODEL_DIR` yang berisi artefak hasil `scripts/export_model.py`.
- `ai` healthcheck `GET /health` tetap `200` walau model belum ada (`status: "model_missing"`), jadi backend tetap bisa start; parse akan `502` dan FE menawarkan isi manual.

## Langkah scaffold berikutnya

1. Salin `fs/docs/init.sql` → `migrations/001_init.sql` (jangan edit isi; file itu sudah final).
2. Buat `package.json` + dependencies: `express`, `pg`, `jsonwebtoken`, `bcrypt`, `joi`, `axios`, `cors`, `morgan`; dev `nodemon`.
3. Implementasi `config/db.js` (wajib set type parser `DATE` OID 1082 → string, `COUNT/SUM` di-cast `::int`).
4. Auth (`login` + `register` invite) sesuai `MERGE_DECISIONS.md` §3.2; seed default `admin@kantin.test`.
5. CRUD menu + `POST /menus/bulk`; order confirm/cancel/status-dapur; dashboard; parse.
6. `Dockerfile` + `docker-compose.yml`; uji `docker compose up -d --build`.
7. Smoke test sesuai `MERGE_DECISIONS.md` §8.

## Yang **tidak** dilakukan di folder ini

- Jangan menyalin `fs/jelita/backend-tambahan/migrations/002_tambahan_fe.sql` (bentrok skema; lihat warning di `MERGE_DECISIONS.md` §1).
- Jangan memakai `fs/docs/*` versi lama dari git history (masih `menu_alias`); pakai versi yang sekarang.
- Jangan mengubah `ae/production/` dari sini.
