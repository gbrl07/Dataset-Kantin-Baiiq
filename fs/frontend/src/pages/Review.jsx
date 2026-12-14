import { useState } from 'react';
import { ChevronDown, Minus, Plus, TriangleAlert, X } from 'lucide-react';
import { Navigate, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Button, Card, ErrorState, Field, Modal, PlusCircle, Select, Skeleton, useConfirm, useToast } from '../components/ui';
import { labelAlasan, rupiah, tanggalPanjang, totalHarga } from '../lib/format';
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
  const confirm = useConfirm();
  const [init] = useState(() => initialForm(order, draft, menus));
  const [form, setForm] = useState(init);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const [saved, setSaved] = useState(null);
  const [asking, setAsking] = useState(false);
  const [noteOpen, setNoteOpen] = useState({});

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

  const validate = () => {
    if (!form.nama.trim()) return new Error('Nama pemesan wajib diisi.');
    if (!form.items.length || priced.some((i) => !i.nama_menu.trim() || i.jumlah_porsi < 1)) return new Error('Setiap item butuh nama menu dan jumlah minimal 1.');
    return null;
  };

  // pesanan baru: tanya dulu mau disimpan sebagai apa
  const askSave = () => {
    const invalid = validate();
    setError(invalid);
    if (!invalid) setAsking(true);
  };

  const submit = async (status) => {
    const invalid = validate();
    if (invalid) return setError(invalid);
    setAsking(false);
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
    const ok = await confirm({ title: 'Batalkan pesanan ini?', message: 'Pesanan akan dipindahkan ke daftar dibatalkan.', yes: 'Ya, batalkan', no: 'Tidak', danger: true });
    if (!ok) return;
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
      <PageHeader title="Review Pesanan" back />
      <main className="space-y-4 p-4">
        {needsReview && <div role="alert" className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm font-medium text-amber-900"><TriangleAlert aria-hidden="true" className="mr-1.5 inline size-4 align-text-bottom" />{labelAlasan(alasan)}</div>}
        {init.merged > 0 && <p className="text-sm text-amber-800">{init.merged} baris dengan menu yang sama sudah digabung.</p>}
        <details className="group" open>
          <summary className="flex cursor-pointer list-none items-center gap-2 text-sm font-semibold">Chat Asli <ChevronDown aria-hidden="true" className="size-4 text-brand transition group-open:rotate-180" /></summary>
          <p className="mt-1 whitespace-pre-wrap rounded-xl border border-line px-3 py-2 text-sm">{rawText}</p>
        </details>

        <Field label="Nama Pemesan"><input className="input" placeholder="Tulis nama pemesan di sini" value={form.nama} onChange={set('nama')} /></Field>
        {init.pengirim && <Field label="Nama Staf (titipan)"><input className="input" value={form.pengirim} onChange={set('pengirim')} /></Field>}
        <Field label="Tanggal Pesanan"><input className="input" readOnly value={tanggalPanjang(tanggal.slice(0, 10))} /></Field>

        <div className="space-y-3">
          <p className="text-sm font-semibold">Pesanan</p>
          {form.items.map((row, n) => {
            const menu = menus.find((m) => m.id === row.daily_menu_id);
            const qty = Number(row.jumlah_porsi) || 0;
            const over = menu && qty > menu.sisa_kuota;
            const showNote = noteOpen[row.key] ?? Boolean(row.catatan_item);
            return (
              <Card key={row.key} className={`space-y-2 !p-3 ${over ? '!border-danger' : ''}`}>
                <div className="flex items-center gap-2">
                  <Select
                    label={`Menu item ${n + 1}`}
                    className="flex-1"
                    buttonClass="min-h-10 w-full rounded-lg bg-white font-semibold"
                    value={row.daily_menu_id ?? ''}
                    onChange={(v) => pickMenu(row, v)}
                    options={[{ value: '', label: 'Di luar menu hari ini' }, ...menus.map((m) => ({ value: m.id, label: `${m.nama_menu} (sisa ${m.sisa_kuota})` }))]}
                  />
                  <button type="button" aria-label="Hapus item" className="flex size-9 shrink-0 items-center justify-center" onClick={() => setItems((items) => items.filter((i) => i.key !== row.key))}><X aria-hidden="true" className="size-4" /></button>
                </div>
                {!row.daily_menu_id && <input aria-label="Nama menu di luar katalog" className="input" placeholder="Nama menu: masukkan di sini" value={row.nama_menu} onChange={(e) => patch(row.key, { nama_menu: e.target.value })} />}
                <div className="flex items-center gap-2 text-sm">
                  <span>Jumlah pesanan:</span>
                  <span className="flex items-center rounded-lg bg-sky">
                    <button type="button" aria-label="Kurangi" className="flex size-9 items-center justify-center" onClick={() => patch(row.key, { jumlah_porsi: Math.max(1, qty - 1) })}><Minus aria-hidden="true" className="size-4" /></button>
                    <input aria-label="Jumlah porsi" type="number" min="1" className="w-10 bg-transparent text-center font-semibold outline-none [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none" value={row.jumlah_porsi} onChange={(e) => patch(row.key, { jumlah_porsi: e.target.value })} />
                    <button type="button" aria-label="Tambah" className="flex size-9 items-center justify-center" onClick={() => patch(row.key, { jumlah_porsi: qty + 1 })}><Plus aria-hidden="true" className="size-4" /></button>
                  </span>
                  <span className="ml-auto whitespace-nowrap">{rupiah(menu?.harga == null ? null : menu.harga * qty)}</span>
                </div>
                <label className="flex min-h-8 items-center gap-2 text-sm">
                  <input type="checkbox" className="size-4 accent-brand" checked={showNote} onChange={(e) => { setNoteOpen((o) => ({ ...o, [row.key]: e.target.checked })); if (!e.target.checked) patch(row.key, { catatan_item: '' }); }} />
                  Catatan (misal sambal dipisah)
                </label>
                {showNote && <input aria-label="Catatan item" className="input" placeholder="Ketik catatan…" value={row.catatan_item ?? ''} onChange={(e) => patch(row.key, { catatan_item: e.target.value })} />}
                {over && <p className="text-sm text-danger">Melebihi sisa stok ({menu.sisa_kuota}).</p>}
              </Card>
            );
          })}
          <Button variant="soft" className="w-full" onClick={() => setItems((items) => [...items, toRow({ nama_menu: '' }, menus)])}>Tambah Pesanan <PlusCircle /></Button>
        </div>

        <Field label="Catatan Pengantaran"><input className="input" value={form.catatan} onChange={set('catatan')} placeholder="Ketik di sini…" /></Field>
        <p className="flex justify-between font-bold"><span>Total</span><span>{rupiah(totalHarga(priced))}</span></p>

        {error && <ErrorState error={error} />}
        <div className="flex gap-4 pt-2">
          <Button variant={order ? 'danger' : 'secondary'} className="flex-1" onClick={cancel}>{order ? 'Batalkan pesanan' : 'Batalkan'}</Button>
          <Button className="flex-1" loading={busy !== null} onClick={order ? () => submit('confirmed') : askSave}>{order ? 'Konfirmasi' : 'Simpan'}</Button>
        </div>
      </main>

      {asking && (
        <Modal title="Apakah yakin ingin menyimpan pesanan?" onClose={() => setAsking(false)}>
          <div className="flex gap-3">
            <Button variant="secondary" className="flex-1 !px-2 text-sm" onClick={() => submit('needs_review')}>Simpan untuk Dicek</Button>
            <Button className="flex-1 !px-2 text-sm" onClick={() => submit('confirmed')}>Simpan Pesanan</Button>
          </div>
        </Modal>
      )}

      {saved && (
        <Modal title="Pesanan berhasil disimpan" onClose={() => navigate('/pesanan', { replace: true })}>
          <p className="mb-4 text-center text-sm text-muted">{saved.status === 'confirmed' ? 'Stok sudah dikurangi.' : 'Masuk antrean cek. Stok belum dikurangi.'}</p>
          <div className="flex gap-3">
            <Button variant="secondary" className="flex-1" onClick={() => navigate(saved.status === 'confirmed' ? `/pesanan/${saved.id}` : '/pesanan?tab=cek', { replace: true })}>Lihat</Button>
            <Button className="flex-1" onClick={() => navigate('/pesanan', { replace: true })}>Tambah lagi</Button>
          </div>
        </Modal>
      )}
    </>
  );
}
