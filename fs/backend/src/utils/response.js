const success = (res, data, status = 200) => res.status(status).json({ success: true, data });
const error = (res, code, message, status = 400, details = null) =>
  res.status(status).json({ success: false, error: { code, message, details } });
module.exports = { success, error };