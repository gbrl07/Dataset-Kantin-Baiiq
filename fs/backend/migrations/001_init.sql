-- =============================================================================
-- Kantin Baiiq MBR (A26-CS265) — init.sql (skema final)
-- Disalin ke fs/backend/migrations/001_init.sql saat scaffold.
-- Sumber: fs/docs/ERD_AND_API_CONTRACT.md (kontrak final)
--
-- Catatan:
--   * Tabel users di-seed dari env (config/seed.js). Register invite-gated
--     (`POST /auth/register`) bersifat opsional; kalau `INVITE_CODE` kosong,
--     endpoint itu selalu menolak.
--   * `username` = handle login (boleh email), jadi dilebarkan ke 150 dan
--     dibandingkan case-insensitive (`lower(username)`).
--   * Sumber kebenaran status pesanan hanya kolom orders.status
--     (needs_review | confirmed | cancelled). Tidak ada boolean needs_review
--     terpisah.
--   * order_items.daily_menu_id nullable di level DB, tapi WAJIB non-null
--     saat orders.status='confirmed' — divalidasi di service + Joi.
--   * Trigger updated_at dipasang untuk defense in depth; service tetap
--     boleh set manual.
--   * Tidak ada unique constraint (order_id, daily_menu_id) — satu order
--     boleh punya 2 baris menu sama dengan catatan_item berbeda.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Trigger function untuk auto-update updated_at
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 0. Akun admin/owner (seed via env; register invite opsional)
--    Tidak ada UNIQUE di kolom: keunikan handle dijaga `uq_users_username_lower`
--    (satu sumber aturan, case-insensitive).
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    nama_lengkap VARCHAR(100) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'admin'
        CONSTRAINT chk_role CHECK (role IN ('admin', 'owner')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Login/register membandingkan username tanpa beda huruf besar-kecil.
CREATE UNIQUE INDEX uq_users_username_lower ON users (lower(username));

-- 1. Status operasional harian
CREATE TABLE daily_operational (
    tanggal DATE PRIMARY KEY,
    status_operasional VARCHAR(30) NOT NULL DEFAULT 'BUKA_REGULER',
    catatan_harian TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_status_operasional
        CHECK (status_operasional IN ('BUKA_REGULER','MODE_RAMADAN_PO','PO_KHUSUS','LIBUR'))
);

-- 2. Menu & kuota harian
CREATE TABLE daily_menus (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tanggal DATE NOT NULL,
    nama_menu VARCHAR(150) NOT NULL,
    kuota_awal INTEGER NOT NULL,
    sisa_kuota INTEGER NOT NULL,
    harga INTEGER,
    is_ad_hoc BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_kuota_awal CHECK (kuota_awal >= 0),
    CONSTRAINT chk_sisa_kuota CHECK (sisa_kuota >= 0),
    CONSTRAINT chk_sisa_kuota_le_awal CHECK (sisa_kuota <= kuota_awal),
    CONSTRAINT chk_harga CHECK (harga IS NULL OR harga >= 0)
);

CREATE INDEX idx_daily_menus_tanggal ON daily_menus (tanggal);
-- Nama index ini jadi err.constraint saat 23505 (dipakai errorHandler,
-- BLUEPRINT_BACKEND.md §5.4). Case-insensitive: `Ayam` dan `ayam` di tanggal
-- yang sama = duplikat, sejalan dengan pencocokan nama hasil AI.
CREATE UNIQUE INDEX uq_daily_menu_per_date ON daily_menus (tanggal, lower(nama_menu));

-- 3. Header pesanan
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    tanggal_pesan DATE NOT NULL DEFAULT (NOW() AT TIME ZONE 'Asia/Jakarta')::date,
    pengirim_akun VARCHAR(100),
    nama_pemesan_aktual VARCHAR(100) NOT NULL,
    raw_text_wa TEXT NOT NULL,
    catatan_transaksi TEXT,
    metode_antar VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'confirmed',
    status_dapur VARCHAR(10) NOT NULL DEFAULT 'diproses',
    alasan_review TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    confirmed_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    CONSTRAINT chk_order_status
        CHECK (status IN ('needs_review','confirmed','cancelled')),
    CONSTRAINT chk_status_dapur
        CHECK (status_dapur IN ('diproses','selesai'))
);

CREATE INDEX idx_orders_tanggal_status ON orders (tanggal_pesan, status);
CREATE INDEX idx_orders_nama_pemesan ON orders (nama_pemesan_aktual);

-- 4. Detail item pesanan
CREATE TABLE order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    daily_menu_id UUID REFERENCES daily_menus(id) ON DELETE SET NULL,
    nama_menu VARCHAR(150) NOT NULL,
    jumlah_porsi INTEGER NOT NULL,
    catatan_item TEXT,
    harga_satuan INTEGER,
    CONSTRAINT chk_jumlah_porsi CHECK (jumlah_porsi > 0),
    CONSTRAINT chk_harga_satuan CHECK (harga_satuan IS NULL OR harga_satuan >= 0)
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_menu_id ON order_items (daily_menu_id);

-- Trigger auto-update updated_at
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_daily_operational_updated_at
    BEFORE UPDATE ON daily_operational
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_daily_menus_updated_at
    BEFORE UPDATE ON daily_menus
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Comments (dokumentasi ringan)
COMMENT ON TABLE users IS 'Akun admin/owner. Seed via env (config/seed.js); register invite-gated opsional.';
COMMENT ON COLUMN users.username IS 'Handle login (boleh email). Disimpan lowercase oleh /auth/register; login membandingkan lower(username).';
COMMENT ON TABLE daily_operational IS 'Kalau tidak ada row untuk tanggal X, dianggap BUKA_REGULER.';
COMMENT ON COLUMN daily_operational.tanggal IS 'WIB, bukan UTC';
COMMENT ON TABLE daily_menus IS 'Kuota & menu per tanggal.';
COMMENT ON COLUMN daily_menus.harga IS 'NULL boleh, >= 0 kalau ada.';
COMMENT ON TABLE orders IS 'Header pesanan. Sumber kebenaran status hanya kolom status.';
COMMENT ON COLUMN orders.tanggal_pesan IS 'WIB, bukan UTC';
COMMENT ON COLUMN orders.status IS 'needs_review | confirmed | cancelled';
COMMENT ON COLUMN orders.status_dapur IS 'Progres dapur (diproses|selesai). Hanya untuk order confirmed; diubah via PATCH /orders/:id/status-dapur.';
COMMENT ON COLUMN orders.created_by_user_id IS 'User yang pertama kali menyimpan order. Diambil dari JWT, immutable, nullable untuk data lama/seed.';
COMMENT ON COLUMN orders.cancelled_at IS 'Set saat transisi ke cancelled — audit trail';
COMMENT ON COLUMN order_items.daily_menu_id IS 'NULL jika ad-hoc / menu dihapus. Wajib non-null saat status=confirmed (app-layer).';
COMMENT ON COLUMN order_items.nama_menu IS 'Snapshot. Diisi server dari daily_menus.nama_menu jika daily_menu_id ada; dari client hanya jika daily_menu_id NULL.';
COMMENT ON COLUMN order_items.harga_satuan IS 'Snapshot dari daily_menus.harga saat confirm (diisi server); NULL kalau harga menu NULL atau daily_menu_id NULL.';