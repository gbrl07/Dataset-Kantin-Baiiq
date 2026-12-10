# Tambahan Backend dari FE (Jelita)

Untuk Samuel: tambahan yang dibutuhkan antarmuka dan belum ada di `fs/docs/ERD_AND_API_CONTRACT.md`.
Dibuat sebagai modul terpisah. `init.sql` dan kontrak lama tidak diubah.

## Yang ditambahkan

| Perubahan | Detail |
|---|---|
| Tabel `users` | akun admin/staf, password di-hash bcrypt |
| Kolom `orders.status_dapur` | `diproses` (default) / `selesai` |
| `POST /api/auth/register` | `{nama, email, password, kode_undangan}` → `201 {token, user}` |
| `POST /api/auth/login` | `{email, password}` → `{token, user}`, token berlaku 12 jam |
| `POST /api/menus/bulk` | `{tanggal, menus:[{nama_menu, kuota_awal, harga}]}` → `201 {menus}`; satu transaksi, maks. 100 |
| `PATCH /api/orders/:id/status-dapur` | `{status_dapur:"selesai"}`; hanya pesanan `confirmed`, tidak bisa dikembalikan |

Error baru: `401 UNAUTHORIZED`, `409 DUPLICATE_USER`.

## Cara memasang

1. Jalankan `fs/docs/init.sql`, lalu `migrations/002_tambahan_fe.sql`.
2. `npm i express jsonwebtoken bcryptjs`, salin folder `src/`.
3. Isi `JWT_SECRET` dan `INVITE_CODE` (lihat `.env.example`).
4. Di aplikasi Express (urutan penting):

```js
app.use(express.json());
app.use('/api/auth', authRouter({ pool, jwtSecret, inviteCode }));
// GET /api/health taruh di sini (tanpa login)
app.use('/api', requireAuth(jwtSecret));
app.use('/api/menus', menusBulkRouter({ pool }));
app.use('/api/orders', statusDapurRouter({ pool }));
// ...route kontrak lainnya
```

`pool` adalah `Pool` dari `pg`.

## Yang masih perlu di route utama

- `GET /api/orders` dan `GET /api/orders/:id`: sertakan `status_dapur`, `items[].id`, `items[].harga_satuan`, `raw_text_wa`, `alasan_review`, `cancelled_at`.
- Kolom `date` (`tanggal`, `tanggal_pesan`) kirim sebagai string `YYYY-MM-DD` (pakai `to_char`). Bawaan `pg` mengubahnya jadi objek Date dan tanggalnya bisa bergeser sehari.
- Aktifkan CORS untuk origin frontend (`http://localhost:5173` saat lokal).
- `init.sql` sudah tidak punya kolom `needs_review`: FE masih mengirimnya, abaikan dan pakai `status`.

## Belum ada

Pembatasan percobaan login (rate limit). Tambahkan sebelum deploy publik, misalnya dengan `express-rate-limit`.

## Uji

`npm install` lalu `npm test` (memakai PGlite, tidak perlu Postgres terpasang).
