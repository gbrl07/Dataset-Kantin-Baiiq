import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { KitchenStatus, OrderCard } from '../components/cards';
import { PageHeader } from '../components/layout';
import { Badge, Card, EmptyState, ErrorState, SectionTitle, Skeleton } from '../components/ui';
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
        <input aria-label="Tanggal" type="date" className="input" value={tanggal} onChange={(e) => e.target.value && setTanggal(e.target.value)} />
        {loading && <div className="mt-4"><Skeleton /></div>}
        {error && <div className="mt-4"><ErrorState error={error} onRetry={reload} /></div>}
        {s && (
          <>
            {s.ringkasan_pesanan.total_needs_review > 0 && (
              <Link to="/pesanan?tab=cek" className="mt-3 block rounded-xl bg-amber-50 p-3 text-sm text-amber-900">
                ⚠ {s.ringkasan_pesanan.total_needs_review} pesanan perlu dicek (belum dihitung di rekap) →
              </Link>
            )}
            <SectionTitle action={<Badge>{s.ringkasan_pesanan.total_porsi_terpesan} porsi</Badge>}>Rekap Dapur</SectionTitle>
            {rows.length === 0 ? <EmptyState title="Belum ada menu atau pesanan" /> : (
              <Card className="!p-0">
                <ol>
                  {rows.map((r) => (
                    <li key={r.nama_menu} className="flex items-center justify-between gap-2 border-b border-stone-100 p-3 last:border-0">
                      <span className="font-medium">{r.nama_menu}<span className="block text-sm text-stone-500">{r.total_porsi_dipesan} porsi dipesan</span></span>
                      {r.sisa_kuota === 0 ? <Badge tone="red">Habis</Badge> : <span className="shrink-0 text-sm">{r.sisa_kuota == null ? 'Ad-hoc' : `sisa ${r.sisa_kuota}`}</span>}
                    </li>
                  ))}
                </ol>
              </Card>
            )}

            {notes.length > 0 && (
              <>
                <SectionTitle>Catatan Pengemasan</SectionTitle>
                <Card>
                  <ul className="space-y-1 text-sm">
                    {notes.map((n) => <li key={n.key}><b>{n.menu} ×{n.qty}</b>: {n.note} <span className="text-stone-500">({n.who})</span></li>)}
                  </ul>
                </Card>
              </>
            )}

            <SectionTitle>Rekap Pesanan</SectionTitle>
            {data.orders.length === 0 ? <EmptyState title="Belum ada pesanan di tanggal ini" /> : (
              <div className="space-y-3">
                {data.orders.map((o) => (
                  <OrderCard key={o.id} order={o} to={`/pesanan/${o.id}`}>
                    <div className="mt-3 border-t border-stone-100 pt-3"><KitchenStatus order={o} onChange={reload} /></div>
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
