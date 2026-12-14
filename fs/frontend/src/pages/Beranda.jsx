import { Award, CalendarDays, ChevronRight, CircleDollarSign, Star } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { api } from '../api';
import { MenuTable } from '../components/cards';
import { AddButton, BrandHeader } from '../components/layout';
import { EmptyState, ErrorState, SectionTitle, Skeleton } from '../components/ui';
import { rupiah, shiftDate, tanggalPanjang, todayWIB, totalHarga } from '../lib/format';
import { useAsync } from '../lib/useAsync';

// urutan podium: #2, #1, #3
const PODIUM = [[1, 'text-faint'], [0, 'text-gold'], [2, 'text-bronze']];

export default function Beranda() {
  const navigate = useNavigate();
  const today = todayWIB();
  const { data, error, loading, reload } = useAsync(async () => {
    const [menu, orders] = await Promise.all([api.getMenus(today), api.getOrders({ status: 'confirmed' })]);
    return { menu, orders: orders.orders };
  }, [today]);

  // pendapatan & favorit dihitung di FE sampai ada endpoint agregat dari BE
  const since = (days) => (data?.orders ?? []).filter((o) => o.tanggal_pesan > shiftDate(today, -days) && o.tanggal_pesan <= today);
  const income = (days) => totalHarga(since(days).flatMap((o) => o.items)) ?? 0;
  const favorites = Object.entries(
    since(30).flatMap((o) => o.items).reduce((acc, i) => ({ ...acc, [i.nama_menu]: (acc[i.nama_menu] ?? 0) + i.jumlah_porsi }), {}),
  ).sort((a, b) => b[1] - a[1]).slice(0, 3);

  return (
    <>
      <BrandHeader />
      <main className="px-4">
        <h1 className="mt-5 text-base font-bold">Aktivitas Hari Ini</h1>
        <p className="mt-1 flex items-center gap-2 text-sm">
          <CalendarDays aria-hidden="true" className="size-6 text-line" />
          {tanggalPanjang(today)}
        </p>

        {loading && <div className="mt-4"><Skeleton /></div>}
        {error && <div className="mt-4"><ErrorState error={error} onRetry={reload} /></div>}
        {data && (
          <>
            <SectionTitle action={<AddButton />}><Link to="/menu">Katalog Menu</Link></SectionTitle>
            {data.menu.menus.length === 0 ? (
              <EmptyState title="Belum ada menu hari ini">Tekan tombol tambah di kanan atas.</EmptyState>
            ) : (
              <>
                <MenuTable menus={data.menu.menus} onRow={() => navigate('/menu')} />
                <Link to="/menu" className="mt-2 flex items-center justify-end text-sm font-semibold text-brand">Kelola menu <ChevronRight aria-hidden="true" className="size-4" /></Link>
              </>
            )}

            <SectionTitle>Total Pendapatan</SectionTitle>
            <div className="grid grid-cols-2 gap-4 px-2">
              {[['Perminggu', 7], ['Perbulan', 30]].map(([label, days]) => (
                <div key={days} className="rounded-xl border border-line bg-soft px-2 py-2 text-center">
                  <p className="text-xs">{label}</p>
                  <p className="mt-1 flex items-center justify-center gap-1 text-base font-bold">
                    <CircleDollarSign aria-hidden="true" className="size-5 shrink-0 text-brand" />
                    <span className="whitespace-nowrap">{rupiah(income(days))}</span>
                  </p>
                </div>
              ))}
            </div>

            <SectionTitle>Menu Favorit</SectionTitle>
            {favorites.length === 0 ? <EmptyState title="Belum ada data" /> : (
              <ol className="grid grid-cols-3 gap-4">
                {PODIUM.map(([rank, color]) => {
                  const fav = favorites[rank];
                  if (!fav) return <li key={rank} aria-hidden="true" />;
                  const [name, qty] = fav;
                  return (
                    <li key={name} className="bg-favorit relative flex flex-col items-center rounded-xl border border-line px-2 pb-6 pt-2">
                      <Award aria-hidden="true" className={`size-9 ${color}`} strokeWidth={2.25} />
                      <p className="mt-1 text-[11px] font-bold">#TOP {rank + 1}</p>
                      <p className="mt-2 w-full text-xs font-medium leading-tight">{name}</p>
                      <p className="w-full text-[11px]">{qty} porsi terjual</p>
                      <Star aria-hidden="true" className="absolute bottom-1.5 right-1.5 size-4 fill-brand text-brand" />
                    </li>
                  );
                })}
              </ol>
            )}
          </>
        )}
      </main>
    </>
  );
}
