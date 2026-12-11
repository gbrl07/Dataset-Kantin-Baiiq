import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // izinkan import data KPI DS langsung dari ds/ (tanpa menyalin file)
  server: { port: 5173, fs: { allow: ['../../..'] } },
});
