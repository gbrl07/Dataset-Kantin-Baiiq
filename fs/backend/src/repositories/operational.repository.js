const pool = require('../config/db');
const findByTanggal = async (tanggal, client = pool) =>
  (await client.query('SELECT status_operasional, catatan_harian FROM daily_operational WHERE tanggal = $1', [tanggal])).rows[0] || null;
const upsert = async (tanggal, p, client = pool) =>
  (await client.query(
    `INSERT INTO daily_operational (tanggal, status_operasional, catatan_harian) VALUES ($1,$2,$3)
     ON CONFLICT (tanggal) DO UPDATE SET status_operasional = EXCLUDED.status_operasional,
       catatan_harian = EXCLUDED.catatan_harian, updated_at = NOW()
     RETURNING tanggal, status_operasional, catatan_harian, updated_at`,
    [tanggal, p.status_operasional, p.catatan_harian])).rows[0];
module.exports = { findByTanggal, upsert };