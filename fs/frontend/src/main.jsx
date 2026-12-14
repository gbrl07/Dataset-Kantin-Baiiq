import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { ToastProvider } from './components/ui';
import '@fontsource-variable/plus-jakarta-sans';
import './index.css';

// scroll mouse di atas input angka jangan sampai mengubah nilainya (mis. harga 3000 jadi 2997)
document.addEventListener('wheel', () => document.activeElement?.type === 'number' && document.activeElement.blur(), { passive: true });

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <ToastProvider>
        <App />
      </ToastProvider>
    </BrowserRouter>
  </StrictMode>,
);
