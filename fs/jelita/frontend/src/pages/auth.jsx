import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { api } from '../api';
import { TOKEN_KEY, USE_MOCK } from '../api/client';
import { Button, ErrorState, Field } from '../components/ui';

export function Landing() {
  if (localStorage.getItem(TOKEN_KEY)) return <Navigate to="/beranda" replace />;
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-6 p-8 text-center">
      <h1 className="text-3xl font-bold">Selamat Datang di<br />Kantin Baiiq</h1>
      <div className="flex size-40 items-center justify-center rounded-full bg-orange-100 text-7xl" aria-hidden="true">🍱</div>
      <Link to="/login" className="w-full rounded-xl bg-orange-700 py-3 font-semibold text-white">Masuk</Link>
      <Link to="/register" className="text-sm text-stone-600 underline">atau daftar akun</Link>
    </main>
  );
}

function AuthForm({ title, fields, submit, submitLabel, footer }) {
  const navigate = useNavigate();
  const [values, setValues] = useState({});
  const [state, setState] = useState({ loading: false, error: null });
  const onSubmit = async (e) => {
    e.preventDefault();
    if (values.konfirmasi !== undefined && values.konfirmasi !== values.password)
      return setState({ loading: false, error: new Error('Konfirmasi password tidak sama.') });
    setState({ loading: true, error: null });
    try {
      const { konfirmasi, ...body } = values;
      const { token } = await submit(body);
      localStorage.setItem(TOKEN_KEY, token);
      navigate('/beranda', { replace: true });
    } catch (error) {
      setState({ loading: false, error });
    }
  };
  return (
    <main className="p-6">
      <Link to="/" className="text-2xl" aria-label="Kembali">←</Link>
      <h1 className="my-6 text-3xl font-bold">{title}</h1>
      <form onSubmit={onSubmit} className="space-y-4">
        {fields.map(([name, label, type = 'text', hint]) => (
          <Field key={name} label={label} hint={hint}>
            <input className="input" type={type} required minLength={name === 'password' && title === 'Daftar' ? 8 : undefined} value={values[name] ?? ''} onChange={(e) => setValues({ ...values, [name]: e.target.value })} />
          </Field>
        ))}
        {state.error && <ErrorState error={state.error} />}
        <Button type="submit" className="w-full" loading={state.loading}>{submitLabel}</Button>
      </form>
      <p className="mt-4 text-center text-sm text-stone-600">{footer}</p>
    </main>
  );
}

export const Login = () => (
  <AuthForm
    key="login"
    title="Masuk"
    submit={api.login}
    submitLabel="Masuk"
    fields={[['email', 'Email', 'email', USE_MOCK && 'Akun contoh: admin@kantin.test'], ['password', 'Password', 'password', USE_MOCK && 'Password contoh: kantin123']]}
    footer={<>Belum punya akun? <Link to="/register" className="underline">Daftar</Link></>}
  />
);

export const Register = () => (
  <AuthForm
    key="register"
    title="Daftar"
    submit={api.register}
    submitLabel="Daftar"
    fields={[['nama', 'Nama'], ['email', 'Email', 'email'], ['password', 'Password', 'password', 'Minimal 8 karakter'], ['konfirmasi', 'Ulangi password', 'password'], ['kode_undangan', 'Kode undangan', 'text', USE_MOCK ? 'Kode contoh: BAIIQ2026' : 'Minta ke pemilik kantin']]}
    footer={<>Sudah punya akun? <Link to="/login" className="underline">Masuk</Link></>}
  />
);
