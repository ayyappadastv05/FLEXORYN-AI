import axios from 'axios';

const KEY = 'fitnexa.tokens';
const BASE_KEY = 'flexoryn.apiBase';

/** Where the API lives. On the website it is the same address as the page (empty). In the Android app there is no "same address", so the
 *  server address is typed once on the sign-in screen and remembered. A build can also bake one in with VITE_API_BASE_URL. */
export const apiBase = {
  get() { const fallback = import.meta.env.PROD ? 'https://flexoryn-ai.onrender.com' : ''; try { return localStorage.getItem(BASE_KEY) || import.meta.env.VITE_API_BASE_URL || fallback; } catch { return import.meta.env.VITE_API_BASE_URL || fallback; } },
  set(url) { try { if (url) localStorage.setItem(BASE_KEY, url.replace(/\/+$/, '')); else localStorage.removeItem(BASE_KEY); } catch { /* storage blocked */ } },
};
const BASE = '';   // kept so older references still compile; the live value is apiBase.get()

/** Tokens live in localStorage so a refresh keeps you signed in. Access tokens are short lived and the refresh token rotates. */
export const tokens = {
  get() { try { return JSON.parse(localStorage.getItem(KEY)) || null; } catch { return null; } },
  set(t) { try { localStorage.setItem(KEY, JSON.stringify(t)); } catch { /* storage blocked */ } },
  clear() { try { localStorage.removeItem(KEY); } catch { /* storage blocked */ } },
};

export const api = axios.create({ timeout: 30000 });

api.interceptors.request.use((cfg) => {
  cfg.baseURL = apiBase.get();
  const t = tokens.get();
  if (t?.access) cfg.headers.Authorization = `Bearer ${t.access}`;
  return cfg;
});

let refreshing = null;
api.interceptors.response.use(
  (r) => r,
  async (err) => {
    const { config, response } = err;
    const isAuthCall = ['/api/auth/login', '/api/auth/refresh', '/api/auth/otp/', '/api/auth/demo-login'].some((u) => config?.url?.includes(u));
    if (response?.status === 401 && config && !config._retry && !isAuthCall) {
      const t = tokens.get();
      if (t?.refresh) {
        config._retry = true;
        try {
          refreshing = refreshing || axios.post(`${apiBase.get()}/api/auth/refresh/`, { refresh: t.refresh }).finally(() => { refreshing = null; });
          const { data } = await refreshing;
          tokens.set({ access: data.access, refresh: data.refresh || t.refresh });
          config.headers.Authorization = `Bearer ${data.access}`;
          return api(config);
        } catch {
          tokens.clear();
          window.dispatchEvent(new Event('fitnexa:logout'));
        }
      }
    }
    return Promise.reject(err);
  }
);

/** One readable sentence for any failed request. */
export function errMsg(e, fallback = 'Something went wrong. Please try again.') {
  if (!e) return fallback;
  if (!e.response) return e.code === 'ECONNABORTED' ? 'The server took too long to answer. Please try again.' : 'Cannot reach the server. Check your connection and try again.';
  const d = e.response.data;
  if (e.response.status === 429) return 'Too many attempts. Please wait a minute and try again.';
  if (e.response.status === 403 && !d?.detail) return 'Your role is not allowed to do this.';
  if (d?.detail) return typeof d.detail === 'string' ? d.detail : fallback;
  if (typeof d === 'string' && d.length < 200) return d;
  return fallback;
}

export const fieldErrors = (e) => e?.response?.data?.errors || {};
/** Lists come back either as a plain array or as a paginated {count, results} object. */
export const asList = (d) => (Array.isArray(d) ? d : d?.results ?? []);
export const absUrl = (path) => (path?.startsWith('http') ? path : `${apiBase.get()}${path || ''}`);

/** Download a file that needs the bearer token (CSV reports, QR images). */
export async function downloadFile(url, filename, params) {
  const res = await api.get(url, { params, responseType: 'blob' });
  const href = URL.createObjectURL(res.data);
  const a = document.createElement('a');
  a.href = href; a.download = filename; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 2000);
}
