const menus = require('../repositories/menu.repository');
const operational = require('../repositories/operational.repository');
const transaction = require('../utils/transaction');
const { todayWIB } = require('../utils/date');
const { AppError } = require('../utils/errors');

const invalid = (msg) => new AppError(400, 'VALIDATION_ERROR', msg);
const notFound = () => new AppError(404, 'NOT_FOUND', 'Menu tidak ditemukan');

const list = async (tanggal = todayWIB()) => {
  const rows = await menus.findAllByTanggal(tanggal);
  const op = await operational.findByTanggal(tanggal);
  return { tanggal, status_operasional: op?.status_operasional ?? 'BUKA_REGULER',
    catatan_harian: op?.catatan_harian ?? null, menus: rows };
};

const insert = async (data, client) => {
  try {
    return await menus.create({ ...data, sisa_kuota: data.kuota_awal }, client);
  } catch (err) {
    if (err.code === '23505' && err.constraint === 'uq_daily_menu_per_date')
      throw new AppError(409, 'DUPLICATE_MENU', `Menu "${data.nama_menu}" sudah ada di tanggal ${data.tanggal}.`);
    throw err;
  }
};

const create = (body) => insert(body);

const bulkCreate = ({ tanggal, menus: items }) => transaction(async (client) => {
  const created = [];
  for (const m of items) created.push(await insert({ tanggal, ...m }, client));
  return { menus: created };
});

const update = (id, body, user) => transaction(async (client) => {
  const row = await menus.findByIdForUpdate(id, client);
  if (!row) throw notFound();
  if (body.kuota_awal !== undefined && user.role !== 'owner')
    throw new AppError(403, 'FORBIDDEN', 'Hanya owner yang boleh mengubah kuota awal');
  const next = {
    kuota_awal: body.kuota_awal ?? row.kuota_awal,
    sisa_kuota: body.sisa_kuota ?? row.sisa_kuota,
    harga: body.harga !== undefined ? body.harga : row.harga,
  };
  if (next.sisa_kuota > next.kuota_awal) throw invalid('sisa_kuota melebihi kuota_awal');
  const used = await menus.sumConfirmedPorsi(id, client);
  if (next.sisa_kuota + used > next.kuota_awal)
    throw invalid(`sisa_kuota (${next.sisa_kuota}) + confirmed_porsi (${used}) melebihi kuota_awal (${next.kuota_awal}). Cancel order confirmed dulu.`);
  return menus.update(id, next, client);
});

const remove = (id) => transaction(async (client) => {
  if (!(await menus.findByIdForUpdate(id, client))) throw notFound();
  const n = await menus.countConfirmedOrders(id, client);
  if (n > 0) throw new AppError(409, 'MENU_IN_USE', 'Menu sudah dipakai pesanan', { confirmed_order_count: n });
  await menus.delete(id, client);
  return { deleted_id: id };
});

module.exports = { list, create, bulkCreate, update, remove };