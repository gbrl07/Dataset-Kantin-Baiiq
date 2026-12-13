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
/** Fitur generatif (Gemini + fallback template) di AE. */
const SUMMARY_PATH = '/api/v1/generate-summary';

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

/** POST JSON ke AI. Jaringan, timeout, 4xx/5xx (termasuk 503) -> AppError 502. */
async function callAi(path, body, failMessage = 'Layanan AI tidak merespons dengan benar. Coba lagi atau isi pesanan manual.') {
  try {
    const response = await axios.post(`${baseUrl()}${path}`, body, {
      timeout: timeoutMs(),
      headers: { 'Content-Type': 'application/json' },
    });
    return response.data;
  } catch (err) {
    console.error(
      '[ai.service] gagal memanggil AI:',
      path,
      err.code ?? err.message,
      err.response?.status ?? '',
    );
    throw new AppError(
      502,
      'AI_SERVICE_ERROR',
      failMessage,
    );
  }
}

/**
 * @param {{ raw_text_wa: string, pengirim_akun?: string|null, daily_menus: string[] }} input
 * @returns {Promise<{is_order:boolean,nama_pemesan:string|null,items:Array,catatan_transaksi:string|null,metode_antar_terdeteksi:string|null,needs_review:boolean,alasan_review:string|null}>}
 */
async function parse({ raw_text_wa, pengirim_akun, daily_menus }) {
  const ai = await callAi(PARSE_PATH, {
    pesan: raw_text_wa,
    // `pengirim` = nama field AE; `pengirim_akun` = nama field kontrak BE.
    pengirim: pengirim_akun ?? null,
    daily_active_menu: Array.isArray(daily_menus) && daily_menus.length ? daily_menus : null,
  });

  if (!isValidResponse(ai)) {
    console.error('[ai.service] balasan AI tidak sesuai kontrak:', String(JSON.stringify(ai)).slice(0, 500));
    throw new AppError(502, 'AI_SERVICE_ERROR', 'Balasan layanan AI tidak sesuai kontrak.');
  }

  return normalize(ai);
}

const SUMMARY_SOURCES = ['gemini', 'fallback'];

/** Bentuk balasan generate-summary (kontrak AE 13 Des). Bentuk lain -> 502. */
const isValidSummary = (ai) =>
  ai !== null &&
  typeof ai === 'object' &&
  isStringOrNull(ai.tanggal) &&
  typeof ai.ringkasan_dapur === 'string' &&
  typeof ai.ringkasan_pemilik === 'string' &&
  Array.isArray(ai.poin_penting) &&
  ai.poin_penting.every((p) => typeof p === 'string') &&
  SUMMARY_SOURCES.includes(ai.source) &&
  isStringOrNull(ai.model_used) &&
  isStringOrNull(ai.fallback_reason);

/**
 * Ringkasan harian dapur & pemilik. AI sendiri yang jatuh ke template
 * (`source: "fallback"`) kalau Gemini gagal, jadi 502 di sini hanya kalau AI
 * service-nya mati / balasannya rusak.
 *
 * @param {{ tanggal: string, ringkasan_pesanan: object, rekap_dapur_per_menu: Array,
 *           catatan_khusus?: Array<{nama_pemesan,nama_menu,jumlah_porsi,catatan_item,catatan_transaksi,metode_antar}>,
 *           forecast_besok?: any }} input
 * @returns {Promise<{tanggal:string,ringkasan_dapur:string,ringkasan_pemilik:string,poin_penting:string[],source:'gemini'|'fallback',model_used:string|null,fallback_reason:string|null}>}
 */
async function generateSummary({
  tanggal,
  ringkasan_pesanan,
  rekap_dapur_per_menu,
  catatan_khusus = [],
  forecast_besok = null,
}) {
  // Sesuai kontrak AE: catatan_khusus default [], forecast_besok default null.
  const body = { tanggal, ringkasan_pesanan, rekap_dapur_per_menu, catatan_khusus, forecast_besok };

  const ai = await callAi(SUMMARY_PATH, body, 'Layanan AI tidak merespons dengan benar. Coba lagi sebentar lagi.');
  if (!isValidSummary(ai)) {
    console.error('[ai.service] balasan summary tidak sesuai kontrak:', String(JSON.stringify(ai)).slice(0, 500));
    throw new AppError(502, 'AI_SERVICE_ERROR', 'Balasan layanan AI tidak sesuai kontrak.');
  }

  return {
    tanggal: ai.tanggal ?? tanggal,
    ringkasan_dapur: ai.ringkasan_dapur,
    ringkasan_pemilik: ai.ringkasan_pemilik,
    poin_penting: ai.poin_penting,
    source: ai.source,
    model_used: ai.model_used ?? null,
    fallback_reason: ai.fallback_reason ?? null,
  };
}

module.exports = { parse, generateSummary, isValidResponse, isValidSummary, PARSE_PATH, SUMMARY_PATH };
