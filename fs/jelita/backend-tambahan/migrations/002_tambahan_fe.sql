-- Jalankan SETELAH fs/docs/init.sql. Aman dijalankan ulang.
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nama VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    password_hash VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email ON users (lower(email));

ALTER TABLE orders ADD COLUMN IF NOT EXISTS status_dapur VARCHAR(10) NOT NULL DEFAULT 'diproses'
    CONSTRAINT chk_status_dapur CHECK (status_dapur IN ('diproses', 'selesai'));
