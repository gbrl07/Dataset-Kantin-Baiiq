import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import kpi from '../../../../ds/aris/kpi_referensi_fs.json';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Button, Card, ErrorState, Field, useToast } from '../components/ui';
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
  const totalStok = rows.reduce((s, r) => s + (Number(r.kuota_awal) || 0), 0);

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
      <PageHeader title="Menu Hari Ini ☀" back />
      <main className="space-y-4 p-4">
        <Field label="Tanggal" hint={estimasi && `Referensi historis: hari ${namaHari(tanggal)} rata-rata ±${Math.round(estimasi.estimasi_total_porsi_dasar)} porsi`}>
          <input type="date" className="input" value={tanggal} onChange={(e) => e.target.value && setTanggal(e.target.value)} />
        </Field>
        <form onSubmit={save} className="space-y-3">
            <p className="text-sm text-stone-600">{rows.length} menu · total stok {totalStok}</p>
            {rows.map((r, i) => (
              <Card key={r.key} className="space-y-2 !p-3">
                <div className="flex items-center gap-2">
                  <span className="w-5 text-sm font-bold">{i + 1}.</span>
                  <input aria-label="Nama menu" className="input" required placeholder="Nama menu" value={r.nama_menu} onChange={(e) => update(r.key, 'nama_menu', e.target.value)} />
                  <button type="button" aria-label="Hapus baris" className="size-10 text-2xl text-red-700" onClick={() => setRows((rs) => rs.filter((x) => x.key !== r.key))}>×</button>
                </div>
                <div className="grid grid-cols-2 gap-2 pl-7">
                  <input aria-label="Stok" className={`input ${r.kuota_awal === '' ? '!border-amber-500' : ''}`} type="number" min="0" required placeholder="Stok" value={r.kuota_awal} onChange={(e) => update(r.key, 'kuota_awal', e.target.value)} />
                  <input aria-label="Harga" className="input" type="number" min="0" placeholder="Harga" value={r.harga} onChange={(e) => update(r.key, 'harga', e.target.value)} />
                </div>
              </Card>
            ))}
            <Button variant="secondary" className="w-full" onClick={() => setRows((rs) => [...rs, newRow()])}>+ Tambah menu</Button>
            {error && <ErrorState error={error} />}
            <div className="flex gap-2">
              <Button variant="secondary" className="flex-1" onClick={() => navigate(-1)}>Batal</Button>
              <Button type="submit" className="flex-1" loading={busy} disabled={!rows.length}>Simpan</Button>
            </div>
        </form>
      </main>
    </>
  );
}
