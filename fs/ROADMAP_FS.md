# Roadmap Full-Stack Web (`fs/`) — Kantin Baiiq MBR

> **Navigasi**: Kembali ke [`../ROADMAP.md`](../ROADMAP.md) | Panduan Quickstart: [`README.md`](README.md) | Lihat juga: [`../ds/ROADMAP_DS.md`](../ds/ROADMAP_DS.md) · [`../ae/ROADMAP_AE.md`](../ae/ROADMAP_AE.md)

> [!NOTE]
> **Draf Inisiasi Terbuka untuk Tim Full-Stack (Samuel & Jelita)**: Dokumen ini disusun sebagai acuan awal penyelarasan integrasi lintas tim. Tim Full-Stack **bebas mengubah, merinci, atau menyesuaikan** stack teknologi, skema basis data, dan pembagian tugas di dalamnya sesuai arsitektur pilihan tim FS.

---

## 1. Fitur Wajib MVP (Selaras Project Plan & Temuan EDA)

1. **Manajemen *Daily Active Menu* & Kuota Harian**:
   - Mendukung model bisnis *rotating daily menu* (menu berganti tiap pagi, 51,82% menu hanya muncul 1x di ground truth).
   - Mendukung penetapan kuota porsi awal per menu setiap hari sekaligus pencatatan item *ad-hoc* jika pelanggan memesan menu di luar daftar broadcast pagi.
2. **Integrasi AI Order Parser (`ae/production/`)**:
   - Backend Express memanggil FastAPI microservice (`POST /api/v1/parse-order` atau `POST /api/v1/parse-batch`) sambil meneruskan daftar `daily_active_menu` hari berjalan dan `context_messages` (bila tersedia).
3. **Form Konfirmasi & Koreksi Manual (*Human-in-the-Loop*)**:
   - Staf/admin dapat meninjau, mengedit nama menu, menambah/mengurangi `jumlah_porsi`, atau memperbarui `catatan_item` sebelum pesanan dikunci ke rekap dapur.
4. **Dukungan *Proxy Ordering* & Antrean `needs_review`**:
   - Menampilkan identitas `nama_pemesan` aktual (termasuk pesanan titipan staf atas nama pelanggan seperti `Bu Lita`, `Melina`, atau kode `Pelanggan_N`).
   - Memisahkan tampilan `catatan_item` (misal `paha`, `tidak pedas`, `kuah dipisah`) dan `catatan_transaksi` / `metode_antar_terdeteksi` (`Titip Satpam`, `Antar MBR`, `Grab/Kurir`, dll.).
   - Menyediakan antrean/filter khusus untuk transaksi dengan **`needs_review: true`** beserta alasan terstruktur dari `alasan_review` (`nominal_rupiah`, `pesanan_bersyarat`, `butuh_konteks_bubble`, `item_kosong_perlu_cek`, `low_confidence`).
5. **Dashboard Rekap Dapur & Monitoring Kuota Porsi**:
   - Rekapitulasi total porsi per menu secara *real-time* (mengakomodasi rata-rata 3,24 item / 6,41 porsi per order dan lonjakan jam puncak `08:00–09:59 WIB`), indikator sisa kuota, serta daftar catatan khusus yang wajib diperhatikan saat mengemas pesanan.
6. **Antarmuka *Responsive Mobile Web***:
   - Tata letak dioptimalkan untuk layar ponsel agar pemilik/staf kantin nyaman mengoperasikan saat jam sibuk pagi di dapur.
7. **Deployment *Free-Tier* Siap Demo**:
   - Aplikasi web, backend Express, dan microservice FastAPI dapat diakses daring pada *free-tier* untuk keperluan pengujian 18–19 Des dan **Demo PIC UMKM (24–31 Des 2026)**.

---

## 2. Referensi Kontrak API AI Order Parser (`ae/production/api/main.py`)

Tim FS dapat langsung membangun backend & UI secara paralel menggunakan **mock JSON** di bawah ini atau menjalankan server FastAPI lokal (lihat [`fs/README.md`](README.md)).

### A. Endpoint `GET /health`
Memastikan layanan AI siap menerima permintaan:
```json
{
  "status": "ok",
  "model_type": "indobert_two_stage",
  "version": "v1.0.0"
}
```

### B. Endpoint `POST /api/v1/parse-order`

**Request Payload (`OrderParseRequest`)**:
| Field | Tipe | Wajib | Keterangan |
| :--- | :--- | :---: | :--- |
| `pesan` | `string` | Ya | Teks pesan WhatsApp mentah atau gabungan (`min_length=1`). |
| `pengirim` | `string \| null` | Tidak | Nama akun WA / pseudonim (`Pelanggan_11`, `Afri Kantin Baiiq MBR`, dll.). |
| `tanggal` | `string \| null` | Tidak | Tanggal pesan (opsional, misal `"11/13/26"`). |
| `waktu` | `string \| null` | Tidak | Waktu pesan (opsional, misal `"8:38 AM"`). |
| `daily_active_menu` | `string[] \| null` | Tidak | Daftar menu aktif hari tersebut untuk *fuzzy snapping* konservatif. |
| `context_messages` | `ContextMessage[] \| null` | Tidak | 2–3 pesan sebelumnya (`{"pengirim": "...", "pesan": "..."}`) untuk resolusi lintas bubble. |

**Response Payload (`OrderParseResponse`) — Contoh 1 (Pesanan Valid + Butuh Review)**:
```json
{
  "is_order": true,
  "nama_pemesan": "Pelanggan_3",
  "items": [
    {
      "nama_menu": "Soto Bandung",
      "jumlah_porsi": 1,
      "catatan_item": "20k"
    }
  ],
  "catatan_transaksi": null,
  "metode_antar_terdeteksi": null,
  "needs_review": true,
  "alasan_review": "nominal_rupiah"
}
```

**Response Payload (`OrderParseResponse`) — Contoh 2 (Pesanan Valid + Logistik)**:
```json
{
  "is_order": true,
  "nama_pemesan": "Melina",
  "items": [
    {
      "nama_menu": "Ayam Penyet Cabe Ijo",
      "jumlah_porsi": 2,
      "catatan_item": "paha"
    }
  ],
  "catatan_transaksi": "alamat mbr f9/33",
  "metode_antar_terdeteksi": "Antar MBR",
  "needs_review": false,
  "alasan_review": null
}
```

**Response Payload (`OrderParseResponse`) — Contoh 3 (Bukan Pesanan)**:
```json
{
  "is_order": false,
  "nama_pemesan": null,
  "items": [],
  "catatan_transaksi": null,
  "metode_antar_terdeteksi": null,
  "needs_review": false,
  "alasan_review": null
}
```

### C. Endpoint `POST /api/v1/parse-batch`
- **Request**: `{"requests": [OrderParseRequest, ...]}` (1 s.d. 200 pesan per batch).
- **Response**: `{"results": [OrderParseResponse, ...], "total": <int>}`.

---

## 3. Target Integrasi & Timeline Tim FS

- **s.d. 13 Des 2026**: Integrasi penuh Express ↔ FastAPI + alur *Daily Active Menu*, konfirmasi HITL, dan dashboard rekap porsi.
- **15–16 Des 2026**: Uji coba skenario demo untuk bahan rekaman video 10 menit & panduan pengguna.
- **18–19 Des 2026**: Pengujian menyeluruh (termasuk 4 *edge cases*: header `*Nama - Alamat*`, nominal rupiah/bersyarat, paket `+`, serta *proxy ordering* tanpa tag `👆`) dan deployment *free-tier*.
- **24–31 Des 2026**: Demo langsung di depan PIC UMKM Kantin Baiiq MBR.

---

## 4. Status & Log Progres Tim FS

### Checklist Implementasi (ubah aja kalo ga sesuai)
- **Database & Kontrak API**
  - [x] Desain skema PostgreSQL v1.0 (`schema.dbml`, `init.sql`, `ERD.png`) & verifikasi tabel (`hasil_tabel.png`)
  - [x] Dokumen kontrak REST API Backend (`ERD_AND_API_CONTRACT.md`)
- **Backend (Express + PostgreSQL)**
  - [ ] Setup project Express, koneksi PostgreSQL (`init.sql`), & `GET /api/health`
  - [ ] Endpoint status operasional & menu harian (`PUT /api/operational/:tanggal`, CRUD `/api/menus`)
  - [ ] Bridge AI parser (`POST /api/orders/parse` → FastAPI `POST /api/v1/parse-order` & `menu_alias`)
  - [ ] Transaksi order, konfirmasi HITL, review, & batal (`POST /api/orders/confirm`, `PUT /api/orders/:id/confirm`, `GET /api/orders`, `POST /api/orders/:id/cancel`)
  - [ ] Endpoint ringkasan dapur (`GET /api/dashboard/summary`)
- **Frontend (React Mobile Web)**
  - [ ] Halaman manajemen status operasional & *Daily Active Menu* + kuota pagi
  - [ ] Form paste chat WA → preview hasil parsing & koreksi HITL
  - [ ] Antrean & filter `needs_review` (termasuk *proxy ordering* & `alasan_review`)
  - [ ] Dashboard rekap dapur *real-time* (total porsi, sisa kuota, catatan khusus)
- **Integrasi & Deployment**
  - [ ] Uji *end-to-end* (4 *edge cases*: `*Nama - Alamat*`, nominal rupiah/bersyarat, paket `+`, *proxy ordering*)
  - [ ] Deployment *free-tier* (Frontend, Backend Express, & FastAPI) siap demo

### Log Progres

#### 6 Des 2026
- ✅ **Kontrak REST API & Arsitektur Backend** ([`docs/ERD_AND_API_CONTRACT.md`](docs/ERD_AND_API_CONTRACT.md)): Merinci alur komunikasi Frontend (React.js) ↔ Backend (Node.js + Express) ↔ PostgreSQL ↔ AI Service, format response standar (`success`/`data`/`error`), serta spesifikasi endpoint (`/api/health`, `/api/operational/:tanggal`, `/api/menus`, `/api/orders/parse`, `/api/orders/confirm`, `/api/orders/:id/confirm`, `/api/orders`, `/api/orders/:id`, `/api/orders/:id/cancel`, `/api/dashboard/summary`).
- ✅ **Skema Database PostgreSQL v1.0** ([`docs/schema.dbml`](docs/schema.dbml) & [`docs/init.sql`](docs/init.sql)): Mendefinisikan 5 tabel (`daily_operational`, `daily_menus`, `orders`, `order_items`, `menu_alias`) lengkap dengan *constraints*, *indexes*, ekstensi `pgcrypto`, dan trigger `set_updated_at()`. Pada versi final `init.sql` / `schema.dbml` ini, kolom boolean `needs_review` pada `orders` disederhanakan menjadi bagian dari kolom `status` (`needs_review | confirmed | cancelled`) dan ditambahkan tabel `menu_alias` untuk resolusi nama menu.
- ✅ **Diagram ERD & Bukti Implementasi Tabel** ([`docs/ERD.png`](docs/ERD.png) & [`docs/hasil_tabel.png`](docs/hasil_tabel.png)): Visualisasi relasi antar tabel dan verifikasi hasil pembuatan tabel di PostgreSQL.

> [!NOTE]
> **Catatan Penyelarasan Integrasi**: Pada implementasi pemanggilan AI Service dari Backend Express nanti, sesuaikan payload dan path endpoint dengan kontrak aktif `ae/production/api/main.py` pada Bagian 2 dokumen ini (`POST /api/v1/parse-order` dengan field `pesan`, `pengirim`, `daily_active_menu`, `context_messages`).
