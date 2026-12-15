import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, asList, errMsg } from '../api/client.js';
import { useToast } from '../components/Toast.jsx';

/** GET a URL. `data` is null until it arrives. Call reload() after a change. Pass enabled:false to wait. */
export function useFetch(url, { params, enabled = true, interval } = {}) {
  const [state, setState] = useState({ data: null, loading: enabled && Boolean(url), error: null });
  const [tick, setTick] = useState(0);
  const key = `${url}|${JSON.stringify(params || {})}`;
  useEffect(() => {
    if (!enabled || !url) return undefined;
    let live = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    api.get(url, { params }).then((r) => live && setState({ data: r.data, loading: false, error: null })).catch((e) => live && setState({ data: null, loading: false, error: e }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, enabled, tick]);
  useEffect(() => {
    if (!interval || !enabled) return undefined;
    const t = setInterval(() => setTick((n) => n + 1), interval);
    return () => clearInterval(t);
  }, [interval, enabled]);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  return { ...state, reload };
}

/** Paginated list with filters. rows is always an array. */
export function useList(url, { pageSize = 25, filters = {}, enabled = true } = {}) {
  const [page, setPage] = useState(1);
  const fkey = JSON.stringify(filters);
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } setPage(1); }, [fkey]);
  const params = useMemo(() => {
    const p = { page, page_size: pageSize };
    Object.entries(filters).forEach(([k, v]) => { if (v !== '' && v !== null && v !== undefined && v !== 'all') p[k] = v; });
    return p;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, pageSize, fkey]);
  const q = useFetch(url, { params, enabled });
  const rows = asList(q.data);
  const count = Array.isArray(q.data) ? q.data.length : q.data?.count ?? rows.length;
  return { rows, count, page, setPage, pageSize, loading: q.loading, error: q.error, reload: q.reload, raw: q.data };
}

/** Run a change: [run, busy] = useAction(); run(() => api.post(...), { success: 'Saved', onDone }). Errors become a toast. */
export function useAction() {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const run = useCallback(async (fn, { success, onDone, onError, silent } = {}) => {
    setBusy(true);
    try {
      const r = await fn();
      if (success) toast.success(typeof success === 'function' ? success(r) : success);
      onDone?.(r);
      return r ?? true;
    } catch (e) {
      if (!silent) toast.error(errMsg(e));
      onError?.(e);
      return null;
    } finally { setBusy(false); }
  }, [toast]);
  return [run, busy];
}

/** Fetch an image that needs the bearer token and expose it as an object URL. */
export function useBlobUrl(path, enabled = true) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    if (!path || !enabled) return undefined;
    let live = true; let href = null;
    api.get(path, { responseType: 'blob' }).then((r) => { if (live) { href = URL.createObjectURL(r.data); setUrl(href); } }).catch(() => live && setUrl(null));
    return () => { live = false; if (href) URL.revokeObjectURL(href); };
  }, [path, enabled]);
  return url;
}

export function useDebounced(value, ms = 350) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}
