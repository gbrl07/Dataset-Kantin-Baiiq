const { AppError } = require('../utils/errors');
const { error } = require('../utils/response');

module.exports = (err, req, res, next) => {
  if (err instanceof AppError) return error(res, err.code, err.message, err.status, err.details);
  if (err.type === 'entity.parse.failed') return error(res, 'VALIDATION_ERROR', 'JSON tidak valid');
  if (err.type === 'entity.too.large') return error(res, 'VALIDATION_ERROR', 'Body terlalu besar');
  if (err.code === '23505' && err.constraint === 'uq_daily_menu_per_date')
    return error(res, 'DUPLICATE_MENU', 'Menu sudah ada di tanggal itu', 409);
  if (err.code === '23505' && err.constraint === 'uq_users_username_lower')
    return error(res, 'DUPLICATE_USER', 'User sudah terdaftar', 409);
  if (err.code === '23503') {
    return err.constraint === 'orders_created_by_user_id_fkey'
      ? error(res, 'INVALID_TOKEN', 'User tidak ditemukan, login ulang', 401)
      : error(res, 'NOT_FOUND', 'Referensi tidak ditemukan', 404);
  }
  if (['22P02', '23514'].includes(err.code)) return error(res, 'VALIDATION_ERROR', 'Input tidak valid');
  console.error(err);
  return error(res, 'INTERNAL_ERROR', 'Terjadi kesalahan pada server', 500);
};