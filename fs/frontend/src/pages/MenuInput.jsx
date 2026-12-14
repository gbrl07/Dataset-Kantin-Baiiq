import { useState } from 'react';
import { X } from 'lucide-react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import kpi from '../../../../ds/aris/kpi_referensi_fs.json';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Button, DateInput, ErrorState, Field, PlusCircle, useToast } from '../components/ui';
import { namaHari, todayWIB } from '../lib/format';

let rowId = 0;
const newRow = () => ({ key: (rowId += 1), nama_menu: '', kuota_awal: '', harga: '' });

export default function MenuInput() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [tanggal, setTanggal] = useState(params.get('tanggal') ?? todayWIB());
  const [rows, setRows] = useState(() => [newRow()]);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  // estimasi historis dari DS, hanya saran (tidak mengisi otomatis)
  const estimasi = kpi.estimasi_kuota_harian_awal[namaHari(tanggal).replace("Jum'at", 'Jumat')];
  const update = (key, field, value) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, [field]: value } : r)));

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.createMenusBulk({
        tanggal,
        menus: rows.map((r) => ({ nama_menu: r.nama_menu.trim(), kuota_awal: Number(r.kuota_awal), harga: r.harga === '' ? null : Number(r.harga) })),
      });
      toast(`${rows.length} menu tersimpan.`);
      navigate('/menu');
    } catch (err) {
      setError(err); // satu gagal = semua batal
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Buat Menu Harian" back />
      <main className="p-4">
        <Field label="Tanggal" hint={estimasi && `Referensi historis: hari ${namaHari(tanggal)} rata-rata ±${Math.round(estimasi.estimasi_total_porsi_dasar)} porsi`}>
          <DateInput value={tanggal} onChange={(e) => e.target.value && setTanggal(e.target.value)} />
        </Field>
        <form onSubmit={save} className="mt-5 space-y-4">
          {rows.map((r) => (
            <fieldset key={r.key} className="space-y-2">
              <div className="flex items-end gap-1">
                <div className="flex-1">
                  <Field label="Nama Menu"><input className="input" required placeholder="Ketik di sini…" value={r.nama_menu} onChange={(e) => update(r.key, 'nama_menu', e.target.value)} /></Field>
                </div>
                {rows.length > 1 && <button type="button" aria-label="Hapus baris" className="flex size-11 shrink-0 items-center justify-center text-danger" onClick={() => setRows((rs) => rs.filter((x) => x.key !== r.key))}><X aria-hidden="true" className="size-5" /></button>}
              </div>
              <div className="grid grid-cols-2 gap-2">
                <Field label="Stok"><input className="input !text-sm" type="number" min="0" required placeholder="Masukkan angka" value={r.kuota_awal} onChange={(e) => update(r.key, 'kuota_awal', e.target.value)} /></Field>
                <Field label="Harga"><input className="input !text-sm" type="number" min="0" placeholder="Masukkan angka" value={r.harga} onChange={(e) => update(r.key, 'harga', e.target.value)} /></Field>
              </div>
            </fieldset>
          ))}
          <Button variant="soft" className="w-full" onClick={() => setRows((rs) => [...rs, newRow()])}>Tambah Menu <PlusCircle /></Button>
          {error && <ErrorState error={error} />}
          <div className="flex justify-end gap-3">
            <Button variant="secondary" className="min-w-24" onClick={() => navigate(-1)}>Cancel</Button>
            <Button type="submit" className="min-w-24" loading={busy}>Save</Button>
          </div>
        </form>
      </main>
    </>
  );
}
