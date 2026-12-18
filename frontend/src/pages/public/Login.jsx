import { useEffect, useRef, useState } from 'react';
import ServerSettings from '../../components/ServerSettings.jsx';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { Dumbbell, LogIn, UserCog, Users, Wrench } from 'lucide-react';
import { ROLES, ROLE_LABEL, homeFor, useAuth } from '../../auth/AuthContext.jsx';
import useAuthConfig from '../../auth/useAuthConfig.js';
import { errMsg, fieldErrors } from '../../api/client.js';
import { Button, Field, Input, cx } from '../../components/ui.jsx';
import { Logo } from '../../layout/AppShell.jsx';
import ThemeToggle from '../../theme/ThemeToggle.jsx';

const ICON = { client: Dumbbell, trainer: Users, maintenance: Wrench, admin: UserCog };

export default function Login() {
  const { user, login, googleLogin, demoLogin } = useAuth();
  const config = useAuthConfig();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const wanted = ROLES.includes(sp.get('portal')) ? sp.get('portal') : 'client';
  const [portal, setPortal] = useState(wanted);
  const [value, setValue] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const googleButton = useRef(null);
  useEffect(() => {
    if (portal !== 'client') return;
    const clientId = config?.google_client_id;
    if (!clientId || !googleButton.current) return;
    let cancelled = false;
    const renderGoogleButton = () => {
      if (cancelled || !window.google?.accounts?.id || !googleButton.current) return;
      window.google.accounts.id.initialize({
        client_id: clientId,
        callback: async ({ credential }) => {
          setError('');
          setBusy(true);
          try { const signedIn = await googleLogin(credential); done(signedIn); }
          catch (e) { setError(errMsg(e, 'Google sign-in failed. Please try again.')); }
          finally { setBusy(false); }
        },
        auto_select: false,
      });
      window.google.accounts.id.renderButton(googleButton.current, {
        type: 'standard', theme: 'outline', size: 'large',
        text: 'continue_with', shape: 'pill',
        logo_alignment: 'left', width: 340,
      });
    };
    if (window.google?.accounts?.id) renderGoogleButton();
    else {
      const script = document.createElement('script');
      script.src = 'https://accounts.google.com/gsi/client';
      script.async = true;
      script.defer = true;
      script.onload = renderGoogleButton;
      document.head.appendChild(script);
    }
    return () => { cancelled = true; };
  }, [config?.google_client_id, googleLogin, portal]);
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
          {portal === 'client' && (
            <>
          <div className="my-6 flex items-center gap-3 text-[10px] font-bold uppercase tracking-[0.22em] text-ink-400"><span className="h-px flex-1 bg-line" /><span className="whitespace-nowrap">Or continue with</span><span className="h-px flex-1 bg-line" /></div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-3 shadow-inner shadow-black/10">
            <div className="flex min-h-12 w-full items-center justify-center rounded-xl bg-white px-2 py-1" ref={googleButton} aria-label="Continue with Google">
              {!config?.google_client_id && <p className="px-2 text-center text-xs text-slate-600">Google sign-in is being configured. You can still use password or demo login.</p>}
            </div>
          </div>
            </>
          )}
          <p className="mt-4 text-center text-sm text-ink-400">New here? <Link to="/register" className="font-semibold text-lime-300 hover:text-ink-100">Create a client account</Link></p>
        </div>
        {config?.demo_mode && (() => {
          const account = (config.demo_accounts || []).find((a) => a.role === portal);
          const I = ICON[portal];
          return <div className="mt-5 rounded-2xl border border-brand-500/30 bg-navy-900/90 p-5 shadow-lg" data-testid="demo-panel">
            <div className="mb-3 flex items-center gap-2"><span className="rounded-lg bg-brand-500/15 p-2 text-brand-400"><I className="h-5 w-5" /></span><h2 className="text-sm font-bold text-ink-100">{ROLE_LABEL[portal]} Demo Account</h2></div>
            {account ? <div className="rounded-xl bg-navy-800/70 p-3">
              <p className="truncate text-sm font-semibold text-ink-100">{account.name}</p>
              <p className="mt-1 truncate font-mono text-xs text-ink-300">{account.email}</p>
              <Button size="md" variant="secondary" disabled={busy} data-demo={portal} onClick={() => demo(portal)} className="mt-3 w-full">Login as Demo {ROLE_LABEL[portal]}</Button>
            </div> : <p className="rounded-xl bg-navy-800/70 p-3 text-xs text-ink-300">{config.demo_accounts?.length ? `No active ${ROLE_LABEL[portal].toLowerCase()} demo account is configured.` : 'Demo accounts are not loaded on the server yet. Load the demo seed data to enable this login.'}</p>}
          </div>;
        })()}
        <ServerSettings />
        <p className="mt-6 text-center text-sm"><Link to="/" className="text-ink-400 hover:text-ink-100">Back to home</Link></p>
      </div>
    </div>
  );
}
