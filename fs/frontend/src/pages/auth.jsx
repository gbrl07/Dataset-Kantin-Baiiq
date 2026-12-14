import { useState } from 'react';
import { ArrowLeft } from 'lucide-react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import nasiLemak from '../assets/nasi-lemak.png';
import { api } from '../api';
import { TOKEN_KEY, USE_MOCK } from '../api/client';
import { Brand } from '../components/layout';
import { Button, ErrorState, Field } from '../components/ui';

export function Landing() {
  if (localStorage.getItem(TOKEN_KEY)) return <Navigate to="/beranda" replace />;
  return (
    <main className="flex min-h-dvh flex-col items-center px-8 pb-10 pt-20 text-center">
      <h1><Brand className="text-4xl" /></h1>
      <img src={nasiLemak} alt="Nasi lemak dengan lauk" className="mt-6 w-full max-w-[16rem]" />
      <Link to="/login" className="mt-12 w-full rounded-xl bg-sky py-3 font-semibold hover:brightness-95">Masuk</Link>
      <p className="mt-4 text-sm">Belum punya akun? <Link to="/register" className="text-brand">Daftar di sini</Link></p>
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
    <main className="flex min-h-dvh flex-col px-8 pb-10 pt-6">
      <Link to="/" className="-ml-3 flex size-9 items-center justify-center" aria-label="Kembali"><ArrowLeft aria-hidden="true" className="size-5" /></Link>
      <div className="mb-8 mt-6 text-center"><Brand className="text-4xl" /></div>
      <h1 className="sr-only">{title}</h1>
      <form onSubmit={onSubmit} className="space-y-4">
        {fields.map(([name, label, type = 'text', hint]) => (
          <Field key={name} label={label} hint={hint}>
            <input className="input" type={type} required minLength={name === 'password' && title === 'Daftar' ? 8 : undefined} value={values[name] ?? ''} onChange={(e) => setValues({ ...values, [name]: e.target.value })} />
          </Field>
        ))}
        {state.error && <ErrorState error={state.error} />}
        <div className="pt-3"><Button type="submit" variant="sky" className="w-full" loading={state.loading}>{submitLabel}</Button></div>
      </form>
      <p className="mt-4 text-center text-sm">{footer}</p>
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
    footer={<>Belum punya akun? <Link to="/register" className="text-brand">Daftar di sini</Link></>}
  />
);

export const Register = () => (
  <AuthForm
    key="register"
    title="Daftar"
    submit={api.register}
    submitLabel="Daftar Akun"
    fields={[['nama', 'Nama'], ['email', 'Email', 'email'], ['password', 'Password', 'password', 'Minimal 8 karakter'], ['konfirmasi', 'Konfirmasi Password', 'password'], ['kode_undangan', 'Kode Undangan', 'text', USE_MOCK ? 'Kode contoh: BAIIQ2026' : 'Minta ke pemilik kantin']]}
    footer={<>Sudah punya akun? <Link to="/login" className="text-brand">Masuk</Link></>}
  />
);
