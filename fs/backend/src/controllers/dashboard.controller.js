const s = require('../services/dashboard.service');
const handle = require('../utils/handle');
module.exports = {
  summary: handle((req) => s.summary(req.query.tanggal)),
  generateSummary: handle((req) => s.generateSummary(req.body)),
};
