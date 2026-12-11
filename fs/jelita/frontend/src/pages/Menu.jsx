import { useState } from 'react';
import { api } from '../api';
import { MenuCard } from '../components/cards';
import { AddButton, PageHeader } from '../components/layout';
import { Button, EmptyState, ErrorState, Field, Sheet, Skeleton, useToast } from '../components/ui';
import { todayWIB } from '../lib/format';
import { useAsync } from '../lib/useAsync';

function EditSheet({ menu, onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ nama_menu: menu.nama_menu, kuota_awal: menu.kuota_awal, sisa_kuota: menu.sisa_kuota, harga: menu.harga ?? '' });
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const tooMuch = Number(form.sisa_kuota) > Number(form.kuota_awal); // chk_sisa_kuota_le_awal

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api.updateMenu(menu.id, {
        nama_menu: form.nama_menu.trim(),
        kuota_awal: Number(form.kuota_awal),
        sisa_kuota: Number(form.sisa_kuota),
        harga: form.harga === '' ? null : Number(form.harga),
      });
      toast('Menu diperbarui.');
      onSaved();
    } catch (err) {
      toast(err.message, 'error');
      setBusy(false);
    }
  };

  return (
    <Sheet title="Edit menu" onClose={onClose}>
      <form onSubmit={submit} className="space-y-3">
        <Field label="Nama menu"><input className="input" required value={form.nama_menu} onChange={set('nama_menu')} /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Stok awal"><input className="input" type="number" min="0" required value={form.kuota_awal} onChange={set('kuota_awal')} /></Field>
          <Field label="Sisa stok"><input className="input" type="number" min="0" required value={form.sisa_kuota} onChange={set('sisa_kuota')} /></Field>
        </div>
        {tooMuch && <p className="text-sm text-red-700">Sisa stok tidak boleh melebihi stok awal.</p>}
        <Field label="Harga (opsional)"><input className="input" type="number" min="0" value={form.harga} onChange={set('harga')} /></Field>
        <Button type="submit" className="w-full" loading={busy} disabled={tooMuch}>Simpan</Button>
      </form>
    </Sheet>
  );
}

export default function Menu() {
  const toast = useToast();
  const [tanggal, setTanggal] = useState(todayWIB());
  const [editing, setEditing] = useState(null);
  const { data, error, loading, reload } = useAsync(() => api.getMenus(tanggal), [tanggal]);

  const remove = async (menu) => {
    if (!window.confirm(`Hapus "${menu.nama_menu}"? Pesanan yang sudah ada tetap tersimpan, tapi tidak terhubung lagi ke menu ini.`)) return;
    try {
      await api.deleteMenu(menu.id);
      toast('Menu dihapus.');
      reload();
    } catch (err) {
      toast(err.message, 'error');
    }
  };

  return (
    <>
      <PageHeader title="Katalog Menu" back action={<AddButton date={tanggal} />} />
      <main className="space-y-3 p-4">
        <input aria-label="Tanggal" type="date" className="input" value={tanggal} onChange={(e) => e.target.value && setTanggal(e.target.value)} />
        {loading && <Skeleton />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {data?.menus.length === 0 && <EmptyState title="Belum ada menu di tanggal ini">Tekan "+ Tambah" untuk menambahkan.</EmptyState>}
        {data?.menus.map((m) => (
          <MenuCard key={m.id} menu={m}>
            <div className="mt-3 flex gap-2">
              <Button variant="secondary" className="flex-1" onClick={() => setEditing(m)}>Edit</Button>
              <Button variant="danger" className="flex-1" onClick={() => remove(m)}>Hapus</Button>
            </div>
          </MenuCard>
        ))}
      </main>
      {editing && <EditSheet menu={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </>
  );
}
