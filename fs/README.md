# Direktori Full-Stack Web (`fs/`) — Sistem Manajemen Pesanan Kantin Baiiq MBR

> **Navigasi**: Roadmap Tim FS: [`ROADMAP_FS.md`](ROADMAP_FS.md) · Roadmap Lintas Tim: [`../ROADMAP.md`](../ROADMAP.md)

Folder ini disediakan sebagai ruang kerja tim **Full-Stack Web (Samuel & Jelita)** untuk pengembangan backend Express, basis data, dan antarmuka web/dasbor admin. Rincian fitur MVP dan referensi payload API lengkap juga tersedia pada [`fs/ROADMAP_FS.md`](ROADMAP_FS.md).

## Integrasi dengan AI Order Parser (`ae/production/`)

Layanan AI Order Parser dijalankan sebagai *microservice* terpisah berbasis **FastAPI** di direktori [`ae/production/`](../ae/production/).

### Menjalankan Server AI Lokal
```bash
cd ae/production
# Aktifkan virtual environment yang sudah terpasang dependensi
../../.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

### Kontrak Endpoint API

1. **`GET /health`** — Cek kesiapan layanan & model aktif:
   ```json
   {
     "status": "ok",
     "model_type": "indobert_two_stage",
     "version": "v1.0.0"
   }
   ```

2. **`POST /api/v1/parse-order`** — Parse satu pesan WhatsApp:
   - **Request Body**:
     ```json
     {
       "pesan": "Bu mau\nSemur telor 2 porsi\nPerkedel kentang 3\nDi titip pak satpam ya",
       "pengirim": "Pelanggan_11",
       "daily_active_menu": ["Semur Telur", "Perkedel Kentang"],
       "context_messages": []
     }
     ```
   - **Response Body**:
     ```json
     {
       "is_order": true,
       "nama_pemesan": "Pelanggan_11",
       "items": [
         {"nama_menu": "Semur Telur", "jumlah_porsi": 2, "catatan_item": null},
         {"nama_menu": "Perkedel Kentang", "jumlah_porsi": 3, "catatan_item": null}
       ],
       "catatan_transaksi": "di titip pak satpam ya",
       "metode_antar_terdeteksi": "Titip Satpam",
       "needs_review": false,
       "alasan_review": null
     }
     ```

3. **`POST /api/v1/parse-batch`** — Parse banyak pesan sekaligus (maks. 200 item dalam `{"requests": [...]}`).

> [!NOTE]
> Jika `needs_review` bernilai `true` (misalnya `nominal_rupiah`, `pesanan_bersyarat`, `butuh_konteks_bubble`, `item_kosong_perlu_cek`, atau `low_confidence`), tampilkan transaksi pada antrean verifikasi manual di dasbor admin menggunakan keterangan dari `alasan_review`.
