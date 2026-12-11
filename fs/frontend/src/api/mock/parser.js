// Tiruan sederhana AI Order Parser (bentuk respons mengikuti ae/production/src/schema.py).
const words = (s) => s.toLowerCase().replace(/[^a-z0-9\s]/g, ' ').split(/\s+/).filter(Boolean);
const ABBR = { grg: 'goreng', cb: 'cabe', telor: 'telur', ayem: 'ayam' };

const bestMenu = (text, menus) => {
  const w = words(text).map((x) => ABBR[x] ?? x);
  let best = null;
  let score = 0;
  for (const m of menus) {
    const mw = words(m);
    const s = mw.filter((x) => w.includes(x)).length / mw.length;
    if (s > score) [best, score] = [m, s];
  }
  return score >= 0.6 ? best : null;
};

export function mockParse(text, pengirim, menus) {
  const items = [];
  let nama = null;
  let catatan = null;
  let alasan = null;
  for (const raw of text.split('\n')) {
    let line = raw.trim();
    if (!line) continue;
    const header = line.match(/^\*(.+?)(?:\s*-\s*(.+?))?\*$/);
    if (header) {
      nama = header[1].trim();
      if (header[2]) catatan = `alamat ${header[2].trim()}`;
      continue;
    }
    if (/titip|antar|satpam|grab|transfer|alamat/i.test(line)) {
      catatan = [catatan, line].filter(Boolean).join(', ');
      continue;
    }
    if (/kalau (masih )?ada|jika (masih )?ada/i.test(line)) alasan = 'pesanan_bersyarat';
    const nominal = line.match(/\b\d+\s*(k|rb|ribu)\b/i);
    if (nominal) {
      alasan = 'nominal_rupiah';
      line = line.replace(nominal[0], ' ');
    }
    const qty = line.match(/(?:^|\s|:)(\d{1,2})(?=\s|$|\()/);
    const menu = bestMenu(line, menus);
    if (!menu && !qty && !nominal) continue;
    const note = line.match(/\((.+?)\)|\b(paha|dada|tidak pedas|pedas|kuah dipisah)\b/i);
    const name = menu ?? line.replace(/[:\d]+|\b(porsi|bu|mau|ya)\b|\(.*?\)/gi, ' ').replace(/\s+/g, ' ').trim();
    if (!name) continue;
    items.push({ nama_menu: name, jumlah_porsi: qty ? Number(qty[1]) : 1, catatan_item: nominal?.[0] ?? note?.[1] ?? note?.[2] ?? null });
  }
  const isOrder = items.length > 0;
  const metode = /satpam/i.test(catatan ?? '') ? 'Titip Satpam' : /grab|kurir/i.test(catatan ?? '') ? 'Grab/Kurir' : /mbr/i.test(catatan ?? '') ? 'Antar MBR' : null;
  return {
    is_order: isOrder,
    nama_pemesan: isOrder ? (nama ?? pengirim ?? null) : null,
    items,
    catatan_transaksi: isOrder ? catatan : null,
    metode_antar_terdeteksi: isOrder ? metode : null,
    needs_review: isOrder && Boolean(alasan),
    alasan_review: isOrder ? alasan : null,
  };
}
