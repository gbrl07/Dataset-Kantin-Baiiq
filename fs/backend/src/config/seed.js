const bcrypt = require('bcrypt');
const users = require('../repositories/user.repository');

module.exports = async () => {
  if (await users.count() > 0) return;
  await users.create({
    username: process.env.SEED_ADMIN_USERNAME,
    password_hash: await bcrypt.hash(process.env.SEED_ADMIN_PASSWORD, 10),
    nama_lengkap: process.env.SEED_ADMIN_NAMA_LENGKAP,
    role: process.env.SEED_ADMIN_ROLE,
  });
  console.log('Seed user dibuat');
};