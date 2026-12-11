import { Router } from 'express';
import { handle, HttpError } from './http.js';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** PATCH /:id/status-dapur : hanya diproses -> selesai. */
export function statusDapurRouter({ pool }) {
  const router = Router();
  router.patch('/:id/status-dapur', handle(async ({ params, body = {} }) => {
    if (body.status_dapur !== 'selesai') throw new HttpError(400, 'VALIDATION_ERROR', 'Status dapur hanya bisa diubah ke "selesai".');
    if (!UUID.test(params.id)) throw new HttpError(404, 'NOT_FOUND', 'Pesanan tidak ditemukan.');
    // syarat ada di WHERE supaya aman kalau dua orang menekan bersamaan
    const { rows } = await pool.query(
      `UPDATE orders SET status_dapur = 'selesai'
       WHERE id = $1 AND status = 'confirmed' AND status_dapur = 'diproses'
       RETURNING id, status, status_dapur`,
      [params.id],
    );
    if (rows[0]) return rows[0];
    const exists = await pool.query('SELECT 1 FROM orders WHERE id = $1', [params.id]);
    if (!exists.rows.length) throw new HttpError(404, 'NOT_FOUND', 'Pesanan tidak ditemukan.');
    throw new HttpError(400, 'VALIDATION_ERROR', 'Pesanan ini sudah selesai atau belum dikonfirmasi.');
  }));
  return router;
}
