import { Navigate, useParams } from 'react-router-dom';
import { api } from '../api';
import { KitchenStatus, StatusBadge } from '../components/cards';
import { PageHeader } from '../components/layout';
import { Button, Card, ErrorState, Skeleton, useToast } from '../components/ui';
import { rupiah, tanggalPanjang, totalHarga } from '../lib/format';
import { useAsync } from '../lib/useAsync';

export default function Detail() {
  const { id } = useParams();
  const toast = useToast();
  const { data: order, error, loading, reload } = useAsync(() => api.getOrder(id), [id]);

  if (loading) return <div className="p-4"><Skeleton /></div>;
  if (error) return <div className="p-4"><ErrorState error={error} onRetry={reload} /></div>;
  if (order.status === 'needs_review') return <Navigate to={`/pesanan/${id}/review`} replace />;

  const cancel = async () => {
    if (!window.confirm('Batalkan pesanan ini? Stok akan dikembalikan.')) return;
    try {
      await api.cancelOrder(id);
      toast('Pesanan dibatalkan, stok dikembalikan.');
      reload();
    } catch (err) {
      toast(err.message, 'error');
    }
  };

  const info = [
    ['Dikirim oleh', order.pengirim_akun],
    ['Catatan pengantaran', order.catatan_transaksi],
    ['Metode antar', order.metode_antar],
    ['Dibatalkan pada', order.cancelled_at && new Date(order.cancelled_at).toLocaleString('id-ID', { timeZone: 'Asia/Jakarta' })],
  ];

  return (
    <>
      <PageHeader title="Detail Pesanan" subtitle={tanggalPanjang(order.tanggal_pesan.slice(0, 10))} back />
      <main className="space-y-4 p-4">
        <Card>
          <div className="flex items-start justify-between">
            <p className="text-lg font-bold">{order.nama_pemesan_aktual}</p>
            <StatusBadge status={order.status} />
          </div>
          <ol className="my-3 list-decimal space-y-2 pl-5">
            {order.items.map((i) => (
              <li key={i.id ?? i.nama_menu}>
                <div className="flex justify-between gap-2">
                  <span>{i.nama_menu} ×{i.jumlah_porsi}</span>
                  <span className="shrink-0">{rupiah(i.harga_satuan == null ? null : i.harga_satuan * i.jumlah_porsi)}</span>
                </div>
                {i.catatan_item && <p className="text-sm text-amber-800">{i.catatan_item}</p>}
              </li>
            ))}
          </ol>
          <p className="flex justify-between border-t pt-2 font-bold"><span>Total</span><span>{rupiah(totalHarga(order.items))}</span></p>
          <dl className="mt-3 space-y-1 text-sm">
            {info.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt className="inline text-stone-500">{k}: </dt><dd className="inline">{v}</dd></div>)}
          </dl>
          {order.status === 'confirmed' && <div className="mt-3"><KitchenStatus order={order} onChange={reload} /></div>}
        </Card>
        {order.raw_text_wa && (
          <details className="rounded-xl bg-stone-100 p-3 text-sm">
            <summary className="cursor-pointer font-semibold">Chat asli</summary>
            <p className="mt-2 whitespace-pre-wrap">{order.raw_text_wa}</p>
          </details>
        )}
        {order.status === 'confirmed' && <Button variant="danger" className="w-full" onClick={cancel}>Batalkan pesanan</Button>}
      </main>
    </>
  );
}
