const pool = require('../config/db');

const create = (l, client = pool) =>
  client.query(
    `INSERT INTO ai_parse_logs (user_id, tanggal, pengirim_akun, raw_text_wa, status, response, error_message)
     VALUES ($1,$2,$3,$4,$5,$6,$7)`,
    [l.user_id, l.tanggal, l.pengirim_akun, l.raw_text_wa, l.status,
      l.response ? JSON.stringify(l.response) : null, l.error_message ?? null]);

module.exports = { create };