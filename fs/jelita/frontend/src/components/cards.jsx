import { Link } from 'react-router-dom';
import { api } from '../api';
import { labelAlasan, ringkasanItem, rupiah, totalHarga } from '../lib/format';
import { Badge, Card, useToast } from './ui';

export function StockBar({ sisa, awal }) {
  const pct = awal ? Math.round((sisa / awal) * 100) : 0;
  const color = sisa === 0 ? 'bg-red-600' : pct < 20 ? 'bg-amber-500' : 'bg-emerald-600';
  return (
    <div className="h-2 rounded-full bg-stone-200" role="img" aria-label={`Sisa ${sisa} dari ${awal}`}>
      <div className={`h-2 rounded-full ${color}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function MenuCard({ menu, children, className = '', titleClass = '' }) {
  return (
    <Card className={`flex h-full flex-col ${className}`}>
      <div className="flex items-start justify-between gap-2">
        <p className={`line-clamp-2 font-semibold leading-snug ${titleClass}`}>{menu.nama_menu}</p>
        {menu.sisa_kuota === 0 ? <Badge tone="red">Habis</Badge> : menu.is_ad_hoc && <Badge tone="yellow">Ad-hoc</Badge>}
      </div>
      <p className="mt-1 whitespace-nowrap text-sm font-medium">{rupiah(menu.harga)}</p>
      <p className="mb-2 text-sm text-stone-500">Sisa <b className="text-stone-900">{menu.sisa_kuota}</b> / {menu.kuota_awal}</p>
      <div className="mt-auto">
        <StockBar sisa={menu.sisa_kuota} awal={menu.kuota_awal} />
        {children}
      </div>
    </Card>
  );
}

const STATUS = { confirmed: ['green', 'Dikonfirmasi'], needs_review: ['yellow', 'Perlu Dicek'], cancelled: ['red', 'Dibatalkan'] };
export const StatusBadge = ({ status }) => <Badge tone={STATUS[status]?.[0]}>{STATUS[status]?.[1] ?? status}</Badge>;

/** Satu arah: diproses -> selesai. */
export function KitchenStatus({ order, onChange }) {
  const toast = useToast();
  const status = order.status_dapur ?? 'diproses';
  const change = async (e) => {
    const next = e.target.value;
    if (!window.confirm('Tandai selesai? Status tidak bisa dikembalikan.')) return;
    try {
      await api.setStatusDapur(order.id, next);
      toast('Pesanan ditandai selesai.');
      onChange();
    } catch (err) {
      toast(err.message, 'error');
    }
  };
  return (
    <label className="inline-flex items-center gap-2 text-sm">
      Dapur:
      <select value={status} onChange={change} disabled={status === 'selesai'} className={`min-h-10 rounded-lg border px-2 font-semibold ${status === 'selesai' ? 'border-emerald-300 bg-emerald-50 text-emerald-800' : 'border-amber-300 bg-amber-50 text-amber-900'}`}>
        <option value="diproses">Diproses</option>
        <option value="selesai">Selesai</option>
      </select>
    </label>
  );
}

export function OrderCard({ order, to, children }) {
  return (
    <Card>
      <Link to={to} className="block">
        <div className="flex items-start justify-between gap-2">
          <p className="font-semibold">{order.nama_pemesan_aktual}</p>
          <StatusBadge status={order.status} />
        </div>
        <p className="mt-1 text-sm text-stone-600">{ringkasanItem(order.items)}</p>
        {order.status === 'needs_review' && <p className="mt-2 rounded-lg bg-amber-50 p-2 text-sm text-amber-900">⚠ {labelAlasan(order.alasan_review)}</p>}
        <p className="mt-2 text-sm text-stone-500">{rupiah(totalHarga(order.items))} · Lihat →</p>
      </Link>
      {children}
    </Card>
  );
}
