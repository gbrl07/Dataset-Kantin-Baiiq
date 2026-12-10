import { Router } from 'express';
import bcrypt from 'bcryptjs';
import jwt from 'jsonwebtoken';
import { handle, HttpError } from './http.js';

const bad = (message) => new HttpError(400, 'VALIDATION_ERROR', message);

export function authRouter({ pool, jwtSecret, inviteCode }) {
  if (!jwtSecret || !inviteCode) throw new Error('JWT_SECRET dan INVITE_CODE wajib diisi.');
  const router = Router();
  const session = (u) => ({
    token: jwt.sign({ sub: u.id }, jwtSecret, { expiresIn: '12h' }),
    user: { nama: u.nama, email: u.email },
  });

  router.post('/register', handle(async ({ body = {} }) => {
    const { nama, email, password, kode_undangan: kode } = body;
    if (String(kode ?? '').trim().toUpperCase() !== inviteCode.trim().toUpperCase()) throw bad('Kode undangan salah.');
    if (!nama?.trim() || !/^\S+@\S+\.\S+$/.test(email ?? '') || typeof password !== 'string' || password.length < 8)
      throw bad('Nama, email valid, dan password (min. 8 karakter) wajib diisi.');
    const hash = await bcrypt.hash(password, 10);
    try {
      const { rows } = await pool.query(
        'INSERT INTO users (nama, email, password_hash) VALUES ($1, lower($2), $3) RETURNING id, nama, email',
        [nama.trim(), email, hash],
      );
      return session(rows[0]);
    } catch (e) {
      if (e.code === '23505') throw new HttpError(409, 'DUPLICATE_USER', 'Email sudah terdaftar.');
      throw e;
    }
  }, 201));

  router.post('/login', handle(async ({ body = {} }) => {
    const { rows } = await pool.query('SELECT * FROM users WHERE lower(email) = lower($1)', [body.email ?? '']);
    const ok = rows[0] && (await bcrypt.compare(String(body.password ?? ''), rows[0].password_hash));
    if (!ok) throw new HttpError(401, 'UNAUTHORIZED', 'Email atau password salah.');
    return session(rows[0]);
  }));

  return router;
}

/** Pasang di depan semua route selain /auth dan /health. */
export const requireAuth = (jwtSecret) => (req, res, next) => {
  try {
    const token = (req.headers.authorization ?? '').replace(/^Bearer /, '');
    req.user = jwt.verify(token, jwtSecret, { algorithms: ['HS256'] });
    next();
  } catch {
    res.status(401).json({ success: false, error: { code: 'UNAUTHORIZED', message: 'Silakan masuk kembali.', details: null } });
  }
};
