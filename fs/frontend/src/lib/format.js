// Semua tanggal memakai zona WIB (aturan di init.sql)
export const todayWIB = () =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Jakarta' }).format(new Date());

export const shiftDate = (ymd, days) => {
  const d = new Date(`${ymd}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
};

const fmt = (ymd, opts) =>
  new Intl.DateTimeFormat('id-ID', { timeZone: 'UTC', ...opts }).format(new Date(`${ymd}T00:00:00Z`));
export const tanggalPanjang = (ymd) => fmt(ymd, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
export const namaHari = (ymd) => fmt(ymd, { weekday: 'long' });

export const rupiah = (n) => (n == null ? '-' : `Rp ${Number(n).toLocaleString('id-ID')}`);

/** Total hanya dari item yang punya harga; null kalau tidak ada satu pun. */
export const totalHarga = (items) => {
  const priced = items.filter((i) => i.harga_satuan != null);
  return priced.length ? priced.reduce((s, i) => s + i.harga_satuan * i.jumlah_porsi, 0) : null;
};

export const ringkasanItem = (items) => items.map((i) => `${i.nama_menu} ×${i.jumlah_porsi}`).join(', ');

// 5 alasan dari AE (ae/production)
export const ALASAN_REVIEW = {
  nominal_rupiah: 'Pakai nominal rupiah, tentukan jumlah porsinya',
  pesanan_bersyarat: 'Pesanan bersyarat ("kalau ada"), cek stok dulu',
  butuh_konteks_bubble: 'Butuh pesan sebelumnya untuk dipahami',
  item_kosong_perlu_cek: 'Item tidak terbaca, cek teks aslinya',
  low_confidence: 'AI kurang yakin, mohon dicek',
};
// AE bisa mengirim beberapa alasan sekaligus, dipisah koma
export const labelAlasan = (a) =>
  !a ? 'Perlu dicek manual' : String(a).split(',').map((s) => ALASAN_REVIEW[s.trim()] ?? s.trim()).join(' · ');

export const STATUS_OPERASIONAL = {
  BUKA_REGULER: 'Buka',
  MODE_RAMADAN_PO: 'Ramadan (PO)',
  PO_KHUSUS: 'PO Khusus',
  LIBUR: 'Libur',
};

export const METODE_ANTAR = ['Ambil Sendiri', 'Titip Satpam', 'Antar MBR', 'Grab/Kurir'];
