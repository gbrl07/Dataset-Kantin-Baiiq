import { Navigate, Route, Routes } from 'react-router-dom';
import { AppLayout } from './components/layout';
import { Landing, Login, Register } from './pages/auth';
import Beranda from './pages/Beranda';
import Menu from './pages/Menu';
import MenuInput from './pages/MenuInput';
import Pesanan from './pages/Pesanan';
import Review from './pages/Review';
import Detail from './pages/Detail';
import Rekap from './pages/Rekap';
import Analitik from './pages/Analitik';
import Profil from './pages/Profil';

export default function App() {
  return (
    <div className="mx-auto min-h-dvh max-w-md bg-white shadow-xl">
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route element={<AppLayout />}>
          <Route path="/beranda" element={<Beranda />} />
          <Route path="/menu" element={<Menu />} />
          <Route path="/menu/input" element={<MenuInput />} />
          <Route path="/pesanan" element={<Pesanan />} />
          <Route path="/pesanan/baru/review" element={<Review />} />
          <Route path="/pesanan/:id/review" element={<Review />} />
          <Route path="/pesanan/:id" element={<Detail />} />
          <Route path="/rekap" element={<Rekap />} />
          <Route path="/analitik" element={<Analitik />} />
          <Route path="/profil" element={<Profil />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}
