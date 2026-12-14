import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Button, ErrorState, Field, Skeleton } from '../components/ui';
import { useAsync } from '../lib/useAsync';

export default function Profil() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useAsync(() => api.getMe(), []);

  return (
    <>
      <PageHeader title="Profile Admin" />
      <main className="p-4">
        {loading && <Skeleton />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {data && (
          <div className="space-y-4">
            <Field label="Nama"><input className="input" readOnly value={data.nama_lengkap ?? ''} /></Field>
            <Field label="Email"><input className="input" readOnly value={data.username ?? ''} /></Field>
            {/* backend belum punya endpoint ubah profil/password */}
            <Field label="Ganti Password"><input className="input" type="password" disabled placeholder="Masukkan password baru" /></Field>
            <Field label="Konfirmasi Password"><input className="input" type="password" disabled placeholder="Masukkan ulang password baru" /></Field>
            <p className="rounded-xl bg-soft p-3 text-sm text-muted">Ganti password belum tersedia.</p>
            <div className="flex gap-4">
              <Button variant="secondary" className="flex-1" onClick={() => navigate(-1)}>Batalkan</Button>
              <Button className="flex-1" disabled>Simpan Perubahan</Button>
            </div>
          </div>
        )}
      </main>
    </>
  );
}
