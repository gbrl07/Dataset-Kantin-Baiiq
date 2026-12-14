import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react';
import { CalendarDays, Check, ChevronDown, CircleAlert, CircleCheck, Plus, X } from 'lucide-react';

const VARIANT = {
  primary: 'bg-brand text-white hover:brightness-95',
  secondary: 'border border-line bg-white text-muted hover:bg-soft',
  sky: 'bg-sky text-ink hover:brightness-95',
  soft: 'border border-line bg-soft text-ink hover:brightness-95',
  danger: 'border border-danger/50 bg-white text-danger hover:bg-red-50',
  destructive: 'bg-danger text-white hover:brightness-95',
  ghost: 'text-brand underline',
};

export function Button({ variant = 'primary', className = '', loading, children, disabled, type = 'button', ...props }) {
  return (
    <button type={type} disabled={disabled || loading} className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-4 py-2.5 font-semibold leading-tight transition disabled:opacity-50 ${VARIANT[variant]} ${className}`} {...props}>
      {loading ? 'Memproses…' : children}
    </button>
  );
}

/** Tanda + di dalam lingkaran, selalu pas di tengah. */
export const PlusCircle = ({ size = 'size-5' }) => (
  <span aria-hidden="true" className={`flex shrink-0 items-center justify-center rounded-full bg-brand text-white ${size}`}>
    <Plus className="size-[70%]" strokeWidth={3} />
  </span>
);

export const Card = ({ className = '', ...props }) => <div className={`rounded-xl border border-line bg-white p-4 ${className}`} {...props} />;

export const Field = ({ label, children, hint }) => (
  <label className="block space-y-1">
    <span className="text-sm font-semibold">{label}</span>
    {children}
    {hint && <span className="block text-xs text-muted">{hint}</span>}
  </label>
);

/** Seperti Field tapi tanpa <label>, untuk isi yang punya tombol sendiri. */
export const Group = ({ label, children }) => (
  <div className="space-y-1">
    <p className="text-sm font-semibold">{label}</p>
    {children}
  </div>
);

const TONE = {
  green: 'bg-emerald-100 text-emerald-800',
  yellow: 'bg-amber-100 text-amber-900',
  red: 'bg-red-100 text-red-800',
  gray: 'bg-lilac text-ink',
};
export const Badge = ({ tone = 'gray', children }) => <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold ${TONE[tone]}`}>{children}</span>;

export const SectionTitle = ({ children, action }) => (
  <div className="mb-2 mt-5 flex items-center justify-between gap-2">
    <h2 className="text-base font-bold">{children}</h2>
    {action}
  </div>
);

export const EmptyState = ({ title, children }) => (
  <div className="rounded-xl border-2 border-dashed border-sky p-6 text-center">
    <p className="font-semibold">{title}</p>
    {children && <div className="mt-2 text-sm text-muted">{children}</div>}
  </div>
);

export const ErrorState = ({ error, onRetry }) => (
  <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
    <p>{error.message}</p>
    {onRetry && <Button variant="danger" className="mt-3" onClick={onRetry}>Coba lagi</Button>}
  </div>
);

export const Skeleton = ({ rows = 3 }) => (
  <div className="space-y-3" aria-label="Memuat">
    {Array.from({ length: rows }, (_, i) => <div key={i} className="h-20 animate-pulse rounded-xl bg-soft" />)}
  </div>
);

/** Dropdown pengganti <select>. options: [{ value, label }] */
export function Select({ value, options, onChange, label, disabled, className = '', buttonClass = 'input' }) {
  const [open, setOpen] = useState(false);
  const root = useRef(null);
  const list = useRef(null);
  const id = useId();
  const selected = options.find((o) => o.value === value);

  useEffect(() => {
    if (!open) return undefined;
    const outside = (e) => !root.current.contains(e.target) && setOpen(false);
    document.addEventListener('pointerdown', outside);
    list.current.scrollIntoView({ block: 'nearest' });
    (list.current.querySelector('[aria-selected="true"]') ?? list.current.firstElementChild)?.focus({ preventScroll: true });
    return () => document.removeEventListener('pointerdown', outside);
  }, [open]);

  const close = () => {
    setOpen(false);
    root.current.querySelector('button').focus();
  };
  const pick = (v) => {
    close();
    if (v !== value) onChange(v);
  };
  const onKeyDown = (e) => {
    if (!open) return;
    if (e.key === 'Escape') { e.stopPropagation(); close(); }
    if (e.key === 'Tab') setOpen(false);
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const items = [...list.current.children];
    const next = items.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1);
    items[(next + items.length) % items.length].focus();
  };

  return (
    <div ref={root} className={`relative min-w-0 ${className}`} onKeyDown={onKeyDown}>
      <button type="button" aria-haspopup="listbox" aria-expanded={open} aria-controls={id} aria-label={label} disabled={disabled} onClick={() => setOpen((v) => !v)} className={`flex items-center justify-between gap-2 text-left ${buttonClass}`}>
        <span className="truncate">{selected?.label}</span>
        {!disabled && <ChevronDown aria-hidden="true" className={`size-4 shrink-0 text-brand transition ${open ? 'rotate-180' : ''}`} />}
      </button>
      {open && (
        <ul ref={list} id={id} role="listbox" aria-label={label} className="absolute left-0 top-full z-30 mt-1 max-h-60 w-full min-w-44 scroll-mb-24 overflow-y-auto rounded-xl border border-line bg-white p-1 text-sm font-medium shadow-lg">
          {options.map((o) => (
            <li key={o.value} role="option" tabIndex={-1} aria-selected={o.value === value} onClick={() => pick(o.value)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(o.value); } }} className={`flex min-h-10 cursor-pointer items-center justify-between gap-3 rounded-lg px-3 py-2 outline-none hover:bg-soft focus:bg-soft ${o.value === value ? 'font-semibold text-brand' : ''}`}>
              {o.label}
              {o.value === value && <Check aria-hidden="true" className="size-4 shrink-0" />}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** Input tanggal dengan ikon kalender yang membuka pemilih tanggal. */
export function DateInput({ className = '', ...props }) {
  const ref = useRef(null);
  return (
    <span className={`relative block ${className}`}>
      <input ref={ref} type="date" className="input !pr-11" {...props} />
      <button type="button" aria-label="Buka kalender" className="absolute inset-y-0 right-1 flex w-10 items-center justify-center text-brand" onClick={() => (ref.current.showPicker ? ref.current.showPicker() : ref.current.focus())}>
        <CalendarDays aria-hidden="true" className="size-5" />
      </button>
    </span>
  );
}

/** Pop up di tengah layar. */
export function Modal({ title, onClose, children }) {
  const box = useRef(null);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const previous = document.activeElement;
    box.current.focus();
    const onKey = (e) => e.key === 'Escape' && close.current();
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('keydown', onKey);
      previous?.focus?.();
    };
  }, []);
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-5" onClick={onClose}>
      <div ref={box} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title} className="max-h-[85dvh] w-full max-w-sm overflow-y-auto rounded-2xl bg-white p-5 outline-none" onClick={(e) => e.stopPropagation()}>
        <div className="flex justify-end">
          <button type="button" aria-label="Tutup" className="-mr-2 -mt-2 flex size-9 items-center justify-center" onClick={onClose}><X aria-hidden="true" className="size-5" /></button>
        </div>
        <h2 className="mb-3 text-center text-base font-bold">{title}</h2>
        {children}
      </div>
    </div>
  );
}

const ToastContext = createContext(() => {});
export const useToast = () => useContext(ToastContext);

const ConfirmContext = createContext(async () => false);
/** const ok = await confirm({ title, message, yes, no, danger }) */
export const useConfirm = () => useContext(ConfirmContext);

export function ToastProvider({ children }) {
  const [toast, setToast] = useState(null);
  const [ask, setAsk] = useState(null);
  const show = useCallback((message, tone = 'ok') => {
    const id = Date.now();
    setToast({ id, message, tone });
    setTimeout(() => setToast((t) => (t?.id === id ? null : t)), 4000);
  }, []);
  const confirm = useCallback((options) => new Promise((resolve) => setAsk({ ...options, resolve })), []);
  const answer = (value) => {
    ask.resolve(value);
    setAsk(null);
  };
  const Icon = toast?.tone === 'error' ? CircleAlert : CircleCheck;
  return (
    <ToastContext.Provider value={show}>
      <ConfirmContext.Provider value={confirm}>
        {children}
        {ask && (
          <Modal title={ask.title} onClose={() => answer(false)}>
            {ask.message && <p className="mb-4 text-center text-sm text-muted">{ask.message}</p>}
            <div className="flex gap-3">
              <Button variant="secondary" className="flex-1 !px-2 text-sm" onClick={() => answer(false)}>{ask.no ?? 'Batal'}</Button>
              <Button variant={ask.danger ? 'destructive' : 'primary'} className="flex-1 !px-2 text-sm" onClick={() => answer(true)}>{ask.yes ?? 'Ya'}</Button>
            </div>
          </Modal>
        )}
        {toast && (
          <div role="status" className={`fixed inset-x-4 bottom-24 z-50 mx-auto flex max-w-sm items-center gap-2 rounded-xl p-3 text-sm font-medium text-white shadow-lg ${toast.tone === 'error' ? 'bg-red-700' : 'bg-emerald-700'}`}>
            <Icon aria-hidden="true" className="size-5 shrink-0" />
            {toast.message}
          </div>
        )}
      </ConfirmContext.Provider>
    </ToastContext.Provider>
  );
}
