import { useState } from 'react';
import ServerSettings from '../../components/ServerSettings.jsx';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { Dumbbell, KeyRound, LogIn, Mail, Send, UserCog, Users, Wrench } from 'lucide-react';
import { ROLES, ROLE_LABEL, homeFor, useAuth } from '../../auth/AuthContext.jsx';
import useAuthConfig from '../../auth/useAuthConfig.js';
import { errMsg, fieldErrors } from '../../api/client.js';
import { Button, Field, Input, Note, cx } from '../../components/ui.jsx';
import OtpBox from '../../components/OtpBox.jsx';
import { Logo } from '../../layout/AppShell.jsx';
import ThemeToggle from '../../theme/ThemeToggle.jsx';

const ICON = { client: Dumbbell, trainer: Users, maintenance: Wrench, admin: UserCog };
const METHODS = [['email', 'Email code', Mail], ['password', 'Password', KeyRound]];

export default function Login() {
  const { user, login, otpRequest, otpVerify, demoLogin } = useAuth();
  const config = useAuthConfig();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const wanted = ROLES.includes(sp.get('portal')) ? sp.get('portal') : 'client';
  const [portal, setPortal] = useState(wanted);
  const [method, setMethod] = useState('email');
  const [value, setValue] = useState('');       // the email address
  const [password, setPassword] = useState('');
  const [sentTo, setSentTo] = useState(null);   // answer from "send code": shown masked, with the demo code when the server is in demo mode
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const next = sp.get('next');
  const safeNext = next && next.startsWith('/') && !next.startsWith('//') ? next : null;

  if (user) return <Navigate to={safeNext || homeFor(user.role)} replace />;

  const done = (u) => nav(safeNext || homeFor(u.role), { replace: true });
  const run = async (fn, fallback) => { setError(''); setBusy(true); try { return await fn(); } catch (x) { setError(fieldErrors(x).identifier?.[0] || fieldErrors(x).identifier || errMsg(x, fallback)); return null; } finally { setBusy(false); } };

  const sendCode = async (e) => { e?.preventDefault(); const r = await run(() => otpRequest(value.trim()), 'Could not send the code. Please try again.'); if (r) setSentTo(r); };
  const verify = async (code) => { const u = await run(() => otpVerify(value.trim(), code, portal), 'That code did not work.'); if (u) done(u); };
  const signInPassword = async (e) => { e.preventDefault(); const u = await run(() => login(value.trim(), password, portal), 'Could not sign in. Check your email and password.'); if (u) done(u); };
  const demo = async (role) => { setPortal(role); const u = await run(() => demoLogin(role), 'Demo sign-in is not available.'); if (u) done(u); };
  const pick = (m) => { setMethod(m); setValue(''); setSentTo(null); setError(''); };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="fixed right-4 top-4 z-20"><ThemeToggle /></div>
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <Logo className="justify-center" />
          <h1 className="h-display mt-6 text-3xl font-bold text-ink-100">Sign in to Flexoryn AI</h1>
          <p className="mt-1 text-xs font-semibold uppercase tracking-[0.2em] text-lime-300">AI-Powered Smart Gym Management System</p>
        </div>
        <div className="card p-6">
          <div className="mb-5 grid grid-cols-4 gap-1.5" role="tablist" aria-label="Portal">
            {ROLES.map((r) => { const I = ICON[r]; return (
              <button key={r} role="tab" aria-selected={portal === r} onClick={() => { setPortal(r); setError(''); }} className={cx('flex flex-col items-center gap-1 rounded-xl px-1 py-2.5 text-[11px] font-semibold transition', portal === r ? 'bg-brand-500 text-black shadow-glow' : 'bg-navy-700/60 text-ink-300 hover:bg-navy-600')}>
                <I className="h-5 w-5" />{ROLE_LABEL[r]}
              </button>
            ); })}
          </div>
          <div className="mb-5 grid grid-cols-2 gap-1 rounded-xl bg-navy-800/60 p-1" role="tablist" aria-label="Sign-in method">
            {METHODS.map(([m, label, I]) => (
              <button key={m} type="button" role="tab" aria-selected={method === m} data-method={m} onClick={() => pick(m)} className={cx('flex items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs font-semibold transition', method === m ? 'bg-navy-600 text-ink-100' : 'text-ink-400 hover:text-ink-100')}>
                <I className="h-3.5 w-3.5" />{label}
              </button>
            ))}
          </div>

          {method !== 'password' && sentTo && (
            <OtpBox destination={sentTo.destination} length={config?.otp?.length || 6} resendSeconds={sentTo.resend_in} demoCode={sentTo.demo_code} live={sentTo.live} error={error} busy={busy}
                    submitLabel={`Verify and sign in as ${ROLE_LABEL[portal]}`} onSubmit={verify} onResend={() => sendCode()} onBack={() => { setSentTo(null); setError(''); }} />
          )}

          {method !== 'password' && !sentTo && (
            <form onSubmit={sendCode} className="space-y-4" noValidate>
              <Field label="Email">{(id) => <Input id={id} type="email" autoComplete="username" value={value} onChange={(e) => setValue(e.target.value)} placeholder="you@example.com" />}</Field>
              {error && <p className="rounded-xl border border-bad-500/40 bg-bad-500/10 px-3 py-2 text-sm text-bad-400" role="alert">{error}</p>}
              <Button type="submit" icon={Send} loading={busy} disabled={!value.trim()} className="w-full">Send code</Button>
            </form>
          )}

          {method === 'password' && (
            <form onSubmit={signInPassword} className="space-y-4" noValidate>
              <Field label="Email">{(id) => <Input id={id} type="email" autoComplete="username" value={value} onChange={(e) => setValue(e.target.value)} placeholder="you@example.com" />}</Field>
              <Field label="Password">{(id) => <Input id={id} type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
              {error && <p className="rounded-xl border border-bad-500/40 bg-bad-500/10 px-3 py-2 text-sm text-bad-400" role="alert">{error}</p>}
              <Button type="submit" icon={LogIn} loading={busy} disabled={!value || !password} className="w-full">Sign in as {ROLE_LABEL[portal]}</Button>
            </form>
          )}

          {portal === 'client' && <p className="mt-4 text-center text-sm text-ink-400">New here? <Link to="/register" className="font-semibold text-lime-300 hover:text-ink-100">Create a client account</Link></p>}
          {portal !== 'client' && <p className="mt-4 text-center text-xs text-ink-500">Trainer, maintenance and admin accounts are created by the gym administrator. Sign in with the email address they used.</p>}
        </div>

        {config?.demo_mode && (
          <div className="mt-5" data-testid="demo-panel"><Note tone="blue" title="Demo mode">
            <p className="mb-2 text-xs">One tap signs you in as a sample account. To try the code flow instead, type one of these emails above: the code appears on screen.</p>
            <div className="grid gap-2">
              {(config.demo_accounts || []).map((a) => (
                <div key={a.role} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-navy-800/50 px-3 py-2">
                  <div className="min-w-0 text-xs"><b className="text-ink-100">{ROLE_LABEL[a.role]}</b> <span className="text-ink-400">{a.name}</span>
                    <div className="truncate font-mono text-[11px] text-ink-400">{a.email}</div></div>
                  <Button size="sm" variant="secondary" disabled={busy} data-demo={a.role} onClick={() => demo(a.role)}>Demo login</Button>
                </div>
              ))}
            </div>
          </Note></div>
        )}
        <ServerSettings />
        <p className="mt-6 text-center text-sm"><Link to="/" className="text-ink-400 hover:text-ink-100">Back to home</Link></p>
      </div>
    </div>
  );
}
