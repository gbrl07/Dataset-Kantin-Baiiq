import { Router } from 'express';
import { handle, HttpError } from './http.js';

const bad = (message) => new HttpError(400, 'VALIDATION_ERROR', message);

function validate({ tanggal, menus } = {}) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(tanggal ?? '') || Number.isNaN(Date.parse(tanggal))) throw bad('Tanggal harus YYYY-MM-DD.');
  if (!Array.isArray(menus) || menus.length < 1 || menus.length > 100) throw bad('menus harus berisi 1 sampai 100 item.');
  const int = (v) => Number.isInteger(v) && v >= 0 && v <= 1_000_000_000;
  return menus.map((m) => {
    const nama = m?.nama_menu?.trim?.();
    if (!nama || nama.length > 150) throw bad('Nama menu wajib diisi (maks. 150 karakter).');
    if (!int(m.kuota_awal)) throw bad(`Stok "${nama}" harus bilangan bulat 0 atau lebih.`);
    if (m.harga != null && !int(m.harga)) throw bad(`Harga "${nama}" tidak valid.`);
    return [nama, m.kuota_awal, m.harga ?? null];
  });
}

/** POST /bulk : simpan banyak menu dalam satu transaksi (satu gagal, semua batal). */
export function menusBulkRouter({ pool }) {
  const router = Router();
  router.post('/bulk', handle(async ({ body }) => {
    const rows = validate(body);
    const client = await pool.connect();
    try {
      await client.query('BEGIN');
      const saved = [];
      for (const [nama, kuota, harga] of rows) {
        // cek tanpa beda huruf besar; index unik di DB tetap jadi pengaman terakhir
        const dup = await client.query('SELECT 1 FROM daily_menus WHERE tanggal = $1 AND lower(nama_menu) = lower($2)', [body.tanggal, nama]);
        if (dup.rows.length) throw new HttpError(409, 'DUPLICATE_MENU', `Menu "${nama}" sudah ada di tanggal ini.`);
        const res = await client.query(
          `INSERT INTO daily_menus (tanggal, nama_menu, kuota_awal, sisa_kuota, harga)
           VALUES ($1, $2, $3, $3, $4)
           RETURNING id, to_char(tanggal, 'YYYY-MM-DD') AS tanggal, nama_menu, kuota_awal, sisa_kuota, harga, is_ad_hoc`,
          [body.tanggal, nama, kuota, harga],
        );
        saved.push(res.rows[0]);
      }
      await client.query('COMMIT');
      return { menus: saved };
    } catch (e) {
      await client.query('ROLLBACK');
      if (e.code === '23505') throw new HttpError(409, 'DUPLICATE_MENU', 'Ada nama menu yang dobel di tanggal ini.');
      throw e;
    } finally {
      client.release();
    }
  }, 201));
  return router;
}
