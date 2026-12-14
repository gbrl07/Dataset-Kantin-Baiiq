const pool = require('../config/db');

const findByUsername = async (username, client = pool) =>
  (await client.query(
    'SELECT id, username, password_hash, nama_lengkap, role FROM users WHERE lower(username) = lower($1)',
    [username])).rows[0] || null;

const findById = async (id, client = pool) =>
  (await client.query('SELECT id, username, nama_lengkap, role FROM users WHERE id = $1', [id])).rows[0] || null;

// Khusus ganti password: butuh hash untuk verifikasi password lama.
const findByIdWithPassword = async (id, client = pool) =>
  (await client.query('SELECT id, password_hash FROM users WHERE id = $1', [id])).rows[0] || null;

const updatePassword = async (id, password_hash, client = pool) =>
  (await client.query(
    'UPDATE users SET password_hash = $2 WHERE id = $1 RETURNING id',
    [id, password_hash])).rows[0] || null;

const create = async ({ username, password_hash, nama_lengkap, role }, client = pool) =>
  (await client.query(
    `INSERT INTO users (username, password_hash, nama_lengkap, role) VALUES ($1, $2, $3, $4)
     RETURNING id, username, nama_lengkap, role`,
    [username, password_hash, nama_lengkap, role])).rows[0];

const count = async (client = pool) =>
  (await client.query('SELECT COUNT(*)::int AS n FROM users')).rows[0].n;

module.exports = { findByUsername, findById, findByIdWithPassword, updatePassword, create, count };