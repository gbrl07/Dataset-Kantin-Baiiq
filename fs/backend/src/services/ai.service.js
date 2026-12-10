/**
 * src/services/ai.service.js — SATU-SATUNYA tempat backend memanggil AI Service.
 *
 * Kenapa file ini ada:
 *  - Kontrak lampiran menulis `POST {AI_SERVICE_URL}/parse` dengan body
 *    `{ raw_text_wa, pengirim_akun, daily_menus }`.
 *  - Kontrak AE yang BENAR (ae/production/api/main.py) adalah
 *    `POST /api/v1/parse-order` dengan body
 *    `{ pesan, pengirim, daily_active_menu, ... }`.
 *  - Response AE sudah SAMA dengan kontrak JSON di ERD §4.4, jadi cukup
 *    diterjemahkan di request + divalidasi di response. Tidak perlu ubah AE.
 *
 * Cara pakai di order.service:
 *   const ai = await aiService.parse({
 *     raw_text_wa: body.raw_text_wa,
 *     pengirim_akun: blankToNull(body.pengirim_akun),
 *     daily_menus: menus.map((m) => m.nama_menu),
 *   });
 *   // lalu tempelkan daily_menu_id (lihat fs/docs/backend/MERGE_DECISIONS.md §3.6 —
 *   // pencocokan case-insensitive, bukan exact, karena norm_nama_menu() AE mengubah Title Case).
 *
 * Layer: service -> external HTTP. Jangan panggil axios di controller/repository.
 * File ini sudah berada di `fs/backend/src/services/ai.service.js`. `AppError` di
 * `fs/backend/src/utils/errors.js` dibuat saat scaffold backend (belum ada).
 */
const axios = require('axios');
const { AppError } = require('../utils/errors');

const DEFAULT_AI_URL = 'http://ai:8000';
const DEFAULT_TIMEOUT_MS = 30000;
/** Path AKTUAL ae/production/api/main.py (BUKAN `/parse`). */
const PARSE_PATH = '/api/v1/parse-order';

const isStringOrNull = (v) => v === null || v === undefined || typeof v === 'string';

const isValidItem = (item) =>
  item !== null &&
  typeof item === 'object' &&
  typeof item.nama_menu === 'string' &&
  item.nama_menu.trim().length > 0 &&
  Number.isInteger(item.jumlah_porsi) &&
  item.jumlah_porsi >= 1 &&
  isStringOrNull(item.catatan_item);

/** Validasi bentuk minimal sesuai ERD §4.4. Bentuk lain -> 502, bukan 500. */
const isValidResponse = (ai) =>
  ai !== null &&
  typeof ai === 'object' &&
  typeof ai.is_order === 'boolean' &&
  Array.isArray(ai.items) &&
  ai.items.every(isValidItem) &&
  isStringOrNull(ai.nama_pemesan) &&
  isStringOrNull(ai.catatan_transaksi) &&
  isStringOrNull(ai.metode_antar_terdeteksi) &&
  isStringOrNull(ai.alasan_review);

/** Buang field di luar kontrak; `is_order: false` selalu tanpa item. */
const normalize = (ai) => ({
  is_order: ai.is_order,
  nama_pemesan: ai.nama_pemesan ?? null,
  items: ai.is_order
    ? ai.items.map((i) => ({
        nama_menu: i.nama_menu.trim(),
        jumlah_porsi: i.jumlah_porsi,
        catatan_item: i.catatan_item ?? null,
      }))
    : [],
  catatan_transaksi: ai.catatan_transaksi ?? null,
  metode_antar_terdeteksi: ai.metode_antar_terdeteksi ?? null,
  needs_review: Boolean(ai.needs_review),
  alasan_review: ai.alasan_review ?? null,
});

const baseUrl = () => (process.env.AI_SERVICE_URL || DEFAULT_AI_URL).replace(/\/+$/, '');

const timeoutMs = () => {
  const n = Number(process.env.AI_TIMEOUT_MS);
  return Number.isFinite(n) && n > 0 ? n : DEFAULT_TIMEOUT_MS;
};

/**
 * @param {{ raw_text_wa: string, pengirim_akun?: string|null, daily_menus: string[] }} input
 * @returns {Promise<{is_order:boolean,nama_pemesan:string|null,items:Array,catatan_transaksi:string|null,metode_antar_terdeteksi:string|null,needs_review:boolean,alasan_review:string|null}>}
 */
async function parse({ raw_text_wa, pengirim_akun, daily_menus }) {
  let response;
  try {
    response = await axios.post(
      `${baseUrl()}${PARSE_PATH}`,
      {
        pesan: raw_text_wa,
        // `pengirim` = nama field AE; `pengirim_akun` = nama field kontrak BE.
        pengirim: pengirim_akun ?? null,
        daily_active_menu: Array.isArray(daily_menus) && daily_menus.length ? daily_menus : null,
      },
      {
        timeout: timeoutMs(),
        headers: { 'Content-Type': 'application/json' },
      },
    );
  } catch (err) {
    // Jaringan, timeout, 4xx/5xx (termasuk 503 "model belum tersedia") -> 502.
    console.error(
      '[ai.service] gagal memanggil AI:',
      err.code ?? err.message,
      err.response?.status ?? '',
    );
    throw new AppError(
      502,
      'AI_SERVICE_ERROR',
      'Layanan AI tidak merespons dengan benar. Coba lagi atau isi pesanan manual.',
    );
  }

  const ai = response.data;
  if (!isValidResponse(ai)) {
    console.error('[ai.service] balasan AI tidak sesuai kontrak:', String(JSON.stringify(ai)).slice(0, 500));
    throw new AppError(502, 'AI_SERVICE_ERROR', 'Balasan layanan AI tidak sesuai kontrak.');
  }

  return normalize(ai);
}

module.exports = { parse, isValidResponse, PARSE_PATH };
