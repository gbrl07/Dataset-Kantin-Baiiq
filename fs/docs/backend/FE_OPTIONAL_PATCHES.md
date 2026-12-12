# Patch FE Opsional

Semua di bawah **tidak wajib** untuk alur utama. Kontrak backend dirancang kompatibel dengan FE apa adanya (backend sudah dibangun — lihat [`fs/backend/README.md`](../../backend/README.md); matriks kompatibilitas per pemanggilan ada di [`MERGE_DECISIONS.md`](MERGE_DECISIONS.md) §6). Patch ini hanya memperbaiki UX/konsistensi.

Semua path file di bawah relatif terhadap [`fs/jelita/frontend/`](../../jelita/frontend/).

---

## 1. Nama menu tidak bisa diedit (kontrak: immutable)

`src/pages/Menu.jsx` — backend men-strip `nama_menu` pada `PUT /menus/:id`, jadi input nama yang bisa diketik akan terasa "tidak tersimpan".

```diff
- <Field label="Nama menu"><input className="input" required value={form.nama_menu} onChange={set('nama_menu')} /></Field>
+ <Field label="Nama menu" hint="Tidak bisa diubah. Hapus lalu tambah ulang kalau salah.">
+   <input className="input" value={form.nama_menu} readOnly />
+ </Field>
```

Lalu hapus `nama_menu` dari body `api.updateMenu` (baris ~21) supaya payload sesuai kontrak:

```diff
  await api.updateMenu(menu.id, {
-   nama_menu: form.nama_menu.trim(),
    kuota_awal: Number(form.kuota_awal),
    sisa_kuota: Number(form.sisa_kuota),
    harga: form.harga === '' ? null : Number(form.harga),
  });
```

---

## 2. Copy dialog hapus menu

`src/pages/Menu.jsx` baris ~57. Backend menolak (`409 MENU_IN_USE`) kalau menu dipakai order `confirmed`. Ingat juga `DELETE /menus/:id` itu owner-only, jadi akun `admin` kena `403`.

```diff
- if (!window.confirm(`Hapus "${menu.nama_menu}"? Pesanan yang sudah ada tetap tersimpan, tapi tidak terhubung lagi ke menu ini.`)) return;
+ if (!window.confirm(`Hapus "${menu.nama_menu}"? Menu yang sudah dipakai pesanan terkonfirmasi tidak bisa dihapus — batalkan pesanannya dulu (khusus pemilik kantin).`)) return;
```

---

## 3. Cegah konfirmasi item ad-hoc

`src/pages/Review.jsx` — `submit()` baris ~75. Ini mencegah `400` dari backend saat admin menekan "Konfirmasi" padahal masih ada baris "Ad-hoc".

```diff
  const submit = async (status) => {
    if (!form.nama.trim()) return setError(new Error('Nama pemesan wajib diisi.'));
    if (!form.items.length || priced.some((i) => !i.nama_menu.trim() || i.jumlah_porsi < 1)) return setError(new Error('Setiap item butuh nama menu dan jumlah minimal 1.'));
+   if (status === 'confirmed' && priced.some((i) => !i.daily_menu_id)) {
+     return setError(new Error('Item ad-hoc belum terhubung ke menu hari ini. Pilih menunya, atau simpan ke antrean cek dulu.'));
+   }
```

Backend tetap memvalidasi hal yang sama, jadi patch ini hanya mempercepat umpan balik.

---

## 4. `alasan_review` gabungan (AE bisa mengirim beberapa alasan)

`src/lib/format.js` — AE menggabungkan alasan dengan koma (`"nominal_rupiah, low_confidence"`), sedangkan map FE hanya mengenal satu kunci.

```diff
- export const labelAlasan = (a) => ALASAN_REVIEW[a] ?? a ?? 'Perlu dicek manual';
+ export const labelAlasan = (a) =>
+   !a
+     ? 'Perlu dicek manual'
+     : String(a)
+         .split(',')
+         .map((s) => ALASAN_REVIEW[s.trim()] ?? s.trim())
+         .join(' · ');
```

---

## 5. Base URL ke `/api/v1` (kalau alias backend dihapus)

Alias `/api` disediakan supaya FE tidak perlu diubah. Kalau tim mau satu path saja:

`src/api/client.js` baris 8 dan `frontend/.env.example`:

```diff
- baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:3000/api',
+ baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:3000/api/v1',
```
```diff
- VITE_API_URL=http://localhost:3000/api
+ VITE_API_URL=http://localhost:3000/api/v1
```

---

## 6. Field login jadi teks (kalau seed tetap `admin`)

Lampiran lama memakai `SEED_ADMIN_USERNAME=admin`; input login FE bertipe `email` sehingga browser menolak `admin`.

`src/pages/auth.jsx` baris 61:

```diff
- fields={[['email', 'Email', 'email', USE_MOCK && 'Akun contoh: admin@kantin.test'], ['password', 'Password', 'password', USE_MOCK && 'Password contoh: kantin123']]}
+ fields={[['email', 'Email / username', 'text', USE_MOCK && 'Akun contoh: admin@kantin.test'], ['password', 'Password', 'password', USE_MOCK && 'Password contoh: kantin123']]}
```

Backend sudah menerima key `email` maupun `username`, jadi tidak ada perubahan lain.

---

## 7. Komentar usang

`src/lib/orderItems.js` masih menyebut `uq_order_item_per_menu` (constraint skema lama sudah dihapus). Fungsinya (merge duplikat) tetap aman dan tidak perlu diubah — cukup perbarui komentarnya kalau mau rapi.

---

## 8. Sembunyikan tombol "Batalkan" untuk pesanan yang sudah selesai dimasak

Backend menolak `POST /orders/:id/cancel` dengan `400` ("Pesanan sudah selesai dimasak, tidak bisa dibatalkan") kalau `status_dapur === 'selesai'`. Supaya pengguna tidak melihat error, tombol Batalkan di halaman Detail pesanan cukup ditampilkan dengan kondisi (sesuaikan dengan kode tombolnya):

```js
const bisaDibatalkan = order.status !== 'cancelled' && order.status_dapur !== 'selesai';
```

Backend tetap memvalidasi hal yang sama, jadi patch ini hanya mempercepat umpan balik.