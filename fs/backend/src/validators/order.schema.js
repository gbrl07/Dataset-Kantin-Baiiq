const Joi = require('joi');
const { uuid, dateString } = require('./common');

const optText = (max) => Joi.string().trim().max(max).allow(null, '').optional();

const itemConfirmed = Joi.object({
  daily_menu_id: uuid.required(),
  nama_menu:     Joi.string().trim().max(150).optional(),   // diabaikan server (di-overwrite)
  jumlah_porsi:  Joi.number().integer().min(1).max(1000).required(),
  catatan_item:  optText(500),
});

const itemReview = Joi.object({
  daily_menu_id: uuid.allow(null).optional(),
  nama_menu: Joi.string().trim().max(150).when('daily_menu_id', {
    is: Joi.string().required(),      // terisi → opsional (di-overwrite)
    then: Joi.optional(),
    otherwise: Joi.required(),        // null/undefined → wajib
  }),
  jumlah_porsi:  Joi.number().integer().min(1).max(1000).required(),
  catatan_item:  optText(500),
});

// POST /orders/confirm
const confirmSchema = Joi.object({
  tanggal_pesan:       dateString.optional(),               // default todayWIB() di service
  pengirim_akun:       optText(100),
  nama_pemesan_aktual: Joi.string().trim().min(1).max(100).required(),
  raw_text_wa:         Joi.string().min(1).max(20000).required(),
  catatan_transaksi:   optText(1000),
  metode_antar:        optText(100),
  status:              Joi.string().valid('confirmed', 'needs_review').required(),
  alasan_review: Joi.when('status', {
    is: 'needs_review',
    // FE boleh kosong ("Simpan dulu, cek nanti") → service mengisi default
    // "Dicek manual oleh admin". Jangan .required() di sini.
    then: Joi.string().trim().max(500).allow(null, '').optional(),
    otherwise: Joi.valid(null, '').optional(),
  }),
  items: Joi.when('status', {
    is: 'confirmed',
    then: Joi.array().items(itemConfirmed).min(1).max(50).required(),
    otherwise: Joi.array().items(itemReview).max(50).default([]),
  }),
});   // TIDAK ada .unique()/distinct pada daily_menu_id

// PUT /orders/:id/confirm  (field immutable otomatis ter-strip oleh stripUnknown)
const confirmExistingSchema = Joi.object({
  nama_pemesan_aktual: Joi.string().trim().min(1).max(100).required(),
  catatan_transaksi:   optText(1000),
  metode_antar:        optText(100),
  status:              Joi.string().valid('confirmed').required(),
  alasan_review:       Joi.valid(null, '').optional(),
  items:               Joi.array().items(itemConfirmed).min(1).max(50).required(),
});

const parseSchema = Joi.object({
  tanggal:       dateString.required(),
  pengirim_akun: optText(100),
  raw_text_wa:   Joi.string().min(1).max(20000).required(),
});

const listOrdersQuery = Joi.object({
  tanggal: dateString.optional(),
  status:  Joi.string().valid('needs_review', 'confirmed', 'cancelled').optional(),
});

// PATCH /orders/:id/status-dapur — satu arah, hanya diproses → selesai
const statusDapurSchema = Joi.object({
  status_dapur: Joi.string().valid('selesai').required(),
});

module.exports = {
  confirmSchema, confirmExistingSchema, parseSchema, listOrdersQuery, statusDapurSchema,
};
