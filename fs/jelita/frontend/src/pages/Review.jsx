import { useState } from 'react';
import { Navigate, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Button, Card, ErrorState, Field, Sheet, Skeleton, useToast } from '../components/ui';
import { labelAlasan, METODE_ANTAR, rupiah, totalHarga } from '../lib/format';
import { matchMenu, mergeDuplicateItems } from '../lib/orderItems';
import { useAsync } from '../lib/useAsync';

/** Satu form untuk dua alur: pesanan baru (hasil AI) dan antrean "Perlu Dicek" (dari database). */
export default function Review() {
  const { id } = useParams();
  const { state } = useLocation();
  const { data, error, loading, reload } = useAsync(async () => {
    const order = id ? await api.getOrder(id) : null;
    const tanggal = order?.tanggal_pesan ?? state?.tanggal;
    const menus = tanggal ? (await api.getMenus(tanggal)).menus : [];
    return { order, menus, tanggal };
  }, [id]);

  if (!id && !state) return <Navigate to="/pesanan" replace />;
  if (loading) return <div className="p-4"><Skeleton /></div>;
  if (error) return <div className="p-4"><ErrorState error={error} onRetry={reload} /></div>;
  if (id && data.order.status !== 'needs_review') return <Navigate to={`/pesanan/${id}`} replace />;
  return <OrderForm {...data} draft={state} />;
}

let rowId = 0;
const toRow = (item, menus) => {
  const menu = menus.find((m) => m.id === item.daily_menu_id) ?? matchMenu(item.nama_menu, menus);
  return { key: (rowId += 1), daily_menu_id: menu?.id ?? null, nama_menu: menu?.nama_menu ?? item.nama_menu ?? '', jumlah_porsi: item.jumlah_porsi ?? 1, catatan_item: item.catatan_item ?? '' };
};

function initialForm(order, draft, menus) {
  const parsed = draft?.parsed;
  const source = order ?? parsed;
  const raw = source?.items?.length ? source.items : [{}];
  const { items, merged } = mergeDuplicateItems(raw.map((i) => toRow(i, menus)));
  return {
    merged,
    items,
    nama: order?.nama_pemesan_aktual ?? parsed?.nama_pemesan ?? '',
    pengirim: order?.pengirim_akun ?? draft?.pengirim_akun ?? '',
    catatan: source?.catatan_transaksi ?? '',
    metode: order?.metode_antar ?? parsed?.metode_antar_terdeteksi ?? '',
  };
}

function OrderForm({ order, menus, tanggal, draft }) {
  const navigate = useNavigate();
  const toast = useToast();
  const [init] = useState(() => initialForm(order, draft, menus));
  const [form, setForm] = useState(init);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(null);

  const needsReview = order ? true : Boolean(draft.parsed?.needs_review);
  const alasan = order?.alasan_review ?? draft?.parsed?.alasan_review;
  const rawText = order?.raw_text_wa ?? draft.raw_text_wa;

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const setItems = (fn) => setForm((f) => ({ ...f, items: fn(f.items) }));
  const patch = (key, changes) => setItems((items) => items.map((i) => (i.key === key ? { ...i, ...changes } : i)));
  const priced = form.items.map((i) => ({ ...i, harga_satuan: menus.find((m) => m.id === i.daily_menu_id)?.harga ?? null, jumlah_porsi: Number(i.jumlah_porsi) || 0 }));

  const pickMenu = (row, menuId) => {
    const menu = menus.find((m) => m.id === menuId);
    const next = form.items.map((i) => (i.key === row.key ? { ...i, daily_menu_id: menu?.id ?? null, nama_menu: menu?.nama_menu ?? i.nama_menu } : i));
    const { items, merged } = mergeDuplicateItems(next.map((i) => ({ ...i, jumlah_porsi: Number(i.jumlah_porsi) || 0 })));
    if (merged) toast('Menu yang sama digabung jadi satu baris.');
    setForm({ ...form, items });
  };

  const submit = async (status) => {
    if (!form.nama.trim()) return setError(new Error('Nama pemesan wajib diisi.'));
    if (!form.items.length || priced.some((i) => !i.nama_menu.trim() || i.jumlah_porsi < 1)) return setError(new Error('Setiap item butuh nama menu dan jumlah minimal 1.'));
    setBusy(status);
    setError(null);
    const body = {
      tanggal_pesan: tanggal,
      pengirim_akun: form.pengirim || null,
      nama_pemesan_aktual: form.nama.trim(),
      raw_text_wa: rawText,
      catatan_transaksi: form.catatan || null,
      metode_antar: form.metode || null,
      status,
      needs_review: status === 'needs_review',
      alasan_review: status === 'needs_review' ? (alasan ?? null) : null,
      items: priced.map((i) => ({ daily_menu_id: i.daily_menu_id, nama_menu: i.nama_menu.trim(), jumlah_porsi: i.jumlah_porsi, catatan_item: i.catatan_item || null })),
    };
    try {
      const result = order ? await api.confirmOrder(order.id, body) : await api.createOrder(body);
      setSaved({ id: result.id, status });
    } catch (err) {
      setError(err);
      setBusy(null);
    }
  };

  const cancel = async () => {
    if (!order) return navigate('/pesanan');
    if (!window.confirm('Batalkan pesanan ini?')) return;
    try {
      await api.cancelOrder(order.id);
      toast('Pesanan dibatalkan.');
      navigate('/pesanan?tab=cek', { replace: true });
    } catch (err) {
      toast(err.message, 'error');
    }
  };

  return (
    <>
      <PageHeader title="Cek Pesanan" back />
      <main className="space-y-4 p-4">
        {needsReview && <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-medium text-amber-900">⚠ {labelAlasan(alasan)}</div>}
        {init.merged > 0 && <p className="text-sm text-amber-800">{init.merged} baris dengan menu yang sama sudah digabung.</p>}
        <details className="rounded-xl bg-stone-100 p-3 text-sm" open={needsReview}>
          <summary className="cursor-pointer font-semibold">Chat asli</summary>
          <p className="mt-2 whitespace-pre-wrap">{rawText}</p>
        </details>

        <Field label="Nama pemesan"><input className="input" value={form.nama} onChange={set('nama')} /></Field>
        <Field label="Dikirim oleh (akun WA)"><input className="input" value={form.pengirim} onChange={set('pengirim')} /></Field>

        {form.items.map((row, n) => {
          const menu = menus.find((m) => m.id === row.daily_menu_id);
          const over = menu && Number(row.jumlah_porsi) > menu.sisa_kuota;
          return (
            <Card key={row.key} className={`space-y-2 !p-3 ${over ? '!border-red-400' : ''}`}>
              <div className="flex items-center gap-2">
                <select aria-label={`Menu item ${n + 1}`} className="input" value={row.daily_menu_id ?? ''} onChange={(e) => pickMenu(row, e.target.value)}>
                  <option value="">Ad-hoc (di luar menu hari ini)</option>
                  {menus.map((m) => <option key={m.id} value={m.id}>{m.nama_menu} (sisa {m.sisa_kuota})</option>)}
                </select>
                <button type="button" aria-label="Hapus item" className="size-10 text-2xl text-red-700" onClick={() => setItems((items) => items.filter((i) => i.key !== row.key))}>×</button>
              </div>
              {!row.daily_menu_id && <input aria-label="Nama menu ad-hoc" className="input !border-amber-500" placeholder="Nama menu" value={row.nama_menu} onChange={(e) => patch(row.key, { nama_menu: e.target.value })} />}
              <div className="flex items-center gap-2">
                <button type="button" aria-label="Kurangi" className="size-11 rounded-lg bg-stone-200 text-xl" onClick={() => patch(row.key, { jumlah_porsi: Math.max(1, Number(row.jumlah_porsi) - 1) })}>−</button>
                <input aria-label="Jumlah porsi" type="number" min="1" className="input !w-20 text-center" value={row.jumlah_porsi} onChange={(e) => patch(row.key, { jumlah_porsi: e.target.value })} />
                <button type="button" aria-label="Tambah" className="size-11 rounded-lg bg-stone-200 text-xl" onClick={() => patch(row.key, { jumlah_porsi: Number(row.jumlah_porsi) + 1 })}>+</button>
                <span className="ml-auto text-sm text-stone-500">{rupiah(menu?.harga)}</span>
              </div>
              <input aria-label="Catatan item" className="input" placeholder="Catatan (paha, tidak pedas…)" value={row.catatan_item ?? ''} onChange={(e) => patch(row.key, { catatan_item: e.target.value })} />
              {over && <p className="text-sm text-red-700">Melebihi sisa stok ({menu.sisa_kuota}).</p>}
            </Card>
          );
        })}
        <Button variant="secondary" className="w-full" onClick={() => setItems((items) => [...items, toRow({ nama_menu: '' }, menus)])}>+ Tambah item</Button>

        <Field label="Catatan pengantaran"><input className="input" value={form.catatan} onChange={set('catatan')} placeholder="Alamat, titip satpam…" /></Field>
        <Field label="Metode antar">
          <input className="input" list="metode" value={form.metode} onChange={set('metode')} />
          <datalist id="metode">{METODE_ANTAR.map((m) => <option key={m} value={m} />)}</datalist>
        </Field>
        <p className="flex justify-between text-lg font-bold"><span>Total</span><span>{rupiah(totalHarga(priced))}</span></p>

        {error && <ErrorState error={error} />}
        {order || !needsReview ? (
          <Button className="w-full" loading={busy === 'confirmed'} onClick={() => submit('confirmed')}>{order ? 'Konfirmasi' : 'Simpan & Konfirmasi'}</Button>
        ) : (
          <Button className="w-full" loading={busy === 'needs_review'} onClick={() => submit('needs_review')}>Simpan ke Antrean Cek</Button>
        )}
        {!order && !needsReview && <Button variant="ghost" className="w-full" onClick={() => submit('needs_review')}>Simpan dulu, cek nanti</Button>}
        {!order && needsReview && <Button variant="ghost" className="w-full" onClick={() => submit('confirmed')}>Sudah saya cek, langsung konfirmasi</Button>}
        <Button variant={order ? 'danger' : 'secondary'} className="w-full" onClick={cancel}>{order ? 'Batalkan pesanan' : 'Batal'}</Button>
      </main>

      {saved && (
        <Sheet title="Pesanan berhasil disimpan" onClose={() => navigate('/pesanan', { replace: true })}>
          <p className="mb-4 text-stone-600">{saved.status === 'confirmed' ? 'Stok sudah dikurangi.' : 'Masuk antrean cek. Stok belum dikurangi.'}</p>
          <div className="flex gap-2">
            <Button variant="secondary" className="flex-1" onClick={() => navigate(saved.status === 'confirmed' ? `/pesanan/${saved.id}` : '/pesanan?tab=cek', { replace: true })}>Lihat</Button>
            <Button className="flex-1" onClick={() => navigate('/pesanan', { replace: true })}>Tambah lagi</Button>
          </div>
        </Sheet>
      )}
    </>
  );
}
