import { ChevronDown } from 'lucide-react';
import kpi from '../../../../ds/aris/kpi_referensi_fs.json';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Card, ErrorState, SectionTitle, Skeleton } from '../components/ui';
import { namaHari, rupiah, shiftDate, todayWIB, totalHarga } from '../lib/format';
import { useAsync } from '../lib/useAsync';

function Bars({ data }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <ul className="space-y-2">
      {data.map((d) => (
        <li key={d.label} className="grid grid-cols-[6.5rem_1fr_2.5rem] items-center gap-2 text-sm">
          <span className="truncate">{d.label}</span>
          <span className="h-4 rounded bg-soft"><span className="block h-4 rounded bg-brand" style={{ width: `${(d.value / max) * 100}%` }} /></span>
          <span className="text-right font-semibold">{d.value}</span>
        </li>
      ))}
    </ul>
  );
}

export default function Analitik() {
  const today = todayWIB();
  const { data, error, loading, reload } = useAsync(() => api.getOrders({ status: 'confirmed' }), [today]);
  const orders = data?.orders ?? [];
  const porsi = (list) => list.reduce((s, o) => s + o.items.reduce((t, i) => t + i.jumlah_porsi, 0), 0);
  const between = (from, to) => orders.filter((o) => o.tanggal_pesan >= from && o.tanggal_pesan <= to);

  const week = Array.from({ length: 7 }, (_, i) => shiftDate(today, i - 6)).map((d) => ({ label: namaHari(d), value: porsi(between(d, d)) }));
  const month = Array.from({ length: 4 }, (_, i) => {
    const from = shiftDate(today, -27 + i * 7);
    return { label: `Minggu ${i + 1}`, value: porsi(between(from, shiftDate(from, 6))) };
  });
  const income = (days) => totalHarga(between(shiftDate(today, 1 - days), today).flatMap((o) => o.items)) ?? 0;

  return (
    <>
      <PageHeader title="Analitik" />
      <main className="px-4">
        {loading && <div className="mt-4"><Skeleton /></div>}
        {error && <div className="mt-4"><ErrorState error={error} onRetry={reload} /></div>}
        {data && (
          <>
            <SectionTitle>Rekap Mingguan (porsi)</SectionTitle>
            <Card><Bars data={week} /><p className="mt-3 text-sm text-muted">Pendapatan 7 hari: <b>{rupiah(income(7))}</b></p></Card>
            <SectionTitle>Rekap 4 Minggu (porsi)</SectionTitle>
            <Card><Bars data={month} /><p className="mt-3 text-sm text-muted">Pendapatan 28 hari: <b>{rupiah(income(28))}</b></p></Card>
          </>
        )}

        <SectionTitle>Referensi Historis</SectionTitle>
        <p className="mb-3 text-sm text-muted">Dari analisis chat WhatsApp oleh tim Data Science, bukan transaksi aplikasi ini.</p>
        <Card className="mb-3">
          <p className="mb-2 font-semibold">Perkiraan porsi per hari</p>
          <Bars data={['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu'].map((d) => ({ label: d, value: Math.round(kpi.estimasi_kuota_harian_awal[d].estimasi_total_porsi_dasar) }))} />
          <p className="mt-3 text-sm text-muted">Jam puncak: {kpi.indikator_operasional.jam_puncak_reguler_wib} WIB ({kpi.indikator_operasional.persentase_order_jam_puncak}% pesanan)</p>
        </Card>
        <Card>
          <p className="mb-2 font-semibold">Menu populer per kategori</p>
          {kpi.kategori_kuliner_8.map((k) => (
            <details key={k.kategori} className="group border-b border-lilac py-2 last:border-0">
              <summary className="flex min-h-8 cursor-pointer list-none items-center justify-between text-sm font-medium">{k.kategori} <ChevronDown aria-hidden="true" className="size-4 text-brand transition group-open:rotate-180" /></summary>
              <div className="mt-2"><Bars data={k.top_5_menu_populer.map((m) => ({ label: m.nama_menu, value: m.total_porsi_gt }))} /></div>
            </details>
          ))}
        </Card>
      </main>
    </>
  );
}
