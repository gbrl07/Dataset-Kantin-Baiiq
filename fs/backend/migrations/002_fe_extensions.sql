-- =============================================================================
-- Kantin Baiiq MBR — 002_fe_extensions.sql
-- Migration OPSIONAL: untuk database yang sudah terlanjur dibuat dari
-- `init.sql` lampiran (sebelum revisi integrasi FE). Skema final sekarang ada
-- di `fs/docs/init.sql`; DB baru cukup memakai file itu.
--
-- Isi:
--   1. users.username diperlebar 50 -> 150 (username dipakai sebagai handle
--      login berupa email; lihat fs/docs/backend/MERGE_DECISIONS.md §3.2).
--   2. Index unik case-insensitive untuk username (email tidak case-sensitive).
--   3. orders.status_dapur ('diproses' | 'selesai') + CHECK.
--
-- Cara pakai:
--   * DB baru : cukup `fs/docs/init.sql` (sudah memuat semua delta ini).
--   * DB lama : `docker compose exec -T db psql -U postgres -d kantin_baiiq < 002_fe_extensions.sql`.
--   * File ini aman dijalankan ulang / setelah init.sql final (semua operasi
--     idempotent: ADD COLUMN / INDEX IF NOT EXISTS, ALTER TYPE, CHECK via DO block).
--
-- Catatan: kolom status_dapur TIDAK masuk ke source-of-truth status pesanan.
-- orders.status tetap satu-satunya sumber kebenaran (needs_review|confirmed|cancelled).
-- =============================================================================

BEGIN;

-- 1. Handle login berupa email butuh ruang > 50 karakter.
ALTER TABLE users ALTER COLUMN username TYPE VARCHAR(150);

-- 2. Email/username tidak case-sensitive saat login.
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username_lower ON users (lower(username));

COMMENT ON COLUMN users.username IS
  'Handle login (boleh email). Disimpan lowercase oleh /auth/register; login membandingkan lower(username).';

-- 3. Status dapur untuk halaman Detail & Rekap (satu arah: diproses -> selesai).
ALTER TABLE orders
  ADD COLUMN IF NOT EXISTS status_dapur VARCHAR(10) NOT NULL DEFAULT 'diproses';

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'chk_status_dapur'
  ) THEN
    ALTER TABLE orders
      ADD CONSTRAINT chk_status_dapur
      CHECK (status_dapur IN ('diproses', 'selesai'));
  END IF;
END
$$;

COMMENT ON COLUMN orders.status_dapur IS
  'Progres dapur (diproses|selesai). Hanya untuk order confirmed; diubah via PATCH /orders/:id/status-dapur.';

COMMIT;
