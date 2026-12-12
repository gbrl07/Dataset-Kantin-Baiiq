const s = require('../services/order.service');
const handle = require('../utils/handle');
module.exports = {
  list: handle((req) => s.list(req.query)),
  get: handle((req) => s.get(req.params.id)),
  confirm: handle((req) => s.confirm(req.body, req.user.id), 201),
  confirmExisting: handle((req) => s.confirmExisting(req.params.id, req.body)),
  cancel: handle((req) => s.cancel(req.params.id)),
  statusDapur: handle((req) => s.markKitchenDone(req.params.id)),
  parse: handle((req) => s.parse(req.body, req.user.id)),
};