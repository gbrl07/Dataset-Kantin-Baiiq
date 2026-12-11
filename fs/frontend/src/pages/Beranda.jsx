import { Link } from 'react-router-dom';
import { api } from '../api';
import { MenuCard } from '../components/cards';
import { AddButton, LogoutButton, PageHeader } from '../components/layout';
import { Card, EmptyState, ErrorState, SectionTitle, Skeleton, useToast } from '../components/ui';
import { rupiah, shiftDate, STATUS_OPERASIONAL, tanggalPanjang, todayWIB, totalHarga } from '../lib/format';
import { useAsync } from '../lib/useAsync';

export default function Beranda() {
  const toast = useToast();
  const today = todayWIB();
  const { data, error, loading, reload } = useAsync(async () => {
    const [menu, orders] = await Promise.all([api.getMenus(today), api.getOrders({ status: 'confirmed' })]);
    return { menu, orders: orders.orders };
  }, [today]);

  const setStatus = async (e) => {
    try {
      await api.setOperational(today, { status_operasional: e.target.value });
      toast('Status kantin diperbarui.');
      reload();
    } catch (err) {
      toast(err.message, 'error');
    }
  };

  // pendapatan & favorit dihitung di FE sampai ada endpoint agregat dari BE
  const since = (days) => (data?.orders ?? []).filter((o) => o.tanggal_pesan > shiftDate(today, -days) && o.tanggal_pesan <= today);
  const income = (days) => totalHarga(since(days).flatMap((o) => o.items)) ?? 0;
  const favorites = Object.entries(
    since(30).flatMap((o) => o.items).reduce((acc, i) => ({ ...acc, [i.nama_menu]: (acc[i.nama_menu] ?? 0) + i.jumlah_porsi }), {}),
  ).sort((a, b) => b[1] - a[1]).slice(0, 3);

  return (
    <>
      <PageHeader title="Kantin Baiiq" subtitle={tanggalPanjang(today)} action={<LogoutButton />} />
      <main className="px-4">
        {loading && <div className="mt-4"><Skeleton /></div>}
        {error && <div className="mt-4"><ErrorState error={error} onRetry={reload} /></div>}
        {data && (
          <>
            <label className="mt-3 flex items-center gap-2 text-sm font-medium">
              Status hari ini:
              <select className="input !w-auto !py-1.5" value={data.menu.status_operasional} onChange={setStatus}>
                {Object.entries(STATUS_OPERASIONAL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
            </label>

            <SectionTitle action={<AddButton />}><Link to="/menu">Katalog Menu →</Link></SectionTitle>
            {data.menu.menus.length === 0 ? (
              <EmptyState title="Belum ada menu hari ini">Tekan "+ Tambah" untuk menambahkan.</EmptyState>
            ) : (
              <>
                <div className="grid grid-cols-2 gap-3">
                  {data.menu.menus.slice(0, 4).map((m) => <MenuCard key={m.id} menu={m} className="!p-3" titleClass="min-h-11" />)}
                </div>
                {data.menu.menus.length > 4 && <Link to="/menu" className="mt-3 block text-center text-sm font-semibold text-orange-800">Lihat {data.menu.menus.length - 4} menu lainnya</Link>}
              </>
            )}

            <SectionTitle>Total Pendapatan</SectionTitle>
            <div className="grid grid-cols-2 gap-3">
              {[['7 hari terakhir', 7], ['30 hari terakhir', 30]].map(([label, days]) => (
                <Card key={days}>
                  <p className="text-lg font-bold">{rupiah(income(days))}</p>
                  <p className="text-xs text-stone-500">{label}</p>
                </Card>
              ))}
            </div>

            <SectionTitle>Menu Favorit</SectionTitle>
            {favorites.length === 0 ? <EmptyState title="Belum ada data" /> : (
              <ol className="grid grid-cols-3 gap-3">
                {favorites.map(([name, qty], i) => (
                  <li key={name}>
                    <Card className="h-full !p-3">
                      <p className="text-xl font-bold text-orange-700">#{i + 1}</p>
                      <p className="text-sm font-semibold leading-snug">{name}</p>
                      <p className="text-xs text-stone-500">{qty} porsi</p>
                    </Card>
                  </li>
                ))}
              </ol>
            )}
          </>
        )}
      </main>
    </>
  );
}
