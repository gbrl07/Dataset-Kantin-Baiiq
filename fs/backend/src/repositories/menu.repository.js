const pool = require('../config/db');
const COLS = 'id, tanggal, nama_menu, kuota_awal, sisa_kuota, harga, is_ad_hoc';
const one = async (client, sql, params) => (await client.query(sql, params)).rows[0] || null;

const findByIdForUpdate = (id, client = pool) =>
  one(client, `SELECT ${COLS} FROM daily_menus WHERE id = $1 FOR UPDATE`, [id]);
const findAllByTanggal = async (tanggal, client = pool) =>
  (await client.query(`SELECT ${COLS} FROM daily_menus WHERE tanggal = $1 ORDER BY created_at, nama_menu`, [tanggal])).rows;
const create = (m, client = pool) =>
  one(client, `INSERT INTO daily_menus (tanggal, nama_menu, kuota_awal, sisa_kuota, harga, is_ad_hoc)
    VALUES ($1,$2,$3,$4,$5,$6) RETURNING ${COLS}`,
    [m.tanggal, m.nama_menu, m.kuota_awal, m.sisa_kuota, m.harga, m.is_ad_hoc]);
const update = (id, m, client = pool) =>
  one(client, `UPDATE daily_menus SET kuota_awal=$2, sisa_kuota=$3, harga=$4 WHERE id=$1 RETURNING ${COLS}`,
    [id, m.kuota_awal, m.sisa_kuota, m.harga]);
const remove = (id, client = pool) => client.query('DELETE FROM daily_menus WHERE id = $1', [id]);

const CONFIRMED = `FROM order_items oi JOIN orders o ON o.id = oi.order_id
  WHERE oi.daily_menu_id = $1 AND o.status = 'confirmed'`;
const sumConfirmedPorsi = async (id, client = pool) =>
  (await one(client, `SELECT COALESCE(SUM(oi.jumlah_porsi),0)::int AS n ${CONFIRMED}`, [id])).n;
const countConfirmedOrders = async (id, client = pool) =>
  (await one(client, `SELECT COUNT(DISTINCT o.id)::int AS n ${CONFIRMED}`, [id])).n;

const findByIds = async (ids, client = pool) =>
  (await client.query(`SELECT ${COLS} FROM daily_menus WHERE id = ANY($1::uuid[])`, [ids])).rows;
const decrementQuota = (id, qty, client = pool) =>
  client.query('UPDATE daily_menus SET sisa_kuota = sisa_kuota - $2 WHERE id = $1 AND sisa_kuota >= $2', [id, qty]);
const incrementQuota = (id, qty, client = pool) =>
  client.query('UPDATE daily_menus SET sisa_kuota = sisa_kuota + $2 WHERE id = $1', [id, qty]);

module.exports = { findByIdForUpdate, findByIds, findAllByTanggal, create, update, delete: remove,
  sumConfirmedPorsi, countConfirmedOrders, decrementQuota, incrementQuota };