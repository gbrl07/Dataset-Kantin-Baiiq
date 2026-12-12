const orders = require('../repositories/order.repository');
const menus = require('../repositories/menu.repository');
const transaction = require('../utils/transaction');
const { blankToNull } = require('../utils/text');
const { todayWIB } = require('../utils/date');
const { AppError } = require('../utils/errors');
const ai = require('./ai.service');
const aiLogs = require('../repositories/ai-log.repository');

const invalid = (msg) => new AppError(400, 'VALIDATION_ERROR', msg);
const notFound = (msg = 'Pesanan tidak ditemukan') => new AppError(404, 'NOT_FOUND', msg);

// total porsi per menu, urut ID biar urutan lock konsisten (anti-deadlock)
const sumByMenu = (items) => {
  const totals = new Map();
  for (const i of items) {
    if (i.daily_menu_id) totals.set(i.daily_menu_id, (totals.get(i.daily_menu_id) || 0) + i.jumlah_porsi);
  }
  return new Map([...totals].sort(([a], [b]) => (a < b ? -1 : 1)));
};

const prepareItems = async (items, status, tanggal, client) => {
  const totals = sumByMenu(items);
  const found = new Map();
  if (status === 'confirmed') {
    for (const id of totals.keys()) found.set(id, await menus.findByIdForUpdate(id, client));
  } else {
    for (const m of await menus.findByIds([...totals.keys()], client)) found.set(m.id, m);
  }
  for (const [id, total] of totals) {
    const menu = found.get(id);
    if (!menu) throw notFound(`Menu ${id} tidak ditemukan`);
    if (menu.tanggal !== tanggal) throw invalid(`Menu ${menu.nama_menu} bukan milik tanggal ${tanggal}`);
    if (status === 'confirmed' && menu.sisa_kuota < total) {
      throw new AppError(409, 'INSUFFICIENT_QUOTA',
        `Sisa kuota untuk ${menu.nama_menu} tidak mencukupi (tersisa ${menu.sisa_kuota}, diminta ${total}).`,
        { nama_menu: menu.nama_menu, sisa_kuota: menu.sisa_kuota, diminta: total });
    }
  }
  const rows = items.map((i) => {
    const menu = found.get(i.daily_menu_id);
    return {
      daily_menu_id: menu?.id ?? null,
      nama_menu: menu?.nama_menu ?? i.nama_menu,
      harga_satuan: menu?.harga ?? null,
      jumlah_porsi: i.jumlah_porsi,
      catatan_item: blankToNull(i.catatan_item),
    };
  });
  return { rows, totals };
};

const decrement = async (totals, client) => {
  for (const [id, qty] of totals) {
    const { rowCount } = await menus.decrementQuota(id, qty, client);
    if (!rowCount) throw new AppError(409, 'INSUFFICIENT_QUOTA', 'Sisa kuota tidak mencukupi');
  }
};

const view = async (id) => {
  const { raw_text_wa, ...order } = await orders.findById(id);
  return order;
};

const confirm = async (body, userId) => {
  const tanggal = body.tanggal_pesan ?? todayWIB();
  const id = await transaction(async (client) => {
    const { rows, totals } = await prepareItems(body.items, body.status, tanggal, client);
    const order = await orders.create({
      tanggal_pesan: tanggal,
      pengirim_akun: blankToNull(body.pengirim_akun),
      nama_pemesan_aktual: body.nama_pemesan_aktual,
      raw_text_wa: body.raw_text_wa,
      catatan_transaksi: blankToNull(body.catatan_transaksi),
      metode_antar: blankToNull(body.metode_antar),
      status: body.status,
      alasan_review: blankToNull(body.alasan_review)
        ?? (body.status === 'needs_review' ? 'Dicek manual oleh admin' : null),
      created_by_user_id: userId,
    }, client);
    await orders.bulkCreateItems(order.id, rows, client);
    if (body.status === 'confirmed') await decrement(totals, client);
    return order.id;
  });
  return view(id);
};

const confirmExisting = async (id, body) => {
  await transaction(async (client) => {
    const order = await orders.findByIdForUpdate(id, client);
    if (!order) throw notFound();
    if (order.status !== 'needs_review')
      throw invalid(`Pesanan sudah berstatus ${order.status}, tidak bisa dikonfirmasi ulang`);
    const { rows, totals } = await prepareItems(body.items, 'confirmed', order.tanggal_pesan, client);
    await orders.deleteItemsByOrderId(id, client);
    await orders.bulkCreateItems(id, rows, client);
    await decrement(totals, client);
    await orders.update(id, {
      nama_pemesan_aktual: body.nama_pemesan_aktual,
      catatan_transaksi: blankToNull(body.catatan_transaksi),
      metode_antar: blankToNull(body.metode_antar),
      status: 'confirmed',
      alasan_review: null,
      confirmed_at: new Date(),
    }, client);
  });
  return view(id);
};

const cancel = (id) => transaction(async (client) => {
  const order = await orders.findByIdForUpdate(id, client);
  if (!order) throw notFound();
  if (order.status === 'cancelled') throw invalid('Pesanan sudah dibatalkan');
  if (order.status_dapur === 'selesai') throw invalid('Pesanan sudah selesai dimasak, tidak bisa dibatalkan');
  const restore = order.status === 'confirmed';
  if (restore) {
    const totals = sumByMenu(await orders.findItemsByOrderId(id, client));
    for (const [menuId, qty] of totals) {
      if (await menus.findByIdForUpdate(menuId, client)) await menus.incrementQuota(menuId, qty, client);
    }
  }
  await orders.update(id, { status: 'cancelled', cancelled_at: new Date() }, client);
  return { id, status: 'cancelled', quota_restored: restore };
});

const list = async ({ tanggal, status }) => {
  const rows = await orders.findAllByFilter({
    tanggal: tanggal ?? (status ? null : todayWIB()), status: status ?? null });
  const items = await orders.findItemsByOrderIds(rows.map((o) => o.id));
  const result = rows.map((o) => ({
    ...o,
    items: items.filter((i) => i.order_id === o.id).map(({ order_id, ...i }) => i),
  }));
  return { total: result.length, orders: result };
};

const get = async (id) => {
  const order = await orders.findById(id);
  if (!order) throw notFound();
  return order;
};

const markKitchenDone = async (id) => {
  const row = await orders.markKitchenDone(id);
  if (row) return row;
  await get(id);
  throw invalid('Pesanan ini sudah selesai atau belum dikonfirmasi.');
};

// gagal nulis log ga boleh bikin parse ikut gagal
const logParse = async (entry) => {
  try {
    await aiLogs.create(entry);
  } catch (err) {
    console.error('[ai-log] gagal menyimpan riwayat:', err.message);
  }
};

const parse = async ({ tanggal, raw_text_wa, pengirim_akun }, userId) => {
  const daily = await menus.findAllByTanggal(tanggal);
  if (!daily.length)
    throw invalid(`Belum ada menu untuk tanggal ${tanggal}. Input menu dulu via POST /api/v1/menus sebelum parse.`);

  const input = { raw_text_wa, pengirim_akun: blankToNull(pengirim_akun) };
  const entry = { user_id: userId, tanggal, ...input };
  let result;
  try {
    result = await ai.parse({ ...input, daily_menus: daily.map((m) => m.nama_menu) });
  } catch (err) {
    await logParse({ ...entry, status: 'failed', error_message: err.message });
    throw err;
  }
  await logParse({ ...entry, status: 'success', response: result });

  const byName = new Map(daily.map((m) => [m.nama_menu.trim().toLowerCase(), m]));
  result.items = result.items.map((i) => {
    const menu = byName.get(i.nama_menu.trim().toLowerCase());
    return { ...i, daily_menu_id: menu?.id ?? null, nama_menu: menu?.nama_menu ?? i.nama_menu };
  });

  if (result.is_order && !result.needs_review
      && (!result.items.length || result.items.some((i) => !i.daily_menu_id))) {
    result.needs_review = true;
    result.alasan_review ??= result.items.length
      ? 'Menu tidak ada di daftar hari ini'
      : 'Item tidak terbaca dari chat';
  }
  return result;
};

module.exports = { confirm, confirmExisting, cancel, list, get, markKitchenDone, parse };