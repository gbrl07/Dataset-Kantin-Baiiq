import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api';
import { OrderCard } from '../components/cards';
import { PageHeader } from '../components/layout';
import { Button, EmptyState, ErrorState, Field, Skeleton } from '../components/ui';
import { todayWIB } from '../lib/format';
import { useAsync } from '../lib/useAsync';

const TABS = [['baru', 'Baru'], ['cek', 'Perlu Dicek'], ['semua', 'Semua']];

function NewOrder() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ tanggal: todayWIB(), pengirim_akun: '', raw_text_wa: '' });
  const [state, setState] = useState({ loading: false, error: null, notOrder: false });
  const set = (k) => (e) => {
    setForm({ ...form, [k]: e.target.value });
    setState({ loading: false, error: null, notOrder: false });
  };
  const recent = useAsync(() => api.getOrders({}), []);
  const senders = [...new Set((recent.data?.orders ?? []).map((o) => o.pengirim_akun).filter(Boolean))].slice(0, 8);

  const goReview = (parsed) => navigate('/pesanan/baru/review', { state: { ...form, pengirim_akun: form.pengirim_akun || null, parsed } });
  const parse = async (e) => {
    e.preventDefault();
    setState({ loading: true, error: null, notOrder: false });
    try {
      const parsed = await api.parseOrder({ ...form, pengirim_akun: form.pengirim_akun || null });
      if (!parsed.is_order) return setState({ loading: false, error: null, notOrder: true });
      goReview(parsed);
    } catch (error) {
      setState({ loading: false, error, notOrder: false });
    }
  };
  const manual = () => goReview(null);

  return (
    <form onSubmit={parse} className="space-y-4">
      <p className="text-stone-600">Tempelkan pesanan yang telah Anda terima.</p>
      <Field label="Chat WhatsApp">
        <textarea className="input" rows="8" required value={form.raw_text_wa} onChange={set('raw_text_wa')} placeholder="Tempelkan di sini…" />
      </Field>
      <Field label="Dikirim oleh (akun WA)" hint="Penting untuk pesanan titipan staf">
        <input className="input" list="akun" value={form.pengirim_akun} onChange={set('pengirim_akun')} />
        <datalist id="akun">{senders.map((s) => <option key={s} value={s} />)}</datalist>
      </Field>
      <Field label="Tanggal pesanan"><input type="date" className="input" required value={form.tanggal} onChange={set('tanggal')} /></Field>
      {state.loading && <p role="status" className="text-center text-sm text-stone-600">AI sedang membaca pesanan…</p>}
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
      <div className="flex gap-2">
        <Button variant="secondary" className="flex-1" onClick={() => setForm({ ...form, raw_text_wa: '', pengirim_akun: '' })}>Batal</Button>
        <Button type="submit" className="flex-1" loading={state.loading}>Proses dengan AI</Button>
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
          <input aria-label="Filter tanggal" type="date" className="input" value={tanggal} onChange={(e) => setTanggal(e.target.value)} />
          <select aria-label="Filter status" className="input" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">Semua status</option>
            <option value="confirmed">Dikonfirmasi</option>
            <option value="needs_review">Perlu Dicek</option>
            <option value="cancelled">Dibatalkan</option>
          </select>
        </div>
      )}
      {loading && <Skeleton />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data?.total === 0 && <EmptyState title={queue ? 'Antrean kosong' : 'Belum ada pesanan'} />}
      {data?.orders.slice(0, 50).map((o) => <OrderCard key={o.id} order={o} to={o.status === 'needs_review' ? `/pesanan/${o.id}/review` : `/pesanan/${o.id}`} />)}
      {data?.total > 50 && <p className="text-center text-sm text-stone-500">Menampilkan 50 terbaru. Pakai filter tanggal untuk melihat lainnya.</p>}
    </div>
  );
}

export default function Pesanan() {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') ?? 'baru';
  return (
    <>
      <PageHeader title="Pesanan Masuk" />
      <div role="tablist" className="mx-4 mt-3 grid grid-cols-3 rounded-xl bg-stone-200 p-1">
        {TABS.map(([k, label]) => (
          <button key={k} role="tab" aria-selected={tab === k} className={`min-h-10 rounded-lg text-sm font-semibold ${tab === k ? 'bg-white shadow' : 'text-stone-600'}`} onClick={() => setParams({ tab: k }, { replace: true })}>{label}</button>
        ))}
      </div>
      <main className="p-4">{tab === 'baru' ? <NewOrder /> : <OrderList key={tab} queue={tab === 'cek'} />}</main>
    </>
  );
}
