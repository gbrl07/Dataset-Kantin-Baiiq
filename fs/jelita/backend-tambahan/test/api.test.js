// Uji memakai PGlite (Postgres dalam WASM) dengan init.sql asli tim + migrasi tambahan.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import express from 'express';
import { PGlite } from '@electric-sql/pglite';
import { pgcrypto } from '@electric-sql/pglite/contrib/pgcrypto';
import { authRouter, requireAuth } from '../src/auth.js';
import { menusBulkRouter } from '../src/menusBulk.js';
import { statusDapurRouter } from '../src/statusDapur.js';

const sql = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');

test('auth, bulk menu, status dapur', async (t) => {
  const db = new PGlite({ extensions: { pgcrypto } });
  await db.exec(sql('../../../docs/init.sql'));
  await db.exec(sql('../migrations/002_tambahan_fe.sql'));
  await db.exec(sql('../migrations/002_tambahan_fe.sql')); // aman diulang
  const query = (text, params) => db.query(text, params);
  const pool = { query, connect: async () => ({ query, release() {} }) };

  const app = express();
  app.use(express.json());
  app.use('/api/auth', authRouter({ pool, jwtSecret: 'x'.repeat(32), inviteCode: 'UNDANG' }));
  app.use('/api', requireAuth('x'.repeat(32)));
  app.use('/api/menus', menusBulkRouter({ pool }));
  app.use('/api/orders', statusDapurRouter({ pool }));
  const server = app.listen(0);
  t.after(() => server.close());
  let token;
  const call = async (method, path, body) => {
    const res = await fetch(`http://localhost:${server.address().port}/api${path}`, {
      method,
      headers: { 'content-type': 'application/json', ...(token && { authorization: `Bearer ${token}` }) },
      body: body && JSON.stringify(body),
    });
    return [res.status, await res.json()];
  };

  const user = { nama: 'A', email: 'a@x.id', password: 'rahasia123' };
  assert.equal((await call('POST', '/menus/bulk', {}))[0], 401);
  assert.equal((await call('POST', '/auth/register', { ...user, kode_undangan: 'SALAH' }))[0], 400);
  const [st, reg] = await call('POST', '/auth/register', { ...user, kode_undangan: ' undang ' });
  assert.equal(st, 201);
  assert.equal((await call('POST', '/auth/register', { ...user, email: 'A@X.ID', kode_undangan: 'UNDANG' }))[0], 409);
  assert.equal((await call('POST', '/auth/login', { ...user, password: 'salah-banget' }))[0], 401);
  assert.equal((await call('POST', '/auth/login', user))[0], 200);
  token = reg.data.token;

  const bulk = (menus) => call('POST', '/menus/bulk', { tanggal: '2026-12-10', menus });
  const [s1, r1] = await bulk([{ nama_menu: 'Opor', kuota_awal: 5, harga: 13000 }]);
  assert.equal(s1, 201);
  assert.equal(r1.data.menus[0].sisa_kuota, 5);
  assert.equal((await bulk([{ nama_menu: 'Baru', kuota_awal: 1 }, { nama_menu: 'opor', kuota_awal: 1 }]))[0], 409);
  assert.equal((await db.query('SELECT count(*)::int AS n FROM daily_menus')).rows[0].n, 1, 'rollback: "Baru" tidak tersimpan');
  assert.equal((await bulk([{ nama_menu: 'Minus', kuota_awal: -1 }]))[0], 400);

  const { rows } = await db.query("INSERT INTO orders (nama_pemesan_aktual, raw_text_wa) VALUES ('B', 'x') RETURNING id");
  const url = `/orders/${rows[0].id}/status-dapur`;
  assert.equal((await call('PATCH', url, { status_dapur: 'selesai' }))[0], 200);
  assert.equal((await call('PATCH', url, { status_dapur: 'selesai' }))[0], 400);
  assert.equal((await call('PATCH', url, { status_dapur: 'diproses' }))[0], 400);
  assert.equal((await call('PATCH', '/orders/00000000-0000-0000-0000-000000000000/status-dapur', { status_dapur: 'selesai' }))[0], 404);
});
