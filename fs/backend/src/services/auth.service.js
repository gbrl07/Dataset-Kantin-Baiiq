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

const changePassword = async (id, { password_lama, password_baru }) => {
  const user = await users.findByIdWithPassword(id);
  if (!user) throw new AppError(401, 'INVALID_TOKEN', 'User tidak ditemukan');
  if (!(await bcrypt.compare(password_lama, user.password_hash)))
    throw new AppError(400, 'INVALID_PASSWORD', 'Password lama salah.');
  await users.updatePassword(id, await bcrypt.hash(password_baru, 10));
  return { message: 'Password berhasil diubah.' };
};

module.exports = { login, register, me, changePassword };