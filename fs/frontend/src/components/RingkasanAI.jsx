import { useState } from 'react';
import { Copy, RefreshCw, Sparkles } from 'lucide-react';
import { api } from '../api';
import { tanggalPanjang } from '../lib/format';
import { Button, Card, ErrorState, useToast } from './ui';

const TABS = [['ringkasan_dapur', 'Untuk Dapur'], ['ringkasan_pemilik', 'Untuk Pemilik']];

async function salin(text) {
  if (navigator.clipboard) return navigator.clipboard.writeText(text);
  // navigator.clipboard tidak ada kalau dibuka dari HP lewat http biasa
  const area = document.createElement('textarea');
  area.value = text;
  document.body.appendChild(area);
  area.select();
  const ok = document.execCommand('copy');
  area.remove();
  if (!ok) throw new Error('gagal salin');
}

/** Ringkasan harian buatan AI. Pasang dengan key={tanggal} supaya kosong lagi saat tanggal diganti. */
export function RingkasanAI({ tanggal }) {
  const toast = useToast();
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState('ringkasan_dapur');

  const buat = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.generateSummary(tanggal);
      setResult({ ...data, jam: new Date().toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit' }) });
    } catch (err) {
      // 404 = server masih versi lama, belum punya fitur ini
      setError(err.status === 404 ? { message: 'Fitur ringkasan belum aktif di server. Server perlu diperbarui dulu.' } : err);
    } finally {
      setLoading(false);
    }
  };

  const copy = async () => {
    const judul = TABS.find(([k]) => k === tab)[1];
    const poin = result.poin_penting.map((p) => `- ${p}`).join('\n');
    try {
      await salin(`Ringkasan ${judul} (${tanggalPanjang(result.tanggal)})\n\n${result[tab]}${poin && `\n\nPoin penting:\n${poin}`}`);
      toast('Ringkasan disalin. Tinggal tempel di WhatsApp.');
    } catch {
      toast('Tidak bisa menyalin otomatis. Tekan lama teksnya untuk menyalin.', 'error');
    }
  };

  return (
    <Card className="mt-3">
      <h2 className="flex items-center gap-2 text-base font-bold"><Sparkles aria-hidden="true" className="size-5 shrink-0 text-brand" />Ringkasan AI</h2>

      {!result && (
        <>
          <p className="mt-1 text-sm text-muted">Rangkuman pesanan hari itu untuk dapur dan pemilik, siap disalin ke WhatsApp.</p>
          <Button className="mt-3 w-full" loading={loading} onClick={buat}>Buat Ringkasan</Button>
        </>
      )}

      {error && <div className="mt-3"><ErrorState error={error} onRetry={buat} /></div>}

      {result && (
        <>
          <div role="tablist" className="mt-3 grid grid-cols-2 rounded-xl bg-lilac p-1">
            {TABS.map(([k, label]) => (
              <button key={k} type="button" role="tab" aria-selected={tab === k} className={`min-h-10 rounded-lg text-sm font-semibold text-brand ${tab === k ? 'bg-white shadow-sm' : ''}`} onClick={() => setTab(k)}>{label}</button>
            ))}
          </div>
          <p role="tabpanel" className="mt-3 whitespace-pre-line text-sm leading-relaxed">{result[tab]}</p>
          {result.poin_penting.length > 0 && (
            <div className="mt-3 rounded-xl bg-soft p-3">
              <p className="text-sm font-semibold">Poin penting</p>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-sm">
                {result.poin_penting.map((p) => <li key={p}>{p}</li>)}
              </ul>
            </div>
          )}
          <p className="mt-2 text-xs text-muted">
            Dibuat pukul {result.jam}.
            {result.source === 'fallback' && ' AI sedang tidak tersedia, jadi ini ringkasan otomatis dari data pesanan.'}
          </p>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <Button variant="secondary" className="!px-2 text-sm" loading={loading} onClick={buat}><RefreshCw aria-hidden="true" className="size-4" />Buat ulang</Button>
            <Button className="!px-2 text-sm" onClick={copy}><Copy aria-hidden="true" className="size-4" />Salin</Button>
          </div>
        </>
      )}
    </Card>
  );
}
