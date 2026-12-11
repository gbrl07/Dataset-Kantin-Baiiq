const Joi = require('joi');

const operationalSchema = Joi.object({
  status_operasional: Joi.string().valid('BUKA_REGULER','MODE_RAMADAN_PO','PO_KHUSUS','LIBUR').required(),
  catatan_harian:     Joi.string().trim().max(500).allow(null, '').optional(),
});
module.exports = { operationalSchema };
