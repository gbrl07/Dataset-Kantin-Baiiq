const Joi = require('joi');

const uuid = Joi.string().lowercase()
  .pattern(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i)
  .messages({ 'string.pattern.base': '{{#label}} harus UUID' });

const dateString = Joi.string()
  .pattern(/^\d{4}-\d{2}-\d{2}$/)
  .custom((v, helpers) => {
    const d = new Date(`${v}T00:00:00Z`);
    return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== v
      ? helpers.error('any.invalid') : v;           // tolak 2026-02-30
  })
  .messages({ 'string.pattern.base': '{{#label}} harus YYYY-MM-DD', 'any.invalid': '{{#label}} bukan tanggal valid' });

const idParam      = Joi.object({ id: uuid.required() });
const tanggalParam = Joi.object({ tanggal: dateString.required() });
module.exports = { uuid, dateString, idParam, tanggalParam };
