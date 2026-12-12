-- Up Migration
-- Riwayat pemanggilan layanan AI (parse pesanan)
CREATE TABLE IF NOT EXISTS ai_parse_logs (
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

CREATE INDEX IF NOT EXISTS idx_ai_parse_logs_created_at ON ai_parse_logs (created_at);

-- Down Migration
DROP TABLE IF EXISTS ai_parse_logs;