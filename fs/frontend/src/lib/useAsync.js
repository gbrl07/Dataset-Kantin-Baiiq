import { useCallback, useEffect, useRef, useState } from 'react';

/** Ambil data + state loading/error. `pollMs` untuk refresh berkala (rekap dapur). */
export function useAsync(fn, deps, pollMs) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const latest = useRef(0);
  const run = useCallback(async (silent) => {
    const id = (latest.current += 1);
    if (!silent) setState({ data: null, error: null, loading: true });
    try {
      const data = await fn();
      if (id === latest.current) setState({ data, error: null, loading: false });
    } catch (error) {
      if (id === latest.current) setState((s) => ({ data: silent ? s.data : null, error, loading: false }));
    }
  }, deps); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    run();
    if (!pollMs) return undefined;
    const t = setInterval(() => run(true), pollMs);
    return () => clearInterval(t);
  }, [run, pollMs]);

  return { ...state, reload: () => run(true) };
}
