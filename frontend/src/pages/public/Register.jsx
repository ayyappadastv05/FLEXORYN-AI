import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { Send } from 'lucide-react';
import { useAuth, homeFor } from '../../auth/AuthContext.jsx';
import useAuthConfig from '../../auth/useAuthConfig.js';
import { errMsg, fieldErrors } from '../../api/client.js';
import { Button, Field, Input, Note, Select } from '../../components/ui.jsx';
import OtpBox from '../../components/OtpBox.jsx';
import ThemeToggle from '../../theme/ThemeToggle.jsx';
import { Logo } from '../../layout/AppShell.jsx';

const GOALS = [['weight_loss', 'Weight loss'], ['muscle_building', 'Muscle building'], ['strength', 'Strength improvement'], ['general_fitness', 'General fitness'], ['endurance', 'Endurance improvement']].map(([value, label]) => ({ value, label }));
const LEVELS = ['beginner', 'intermediate', 'advanced'].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }));

export default function Register() {
  const { user, registerRequest, registerVerify } = useAuth();
  const config = useAuthConfig();
  const nav = useNavigate();
  const [f, setF] = useState({ full_name: '', email: '', phone: '', goal: 'general_fitness', experience_level: 'beginner' });
  const [err, setErr] = useState({});
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(null);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  if (user) return <Navigate to={homeFor(user.role)} replace />;

  const sendCode = async (e) => {
    e?.preventDefault(); setMsg(''); setErr({}); setBusy(true);
    try { setSent(await registerRequest(f)); } catch (x) { setErr(fieldErrors(x)); setMsg(errMsg(x)); } finally { setBusy(false); }
  };
  const finish = async (code) => {
    setMsg(''); setBusy(true);
    try { await registerVerify({ ...f, code }); nav('/client', { replace: true }); } catch (x) { setMsg(errMsg(x, 'That code did not work.')); } finally { setBusy(false); }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="fixed right-4 top-4 z-20"><ThemeToggle /></div>
      <div className="w-full max-w-lg">
        <div className="mb-8 text-center"><Logo className="justify-center" /><h1 className="h-display mt-6 text-3xl font-bold text-ink-100">Create your client account</h1><p className="mt-1 text-sm text-ink-400">Free to join. We confirm your email with a one-time code. No password needed.</p></div>
        <div className="card p-6">
          {sent ? (
            <OtpBox destination={sent.destination} length={config?.otp?.length || 6} resendSeconds={sent.resend_in} demoCode={sent.demo_code} live={sent.live} error={msg} busy={busy}
                    submitLabel="Verify and create account" onSubmit={finish} onResend={sendCode} onBack={() => { setSent(null); setMsg(''); }} />
          ) : (
            <form onSubmit={sendCode} className="grid gap-4 sm:grid-cols-2" noValidate>
              <Field label="Full name" required error={err.full_name} className="sm:col-span-2">{(id) => <Input id={id} value={f.full_name} onChange={set('full_name')} autoComplete="name" />}</Field>
              <Field label="Email" required error={err.email}>{(id) => <Input id={id} type="email" value={f.email} onChange={set('email')} autoComplete="email" />}</Field>
              <Field label="Mobile number (optional)" error={err.phone} hint="Only kept as a contact number. It is not used to sign in.">{(id) => <Input id={id} type="tel" value={f.phone} onChange={set('phone')} inputMode="tel" autoComplete="tel" />}</Field>
              <Field label="Main goal" error={err.goal}>{(id) => <Select id={id} value={f.goal} onChange={set('goal')} options={GOALS} />}</Field>
              <Field label="Experience" error={err.experience_level}>{(id) => <Select id={id} value={f.experience_level} onChange={set('experience_level')} options={LEVELS} />}</Field>
              {msg && !Object.keys(err).length && <p className="rounded-xl border border-bad-500/40 bg-bad-500/10 px-3 py-2 text-sm text-bad-400 sm:col-span-2" role="alert">{msg}</p>}
              <div className="sm:col-span-2"><Button type="submit" icon={Send} loading={busy} disabled={!f.full_name || !f.email} className="w-full">Send code</Button></div>
            </form>
          )}
          <p className="mt-4 text-center text-sm text-ink-400">Already registered? <Link to="/login" className="font-semibold text-lime-300 hover:text-ink-100">Sign in</Link></p>
        </div>
        {config?.demo_mode && <div className="mt-5"><Note tone="blue" title="Demo mode">The code is shown on the next screen, so you can finish sign-up without an inbox.</Note></div>}
      </div>
    </div>
  );
}
