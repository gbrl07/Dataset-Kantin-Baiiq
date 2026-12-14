// Backend tiruan: data disimpan di localStorage, aturannya mengikuti kontrak + init.sql.
import { AxiosError } from 'axios';
import { todayWIB } from '../../lib/format.js';
import { seed } from './seed.js';
import { mockParse } from './parser.js';

const KEY = 'kb_mock_db_v1';
const load = () => JSON.parse(localStorage.getItem(KEY) ?? 'null') ?? seed();
const save = (db) => localStorage.setItem(KEY, JSON.stringify(db));

const fail = (status, code, message) => {
  throw { status, code, message };
};
const newId = (db, p) => `${p}-${(db.seq += 1)}`;
const find = (list, id) => list.find((x) => x.id === id) ?? fail(404, 'NOT_FOUND', 'Data tidak ditemukan.');

function checkMenu(db, m, selfId) {
  if (!m.nama_menu?.trim()) fail(400, 'VALIDATION_ERROR', 'Nama menu wajib diisi.');
  if (!Number.isInteger(m.kuota_awal) || m.kuota_awal < 0) fail(400, 'VALIDATION_ERROR', `Stok "${m.nama_menu}" harus angka 0 atau lebih.`);
  if (m.sisa_kuota < 0 || m.sisa_kuota > m.kuota_awal) fail(400, 'VALIDATION_ERROR', 'Sisa stok harus antara 0 dan stok awal.');
  if (m.harga != null && m.harga < 0) fail(400, 'VALIDATION_ERROR', 'Harga tidak boleh negatif.');
  if (db.menus.some((x) => x.id !== selfId && x.tanggal === m.tanggal && x.nama_menu.toLowerCase() === m.nama_menu.trim().toLowerCase()))
    fail(409, 'DUPLICATE_MENU', `Menu "${m.nama_menu}" sudah ada di tanggal ini.`);
}

function addMenu(db, tanggal, body) {
  const menu = { id: newId(db, 'menu'), tanggal, nama_menu: body.nama_menu?.trim(), kuota_awal: body.kuota_awal, sisa_kuota: body.kuota_awal, harga: body.harga ?? null, is_ad_hoc: body.is_ad_hoc ?? false };
  checkMenu(db, menu);
  db.menus.push(menu);
  return menu;
}

/** Potong kuota (all-or-nothing karena db hanya disimpan kalau tidak ada error). */
function takeQuota(db, items) {
  for (const it of items) {
    if (!it.daily_menu_id) continue;
    const m = find(db.menus, it.daily_menu_id);
    if (it.jumlah_porsi > m.sisa_kuota)
      fail(409, 'INSUFFICIENT_QUOTA', `Sisa kuota untuk ${m.nama_menu} tidak mencukupi (tersisa ${m.sisa_kuota}, diminta ${it.jumlah_porsi}).`);
    m.sisa_kuota -= it.jumlah_porsi;
  }
}

function buildItems(db, items) {
  if (!items?.length) fail(400, 'VALIDATION_ERROR', 'Pesanan minimal punya satu item.');
  const seen = new Set();
  return items.map((it) => {
    if (!it.nama_menu || !(it.jumlah_porsi > 0)) fail(400, 'VALIDATION_ERROR', 'Setiap item butuh nama menu dan jumlah minimal 1.');
    if (it.daily_menu_id && seen.has(it.daily_menu_id)) fail(400, 'VALIDATION_ERROR', `Menu ${it.nama_menu} muncul dua kali.`);
    seen.add(it.daily_menu_id);
    const menu = db.menus.find((m) => m.id === it.daily_menu_id);
    return { ...it, id: newId(db, 'item'), harga_satuan: menu?.harga ?? null };
  });
}

const routes = [
  ['post', /^\/auth\/login$/, (db, { body }) => {
    const u = db.users.find((x) => x.email === body.email && x.password === body.password) ?? fail(401, 'UNAUTHORIZED', 'Email atau password salah.');
    return { token: `mock-${u.email}`, user: { nama: u.nama, email: u.email } };
  }],
  ['post', /^\/auth\/register$/, (db, { body }) => {
    if (String(body.kode_undangan ?? '').trim().toUpperCase() !== 'BAIIQ2026') fail(400, 'VALIDATION_ERROR', 'Kode undangan salah.');
    if (!body.nama || !body.email || (body.password ?? '').length < 8) fail(400, 'VALIDATION_ERROR', 'Nama, email, dan password (min. 8 karakter) wajib diisi.');
    if (db.users.some((x) => x.email === body.email)) fail(409, 'DUPLICATE_USER', 'Email sudah terdaftar.');
    db.users.push({ nama: body.nama, email: body.email, password: body.password });
    return { token: `mock-${body.email}`, user: { nama: body.nama, email: body.email } };
  }],
  ['get', /^\/auth\/me$/, (db, { token }) => {
    const u = db.users.find((x) => `mock-${x.email}` === token) ?? db.users[0];
    return { username: u.email, nama_lengkap: u.nama, role: 'owner' };
  }],
  ['put', /^\/auth\/password$/, (db, { body, token }) => {
    const u = db.users.find((x) => `mock-${x.email}` === token) ?? db.users[0];
    if ((body.password_baru ?? '').length < 8) fail(400, 'VALIDATION_ERROR', 'Password baru minimal 8 karakter.');
    if (!body.password_lama || body.password_lama !== u.password) fail(400, 'INVALID_PASSWORD', 'Password lama salah.');
    u.password = body.password_baru;
    return { message: 'Password berhasil diubah.' };
  }],
  ['get', /^\/menus$/, (db, { params }) => {
    const tanggal = params.tanggal ?? todayWIB();
    return { tanggal, status_operasional: db.operational[tanggal]?.status_operasional ?? 'BUKA_REGULER', menus: db.menus.filter((m) => m.tanggal === tanggal) };
  }],
  ['post', /^\/menus\/bulk$/, (db, { body }) => ({ menus: body.menus.map((m) => addMenu(db, body.tanggal, m)) })],
  ['post', /^\/menus$/, (db, { body }) => addMenu(db, body.tanggal, body)],
  ['put', /^\/menus\/([^/]+)$/, (db, { body, id }) => {
    const menu = find(db.menus, id);
    const next = { ...menu, ...body };
    checkMenu(db, next, id);
    return Object.assign(menu, next);
  }],
  ['delete', /^\/menus\/([^/]+)$/, (db, { id }) => {
    find(db.menus, id);
    db.menus = db.menus.filter((m) => m.id !== id);
    db.orders.forEach((o) => o.items.forEach((i) => { if (i.daily_menu_id === id) i.daily_menu_id = null; }));
    return { deleted_id: id };
  }],
  ['put', /^\/operational\/([^/]+)$/, (db, { body, id }) => (db.operational[id] = { tanggal: id, ...body })],
  ['post', /^\/orders\/parse$/, (db, { body }) => {
    if (!body.raw_text_wa?.trim()) fail(400, 'VALIDATION_ERROR', 'Teks pesanan masih kosong.');
    const names = db.menus.filter((m) => m.tanggal === body.tanggal).map((m) => m.nama_menu);
    return mockParse(body.raw_text_wa, body.pengirim_akun, names);
  }],
  ['post', /^\/orders\/confirm$/, (db, { body }) => {
    if (!body.nama_pemesan_aktual?.trim()) fail(400, 'VALIDATION_ERROR', 'Nama pemesan wajib diisi.');
    const items = buildItems(db, body.items);
    if (body.status === 'confirmed') takeQuota(db, items);
    const order = { ...body, id: newId(db, 'order'), items, status_dapur: 'diproses', alasan_review: body.status === 'needs_review' ? (body.alasan_review ?? null) : null, created_at: new Date().toISOString() };
    db.orders.push(order);
    return order;
  }],
  ['put', /^\/orders\/([^/]+)\/confirm$/, (db, { body, id }) => {
    const order = find(db.orders, id);
    if (order.status !== 'needs_review') fail(409, 'INVALID_STATE', 'Pesanan ini sudah diproses.');
    const items = buildItems(db, body.items);
    takeQuota(db, items);
    return Object.assign(order, body, { items, status: 'confirmed', alasan_review: null, confirmed_at: new Date().toISOString() });
  }],
  ['post', /^\/orders\/([^/]+)\/cancel$/, (db, { id }) => {
    const order = find(db.orders, id);
    if (order.status === 'cancelled') fail(409, 'INVALID_STATE', 'Pesanan sudah dibatalkan.');
    const restored = order.status === 'confirmed';
    if (restored) order.items.forEach((it) => {
      const m = db.menus.find((x) => x.id === it.daily_menu_id);
      if (m) m.sisa_kuota = Math.min(m.kuota_awal, m.sisa_kuota + it.jumlah_porsi);
    });
    Object.assign(order, { status: 'cancelled', cancelled_at: new Date().toISOString() });
    return { id, status: 'cancelled', quota_restored: restored };
  }],
  ['patch', /^\/orders\/([^/]+)\/status-dapur$/, (db, { body, id }) => {
    const order = find(db.orders, id);
    if (order.status !== 'confirmed' || order.status_dapur !== 'diproses' || body.status_dapur !== 'selesai')
      fail(400, 'VALIDATION_ERROR', 'Status dapur hanya bisa diubah dari diproses ke selesai.');
    order.status_dapur = 'selesai';
    return order;
  }],
  ['get', /^\/orders$/, (db, { params }) => {
    const orders = db.orders.filter((o) =>
      (!params.tanggal || o.tanggal_pesan === params.tanggal) && (!params.status || o.status === params.status)).reverse();
    return { total: orders.length, orders };
  }],
  ['get', /^\/orders\/([^/]+)$/, (db, { id }) => find(db.orders, id)],
  ['get', /^\/dashboard\/summary$/, (db, { params }) => {
    const tanggal = params.tanggal ?? todayWIB();
    const day = db.orders.filter((o) => o.tanggal_pesan === tanggal);
    const items = day.filter((o) => o.status === 'confirmed').flatMap((o) => o.items);
    const map = new Map(db.menus.filter((m) => m.tanggal === tanggal).map((m) => [m.nama_menu, { daily_menu_id: m.id, nama_menu: m.nama_menu, total_porsi_dipesan: 0, kuota_awal: m.kuota_awal, sisa_kuota: m.sisa_kuota }]));
    for (const i of items) {
      const row = map.get(i.nama_menu) ?? { daily_menu_id: null, nama_menu: i.nama_menu, total_porsi_dipesan: 0, kuota_awal: null, sisa_kuota: null };
      row.total_porsi_dipesan += i.jumlah_porsi;
      map.set(i.nama_menu, row);
    }
    return {
      tanggal,
      ringkasan_pesanan: {
        total_confirmed: day.filter((o) => o.status === 'confirmed').length,
        total_needs_review: day.filter((o) => o.status === 'needs_review').length,
        total_porsi_terpesan: items.reduce((s, i) => s + i.jumlah_porsi, 0),
      },
      rekap_dapur_per_menu: [...map.values()],
    };
  }],
];

// tiruan POST /dashboard/generate-summary: selalu "fallback" (tanpa Gemini)
routes.push(['post', /^\/dashboard\/generate-summary$/, (db, { body }) => {
  const tanggal = body.tanggal ?? todayWIB();
  const day = db.orders.filter((o) => o.tanggal_pesan === tanggal && o.status === 'confirmed');
  const porsi = day.reduce((s, o) => s + o.items.reduce((t, i) => t + i.jumlah_porsi, 0), 0);
  const review = db.orders.filter((o) => o.tanggal_pesan === tanggal && o.status === 'needs_review').length;
  const menus = db.menus.filter((m) => m.tanggal === tanggal);
  const habis = menus.filter((m) => m.sisa_kuota === 0).map((m) => m.nama_menu);
  return {
    tanggal,
    ringkasan_dapur: `Total ${porsi} porsi dari ${day.length} pesanan terkonfirmasi.`,
    ringkasan_pemilik: `${day.length} pesanan terkonfirmasi (${porsi} porsi), ${review} pesanan masih perlu dicek.`,
    poin_penting: [`Menu habis: ${habis.join(', ') || 'belum ada'}.`, `${review} pesanan menunggu dicek admin.`],
    source: 'fallback',
    model_used: 'template-deterministik',
    fallback_reason: 'missing_api_key',
  };
}]);

export async function mockAdapter(config) {
  await new Promise((r) => setTimeout(r, 250));
  const url = config.url;
  const db = load();
  try {
    for (const [method, pattern, handler] of routes) {
      const match = url.match(pattern);
      if (config.method !== method || !match) continue;
      const data = handler(db, { token: String(config.headers?.Authorization ?? '').replace('Bearer ', ''), id: match[1], params: config.params ?? {}, body: config.data ? JSON.parse(config.data) : {} });
      save(db);
      return { data: structuredClone({ success: true, data }), status: 200, statusText: 'OK', headers: {}, config };
    }
    fail(404, 'NOT_FOUND', `Endpoint ${url} belum ada.`);
  } catch (e) {
    if (!e.status) throw e;
    const response = { status: e.status, data: { success: false, error: { code: e.code, message: e.message } }, headers: {}, config };
    throw new AxiosError(e.message, e.code, config, null, response);
  }
}
