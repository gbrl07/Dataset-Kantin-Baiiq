import { createContext, useCallback, useContext, useState } from 'react';

const VARIANT = {
  primary: 'bg-orange-700 text-white hover:bg-orange-800',
  secondary: 'border border-stone-300 bg-white text-stone-800 hover:bg-stone-100',
  danger: 'border border-red-300 bg-white text-red-700 hover:bg-red-50',
  ghost: 'text-orange-800 underline',
};

export function Button({ variant = 'primary', className = '', loading, children, disabled, type = 'button', ...props }) {
  return (
    <button type={type} disabled={disabled || loading} className={`min-h-11 rounded-xl px-4 py-2.5 font-semibold transition disabled:opacity-50 ${VARIANT[variant]} ${className}`} {...props}>
      {loading ? 'Memproses…' : children}
    </button>
  );
}

export const Card = ({ className = '', ...props }) => <div className={`rounded-2xl border border-stone-200 bg-white p-4 shadow-sm ${className}`} {...props} />;

export const Field = ({ label, children, hint }) => (
  <label className="block space-y-1">
    <span className="text-sm font-medium text-stone-700">{label}</span>
    {children}
    {hint && <span className="block text-xs text-stone-500">{hint}</span>}
  </label>
);

const TONE = {
  green: 'bg-emerald-100 text-emerald-800',
  yellow: 'bg-amber-100 text-amber-900',
  red: 'bg-red-100 text-red-800',
  gray: 'bg-stone-200 text-stone-700',
};
export const Badge = ({ tone = 'gray', children }) => <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-semibold ${TONE[tone]}`}>{children}</span>;

export const SectionTitle = ({ children, action }) => (
  <div className="mb-2 mt-5 flex items-center justify-between gap-2">
    <h2 className="text-lg font-bold">{children}</h2>
    {action}
  </div>
);

export const EmptyState = ({ title, children }) => (
  <div className="rounded-2xl border-2 border-dashed border-stone-300 p-6 text-center">
    <p className="font-semibold text-stone-700">{title}</p>
    {children && <div className="mt-2 text-sm text-stone-500">{children}</div>}
  </div>
);

export const ErrorState = ({ error, onRetry }) => (
  <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
    <p>{error.message}</p>
    {onRetry && <Button variant="danger" className="mt-3" onClick={onRetry}>Coba lagi</Button>}
  </div>
);

export const Skeleton = ({ rows = 3 }) => (
  <div className="space-y-3" aria-label="Memuat">
    {Array.from({ length: rows }, (_, i) => <div key={i} className="h-20 animate-pulse rounded-2xl bg-stone-200" />)}
  </div>
);

export function Sheet({ title, onClose, children }) {
  return (
    <div className="fixed inset-0 z-30 flex items-end justify-center bg-black/40" onClick={onClose}>
      <div role="dialog" aria-modal="true" aria-label={title} className="max-h-[85dvh] w-full max-w-md overflow-y-auto rounded-t-3xl bg-white p-5" onClick={(e) => e.stopPropagation()}>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-bold">{title}</h2>
          <button aria-label="Tutup" className="size-11 text-2xl" onClick={onClose}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

const ToastContext = createContext(() => {});
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }) {
  const [toast, setToast] = useState(null);
  const show = useCallback((message, tone = 'ok') => {
    const id = Date.now();
    setToast({ id, message, tone });
    setTimeout(() => setToast((t) => (t?.id === id ? null : t)), 4000);
  }, []);
  return (
    <ToastContext.Provider value={show}>
      {children}
      {toast && (
        <div role="status" className={`fixed inset-x-4 top-4 z-40 mx-auto max-w-sm rounded-xl p-3 text-sm font-medium text-white shadow-lg ${toast.tone === 'error' ? 'bg-red-700' : 'bg-emerald-700'}`}>
          {toast.message}
        </div>
      )}
    </ToastContext.Provider>
  );
}
