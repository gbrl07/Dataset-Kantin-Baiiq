import { useState } from 'react';
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { ArrowLeft, ChartNoAxesColumn, ClipboardList, LayoutGrid, LogOut, Plus, Smartphone, User } from 'lucide-react';
import tudungSaji from '../assets/tudung-saji.png';
import { api } from '../api';
import { TOKEN_KEY, USE_MOCK } from '../api/client';
import { todayWIB } from '../lib/format';
import { useAsync } from '../lib/useAsync';

const TABS = [['beranda', 'Beranda', LayoutGrid], ['pesanan', 'Pesanan', Smartphone], ['rekap', 'Rekap', ClipboardList], ['analitik', 'Analitik', ChartNoAxesColumn]];

const tabClass = (active) => `relative flex flex-col items-center gap-1 py-2 text-xs font-medium ${active ? 'text-brand' : 'text-muted'}`;

/** Ikon Profile membuka pop up: lihat profil atau logout. */
function ProfileTab() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    navigate('/');
  };
  return (
    <div className="flex flex-col">
      {open && (
        <>
          <button type="button" aria-label="Tutup menu profil" className="fixed inset-0 cursor-default" onClick={() => setOpen(false)} />
          <div role="menu" className="absolute bottom-full right-3 mb-2 w-40 overflow-hidden rounded-xl border border-line bg-white text-sm font-semibold shadow-lg">
            <Link role="menuitem" to="/profil" className="flex items-center gap-2 px-4 py-3 hover:bg-soft" onClick={() => setOpen(false)}><User aria-hidden="true" className="size-4" />Lihat Profile</Link>
            <button type="button" role="menuitem" className="flex w-full items-center gap-2 border-t border-lilac px-4 py-3 text-left text-danger hover:bg-red-50" onClick={logout}><LogOut aria-hidden="true" className="size-4" />Logout</button>
          </div>
        </>
      )}
      <button type="button" aria-haspopup="menu" aria-expanded={open} className={tabClass(open || pathname === '/profil')} onClick={() => setOpen((v) => !v)}>
        <User aria-hidden="true" className="size-6" />
        Profile
      </button>
    </div>
  );
}

export function AppLayout() {
  const { pathname } = useLocation();
  const authed = Boolean(localStorage.getItem(TOKEN_KEY));
  // badge antrean "Perlu Dicek", diperbarui tiap pindah halaman
  const { data } = useAsync(() => (authed ? api.getOrders({ status: 'needs_review' }) : Promise.resolve(null)), [pathname]);
  if (!authed) return <Navigate to="/login" replace />;
  const pending = data?.total ?? 0;

  return (
    <div className="pb-28">
      {USE_MOCK && <p className="bg-amber-100 px-4 py-1 text-center text-xs text-amber-900">Mode contoh: data tiruan, belum tersambung ke backend</p>}
      <Outlet />
      <nav className="fixed inset-x-0 bottom-0 z-20 mx-auto grid max-w-md grid-cols-5 border-t border-lilac bg-white pb-[env(safe-area-inset-bottom)]">
        {TABS.map(([key, label, Icon]) => (
          <NavLink key={key} to={`/${key}`} className={({ isActive }) => tabClass(isActive || (key === 'beranda' && pathname.startsWith('/menu')))}>
            <Icon aria-hidden="true" className="size-6" />
            {label}
            {key === 'pesanan' && pending > 0 && <span className="absolute right-4 top-1 rounded-full bg-danger px-1.5 text-[10px] font-bold text-white">{pending}</span>}
          </NavLink>
        ))}
        <ProfileTab />
      </nav>
    </div>
  );
}

export const Brand = ({ className = 'text-3xl' }) => (
  <p className={`font-extrabold tracking-tight [text-shadow:0_2px_3px_rgb(0_0_0/0.18)] ${className}`}>Kantin <span className="text-brand">Baiiq</span></p>
);

/** Banner menempel di atas dengan jarak putih, isinya di tengah. */
export const BrandHeader = () => (
  <div className="sticky top-0 z-10 bg-white px-4 pb-2 pt-5">
    <div className="bg-banner flex items-center justify-center gap-4 rounded-xl px-3 py-4">
      <img src={tudungSaji} alt="" className="w-[clamp(4.5rem,21vw,6rem)] shrink-0" />
      <div>
        <Brand className="text-[clamp(1.6rem,7.6vw,2.1rem)] leading-tight" />
        <p className="text-[clamp(0.65rem,2.9vw,0.8rem)]">Satu chat, semua pesanan tercatat</p>
      </div>
    </div>
  </div>
);

/** Banner + judul halaman. */
export function PageHeader({ title, subtitle, back }) {
  const navigate = useNavigate();
  return (
    <>
      <BrandHeader />
      <div className="flex items-center gap-2 px-4 pt-3">
        {back && <button type="button" aria-label="Kembali" className="-ml-2 flex size-9 shrink-0 items-center justify-center" onClick={() => navigate(-1)}><ArrowLeft aria-hidden="true" className="size-5" /></button>}
        <div>
          <h1 className="text-lg font-bold">{title}</h1>
          {subtitle && <p className="text-sm text-muted">{subtitle}</p>}
        </div>
      </div>
    </>
  );
}

export const AddButton = ({ date = todayWIB() }) => (
  <Link to={`/menu/input?tanggal=${date}`} aria-label="Tambah menu" className="flex size-10 shrink-0 items-center justify-center rounded-full bg-brand text-white hover:brightness-95"><Plus aria-hidden="true" className="size-6" strokeWidth={2.75} /></Link>
);
