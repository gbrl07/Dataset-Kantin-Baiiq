import { useState } from 'react';
import { ChevronRight, TriangleAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { KitchenStatus, OrderCard } from '../components/cards';
import { PageHeader } from '../components/layout';
import { RingkasanAI } from '../components/RingkasanAI';
import { Badge, Card, DateInput, EmptyState, ErrorState, SectionTitle, Skeleton } from '../components/ui';
import { todayWIB } from '../lib/format';
import { useAsync } from '../lib/useAsync';

export default function Rekap() {
  const [tanggal, setTanggal] = useState(todayWIB());
  // refresh tiap 30 detik: dipakai saat jam sibuk dapur
  const { data, error, loading, reload } = useAsync(async () => {
    const [summary, orders] = await Promise.all([api.getSummary(tanggal), api.getOrders({ tanggal, status: 'confirmed' })]);
    return { summary, orders: orders.orders };
  }, [tanggal], 30000);

  // catatan per menu belum ada di dashboard/summary, jadi diambil dari pesanan
  const notes = (data?.orders ?? [])
    .filter((o) => o.status_dapur !== 'selesai')
    .flatMap((o) => o.items.filter((i) => i.catatan_item).map((i) => ({ menu: i.nama_menu, note: i.catatan_item, qty: i.jumlah_porsi, who: o.nama_pemesan_aktual, key: `${o.id}-${i.id ?? i.nama_menu}` })));
  const s = data?.summary;
  const rows = s?.rekap_dapur_per_menu ?? [];

  return (
    <>
      <PageHeader title="Rekap Dapur & Pesanan" />
      <main className="p-4">
        <DateInput aria-label="Tanggal" value={tanggal} onChange={(e) => e.target.value && setTanggal(e.target.value)} />
        {loading && <div className="mt-4"><Skeleton /></div>}
        {error && <div className="mt-4"><ErrorState error={error} onRetry={reload} /></div>}
        {s && (
          <>
            {s.ringkasan_pesanan.total_needs_review > 0 && (
              <Link to="/pesanan?tab=cek" className="mt-3 flex items-center gap-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
                <TriangleAlert aria-hidden="true" className="size-4 shrink-0" />
                <span className="flex-1">{s.ringkasan_pesanan.total_needs_review} pesanan perlu dicek (belum dihitung di rekap)</span>
                <ChevronRight aria-hidden="true" className="size-4 shrink-0" />
              </Link>
            )}
            <RingkasanAI key={tanggal} tanggal={tanggal} />

            <SectionTitle action={<Badge>{s.ringkasan_pesanan.total_porsi_terpesan} porsi</Badge>}>Rekap Dapur</SectionTitle>
            {rows.length === 0 ? <EmptyState title="Belum ada menu atau pesanan" /> : (
              <table className="w-full border-b border-ink text-left text-[13px]">
                <thead>
                  <tr className="bg-sky font-bold">
                    <th className="w-8 py-1 pl-1 text-center">No</th>
                    <th className="px-2 py-1">Nama Menu</th>
                    <th className="px-1 py-1">Dipesan</th>
                    <th className="px-1 py-1">Sisa</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={r.nama_menu} className="align-top">
                      <td className="py-3 pl-1 text-center">{i + 1}</td>
                      <td className="px-2 py-3 font-medium">{r.nama_menu}</td>
                      <td className="whitespace-nowrap px-1 py-3">{r.total_porsi_dipesan} porsi</td>
                      <td className="whitespace-nowrap px-1 py-3">{r.sisa_kuota === 0 ? <Badge tone="red">Habis</Badge> : r.sisa_kuota == null ? 'Di luar menu' : `${r.sisa_kuota} porsi`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}

            {notes.length > 0 && (
              <>
                <SectionTitle>Catatan Pengemasan</SectionTitle>
                <Card>
                  <ul className="space-y-1 text-sm">
                    {notes.map((n) => <li key={n.key}><b>{n.menu} ×{n.qty}</b>: {n.note} <span className="text-muted">({n.who})</span></li>)}
                  </ul>
                </Card>
              </>
            )}

            <SectionTitle>Rekap Pesanan</SectionTitle>
            {data.orders.length === 0 ? <EmptyState title="Belum ada pesanan di tanggal ini" /> : (
              <div className="space-y-3">
                {data.orders.map((o) => (
                  <OrderCard key={o.id} order={o} to={`/pesanan/${o.id}`}>
                    <div className="mt-3 border-t border-lilac pt-3"><KitchenStatus order={o} onChange={reload} /></div>
                  </OrderCard>
                ))}
              </div>
            )}
          </>
        )}
      </main>
    </>
  );
}
