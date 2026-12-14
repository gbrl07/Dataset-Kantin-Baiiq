const pool = require('../config/db');
const COLS = `id, tanggal_pesan, pengirim_akun, nama_pemesan_aktual, catatan_transaksi, metode_antar,
  status, status_dapur, alasan_review, created_at, confirmed_at, cancelled_at`;
const ITEM = 'id, daily_menu_id, nama_menu, jumlah_porsi, catatan_item, harga_satuan';

const findItemsByOrderId = async (id, client = pool) =>
  (await client.query(`SELECT ${ITEM} FROM order_items WHERE order_id = $1 ORDER BY nama_menu, id`, [id])).rows;
const findItemsByOrderIds = async (ids, client = pool) =>
  (await client.query(`SELECT order_id, ${ITEM} FROM order_items WHERE order_id = ANY($1::uuid[]) ORDER BY nama_menu, id`, [ids])).rows;

const findById = async (id, client = pool) => {
  const { rows } = await client.query(`SELECT ${COLS}, raw_text_wa FROM orders WHERE id = $1`, [id]);
  return rows[0] ? { ...rows[0], items: await findItemsByOrderId(id, client) } : null;
};
const findByIdForUpdate = async (id, client) =>
  (await client.query(`SELECT ${COLS} FROM orders WHERE id = $1 FOR UPDATE`, [id])).rows[0] || null;
const findAllByFilter = async ({ tanggal, status }, client = pool) =>
  (await client.query(
    `SELECT ${COLS} FROM orders
     WHERE ($1::date IS NULL OR tanggal_pesan = $1::date) AND ($2::text IS NULL OR status = $2::text)
     ORDER BY created_at DESC LIMIT 200`, [tanggal, status])).rows;

const create = async (o, client = pool) =>
  (await client.query(
    `INSERT INTO orders (tanggal_pesan, pengirim_akun, nama_pemesan_aktual, raw_text_wa, catatan_transaksi,
       metode_antar, status, alasan_review, created_by_user_id, confirmed_at)
     VALUES ($1,$2,$3,$4,$5,$6,$7::varchar,$8,$9, CASE WHEN $7::varchar = 'confirmed' THEN NOW() END)
     RETURNING id`,
    [o.tanggal_pesan, o.pengirim_akun, o.nama_pemesan_aktual, o.raw_text_wa, o.catatan_transaksi,
      o.metode_antar, o.status, o.alasan_review, o.created_by_user_id])).rows[0];

// nama kolom (key) cuma boleh dari kode service, jangan pernah dari input user
const update = (id, data, client = pool) => {
  const sets = Object.keys(data).map((k, i) => `${k} = $${i + 2}`).join(', ');
  return client.query(`UPDATE orders SET ${sets} WHERE id = $1`, [id, ...Object.values(data)]);
};

const bulkCreateItems = async (orderId, rows, client = pool) => {
  if (!rows.length) return;
  const values = rows.map((_, i) => {
    const n = i * 5 + 2;
    return `($1, $${n}, $${n + 1}, $${n + 2}, $${n + 3}, $${n + 4})`;
  });
  await client.query(
    `INSERT INTO order_items (order_id, daily_menu_id, nama_menu, jumlah_porsi, catatan_item, harga_satuan)
     VALUES ${values.join(', ')}`,
    [orderId, ...rows.flatMap((r) => [r.daily_menu_id, r.nama_menu, r.jumlah_porsi, r.catatan_item, r.harga_satuan])]);
};
const deleteItemsByOrderId = (id, client = pool) => client.query('DELETE FROM order_items WHERE order_id = $1', [id]);
const markKitchenDone = async (id, client = pool) =>
  (await client.query(
    `UPDATE orders SET status_dapur = 'selesai'
     WHERE id = $1 AND status = 'confirmed' AND status_dapur = 'diproses'
     RETURNING id, status, status_dapur`, [id])).rows[0] || null;

const getSummaryByTanggal = async (tanggal, client = pool) => {
  const header = await client.query(
    `SELECT COUNT(*) FILTER (WHERE status='confirmed')::int AS total_confirmed,
            COUNT(*) FILTER (WHERE status='needs_review')::int AS total_needs_review
     FROM orders WHERE tanggal_pesan = $1`, [tanggal]);
  const porsi = await client.query(
    `SELECT COALESCE(SUM(oi.jumlah_porsi),0)::int AS total_porsi_terpesan
     FROM order_items oi JOIN orders o ON o.id = oi.order_id
     WHERE o.tanggal_pesan = $1 AND o.status = 'confirmed'`, [tanggal]);
  const rekap = await client.query(
    `SELECT m.id AS daily_menu_id, m.nama_menu, m.kuota_awal, m.sisa_kuota,
            COALESCE(SUM(oi.jumlah_porsi) FILTER (WHERE o.status = 'confirmed'), 0)::int AS total_porsi_dipesan
     FROM daily_menus m
     LEFT JOIN order_items oi ON oi.daily_menu_id = m.id
     LEFT JOIN orders o ON o.id = oi.order_id
     WHERE m.tanggal = $1
     GROUP BY m.id ORDER BY m.nama_menu`, [tanggal]);
  return {
    ringkasan_pesanan: { ...header.rows[0], ...porsi.rows[0] },
    rekap_dapur_per_menu: rekap.rows,
  };
};

// Baris per item dari pesanan confirmed hari itu, bahan `catatan_khusus` untuk generate-summary.
// Cuma nama panggilan pemesan; tanpa raw_text_wa / pengirim_akun (hemat data yang dikirim ke Gemini).
const findConfirmedItemNotes = async (tanggal, client = pool) =>
  (await client.query(
    `SELECT o.nama_pemesan_aktual AS nama_pemesan, oi.nama_menu, oi.jumlah_porsi, oi.catatan_item,
            o.catatan_transaksi, o.metode_antar
     FROM orders o JOIN order_items oi ON oi.order_id = o.id
     WHERE o.tanggal_pesan = $1 AND o.status = 'confirmed'
     ORDER BY o.created_at, oi.nama_menu, oi.id
     LIMIT 500`, [tanggal])).rows;

module.exports = { findById, findByIdForUpdate, findAllByFilter, findItemsByOrderId, findItemsByOrderIds,
  create, update, bulkCreateItems, deleteItemsByOrderId, markKitchenDone, getSummaryByTanggal, findConfirmedItemNotes };