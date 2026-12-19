import { useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { UserPlus } from 'lucide-react';
import { useAuth, homeFor } from '../../auth/AuthContext.jsx';
import { errMsg, fieldErrors } from '../../api/client.js';
import { Button, Field, Input, Note, Select } from '../../components/ui.jsx';
import ThemeToggle from '../../theme/ThemeToggle.jsx';
import { Logo } from '../../layout/AppShell.jsx';

const GOALS = [['weight_loss', 'Weight loss'], ['muscle_building', 'Muscle building'], ['strength', 'Strength improvement'], ['general_fitness', 'General fitness'], ['endurance', 'Endurance improvement']].map(([value, label]) => ({ value, label }));
const LEVELS = ['beginner', 'intermediate', 'advanced'].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }));

export default function Register() {
  const { user, registerPassword } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ full_name: '', email: '', password: '', phone: '', goal: 'general_fitness', experience_level: 'beginner' });
  const [err, setErr] = useState({});
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  if (user) return <Navigate to={homeFor(user.role)} replace />;
  const submit = async (e) => {
    e.preventDefault(); setMsg(''); setErr({}); setBusy(true);
    try { await registerPassword(f); nav('/client', { replace: true }); }
    catch (x) { setErr(fieldErrors(x)); setMsg(errMsg(x, 'Could not create your account. Please check the details.')); }
    finally { setBusy(false); }
  };
  return (
    <div className="flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="fixed right-4 top-4 z-20"><ThemeToggle /></div>
      <div className="w-full max-w-lg">
        <div className="mb-8 text-center"><Logo className="justify-center" /><h1 className="h-display mt-6 text-3xl font-bold text-ink-100">Create your member account</h1><p className="mt-1 text-sm text-ink-400">Create an account with your email and password. No OTP or email verification is required.</p></div>
        <div className="card p-6">
          <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
            <Field label="Full name" required error={err.full_name} className="sm:col-span-2">{(id) => <Input id={id} value={f.full_name} onChange={set('full_name')} autoComplete="name" />}</Field>
            <Field label="Email (used as username)" required error={err.email}>{(id) => <Input id={id} type="email" value={f.email} onChange={set('email')} autoComplete="email" />}</Field>
            <Field label="Password" required error={err.password}>{(id) => <Input id={id} type="password" value={f.password} onChange={set('password')} autoComplete="new-password" />}</Field>
            <Field label="Mobile number (optional)" error={err.phone}>{(id) => <Input id={id} type="tel" value={f.phone} onChange={set('phone')} inputMode="tel" autoComplete="tel" />}</Field>
            <Field label="Main goal" error={err.goal}>{(id) => <Select id={id} value={f.goal} onChange={set('goal')} options={GOALS} />}</Field>
            <Field label="Experience level" error={err.experience_level}>{(id) => <Select id={id} value={f.experience_level} onChange={set('experience_level')} options={LEVELS} />}</Field>
            {msg && <p className="rounded-xl border border-bad-500/40 bg-bad-500/10 px-3 py-2 text-sm text-bad-400 sm:col-span-2" role="alert">{msg}</p>}
            <div className="sm:col-span-2"><Button type="submit" icon={UserPlus} loading={busy} disabled={!f.full_name.trim() || !f.email.trim() || !f.password} className="w-full">Create account</Button></div>
          </form>
          <p className="mt-4 text-center text-sm text-ink-400">Already registered? <Link to="/login" className="font-semibold text-lime-300 hover:text-ink-100">Sign in</Link></p>
          <p className="mt-3 text-center text-xs font-semibold text-lime-400">Created by Ayyappadas TV</p>
        </div>
      </div>
    </div>
  );
}
