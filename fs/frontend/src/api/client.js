import axios from 'axios';
import { mockAdapter } from './mock/adapter';

export const USE_MOCK = (import.meta.env.VITE_USE_MOCK ?? 'true') !== 'false';
export const TOKEN_KEY = 'kb_token';

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:3000/api',
  timeout: 20000,
  // mode mock: request tidak keluar dari browser, tapi alur Axios tetap sama
  ...(USE_MOCK ? { adapter: mockAdapter } : {}),
});

client.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export class ApiError extends Error {
  constructor(message, code, status) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

// buka bungkus {success, data} / {success:false, error}
client.interceptors.response.use(
  (res) => res.data.data,
  (err) => {
    const status = err.response?.status;
    const body = err.response?.data?.error;
    if (status === 401 && !err.config.url.startsWith('/auth/')) {
      localStorage.removeItem(TOKEN_KEY);
      window.location.assign('/login');
    }
    throw new ApiError(body?.message ?? 'Tidak bisa terhubung ke server. Cek koneksi lalu coba lagi.', body?.code ?? 'NETWORK', status);
  },
);

export default client;
