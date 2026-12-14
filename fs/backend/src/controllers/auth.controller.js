const service = require('../services/auth.service');
const { success } = require('../utils/response');

const handle = (fn, status = 200) => async (req, res, next) => {
  try { success(res, await fn(req), status); } catch (err) { next(err); }
};

module.exports = {
  login: handle((req) => service.login(req.body)),
  register: handle((req) => service.register(req.body), 201),
  me: handle((req) => service.me(req.user.id)),
  changePassword: handle((req) => service.changePassword(req.user.id, req.body)),
};