import { ChevronRight, TriangleAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { labelAlasan, ringkasanItem, rupiah, totalHarga } from '../lib/format';
import { Badge, Card, Select, useConfirm, useToast } from './ui';

/** Tabel katalog: No, Nama Menu, Harga, Stok, Sisa. `onRow` opsional untuk baris yang bisa ditekan. */
export function MenuTable({ menus, onRow, actions }) {
  return (
    <table className="w-full border-b border-ink text-left text-[13px]">
      <thead>
        <tr className="bg-sky font-bold">
          <th className="w-8 py-1 pl-1 text-center">No</th>
          <th className="px-2 py-1">Nama Menu</th>
          <th className="px-1 py-1">Harga</th>
          <th className="px-1 py-1">Stok</th>
          <th className="px-1 py-1">Sisa</th>
          {actions && <th className="px-1 py-1"><span className="sr-only">Aksi</span></th>}
        </tr>
      </thead>
      <tbody>
        {menus.map((m, i) => (
          <tr key={m.id} className={`align-middle ${onRow ? 'cursor-pointer hover:bg-soft' : ''}`} onClick={onRow && (() => onRow(m))}>
            <td className="py-3 pl-1 text-center">{i + 1}</td>
            <td className="px-2 py-3 font-medium">{m.nama_menu}{m.is_ad_hoc && <span className="ml-1"><Badge tone="yellow">Di luar menu</Badge></span>}</td>
            <td className="whitespace-nowrap px-1 py-3">{rupiah(m.harga)}</td>
            <td className="whitespace-nowrap px-1 py-3">{m.kuota_awal}{!actions && ' porsi'}</td>
            <td className="whitespace-nowrap px-1 py-3">{m.sisa_kuota === 0 ? <Badge tone="red">Habis</Badge> : actions ? m.sisa_kuota : `${m.sisa_kuota} porsi`}</td>
            {actions && <td className="w-16 whitespace-nowrap py-1">{actions(m)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const STATUS = { confirmed: ['green', 'Dikonfirmasi'], needs_review: ['yellow', 'Perlu Dicek'], cancelled: ['red', 'Dibatalkan'] };
export const StatusBadge = ({ status }) => <Badge tone={STATUS[status]?.[0]}>{STATUS[status]?.[1] ?? status}</Badge>;

/** Satu arah: diproses -> selesai. */
export function KitchenStatus({ order, onChange }) {
  const toast = useToast();
  const confirm = useConfirm();
  const status = order.status_dapur ?? 'diproses';
  const change = async (next) => {
    const ok = await confirm({ title: 'Masakan sudah siap?', message: `Pesanan ${order.nama_pemesan_aktual} akan ditandai selesai. Status ini tidak bisa diubah lagi.`, yes: 'Ya, selesai', no: 'Belum' });
    if (!ok) return;
    try {
      await api.setStatusDapur(order.id, next);
      toast('Pesanan ditandai selesai.');
      onChange();
    } catch (err) {
      toast(err.message, 'error');
    }
  };
  return (
    <div className="flex items-center gap-2 text-sm font-medium">
      Dapur:
      <Select
        label="Status dapur"
        value={status}
        onChange={change}
        disabled={status === 'selesai'}
        buttonClass={`min-h-10 w-36 rounded-lg border px-3 font-semibold ${status === 'selesai' ? 'border-emerald-300 bg-emerald-50 text-emerald-800' : 'border-line bg-soft'}`}
        options={[{ value: 'diproses', label: 'Diproses' }, { value: 'selesai', label: 'Selesai' }]}
      />
    </div>
  );
}

export function OrderCard({ order, to, children }) {
  return (
    <Card>
      <Link to={to} className="block">
        <div className="flex items-start justify-between gap-2">
          <p className="font-bold">{order.nama_pemesan_aktual}</p>
          <StatusBadge status={order.status} />
        </div>
        <p className="mt-1 text-sm text-muted">{ringkasanItem(order.items)}</p>
        {order.status === 'needs_review' && <p className="mt-2 rounded-lg bg-amber-50 p-2 text-sm text-amber-900"><TriangleAlert aria-hidden="true" className="mr-1 inline size-4 align-text-bottom" />{labelAlasan(order.alasan_review)}</p>}
        <p className="mt-2 flex justify-between text-sm"><b>{rupiah(totalHarga(order.items))}</b><span className="flex items-center font-semibold text-brand">Lihat <ChevronRight aria-hidden="true" className="size-4" /></span></p>
      </Link>
      {children}
    </Card>
  );
}
