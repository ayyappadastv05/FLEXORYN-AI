import InstallPrompt from '../components/InstallPrompt.jsx';
import { useEffect, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { LogOut, Menu, X } from 'lucide-react';
import { ROLE_LABEL, useAuth } from '../auth/AuthContext.jsx';
import NotificationBell from './NotificationBell.jsx';
import ThemeToggle from '../theme/ThemeToggle.jsx';
import { cx } from '../components/ui.jsx';
import { useFetch } from '../hooks/useApi.js';

/** The Flexoryn AI mark: a speed-italic "F" (strength) with a four-point spark (the AI). Same artwork as /favicon.svg and the app icons. */
export function LogoMark({ className }) {
  return (
    <svg viewBox="0 0 64 64" className={className} role="img" aria-label="Flexoryn AI">
      <rect width="64" height="64" fill="#c3f400" />
      <g fill="#0a0a0a"><path d="M9.51 51.00 L17.49 13.00 L47.49 13.00 L45.49 22.50 L26.00 22.50 L24.73 28.50 L38.23 28.50 L36.34 37.50 L22.84 37.50 L20.01 51.00Z"/><path d="M47.00 32.00 L48.24 38.76 L55.00 40.00 L48.24 41.24 L47.00 48.00 L45.76 41.24 L39.00 40.00 L45.76 38.76Z"/></g>
    </svg>
  );
}

export function Logo({ className }) {
  return (
    <Link to="/" className={cx('flex items-center gap-2.5', className)}>
      <LogoMark className="h-9 w-9 rounded-[10px] shadow-glow" />
      <span className="h-display text-xl tracking-wider text-ink-100">FLEXORYN <span className="text-lime-400">AI</span></span>
    </Link>
  );
}

/** Sidebar + top bar used by every portal. `nav` is [{to, label, icon, end?, group?}]. */
export default function AppShell({ nav, children }) {
  const { user, role, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  const unread = useFetch('/api/chat/unread/', { enabled: nav.some((n) => n.chat), interval: 15000 }).data?.unread || 0;
  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [loc.pathname]);

  const items = (
    <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-4" aria-label="Main">
      {nav.map((n, i) => (
        <div key={n.to}>
          {n.group && n.group !== nav[i - 1]?.group && <p className="px-3 pb-1 pt-4 text-[11px] font-semibold uppercase tracking-wider text-ink-500">{n.group}</p>}
          <NavLink to={n.to} end={n.end} className={({ isActive }) => cx('flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition', isActive ? 'bg-brand-500/20 text-ink-100 ring-1 ring-brand-500/40' : 'text-ink-300 hover:bg-navy-700/60 hover:text-ink-100')}>
            <n.icon className="h-[18px] w-[18px] shrink-0" />{n.label}
            {n.chat && unread > 0 && <span className="ml-auto rounded-full bg-brand-400 px-2 py-0.5 text-[11px] font-bold text-black" aria-label={`${unread} unread messages`}>{unread > 99 ? '99+' : unread}</span>}
          </NavLink>
        </div>
      ))}
    </nav>
  );
  const foot = (
    <div className="border-t border-navy-600/60 p-3">
      <InstallPrompt />
      <Link to={`/${role}/profile`} className="mb-2 flex items-center gap-3 rounded-xl px-3 py-2 hover:bg-navy-700/60">
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-500/25 text-sm font-bold text-lime-300">{(user?.full_name || '?').slice(0, 1).toUpperCase()}</span>
        <span className="min-w-0"><span className="block truncate text-sm font-semibold text-ink-100">{user?.full_name}</span><span className="block text-xs text-ink-400">{ROLE_LABEL[role]}</span></span>
      </Link>
      <button onClick={logout} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-ink-300 transition hover:bg-bad-500/15 hover:text-bad-400"><LogOut className="h-[18px] w-[18px]" />Sign out</button>
    </div>
  );

  return (
    <div className="min-h-screen lg:flex">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-navy-600/60 bg-navy-850/95 lg:flex">
        <div className="px-5 pt-5"><Logo /><p className="mt-1 pl-[46px] text-[11px] font-semibold uppercase tracking-wider text-ink-500">{ROLE_LABEL[role]} portal</p></div>
        {items}{foot}
      </aside>

      {open && <div className="fixed inset-0 z-40 bg-black/60 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={cx('fixed inset-y-0 left-0 z-50 flex w-72 max-w-[85vw] flex-col border-r border-navy-600/60 bg-navy-850 transition-transform lg:hidden', open ? 'translate-x-0' : '-translate-x-full')} aria-hidden={!open}>
        <div className="flex items-center justify-between px-5 pt-5"><Logo /><button onClick={() => setOpen(false)} className="rounded-lg p-2 text-ink-300 hover:bg-navy-700" aria-label="Close menu"><X className="h-5 w-5" /></button></div>
        {items}{foot}
      </aside>

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-navy-600/60 bg-navy-900/85 px-4 py-3 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button onClick={() => setOpen(true)} className="rounded-xl p-2 text-ink-300 hover:bg-navy-700 lg:hidden" aria-label="Open menu"><Menu className="h-5 w-5" /></button>
            <span className="h-display text-sm font-semibold text-ink-300 lg:hidden">FLEXORYN AI</span>
            <span className="hidden text-sm text-ink-400 lg:block">Welcome back, <span className="font-semibold text-ink-100">{user?.full_name?.split(' ')[0]}</span></span>
          </div>
          <div className="flex items-center gap-2"><ThemeToggle /><NotificationBell /></div>
        </header>
        <main className="mx-auto w-full max-w-7xl animate-fadeIn px-4 py-6 lg:px-8 lg:py-8">{children}</main>
      </div>
    </div>
  );
}
