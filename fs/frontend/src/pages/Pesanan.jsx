import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api';
import { OrderCard } from '../components/cards';
import { PageHeader } from '../components/layout';
import { Button, DateInput, EmptyState, ErrorState, Field, Group, Select, Skeleton } from '../components/ui';
import { todayWIB } from '../lib/format';
import { useAsync } from '../lib/useAsync';

const AKUN_STAF_UTAMA = 'Afri Kantin Baiiq MBR';
const TABS = [['baru', 'Pesanan Baru'], ['cek', 'Perlu Dicek'], ['semua', 'Semua']];

function NewOrder() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ tanggal: todayWIB(), pengirim_akun: '', raw_text_wa: '' });
  const [state, setState] = useState({ loading: false, error: null, notOrder: false });
  const [titipan, setTitipan] = useState(false);
  const set = (k) => (e) => {
    setForm({ ...form, [k]: e.target.value });
    setState({ loading: false, error: null, notOrder: false });
  };
  const recent = useAsync(() => api.getOrders({}), []);
  const senders = [...new Set([AKUN_STAF_UTAMA, ...(recent.data?.orders ?? []).map((o) => o.pengirim_akun).filter(Boolean)])].slice(0, 8);

  // nama staf hanya dikirim kalau pesanan memang titipan
  const staf = titipan ? form.pengirim_akun.trim() || null : null;
  const goReview = (parsed) => {
    // nama staf bukan nama pemesan
    const bersih = staf && parsed?.nama_pemesan?.toLowerCase() === staf.toLowerCase() ? { ...parsed, nama_pemesan: null } : parsed;
    navigate('/pesanan/baru/review', { state: { ...form, pengirim_akun: staf, parsed: bersih } });
  };
  const parse = async (e) => {
    e.preventDefault();
    setState({ loading: true, error: null, notOrder: false });
    try {
      const parsed = await api.parseOrder({ ...form, pengirim_akun: staf });
      if (!parsed.is_order) return setState({ loading: false, error: null, notOrder: true });
      goReview(parsed);
    } catch (error) {
      setState({ loading: false, error, notOrder: false });
    }
  };
  const manual = () => goReview(null);

  return (
    <form onSubmit={parse} className="space-y-4">
      <Field label="Tanggal Pesanan (default hari ini)"><DateInput required value={form.tanggal} onChange={set('tanggal')} /></Field>
      <Field label="Tempelkan Pesanan yang telah diterima">
        <textarea className="input" rows="8" required value={form.raw_text_wa} onChange={set('raw_text_wa')} placeholder="Tempelkan pesanan di sini…" />
      </Field>
      <label className="flex min-h-10 items-center justify-end gap-2 text-sm">
        Pesanan Titipan Staf
        <input type="checkbox" className="size-5 accent-brand" checked={titipan} onChange={(e) => setTitipan(e.target.checked)} />
      </label>
      {titipan && (
        <Group label="Cantumkan Nama Staf">
          <input aria-label="Cantumkan Nama Staf" className="input" required autoComplete="off" placeholder="Ketik di sini…" value={form.pengirim_akun} onChange={set('pengirim_akun')} />
          <div className="flex flex-wrap gap-2 pt-1">
            {senders.map((s) => (
              <button key={s} type="button" aria-pressed={form.pengirim_akun === s} className={`min-h-8 rounded-full border px-3 text-xs font-semibold ${form.pengirim_akun === s ? 'border-brand bg-brand text-white' : 'border-line bg-soft'}`} onClick={() => setForm({ ...form, pengirim_akun: s })}>{s}</button>
            ))}
          </div>
        </Group>
      )}
      {state.loading && <p role="status" className="text-center text-sm text-muted">AI sedang membaca pesanan…</p>}
      {state.error && (
        <>
          <ErrorState error={state.error} />
          <Button variant="secondary" className="w-full" onClick={manual}>Isi manual saja</Button>
        </>
      )}
      {state.notOrder && (
        <div role="alert" className="rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
          Pesan ini sepertinya bukan pesanan.
          <Button variant="ghost" onClick={manual}>Tetap isi manual</Button>
        </div>
      )}
      <div className="flex gap-4">
        <Button variant="secondary" className="flex-1" onClick={() => { setForm({ ...form, raw_text_wa: '', pengirim_akun: '' }); setTitipan(false); setState({ loading: false, error: null, notOrder: false }); }}>Batalkan</Button>
        <Button type="submit" className="flex-1" loading={state.loading}>Proses Pesanan</Button>
      </div>
    </form>
  );
}

function OrderList({ queue }) {
  const [tanggal, setTanggal] = useState('');
  const [status, setStatus] = useState('');
  const params = queue ? { status: 'needs_review' } : { tanggal: tanggal || undefined, status: status || undefined };
  const { data, error, loading, reload } = useAsync(() => api.getOrders(params), [queue, tanggal, status]);
  return (
    <div className="space-y-3">
      {!queue && (
        <div className="grid grid-cols-2 gap-2">
          <DateInput aria-label="Filter tanggal" value={tanggal} onChange={(e) => setTanggal(e.target.value)} />
          <Select
            label="Filter status"
            value={status}
            onChange={setStatus}
            options={[{ value: '', label: 'Semua status' }, { value: 'confirmed', label: 'Dikonfirmasi' }, { value: 'needs_review', label: 'Perlu Dicek' }, { value: 'cancelled', label: 'Dibatalkan' }]}
          />
        </div>
      )}
      {loading && <Skeleton />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data?.total === 0 && <EmptyState title={queue ? 'Antrean kosong' : 'Belum ada pesanan'} />}
      {data?.orders.slice(0, 50).map((o) => <OrderCard key={o.id} order={o} to={o.status === 'needs_review' ? `/pesanan/${o.id}/review` : `/pesanan/${o.id}`} />)}
      {data?.total > 50 && <p className="text-center text-sm text-muted">Menampilkan 50 terbaru. Pakai filter tanggal untuk melihat lainnya.</p>}
    </div>
  );
}

export default function Pesanan() {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') ?? 'baru';
  return (
    <>
      <PageHeader title="Pesanan Masuk" />
      <div role="tablist" className="mx-4 mt-2 grid grid-cols-3 rounded-xl bg-lilac p-1">
        {TABS.map(([k, label]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} className={`min-h-10 rounded-lg text-sm font-semibold text-brand ${tab === k ? 'bg-white shadow-sm' : ''}`} onClick={() => setParams({ tab: k }, { replace: true })}>{label}</button>
        ))}
      </div>
      <main className="p-4">{tab === 'baru' ? <NewOrder /> : <OrderList key={tab} queue={tab === 'cek'} />}</main>
    </>
  );
}
