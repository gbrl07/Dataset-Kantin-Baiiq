# Frontend Kantin Baiiq MBR

React + Vite + Tailwind CSS + Axios (JavaScript).

```bash
npm install
npm run dev      # http://localhost:5173
npm test         # tes pemecah teks menu & penggabungan item
npm run build
```

## Mode data
Tanpa `.env`, aplikasi memakai **data tiruan** di browser (localStorage). Akun contoh `admin@kantin.test` / `kantin123`, kode undangan `BAIIQ2026`.
Reset data: hapus key `kb_mock_db_v1` di DevTools → Application → Local Storage.

Untuk backend asli: salin `.env.example` ke `.env`, set `VITE_USE_MOCK=false`. Endpoint tambahan ada di `../backend-tambahan/`.

Parser AI di mode tiruan hanya aturan sederhana, **bukan** model tim AE.

## Struktur
- `src/api/` – Axios, daftar endpoint (`index.js`), backend tiruan (`mock/`)
- `src/pages/` – halaman; `Review.jsx` dipakai untuk pesanan baru dan antrean Perlu Dicek
- `src/components/` – komponen bersama
- `src/lib/` – format, pemecah broadcast menu, aturan item
- Data historis dibaca langsung dari `ds/aris/kpi_referensi_fs.json`

## Perlu diketahui
- Pendapatan, menu favorit, dan grafik dihitung di FE dari semua pesanan `confirmed`; ganti dengan endpoint agregat kalau data sudah besar.
- Saat deploy, build harus dijalankan dengan folder `ds/` ikut tersedia (clone seluruh repo).
- Hosting perlu mengarahkan semua rute ke `index.html` (SPA).
