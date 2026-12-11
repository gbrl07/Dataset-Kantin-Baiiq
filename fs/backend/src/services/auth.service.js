const bcrypt = require('bcrypt');
const jwt = require('jsonwebtoken');
const users = require('../repositories/user.repository');
const { AppError } = require('../utils/errors');

const session = ({ id, username, nama_lengkap, role }) => ({
  token: jwt.sign({ id, role }, process.env.JWT_SECRET, { expiresIn: process.env.JWT_EXPIRES_IN || '7d' }),
  user: { id, username, nama_lengkap, role },
});

const login = async (body) => {
  const user = await users.findByUsername(body.username ?? body.email);
  if (!user || !(await bcrypt.compare(body.password, user.password_hash)))
    throw new AppError(401, 'INVALID_CREDENTIALS', 'Username/email atau password salah.');
  return session(user);
};

const register = async (body) => {
  if (!process.env.INVITE_CODE || body.kode_undangan !== process.env.INVITE_CODE)
    throw new AppError(400, 'VALIDATION_ERROR', 'Kode undangan salah.');
  return session(await users.create({
    username: body.email.toLowerCase(),
    password_hash: await bcrypt.hash(body.password, 10),
    nama_lengkap: body.nama,
    role: 'owner',
  }));
};

const me = async (id) => {
  const user = await users.findById(id);
  if (!user) throw new AppError(401, 'INVALID_TOKEN', 'User tidak ditemukan');
  return user;
};

module.exports = { login, register, me };