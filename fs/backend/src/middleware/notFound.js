const { AppError } = require('../utils/errors');
module.exports = (req, res, next) => next(new AppError(404, 'NOT_FOUND', 'Route tidak ditemukan'));