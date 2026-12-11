const jwt = require('jsonwebtoken');
const users = require('../repositories/user.repository');
const { AppError } = require('../utils/errors');

module.exports = async (req, res, next) => {
  try {
    const [type, token] = (req.headers.authorization || '').split(' ');
    if (type !== 'Bearer' || !token) throw new AppError(401, 'UNAUTHORIZED', 'Token tidak ada');
    let payload;
    try {
      payload = jwt.verify(token, process.env.JWT_SECRET);
    } catch {
      throw new AppError(401, 'INVALID_TOKEN', 'Token tidak valid');
    }
    const user = await users.findById(payload.id);
    if (!user) throw new AppError(401, 'INVALID_TOKEN', 'User tidak ditemukan');
    req.user = { id: user.id, role: user.role };
    next();
  } catch (err) {
    next(err);
  }
};