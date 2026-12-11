const repo = require('../repositories/operational.repository');
const { blankToNull } = require('../utils/text');
const set = (tanggal, body) =>
  repo.upsert(tanggal, { ...body, catatan_harian: blankToNull(body.catatan_harian) });
module.exports = { set };