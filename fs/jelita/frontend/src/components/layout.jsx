import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { api } from '../api';
import { TOKEN_KEY, USE_MOCK } from '../api/client';
import { todayWIB } from '../lib/format';
import { useAsync } from '../lib/useAsync';

const ICON = {
  beranda: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  pesanan: 'M7 3h10a1 1 0 011 1v16a1 1 0 01-1 1H7a1 1 0 01-1-1V4a1 1 0 011-1zM11 18h2',
  rekap: 'M6 3h12v18H6zM9 8h6M9 12h6M9 16h4',
  analitik: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
};
const TABS = [['beranda', 'Beranda'], ['pesanan', 'Pesanan'], ['rekap', 'Rekap'], ['analitik', 'Analitik']];

export function AppLayout() {
  const { pathname } = useLocation();
  const authed = Boolean(localStorage.getItem(TOKEN_KEY));
  // badge antrean "Perlu Dicek", diperbarui tiap pindah halaman
  const { data } = useAsync(() => (authed ? api.getOrders({ status: 'needs_review' }) : Promise.resolve(null)), [pathname]);
  if (!authed) return <Navigate to="/login" replace />;
  const pending = data?.total ?? 0;

  return (
    <div className="pb-24">
      {USE_MOCK && <p className="bg-amber-100 px-4 py-1 text-center text-xs text-amber-900">Mode contoh: data tiruan, belum tersambung ke backend</p>}
      <Outlet />
      <nav className="fixed inset-x-0 bottom-0 z-20 mx-auto grid max-w-md grid-cols-4 border-t border-stone-200 bg-white pb-[env(safe-area-inset-bottom)]">
        {TABS.map(([key, label]) => (
          <NavLink key={key} to={`/${key}`} className={({ isActive }) => `relative flex flex-col items-center gap-1 py-2 text-xs font-medium ${isActive ? 'text-orange-700' : 'text-stone-500'}`}>
            <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={ICON[key]} /></svg>
            {label}
            {key === 'pesanan' && pending > 0 && <span className="absolute right-6 top-1 rounded-full bg-red-600 px-1.5 text-[10px] font-bold text-white">{pending}</span>}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

export function PageHeader({ title, subtitle, back, action }) {
  const navigate = useNavigate();
  return (
    <header className="flex items-start gap-2 px-4 pt-4">
      {back && <button aria-label="Kembali" className="-ml-2 size-10 text-2xl" onClick={() => navigate(-1)}>←</button>}
      <div className="flex-1">
        <h1 className="text-2xl font-bold">{title}</h1>
        {subtitle && <p className="text-sm text-stone-500">{subtitle}</p>}
      </div>
      {action}
    </header>
  );
}

export function LogoutButton() {
  const navigate = useNavigate();
  return (
    <button className="text-sm font-medium text-stone-500 underline" onClick={() => { localStorage.removeItem(TOKEN_KEY); navigate('/'); }}>
      Keluar
    </button>
  );
}

export const AddButton = ({ to = '/menu/input', date = todayWIB() }) => (
  <Link to={`${to}?tanggal=${date}`} aria-label="Tambah menu" className="inline-flex min-h-10 shrink-0 items-center gap-1 whitespace-nowrap rounded-xl bg-orange-700 px-3 text-sm font-semibold text-white hover:bg-orange-800">+ Tambah</Link>
);
