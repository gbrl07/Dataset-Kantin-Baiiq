const required = ['DATABASE_URL', 'JWT_SECRET', 'AI_SERVICE_URL', 'CORS_ORIGIN',
  'SEED_ADMIN_USERNAME', 'SEED_ADMIN_PASSWORD', 'SEED_ADMIN_NAMA_LENGKAP', 'SEED_ADMIN_ROLE'];
const missing = required.filter((k) => !process.env[k]);
if (missing.length) {
  console.error('Env belum diisi:', missing.join(', '));
  process.exit(1);
}
const app = require('./app');
const port = process.env.PORT || 3000;

if (!['admin', 'owner'].includes(process.env.SEED_ADMIN_ROLE)) {
  console.error('SEED_ADMIN_ROLE harus admin atau owner');
  process.exit(1);
}
const secret = process.env.JWT_SECRET;
if (process.env.NODE_ENV === 'production' && (secret.length < 32 || secret === 'dev-secret-change-me')) {
  console.error('JWT_SECRET production tidak aman');
  process.exit(1);
}
require('./config/seed')()
  .then(() => app.listen(port, () => console.log(`Backend jalan di port ${port}`)))
  .catch((err) => { console.error(err); process.exit(1); });