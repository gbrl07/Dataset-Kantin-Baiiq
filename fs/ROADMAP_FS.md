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
  - [x] Desain skema PostgreSQL (`schema.dbml`, `init.sql`) — sinkron dengan kontrak terbaru
  - [x] Dokumen kontrak REST API Backend ([`docs/ERD_AND_API_CONTRACT.md`](docs/ERD_AND_API_CONTRACT.md))
  - [x] Blueprint implementasi backend ([`docs/BLUEPRINT_BACKEND.md`](docs/BLUEPRINT_BACKEND.md))
- **Backend (Express + PostgreSQL)**
  - [x] Setup project Express + PostgreSQL, Docker Compose, & health check
  - [x] Auth: login + register invite + JWT + `GET /api/v1/auth/me`
  - [x] Status operasional & menu harian (`PUT /api/v1/operational/:tanggal`, CRUD `/api/v1/menus`, `POST /api/v1/menus/bulk`)
  - [x] Bridge AI parser (`POST /api/v1/orders/parse` → FastAPI `POST /api/v1/parse-order`), riwayat di `ai_parse_logs`
  - [x] Transaksi order, konfirmasi HITL, review, batal, status dapur
  - [x] Endpoint ringkasan dapur (`GET /api/v1/dashboard/summary`) & ringkasan Gen AI (`POST /api/v1/dashboard/generate-summary`)
  - [x] Ganti password (`PUT /api/v1/auth/password`) — **Samuel**
- **Frontend (React Mobile Web)**
  - [x] *Daily Active Menu* + kuota pagi (input, katalog, edit, hapus)
  - [ ] Pengaturan status operasional (buka / PO / tutup): belum ada di tampilan, diusulkan tidak dibuat (bukan fitur wajib)
  - [x] Form paste chat WA → preview hasil parsing & koreksi HITL
  - [x] Antrean & filter `needs_review` (termasuk *proxy ordering* & `alasan_review`)
  - [x] Dashboard rekap dapur (total porsi, sisa kuota, catatan khusus, status dapur)
  - [x] Ringkasan AI di halaman Rekap (untuk dapur & pemilik, bisa disalin ke WA)
  - [x] Redesain sesuai desain UI (ikon, dropdown, dan pop up sendiri)
  - [x] Form ganti password di Profile aktif — **Jelita**
- **Integrasi & Deployment**
  - [ ] Uji *end-to-end* (4 *edge cases*: `*Nama - Alamat*`, nominal rupiah/bersyarat, paket `+`, *proxy ordering*)
  - [x] Deployment (Frontend, Backend Express, & FastAPI) siap demo — AWS EC2, 18 Des 2026 (`https://kantin-baiiq.duckdns.org`)

### Log Progres

#### 14 Des 2026
**Sudah dikerjakan (Frontend)**
- Redesain seluruh halaman sesuai desain UI, termasuk halaman Profile dan centang pesanan titipan staf.
- Ikon Lucide, dropdown dan pop up konfirmasi sendiri, header dan tampilan HP dirapikan.
- Ringkasan AI di halaman Rekap.
- Diuji di mode data tiruan (build, unit test, dan klik alur utama di browser). **Tampilan baru dan Ringkasan AI belum diuji penuh dengan backend asli.**

**Belum / perlu ditindaklanjuti**
- [x] Samuel: endpoint ganti password (pakai token, body `password_lama` & `password_baru`; password lama salah jangan balas `401`).
- [x] Jelita: aktifkan form ganti password setelah endpoint ada.
- [ ] FS: uji ulang end-to-end dengan backend asli, termasuk 4 *edge cases*.
- [x] FS: deployment *free-tier* (Frontend, Backend, AI) agar bisa diakses publik. *(Selesai 18 Des 2026 di AWS EC2.)*
- [ ] Jelita: konfirmasi ke Samuel bahwa status operasional tidak ditampilkan dulu (backend tetap ada).
- [ ] FS + tim: putuskan soal nama pemesan & catatan yang ikut terkirim ke Gemini (kontrak API butir 39).
- [ ] FS + DS: forecast harian belum tersambung ke aplikasi (yang tampil baru data historis).

> Catatan: hapus menu dan batalkan pesanan hanya bisa dilakukan akun dengan role `owner`.

#### 6 Des 2026
- ✅ **Kontrak REST API & Arsitektur Backend** ([`docs/ERD_AND_API_CONTRACT.md`](docs/ERD_AND_API_CONTRACT.md)): Alur Frontend (React.js) ↔ Backend (Node.js + Express) ↔ PostgreSQL ↔ AI Service, format response standar, serta endpoint `/api/v1` (health, auth login/register, operational, menus + bulk, orders parse/confirm/cancel/status-dapur, dashboard).
- ✅ **Skema Database PostgreSQL** ([`docs/schema.dbml`](docs/schema.dbml) & [`docs/init.sql`](docs/init.sql)): 5 tabel (`users`, `daily_operational`, `daily_menus`, `orders`, `order_items`) + `constraints`, `indexes`, `pgcrypto`, dan trigger `set_updated_at()`. `status` tetap satu-satunya sumber kebenaran pesanan; `orders.status_dapur` untuk progres dapur; **tidak ada `menu_alias`**.

#### 10 Des 2026
- ✅ **Sinkronisasi dokumen backend**: blueprint implementasi dibuat dan diselaraskan dengan kontrak final (alias `/api`, register invite, `menus/bulk`, `status_dapur`, adapter AI `/api/v1/parse-order`, `catatan_harian` di `GET /menus`, unique nama menu case-insensitive).

> [!NOTE]
> **Catatan Penyelarasan Integrasi**: Pada implementasi pemanggilan AI Service dari Backend Express nanti, sesuaikan payload dan path endpoint dengan kontrak aktif `ae/production/api/main.py` pada Bagian 2 dokumen ini (`POST /api/v1/parse-order` dengan field `pesan`, `pengirim`, `daily_active_menu`, `context_messages`).
