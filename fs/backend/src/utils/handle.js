const { success } = require('./response');
module.exports = (fn, status = 200) => async (req, res, next) => {
  try { success(res, await fn(req), status); } catch (err) { next(err); }
};