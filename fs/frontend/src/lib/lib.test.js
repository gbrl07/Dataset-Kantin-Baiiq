import test from 'node:test';
import assert from 'node:assert/strict';
import { parseMenuText } from './menuText.js';
import { mergeDuplicateItems } from './orderItems.js';

test('broadcast asli: nomor, harga k, stok dalam kurung, grup jus', () => {
  const rows = parseMenuText(
    "Menu Kantin Baiiq\nJum'at 23,10.26\n1.Ayam garang asem 13k\n2.Ayam grg  serundeng 13k\n5.Opor telor 10k (2)\nAneka jus 10k\nJus mangga\nJus naga",
  );
  assert.deepEqual(rows.map((r) => [r.nama_menu, r.harga, r.kuota_awal]), [
    ['Ayam garang asem', 13000, null],
    ['Ayam grg serundeng', 13000, null],
    ['Opor telor', 10000, 2],
    ['Jus mangga', 10000, null],
    ['Jus naga', 10000, null],
  ]);
});

test('stok di baris berikutnya dan format "nama - stok - harga"', () => {
  const rows = parseMenuText('Assalamualaikum\nNasi bakar teri 15k\n(Cuma ada 15 pcs)\n(Beras basmati)\nTempe orek - 20 - 5000');
  assert.deepEqual(rows, [
    { nama_menu: 'Nasi bakar teri', kuota_awal: 15, harga: 15000 },
    { nama_menu: 'Tempe orek', kuota_awal: 20, harga: 5000 },
  ]);
});

test('menu duplikat digabung, ad-hoc tetap terpisah', () => {
  const { items, merged } = mergeDuplicateItems([
    { daily_menu_id: 'a', nama_menu: 'Ayam', jumlah_porsi: 2, catatan_item: 'paha' },
    { daily_menu_id: 'a', nama_menu: 'Ayam', jumlah_porsi: 1, catatan_item: 'pedas' },
    { daily_menu_id: null, nama_menu: 'X', jumlah_porsi: 1, catatan_item: null },
    { daily_menu_id: null, nama_menu: 'X', jumlah_porsi: 1, catatan_item: null },
  ]);
  assert.equal(merged, 1);
  assert.equal(items.length, 3);
  assert.deepEqual(items[0], { daily_menu_id: 'a', nama_menu: 'Ayam', jumlah_porsi: 3, catatan_item: 'paha; pedas' });
});
