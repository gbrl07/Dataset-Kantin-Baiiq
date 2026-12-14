import { useState } from 'react';
import { Pencil, Trash2 } from 'lucide-react';
import { api } from '../api';
import { MenuTable } from '../components/cards';
import { AddButton, PageHeader } from '../components/layout';
import { Button, DateInput, EmptyState, ErrorState, Field, Modal, Skeleton, useConfirm, useToast } from '../components/ui';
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
    <Modal title="Edit Menu" onClose={onClose}>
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
    </Modal>
  );
}

export default function Menu() {
  const toast = useToast();
  const [tanggal, setTanggal] = useState(todayWIB());
  const confirm = useConfirm();
  const [editing, setEditing] = useState(null);
  const { data, error, loading, reload } = useAsync(() => api.getMenus(tanggal), [tanggal]);

  const remove = async (menu) => {
    const ok = await confirm({ title: `Hapus ${menu.nama_menu}?`, message: 'Menu akan hilang dari katalog tanggal ini. Menu yang sudah dipesan tidak bisa dihapus.', yes: 'Ya, hapus', danger: true });
    if (!ok) return;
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
      <PageHeader title="Katalog Menu" back />
      <main className="space-y-3 p-4">
        <div className="flex items-center gap-3">
          <DateInput className="flex-1" aria-label="Tanggal" value={tanggal} onChange={(e) => e.target.value && setTanggal(e.target.value)} />
          <AddButton date={tanggal} />
        </div>
        {loading && <Skeleton />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {data?.menus.length === 0 && <EmptyState title="Belum ada menu di tanggal ini">Tekan tombol tambah di kanan atas.</EmptyState>}
        {data?.menus.length > 0 && (
          <MenuTable
            menus={data.menus}
            actions={(m) => (
              <span className="flex justify-end">
                <button type="button" aria-label={`Edit ${m.nama_menu}`} title="Edit" className="flex size-8 items-center justify-center rounded-lg text-brand hover:bg-lilac" onClick={() => setEditing(m)}><Pencil aria-hidden="true" className="size-4" /></button>
                <button type="button" aria-label={`Hapus ${m.nama_menu}`} title="Hapus" className="flex size-8 items-center justify-center rounded-lg text-danger hover:bg-red-50" onClick={() => remove(m)}><Trash2 aria-hidden="true" className="size-4" /></button>
              </span>
            )}
          />
        )}
      </main>
      {editing && <EditSheet menu={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </>
  );
}
