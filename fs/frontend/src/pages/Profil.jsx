import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { PageHeader } from '../components/layout';
import { Button, ErrorState, Field, Skeleton, useToast } from '../components/ui';
import { useAsync } from '../lib/useAsync';

export default function Profil() {
  const navigate = useNavigate();
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.getMe(), []);
  const [lama, setLama] = useState('');
  const [baru, setBaru] = useState('');
  const [konfirmasi, setKonfirmasi] = useState('');
  const [busy, setBusy] = useState(false);
  const [submitError, setSubmitError] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    if (baru.length < 8) return setSubmitError(new Error('Password baru minimal 8 karakter.'));
    if (baru !== konfirmasi) return setSubmitError(new Error('Konfirmasi password tidak sama.'));
    setBusy(true);
    setSubmitError(null);
    try {
      await api.changePassword({ password_lama: lama, password_baru: baru });
      toast('Password berhasil diubah.');
      setLama('');
      setBaru('');
      setKonfirmasi('');
    } catch (err) {
      setSubmitError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Profile Admin" />
      <main className="p-4">
        {loading && <Skeleton />}
        {error && <ErrorState error={error} onRetry={reload} />}
        {data && (
          <form className="space-y-4" onSubmit={submit}>
            <Field label="Nama"><input className="input" readOnly value={data.nama_lengkap ?? ''} /></Field>
            <Field label="Email"><input className="input" readOnly value={data.username ?? ''} /></Field>
            <Field label="Password Lama">
              <input className="input" type="password" autoComplete="current-password" required value={lama} onChange={(e) => setLama(e.target.value)} />
            </Field>
            <Field label="Password Baru" hint="Minimal 8 karakter">
              <input className="input" type="password" autoComplete="new-password" required minLength={8} value={baru} onChange={(e) => setBaru(e.target.value)} />
            </Field>
            <Field label="Konfirmasi Password Baru">
              <input className="input" type="password" autoComplete="new-password" required value={konfirmasi} onChange={(e) => setKonfirmasi(e.target.value)} />
            </Field>
            {submitError && <ErrorState error={submitError} />}
            <div className="flex gap-4">
              <Button variant="secondary" className="flex-1" onClick={() => navigate(-1)}>Batalkan</Button>
              <Button type="submit" className="flex-1" loading={busy}>Simpan Perubahan</Button>
            </div>
          </form>
        )}
      </main>
    </>
  );
}
