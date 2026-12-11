import { shiftDate, todayWIB } from '../../lib/format.js';

const MENU = [
  ['Ayam Penyet Cabe Ijo', 20, 13000],
  ['Opor Ayam', 15, 13000],
  ['Kembung Balado', 10, 12000],
  ['Sop Kimlo', 12, 10000],
  ['Martabak Telur', 30, 3000],
  ['Perkedel Kentang', 25, 3000],
];
const NAMA = ['Bu Lita', 'Melina', 'Pelanggan_3', 'Pelanggan_11', 'Bu Ade', 'Pelanggan_20'];

export function seed() {
  const today = todayWIB();
  let n = 0;
  const id = (p) => `${p}-${(n += 1)}`;
  const menus = MENU.map(([nama_menu, kuota, harga]) => ({
    id: id('menu'), tanggal: today, nama_menu, kuota_awal: kuota, sisa_kuota: kuota, harga, is_ad_hoc: false,
  }));
  const orders = [];
  const add = (tanggal, nama, picks, extra = {}) => {
    const items = picks.map(([mi, qty, catatan = null]) => {
      const m = menus[mi];
      if (tanggal === today && (extra.status ?? 'confirmed') === 'confirmed') m.sisa_kuota -= qty;
      return { id: id('item'), daily_menu_id: tanggal === today ? m.id : null, nama_menu: m.nama_menu, jumlah_porsi: qty, catatan_item: catatan, harga_satuan: m.harga };
    });
    orders.push({
      id: id('order'), tanggal_pesan: tanggal, pengirim_akun: nama, nama_pemesan_aktual: nama,
      raw_text_wa: items.map((i) => `${i.nama_menu} ${i.jumlah_porsi}`).join('\n'),
      catatan_transaksi: null, metode_antar: null, status: 'confirmed', alasan_review: null, status_dapur: 'selesai',
      created_at: `${tanggal}T01:30:00.000Z`, items, ...extra,
    });
  };
  // riwayat contoh untuk grafik analitik
  for (let d = 34; d >= 1; d -= 1) {
    for (let k = 0; k < 2 + (d % 3); k += 1) {
      add(shiftDate(today, -d), NAMA[(d + k) % NAMA.length], [[(d + k) % 6, 1 + ((d * 3 + k) % 4)], [(d + k + 2) % 6, 2]]);
    }
  }
  add(today, 'Melina', [[0, 2, 'paha'], [3, 1]], { pengirim_akun: 'Pelanggan_5', metode_antar: 'Antar MBR', catatan_transaksi: 'alamat mbr f9/33', status_dapur: 'diproses' });
  add(today, 'Bu Lita', [[4, 5], [5, 3]], { metode_antar: 'Titip Satpam', status_dapur: 'diproses' });
  add(today, 'Pelanggan_3', [[1, 1, '20k']], { status: 'needs_review', alasan_review: 'nominal_rupiah', status_dapur: 'diproses', raw_text_wa: 'Opor ayam 20k ya bu' });
  return {
    users: [{ nama: 'Admin Kantin', email: 'admin@kantin.test', password: 'kantin123' }],
    operational: {},
    menus,
    orders,
    seq: n,
  };
}
