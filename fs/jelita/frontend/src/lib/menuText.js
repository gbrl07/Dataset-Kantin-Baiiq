// Pemecah broadcast menu harian (tanpa AI). Pola dari dataset: "1.Ayam garang asem 13k", "(Cuma ada 15 pcs)".
const PRICE = /(?:rp\.?\s*)?(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?\s*(?:k|rb|ribu)\b|\d{4,})/i;
const STOCK_PAREN = /\(\s*(?:[^()\d]*?)(\d{1,3})\s*(?:pcs|porsi|bungkus|box)?\s*\)/i;
const STOCK_WORD = /\b(?:stok\s*:?\s*(\d{1,3})|(\d{1,3})\s*(?:porsi|pcs|bungkus|box))\b/i;
const SKIP = /^(assalam|wassalam|menu\b|yang\b|silahkan|silakan|selamat|insya|terima|ready\b|(senin|selasa|rabu|kamis|jum'?at|sabtu|minggu)\b)/i;
const NUMBERING = /^\s*(?:\d{1,2}\s*[.)]|[-*•▪✅])\s*/;

const toRupiah = (raw) => {
  const s = raw.toLowerCase().replace(/\s/g, '');
  if (/(k|rb|ribu)$/.test(s)) return Math.round(parseFloat(s.replace(',', '.')) * 1000);
  return Number(s.replace(/[.,]/g, ''));
};

export function parseMenuText(text) {
  const rows = [];
  let groupPrice = null; // mis. "Aneka jus 10k" -> harga untuk baris di bawahnya
  for (const original of text.split('\n')) {
    let line = original.replace(/[‎‏⁠*_]/g, '').trim();
    if (!line) continue;
    const numbered = NUMBERING.test(line);
    line = line.replace(NUMBERING, '').trim();

    let stok = null;
    const sm = line.match(STOCK_PAREN) ?? line.match(STOCK_WORD);
    if (sm) {
      stok = Number(sm[1] ?? sm[2]);
      line = line.replace(sm[0], ' ').trim();
    }
    // baris yang isinya hanya stok menempel ke menu sebelumnya
    if (!line.replace(/[()\s\-:|]/g, '') || /^\(?\s*cuma ada/i.test(line)) {
      if (stok != null && rows.length) rows[rows.length - 1].kuota_awal = stok;
      continue;
    }
    if (line.startsWith('(') || SKIP.test(line)) continue;

    let harga = null;
    const pm = line.match(PRICE);
    if (pm) {
      harga = toRupiah(pm[1]);
      line = line.replace(pm[0], ' ').trim();
    }
    // format "Nama - stok - harga"
    const tail = line.match(/[-|;:,\t]\s*(\d{1,3})\s*[-|;:,\t]?\s*$/);
    if (tail && stok == null) {
      stok = Number(tail[1]);
      line = line.slice(0, tail.index);
    }
    const nama = line.replace(/[-|;:,\t\s]+$/g, '').replace(/\s+/g, ' ').trim();
    if (!nama || nama.length > 80) continue;
    if (/^aneka\b/i.test(nama) && harga != null) {
      groupPrice = harga;
      continue;
    }
    if (harga == null && stok == null && !numbered && groupPrice == null) continue;
    rows.push({ nama_menu: nama, kuota_awal: stok, harga: harga ?? (numbered ? null : groupPrice) });
  }
  return rows;
}
