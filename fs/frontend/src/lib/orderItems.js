/**
 * DB punya uq_order_item_per_menu: satu daily_menu_id hanya boleh sekali per pesanan.
 * Item ad-hoc (daily_menu_id null) boleh lebih dari satu.
 */
export function mergeDuplicateItems(items) {
  const result = [];
  const byMenu = new Map();
  let merged = 0;
  for (const item of items) {
    const key = item.daily_menu_id;
    if (!key || !byMenu.has(key)) {
      const copy = { ...item };
      result.push(copy);
      if (key) byMenu.set(key, copy);
      continue;
    }
    const target = byMenu.get(key);
    target.jumlah_porsi += item.jumlah_porsi;
    const notes = [target.catatan_item, item.catatan_item].filter(Boolean);
    target.catatan_item = notes.length ? notes.join('; ') : null;
    merged += 1;
  }
  return { items: result, merged };
}

/** Cocokkan nama dari AI dengan menu hari itu (tanpa beda huruf besar). */
export const matchMenu = (nama, menus) =>
  menus.find((m) => m.nama_menu.toLowerCase() === String(nama).trim().toLowerCase()) ?? null;
