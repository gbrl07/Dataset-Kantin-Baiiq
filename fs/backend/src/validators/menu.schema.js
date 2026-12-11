const Joi = require('joi');
const { dateString } = require('./common');

const createMenuSchema = Joi.object({
  tanggal:    dateString.required(),
  nama_menu:  Joi.string().trim().min(1).max(150).required(),
  kuota_awal: Joi.number().integer().min(0).max(10000).required(),
  harga:      Joi.number().integer().min(0).max(10000000).allow(null).default(null),
  is_ad_hoc:  Joi.boolean().default(false),
});
const updateMenuSchema = Joi.object({           // nama_menu/tanggal/is_ad_hoc → ter-strip
  kuota_awal: Joi.number().integer().min(0).max(10000),
  sisa_kuota: Joi.number().integer().min(0).max(10000),
  harga:      Joi.number().integer().min(0).max(10000000).allow(null),
}).min(1);   // ← .min(1) dihitung SETELAH strip; body hanya field immutable → 400

// POST /menus/bulk — satu transaction, satu gagal = semua batal
const bulkMenusSchema = Joi.object({
  tanggal: dateString.required(),
  menus: Joi.array().items(Joi.object({
    nama_menu:  Joi.string().trim().min(1).max(150).required(),
    kuota_awal: Joi.number().integer().min(0).max(10000).required(),
    harga:      Joi.number().integer().min(0).max(10000000).allow(null).default(null),
    is_ad_hoc:  Joi.boolean().default(false),
  })).min(1).max(100).required(),
});

const listMenusQuery = Joi.object({ tanggal: dateString.optional() });
module.exports = { createMenuSchema, bulkMenusSchema, updateMenuSchema, listMenusQuery };
