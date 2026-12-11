const s = require('../services/menu.service');
const handle = require('../utils/handle');
module.exports = {
  list: handle((req) => s.list(req.query.tanggal)),
  create: handle((req) => s.create(req.body), 201),
  bulkCreate: handle((req) => s.bulkCreate(req.body), 201),
  update: handle((req) => s.update(req.params.id, req.body, req.user)),
  remove: handle((req) => s.remove(req.params.id)),
};