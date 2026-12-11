const { AppError } = require('../utils/errors');
module.exports = (role) => (req, res, next) =>
  next(req.user.role === role ? undefined : new AppError(403, 'FORBIDDEN', 'Akses ditolak'));