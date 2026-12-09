# ERD & Kontrak API Backend — Kantin Baiiq MBR (A26-CS265)

Dokumen ini buat pegangan bareng antara **Backend** (Node.js + Express + PostgreSQL), **Frontend** (React.js), dan **AI Service** (Python) sebelum mulai ngoding.

Acuan: `[Asah 2026] Project Plan - A26-CS265.pdf` & `Dataset-Kantin-Baiiq/README.md`.

---

## 1. Alur Komunikasi Antar Service

```mermaid
flowchart LR
    FE["Frontend (React.js)"] -->|"HTTP REST JSON"| BE["Backend API (Node.js + Express)"]
    BE -->|"SQL"| DB[("PostgreSQL")]
    BE -->|"POST /parse (JSON)"| AI["AI Order Parser (Python)"]
```

Alur kerjanya:
1. **Pagi hari:** Admin set status operasional dan input menu + kuota hari itu (`POST /api/menus`).
2. **Parse chat WA:** Admin paste teks chat WA di Frontend -> Frontend kirim ke Backend (`POST /api/orders/parse`) -> Backend lempar ke AI Service Python -> hasil ekstraksi balik ke Frontend buat dicek admin (di sini kuota **belum** berkurang).
3. **Konfirmasi pesanan:** Admin cek/edit hasil ekstraksi kalau ada yang meleset, lalu klik konfirmasi (`POST /api/orders/confirm`) -> Backend simpan ke PostgreSQL dan langsung potong `sisa_kuota` (pakai DB transaction, jadi kalau stok kurang langsung batal semua).
4. **Pantau dapur:** Frontend ambil data rekap porsi yang harus dimasak hari ini lewat `GET /api/dashboard/summary`.

---

## 2. ERD (Skema Database)

Karena menu di Kantin Baiiq ganti setiap hari (*rotating daily menu*), daftar menu tidak dibuat statis permanen tapi nempel ke `tanggal`. Selain itu ada dukungan menu *ad-hoc* (kalau AI nemu menu baru yang belum diinput admin pagi hari), *proxy ordering* (pesanan titipan staf atas nama pelanggan lain), dan antrean `needs_review`.

```mermaid
erDiagram
    DAILY_OPERATIONAL ||--o{ DAILY_MENUS : "mengatur_hari"
    DAILY_MENUS ||--o{ ORDER_ITEMS : "direferensikan_oleh"
    ORDERS ||--|{ ORDER_ITEMS : "memiliki"

    DAILY_OPERATIONAL {
        date tanggal PK
        varchar status_operasional
        text catatan_harian
        timestamp updated_at
    }

    DAILY_MENUS {
        uuid id PK
        date tanggal
        varchar nama_menu
        int kuota_awal
        int sisa_kuota
        int harga
        boolean is_ad_hoc
        timestamp created_at
        timestamp updated_at
    }

    ORDERS {
        uuid id PK
        date tanggal_pesan
        varchar pengirim_akun
        varchar nama_pemesan_aktual
        text raw_text_wa
        text catatan_transaksi
        varchar metode_antar
        varchar status
        boolean needs_review
        text alasan_review
        timestamp created_at
        timestamp confirmed_at
    }

    ORDER_ITEMS {
        uuid id PK
        uuid order_id FK
        uuid daily_menu_id FK
        varchar nama_menu
        int jumlah_porsi
        text catatan_item
        int harga_satuan
    }
```

Catatan singkat soal tabel:
- **`daily_operational`**: nyimpan status buka/tutup kantin per tanggal (`BUKA_REGULER`, `MODE_RAMADAN_PO`, `PO_KHUSUS`, `LIBUR`).
- **`daily_menus`**: nyimpan menu & kuota per tanggal. Kolom `harga` boleh `NULL` (jaga-jaga kalau nanti mau nambahin fitur rekap tagihan). Kalau ada menu dadakan di luar daftar pagi, set `is_ad_hoc = true`.
- **`orders`**: `pengirim_akun` nyimpan akun pengirim WA (misal akun staf `Pelanggan_5`), sedangkan `nama_pemesan_aktual` nyimpan nama pemesan aslinya (misal `Bu Lita`, `Melina`). Statusnya ada 3: `needs_review`, `confirmed`, `cancelled`.
- **`order_items`**: `daily_menu_id` boleh `NULL` kalau itemnya *ad-hoc* dan belum masuk katalog `daily_menus`.

---

## 3. SQL PostgreSQL

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Status Operasional Harian
CREATE TABLE daily_operational (
    tanggal DATE PRIMARY KEY,
    status_operasional VARCHAR(30) NOT NULL DEFAULT 'BUKA_REGULER'
        CHECK (status_operasional IN ('BUKA_REGULER', 'MODE_RAMADAN_PO', 'PO_KHUSUS', 'LIBUR')),
    catatan_harian TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Menu & Kuota Harian
CREATE TABLE daily_menus (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tanggal DATE NOT NULL,
    nama_menu VARCHAR(150) NOT NULL,
    kuota_awal INTEGER NOT NULL CHECK (kuota_awal >= 0),
    sisa_kuota INTEGER NOT NULL CHECK (sisa_kuota >= 0),
    harga INTEGER CHECK (harga IS NULL OR harga >= 0),
    is_ad_hoc BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_daily_menu_per_date UNIQUE (tanggal, nama_menu)
);

CREATE INDEX idx_daily_menus_tanggal ON daily_menus (tanggal);

-- 3. Header Pesanan
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tanggal_pesan DATE NOT NULL DEFAULT CURRENT_DATE,
    pengirim_akun VARCHAR(100),
    nama_pemesan_aktual VARCHAR(100) NOT NULL,
    raw_text_wa TEXT NOT NULL,
    catatan_transaksi TEXT,
    metode_antar VARCHAR(100),
    status VARCHAR(20) NOT NULL DEFAULT 'confirmed'
        CHECK (status IN ('needs_review', 'confirmed', 'cancelled')),
    needs_review BOOLEAN NOT NULL DEFAULT FALSE,
    alasan_review TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    confirmed_at TIMESTAMPTZ
);

CREATE INDEX idx_orders_tanggal_status ON orders (tanggal_pesan, status);

-- 4. Detail Item Pesanan
CREATE TABLE order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    daily_menu_id UUID REFERENCES daily_menus(id) ON DELETE SET NULL,
    nama_menu VARCHAR(150) NOT NULL,
    jumlah_porsi INTEGER NOT NULL CHECK (jumlah_porsi > 0),
    catatan_item TEXT,
    harga_satuan INTEGER CHECK (harga_satuan IS NULL OR harga_satuan >= 0)
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);
CREATE INDEX idx_order_items_menu_id ON order_items (daily_menu_id);
```

---

## 4. Kontrak REST API

**Base URL (Lokal):** `http://localhost:3000/api`  
**Content-Type:** `application/json`

### Format Response

**Sukses:**
```json
{
  "success": true,
  "data": {}
}
```

**Error:**
```json
{
  "success": false,
  "error": {
    "code": "INSUFFICIENT_QUOTA",
    "message": "Sisa kuota untuk Ayam Penyet Cabe Ijo tidak mencukupi (tersisa 1, diminta 2).",
    "details": null
  }
}
```

| HTTP Status | Code | Kapan dipakai |
| :--- | :--- | :--- |
| `400` | `VALIDATION_ERROR` | Input kosong, kuota negatif, format tanggal salah |
| `404` | `NOT_FOUND` | ID menu atau order tidak ketemu |
| `409` | `INSUFFICIENT_QUOTA` / `DUPLICATE_MENU` | Stok kurang pas konfirmasi, atau nama menu dobel di tanggal yang sama |
| `422` | `UNPROCESSABLE_ORDER` | Teks WA bukan pesanan (`is_order: false`) tapi coba dikonfirmasi |
| `502` | `AI_SERVICE_ERROR` | Service AI Python lagi down atau timeout |

---

### 4.1 Healthcheck

#### `GET /api/health`
Cek server & koneksi PostgreSQL.

```json
{
  "success": true,
  "data": {
    "status": "ok",
    "database": "connected",
    "timestamp": "2026-12-05T13:35:00.000Z"
  }
}
```

---

### 4.2 Status Operasional & Menu Harian

#### `PUT /api/operational/:tanggal`
Set status kantin di tanggal tertentu (`YYYY-MM-DD`).  
Pilihan `status_operasional`: `BUKA_REGULER`, `MODE_RAMADAN_PO`, `PO_KHUSUS`, `LIBUR`.

**Request:**
```json
{
  "status_operasional": "BUKA_REGULER",
  "catatan_harian": "PO dibuka sampai jam 11.00 WIB"
}
```

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-05",
    "status_operasional": "BUKA_REGULER",
    "catatan_harian": "PO dibuka sampai jam 11.00 WIB",
    "updated_at": "2026-12-05T08:00:00.000Z"
  }
}
```

---

#### `GET /api/menus?tanggal=YYYY-MM-DD`
Ambil daftar menu & sisa kuota di tanggal tertentu (default hari ini kalau parameter `tanggal` kosong).

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-05",
    "status_operasional": "BUKA_REGULER",
    "menus": [
      {
        "id": "b1a2c3d4-1111-2222-3333-444455556666",
        "tanggal": "2026-12-05",
        "nama_menu": "Ayam Penyet Cabe Ijo",
        "kuota_awal": 20,
        "sisa_kuota": 15,
        "harga": 18000,
        "is_ad_hoc": false
      }
    ]
  }
}
```

---

#### `POST /api/menus`
Tambah menu baru. `harga` dan `is_ad_hoc` opsional. `sisa_kuota` otomatis diisi sama dengan `kuota_awal`. Kalau `kuota_awal < 0` atau `nama_menu` kosong, tolak dengan `400`.

**Request:**
```json
{
  "tanggal": "2026-12-05",
  "nama_menu": "Ayam Penyet Cabe Ijo",
  "kuota_awal": 20,
  "harga": 18000,
  "is_ad_hoc": false
}
```

**Response `201 Created`:**
```json
{
  "success": true,
  "data": {
    "id": "b1a2c3d4-1111-2222-3333-444455556666",
    "tanggal": "2026-12-05",
    "nama_menu": "Ayam Penyet Cabe Ijo",
    "kuota_awal": 20,
    "sisa_kuota": 20,
    "harga": 18000,
    "is_ad_hoc": false
  }
}
```

---

#### `PUT /api/menus/:id`
Edit menu atau sesuaikan kuota secara manual. Validasi: `kuota_awal >= 0` dan `sisa_kuota >= 0`.

**Request:**
```json
{
  "nama_menu": "Ayam Penyet Cabe Ijo",
  "kuota_awal": 25,
  "sisa_kuota": 20,
  "harga": 18000
}
```

**Response `200 OK`:** Mengembalikan objek menu terbaru.

---

#### `DELETE /api/menus/:id`
Hapus menu harian.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "deleted_id": "b1a2c3d4-1111-2222-3333-444455556666"
  }
}
```

---

### 4.3 AI Order Parser (Frontend <-> Backend <-> AI Python)

#### `POST /api/orders/parse` *(Frontend -> Backend)*
Backend terima teks WA mentah dari Frontend, ambil daftar menu hari itu dari DB, lalu kirim ke service AI Python.

**Request (Frontend -> Backend):**
```json
{
  "tanggal": "2026-12-05",
  "pengirim_akun": "Pelanggan_5",
  "raw_text_wa": "*Melina - MBR F9/33*\nAyam penyet cb ijo 2 paha\nKembung balado 2\nSop kimlo 1\nMartabak telor 3"
}
```

**Request (Backend -> AI Service Python `POST {AI_SERVICE_URL}/parse`):**
```json
{
  "raw_text_wa": "*Melina - MBR F9/33*\nAyam penyet cb ijo 2 paha\nKembung balado 2\nSop kimlo 1\nMartabak telor 3",
  "pengirim_akun": "Pelanggan_5",
  "daily_menus": [
    "Ayam Penyet Cabe Ijo",
    "Kembung Balado",
    "Sop Kimlo",
    "Martabak Telur"
  ]
}
```

**Response AI Service Python (format asli dari AI, lalu dibungkus `success/data` oleh Backend ke Frontend):**  
*(Sesuai kontrak di `Dataset-Kantin-Baiiq/README.md` Bagian 5.1)*
```json
{
  "success": true,
  "data": {
    "is_order": true,
    "nama_pemesan": "Melina",
    "items": [
      {
        "nama_menu": "Ayam Penyet Cabe Ijo",
        "jumlah_porsi": 2,
        "catatan_item": "paha"
      },
      {
        "nama_menu": "Kembung Balado",
        "jumlah_porsi": 2,
        "catatan_item": null
      },
      {
        "nama_menu": "Sop Kimlo",
        "jumlah_porsi": 1,
        "catatan_item": null
      },
      {
        "nama_menu": "Martabak Telur",
        "jumlah_porsi": 3,
        "catatan_item": null
      }
    ],
    "catatan_transaksi": "alamat mbr f9/33",
    "metode_antar_terdeteksi": "Antar MBR",
    "needs_review": false,
    "alasan_review": null
  }
}
```

**Kalau chat ternyata bukan pesanan (basa-basi / tanya stok):**
```json
{
  "success": true,
  "data": {
    "is_order": false,
    "nama_pemesan": null,
    "items": [],
    "catatan_transaksi": null,
    "metode_antar_terdeteksi": null,
    "needs_review": false,
    "alasan_review": null
  }
}
```

---

### 4.4 Simpan, Konfirmasi, Review, & Batal Pesanan

#### `POST /api/orders/confirm`
Simpan pesanan setelah dicek/dikoreksi admin:
- Kalau `status: "confirmed"`: jalankan DB transaction, cek `sisa_kuota` untuk tiap item yang punya `daily_menu_id`. Kalau `jumlah_porsi > sisa_kuota`, rollback dan balikin `409 INSUFFICIENT_QUOTA`. Kalau aman, kurangi `sisa_kuota`.
- Kalau `status: "needs_review"`: simpan ke antrean review **tanpa** mengurangi kuota dulu.

**Request:**
```json
{
  "tanggal_pesan": "2026-12-05",
  "pengirim_akun": "Pelanggan_5",
  "nama_pemesan_aktual": "Melina",
  "raw_text_wa": "*Melina - MBR F9/33*\nAyam penyet cb ijo 2 paha...",
  "catatan_transaksi": "alamat mbr f9/33",
  "metode_antar": "Antar MBR",
  "status": "confirmed",
  "needs_review": false,
  "alasan_review": null,
  "items": [
    {
      "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
      "nama_menu": "Ayam Penyet Cabe Ijo",
      "jumlah_porsi": 2,
      "catatan_item": "paha"
    }
  ]
}
```

**Response `201 Created`:**
```json
{
  "success": true,
  "data": {
    "id": "99998888-7777-6666-5555-444433332222",
    "tanggal_pesan": "2026-12-05",
    "nama_pemesan_aktual": "Melina",
    "status": "confirmed",
    "confirmed_at": "2026-12-05T09:16:00.000Z",
    "items": [
      {
        "id": "aaaa1111-bbbb-2222-cccc-333344445555",
        "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
        "nama_menu": "Ayam Penyet Cabe Ijo",
        "jumlah_porsi": 2,
        "catatan_item": "paha"
      }
    ]
  }
}
```

---

#### `PUT /api/orders/:id/confirm`
Dipakai saat admin mengoreksi dan mengonfirmasi pesanan yang sebelumnya masuk antrean `needs_review`. Backend update data pesanan + item, ubah status ke `confirmed`, dan potong `sisa_kuota` dalam DB transaction (tetap tolak `409` kalau stok kurang).

**Request:** Sama seperti body `POST /api/orders/confirm` (field yang diupdate: `nama_pemesan_aktual`, `catatan_transaksi`, `metode_antar`, `items`).  
**Response `200 OK`:** Mengembalikan objek order yang sudah berstatus `confirmed`.

---

#### `GET /api/orders?tanggal=YYYY-MM-DD&status=confirmed`
Ambil daftar pesanan (filter `tanggal` dan/atau `status`: `needs_review`, `confirmed`, `cancelled`).

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "total": 1,
    "orders": [
      {
        "id": "99998888-7777-6666-5555-444433332222",
        "tanggal_pesan": "2026-12-05",
        "pengirim_akun": "Pelanggan_5",
        "nama_pemesan_aktual": "Melina",
        "catatan_transaksi": "alamat mbr f9/33",
        "metode_antar": "Antar MBR",
        "status": "confirmed",
        "needs_review": false,
        "items": [
          {
            "nama_menu": "Ayam Penyet Cabe Ijo",
            "jumlah_porsi": 2,
            "catatan_item": "paha"
          }
        ]
      }
    ]
  }
}
```

---

#### `GET /api/orders/:id`
Ambil detail lengkap satu pesanan (termasuk `raw_text_wa`).

---

#### `POST /api/orders/:id/cancel`
Batalkan pesanan (*undo*). Kalau status sebelumnya `confirmed`, kuota pada `daily_menus` otomatis dikembalikan sebesar `jumlah_porsi`.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "id": "99998888-7777-6666-5555-444433332222",
    "status": "cancelled",
    "quota_restored": true
  }
}
```

---

### 4.5 Dashboard Ringkasan Dapur

#### `GET /api/dashboard/summary?tanggal=YYYY-MM-DD`
Rekap jumlah pesanan dan total porsi per menu yang harus disiapkan dapur (hanya menghitung pesanan berstatus `confirmed`). Kalau belum ada transaksi di tanggal itu, kembalikan `0` dan array `[]`.

**Response `200 OK`:**
```json
{
  "success": true,
  "data": {
    "tanggal": "2026-12-05",
    "ringkasan_pesanan": {
      "total_confirmed": 12,
      "total_needs_review": 2,
      "total_porsi_terpesan": 34
    },
    "rekap_dapur_per_menu": [
      {
        "daily_menu_id": "b1a2c3d4-1111-2222-3333-444455556666",
        "nama_menu": "Ayam Penyet Cabe Ijo",
        "total_porsi_dipesan": 5,
        "kuota_awal": 20,
        "sisa_kuota": 15
      }
    ]
  }
}
```

---

## 5. Catatan Edge Case (Dari Data Aktual Kantin Baiiq)

Supaya tidak bingung pas integrasi dengan tim AI & Frontend:
1. **Pesanan nominal rupiah (`"10k"`, `"20k"`, `"10 rb"`)**: AI harus set `"needs_review": true` supaya masuk antrean review dan admin tentukan porsinya dulu sebelum kuota dipotong.
2. **Pesanan bersyarat (`"jika masih ada"`, `"kalau ada"`)**: AI set `"needs_review": true` biar admin cek stok dulu.
3. **Paket bertanda `+`** (contoh: `Nasi + Capcay + Perkedel`): dihitung **1 item tunggal** di `items[]`, bukan dipecah jadi 3 item.
4. **Catatan item vs catatan transaksi**: catatan masakan (misal `"paha"`, `"pedas"`) masuk ke `items[].catatan_item`, sedangkan info antar/bayar (misal `"titip satpam"`, `"alamat mbr f9/33"`) masuk ke `catatan_transaksi`.
5. **Menu di luar katalog pagi (*ad-hoc*)**: tetap bisa disimpan (`daily_menu_id: null` atau bikin entri `daily_menus` baru dengan `is_ad_hoc: true`).
