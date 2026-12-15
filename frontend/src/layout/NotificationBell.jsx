import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bell, CheckCheck } from 'lucide-react';
import { api, asList } from '../api/client.js';
import { useFetch } from '../hooks/useApi.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { resolveLink } from '../lib/links.js';
import { ago } from '../lib/format.js';
import { cx } from '../components/ui.jsx';

/** Bell with an unread count that refreshes every 30 seconds. Opening it shows the latest alerts. */
export default function NotificationBell() {
  const { role } = useAuth();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const count = useFetch('/api/notifications/unread-count/', { interval: 30000 });
  const list = useFetch('/api/notifications/', { params: { page_size: 8 }, enabled: open });
  const unread = count.data?.unread ?? count.data?.count ?? 0;

  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    const esc = (e) => e.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', close); document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc); };
  }, [open]);

  const go = async (n) => {
    setOpen(false);
    if (!n.is_read) { try { await api.post(`/api/notifications/${n.id}/read/`); count.reload(); } catch { /* ignore */ } }
    const to = resolveLink(n.link, role);
    if (to) nav(to);
  };
  const readAll = async () => { try { await api.post('/api/notifications/read-all/'); count.reload(); list.reload(); } catch { /* ignore */ } };
  const rows = asList(list.data);

  return (
    <div className="relative" ref={box}>
      <button onClick={() => setOpen((o) => !o)} className="relative rounded-xl p-2.5 text-ink-300 transition hover:bg-navy-700/70 hover:text-ink-100" aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`} aria-expanded={open}>
        <Bell className="h-5 w-5" />
        {unread > 0 && <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-bad-600 px-1 text-[10px] font-bold text-white">{unread > 99 ? '99+' : unread}</span>}
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-2 w-[min(92vw,22rem)] animate-fadeIn overflow-hidden rounded-2xl border border-navy-500/70 bg-navy-800 shadow-card">
          <div className="flex items-center justify-between border-b border-navy-600/60 px-4 py-3">
            <p className="font-semibold text-ink-100">Notifications</p>
            <button onClick={readAll} className="inline-flex items-center gap-1 text-xs font-medium text-lime-300 hover:text-ink-100"><CheckCheck className="h-3.5 w-3.5" />Mark all read</button>
          </div>
          <div className="max-h-96 overflow-y-auto">
            {list.loading && !list.data ? <p className="p-4 text-sm text-ink-400">Loading...</p>
              : rows.length === 0 ? <p className="p-6 text-center text-sm text-ink-400">You are all caught up.</p>
                : rows.map((n) => (
                  <button key={n.id} onClick={() => go(n)} className={cx('block w-full border-b border-navy-600/40 px-4 py-3 text-left transition hover:bg-navy-700/60', !n.is_read && 'bg-brand-500/5')}>
                    <div className="flex items-start gap-2">
                      {!n.is_read && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-400" />}
                      <div className="min-w-0"><p className="truncate text-sm font-semibold text-ink-100">{n.title}</p><p className="line-clamp-2 text-xs text-ink-300">{n.message}</p><p className="mt-1 text-[11px] text-ink-500">{ago(n.created_at)}</p></div>
                    </div>
                  </button>
                ))}
          </div>
          <Link to={`/${role}/notifications`} onClick={() => setOpen(false)} className="block border-t border-navy-600/60 px-4 py-2.5 text-center text-xs font-semibold text-lime-300 hover:text-ink-100">View all</Link>
        </div>
      )}
    </div>
  );
}
