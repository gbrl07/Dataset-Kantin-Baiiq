const Joi = require('joi');

// Login menerima `username` ATAU `email` — keduanya handle yang sama (users.username).
// FE fs/jelita mengirim `email`; curl/Postman boleh `username`.
const loginSchema = Joi.object({
  username: Joi.string().trim().min(1).max(150),
  email:    Joi.string().trim().min(1).max(150),
  password: Joi.string().min(1).max(200).required(),
}).or('username', 'email');

// Register invite-gated — hanya hidup kalau INVITE_CODE diisi.
// tlds allow:false karena seed memakai domain contoh `@kantin.test`.
const registerSchema = Joi.object({
  nama:          Joi.string().trim().min(1).max(100).required(),
  email:         Joi.string().trim().email({ tlds: { allow: false } }).max(150).required(),
  password:      Joi.string().min(8).max(200).required(),
  kode_undangan: Joi.string().trim().min(1).max(100).required(),
});

// Ganti password (butuh token). Bukan reset via email/lupa password.
// password_lama salah TIDAK dibalas 401 — service melempar 400 INVALID_PASSWORD.
const changePasswordSchema = Joi.object({
  password_lama: Joi.string().min(1).max(200).required(),
  password_baru: Joi.string().min(8).max(200).required(),
});

module.exports = { loginSchema, registerSchema, changePasswordSchema };
