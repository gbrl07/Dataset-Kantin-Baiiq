const Joi = require('joi');
const { dateString } = require('./common');

const dashboardQuery = Joi.object({ tanggal: dateString.optional() });

// catatan_khusus sengaja tidak diterima dari FE: diambil dari pesanan confirmed di DB.
// forecast_besok: bentuknya belum dibekukan di kontrak AE, jadi terima teks pendek atau object apa adanya.
const generateSummarySchema = Joi.object({
  tanggal: dateString.optional(),
  forecast_besok: Joi.alternatives()
    .try(Joi.string().trim().max(1000), Joi.object().unknown(true))
    .allow(null)
    .optional(),
});

module.exports = { dashboardQuery, generateSummarySchema };
