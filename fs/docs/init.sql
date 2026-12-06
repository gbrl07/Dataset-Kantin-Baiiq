-- Kantin Baiiq MBR — init.sql (v1.0)
-- Dihasilkan dari schema.dbml (dbml2sql) + patch manual: extension & trigger updated_at.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


CREATE TABLE "daily_operational" (
  "tanggal" date PRIMARY KEY,
  "status_operasional" varchar(30) NOT NULL DEFAULT 'BUKA_REGULER',
  "catatan_harian" text,
  "updated_at" timestamptz NOT NULL DEFAULT (NOW()),
  CONSTRAINT "chk_status_operasional" CHECK (status_operasional IN ('BUKA_REGULER','MODE_RAMADAN_PO','PO_KHUSUS','LIBUR'))
);

CREATE TABLE "daily_menus" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "tanggal" date NOT NULL,
  "nama_menu" varchar(150) NOT NULL,
  "kuota_awal" integer NOT NULL,
  "sisa_kuota" integer NOT NULL,
  "harga" integer,
  "is_ad_hoc" boolean NOT NULL DEFAULT false,
  "created_at" timestamptz NOT NULL DEFAULT (NOW()),
  "updated_at" timestamptz NOT NULL DEFAULT (NOW()),
  CONSTRAINT "chk_kuota_awal" CHECK (kuota_awal >= 0),
  CONSTRAINT "chk_sisa_kuota" CHECK (sisa_kuota >= 0),
  CONSTRAINT "chk_sisa_kuota_le_awal" CHECK (sisa_kuota <= kuota_awal),
  CONSTRAINT "chk_harga" CHECK (harga IS NULL OR harga >= 0)
);

CREATE TABLE "orders" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "tanggal_pesan" date NOT NULL DEFAULT ((NOW() AT TIME ZONE 'Asia/Jakarta')::date),
  "pengirim_akun" varchar(100),
  "nama_pemesan_aktual" varchar(100) NOT NULL,
  "raw_text_wa" text NOT NULL,
  "catatan_transaksi" text,
  "metode_antar" varchar(100),
  "status" varchar(20) NOT NULL DEFAULT 'confirmed',
  "alasan_review" text,
  "created_at" timestamptz NOT NULL DEFAULT (NOW()),
  "confirmed_at" timestamptz,
  "cancelled_at" timestamptz,
  CONSTRAINT "chk_order_status" CHECK (status IN ('needs_review','confirmed','cancelled'))
);

CREATE TABLE "order_items" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "order_id" uuid NOT NULL,
  "daily_menu_id" uuid,
  "nama_menu" varchar(150) NOT NULL,
  "jumlah_porsi" integer NOT NULL,
  "catatan_item" text,
  "harga_satuan" integer,
  CONSTRAINT "chk_jumlah_porsi" CHECK (jumlah_porsi > 0),
  CONSTRAINT "chk_harga_satuan" CHECK (harga_satuan IS NULL OR harga_satuan >= 0)
);

CREATE TABLE "menu_alias" (
  "id" uuid PRIMARY KEY DEFAULT (gen_random_uuid()),
  "alias_text" varchar(200) NOT NULL,
  "canonical_name" varchar(150) NOT NULL,
  "daily_menu_id" uuid,
  "source" varchar(50),
  "created_at" timestamptz NOT NULL DEFAULT (NOW()),
  CONSTRAINT "chk_alias_source" CHECK (source IN ('manual','mined_gt','ai_suggestion'))
);

CREATE INDEX "idx_daily_menus_tanggal" ON "daily_menus" ("tanggal");

CREATE UNIQUE INDEX "uq_daily_menu_per_date" ON "daily_menus" ("tanggal", "nama_menu");

CREATE INDEX "idx_orders_tanggal_status" ON "orders" ("tanggal_pesan", "status");

CREATE INDEX "idx_orders_nama_pemesan" ON "orders" ("nama_pemesan_aktual");

CREATE INDEX "idx_order_items_order_id" ON "order_items" ("order_id");

CREATE INDEX "idx_order_items_menu_id" ON "order_items" ("daily_menu_id");

CREATE UNIQUE INDEX "uq_order_item_per_menu" ON "order_items" ("order_id", "daily_menu_id");

CREATE INDEX "idx_menu_alias_text" ON "menu_alias" ((lower(alias_text)));

CREATE UNIQUE INDEX "uq_menu_alias" ON "menu_alias" ("alias_text", "canonical_name");

COMMENT ON TABLE "daily_operational" IS 'Kalau tidak ada row untuk tanggal X, dianggap BUKA_REGULER.';

COMMENT ON COLUMN "daily_operational"."tanggal" IS 'WIB, bukan UTC';

COMMENT ON COLUMN "daily_operational"."status_operasional" IS 'BUKA_REGULER | MODE_RAMADAN_PO | PO_KHUSUS | LIBUR';

COMMENT ON TABLE "daily_menus" IS 'Trigger set_updated_at ada di init.sql.';

COMMENT ON COLUMN "daily_menus"."harga" IS 'NULL boleh, >= 0 kalau ada';

COMMENT ON TABLE "orders" IS 'Kolom needs_review (boolean) DIHAPUS — sumber kebenaran hanya status.';

COMMENT ON COLUMN "orders"."tanggal_pesan" IS 'WIB, bukan UTC';

COMMENT ON COLUMN "orders"."pengirim_akun" IS 'Akun WA pengirim, mis. Pelanggan_5';

COMMENT ON COLUMN "orders"."nama_pemesan_aktual" IS 'Nama asli / hasil parsing';

COMMENT ON COLUMN "orders"."status" IS 'needs_review | confirmed | cancelled';

COMMENT ON COLUMN "orders"."alasan_review" IS 'Terisi hanya jika status = needs_review';

COMMENT ON COLUMN "orders"."confirmed_at" IS 'Set saat transisi ke confirmed';

COMMENT ON COLUMN "orders"."cancelled_at" IS 'Set saat transisi ke cancelled — audit trail';

COMMENT ON COLUMN "order_items"."daily_menu_id" IS 'NULL jika ad-hoc / menu dihapus';

COMMENT ON COLUMN "order_items"."nama_menu" IS 'Snapshot nama saat pesanan dibuat';

COMMENT ON COLUMN "order_items"."harga_satuan" IS 'Snapshot dari daily_menus.harga; NULL kalau ad-hoc';

COMMENT ON TABLE "menu_alias" IS 'Dipakai backend untuk resolve nama AI -> daily_menus.nama_menu.';

COMMENT ON COLUMN "menu_alias"."alias_text" IS 'e.g. "ayam kaleo", "oreg tempe", "bala2"';

COMMENT ON COLUMN "menu_alias"."daily_menu_id" IS 'NULL jika alias global (lintas tanggal)';

COMMENT ON COLUMN "menu_alias"."source" IS 'manual | mined_gt | ai_suggestion';

ALTER TABLE "order_items" ADD FOREIGN KEY ("order_id") REFERENCES "orders" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "order_items" ADD FOREIGN KEY ("daily_menu_id") REFERENCES "daily_menus" ("id") ON DELETE SET NULL DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "menu_alias" ADD FOREIGN KEY ("daily_menu_id") REFERENCES "daily_menus" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY IMMEDIATE;

-- Trigger auto-update updated_at
CREATE TRIGGER trg_daily_operational_updated_at
    BEFORE UPDATE ON daily_operational
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_daily_menus_updated_at
    BEFORE UPDATE ON daily_menus
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
