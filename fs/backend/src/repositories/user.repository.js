const pool = require('../config/db');

const findByUsername = async (username, client = pool) =>
  (await client.query(
    'SELECT id, username, password_hash, nama_lengkap, role FROM users WHERE lower(username) = lower($1)',
    [username])).rows[0] || null;

const findById = async (id, client = pool) =>
  (await client.query('SELECT id, username, nama_lengkap, role FROM users WHERE id = $1', [id])).rows[0] || null;

const create = async ({ username, password_hash, nama_lengkap, role }, client = pool) =>
  (await client.query(
    `INSERT INTO users (username, password_hash, nama_lengkap, role) VALUES ($1, $2, $3, $4)
     RETURNING id, username, nama_lengkap, role`,
    [username, password_hash, nama_lengkap, role])).rows[0];

const count = async (client = pool) =>
  (await client.query('SELECT COUNT(*)::int AS n FROM users')).rows[0].n;

module.exports = { findByUsername, findById, create, count };