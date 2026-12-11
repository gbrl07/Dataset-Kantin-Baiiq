const s = require('../services/operational.service');
const handle = require('../utils/handle');
module.exports = { set: handle((req) => s.set(req.params.tanggal, req.body)) };