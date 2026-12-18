import { useState } from 'react';
import ServerSettings from '../../components/ServerSettings.jsx';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { Dumbbell, LogIn, UserCog, Users, Wrench } from 'lucide-react';
import { ROLES, ROLE_LABEL, homeFor, useAuth } from '../../auth/AuthContext.jsx';
import useAuthConfig from '../../auth/useAuthConfig.js';
import { errMsg, fieldErrors } from '../../api/client.js';
import { Button, Field, Input, Note, cx } from '../../components/ui.jsx';
import { Logo } from '../../layout/AppShell.jsx';
import ThemeToggle from '../../theme/ThemeToggle.jsx';

const ICON = { client: Dumbbell, trainer: Users, maintenance: Wrench, admin: UserCog };

export default function Login() {
  const { user, login, demoLogin } = useAuth();
  const config = useAuthConfig();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const wanted = ROLES.includes(sp.get('portal')) ? sp.get('portal') : 'client';
  const [portal, setPortal] = useState(wanted);
  const [value, setValue] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const next = sp.get('next');
  const safeNext = next && next.startsWith('/') && !next.startsWith('//') ? next : null;
  if (user) return <Navigate to={safeNext || homeFor(user.role)} replace />;
  const done = (u) => nav(safeNext || homeFor(u.role), { replace: true });
  const run = async (fn, fallback) => { setError(''); setBusy(true); try { return await fn(); } catch (x) { setError(fieldErrors(x).email?.[0] || errMsg(x, fallback)); return null; } finally { setBusy(false); } };
  const signIn = async (e) => { e.preventDefault(); const u = await run(() => login(value.trim(), password, portal), 'Could not sign in. Check your email and password.'); if (u) done(u); };
  const demo = async (role) => { setPortal(role); const u = await run(() => demoLogin(role), 'Demo sign-in is unavailable. Check that demo data is loaded on the server.'); if (u) done(u); };
  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="fixed right-4 top-4 z-20"><ThemeToggle /></div>
      <div className="w-full max-w-md">
        <div className="mb-8 text-center"><Logo className="justify-center" /><h1 className="h-display mt-6 text-3xl font-bold text-ink-100">Sign in to Flexoryn AI</h1><p className="mt-1 text-xs font-semibold uppercase tracking-[0.2em] text-lime-300">AI-Powered Smart Gym Management System</p></div>
        <div className="card p-6">
          <div className="mb-5 grid grid-cols-4 gap-1.5" role="tablist" aria-label="Portal">
            {ROLES.map((r) => { const I = ICON[r]; return <button key={r} role="tab" aria-selected={portal === r} onClick={() => { setPortal(r); setError(''); }} className={cx('flex flex-col items-center gap-1 rounded-xl px-1 py-2.5 text-[11px] font-semibold transition', portal === r ? 'bg-brand-500 text-black shadow-glow' : 'bg-navy-700/60 text-ink-300 hover:bg-navy-600')}><I className="h-5 w-5" />{ROLE_LABEL[r]}</button>; })}
          </div>
          <form onSubmit={signIn} className="space-y-4" noValidate>
            <Field label="Username / Email">{(id) => <Input id={id} type="email" autoComplete="username" value={value} onChange={(e) => setValue(e.target.value)} placeholder="Enter your registered email" />}</Field>
            <Field label="Password">{(id) => <Input id={id} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter your password" />}</Field>
            {error && <p className="rounded-xl border border-bad-500/40 bg-bad-500/10 px-3 py-2 text-sm text-bad-400" role="alert">{error}</p>}
            <Button type="submit" icon={LogIn} loading={busy} disabled={!value.trim() || !password} className="w-full">Sign in as {ROLE_LABEL[portal]}</Button>
          </form>
          <p className="mt-4 text-center text-sm text-ink-400">New here? <Link to="/register" className="font-semibold text-lime-300 hover:text-ink-100">Create a client account</Link></p>
        </div>
        {config?.demo_mode && <div className="mt-5" data-testid="demo-panel"><Note tone="blue" title="Demo accounts – try the application">
          <p className="mb-2 text-xs">Use one-tap demo login to explore the preloaded sample data. No email or OTP is required.</p>
          <div className="grid gap-2">{(config.demo_accounts || []).map((a) => <div key={a.role} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-navy-800/50 px-3 py-2"><div className="min-w-0 text-xs"><b className="text-ink-100">{ROLE_LABEL[a.role]}</b> <span className="text-ink-400">{a.name}</span><div className="truncate font-mono text-[11px] text-ink-400">{a.email}</div></div><Button size="sm" variant="secondary" disabled={busy} data-demo={a.role} onClick={() => demo(a.role)}>Demo login</Button></div>)}
          {!config.demo_accounts?.length && <p className="text-xs text-ink-300">Demo mode is enabled, but no demo accounts were found in the database. The server demo seed data must be loaded.</p>}</div>
        </Note></div>}
        <ServerSettings />
        <p className="mt-6 text-center text-sm"><Link to="/" className="text-ink-400 hover:text-ink-100">Back to home</Link></p>
      </div>
    </div>
  );
}
