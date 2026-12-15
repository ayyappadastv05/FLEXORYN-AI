import { useEffect, useState } from 'react';
import { KeyRound, Save, ShieldCheck } from 'lucide-react';
import { api, errMsg, fieldErrors } from '../../api/client.js';
import { useAuth, ROLE_LABEL } from '../../auth/AuthContext.jsx';
import { useToast } from '../../components/Toast.jsx';
import { ThemePicker } from '../../theme/ThemeToggle.jsx';
import { Button, Card, Field, Input, Note, PageHeader, Select, Textarea, Toggle } from '../../components/ui.jsx';

const GOALS = [['weight_loss', 'Weight loss'], ['muscle_building', 'Muscle building'], ['strength', 'Strength improvement'], ['general_fitness', 'General fitness'], ['endurance', 'Endurance improvement']].map(([value, label]) => ({ value, label }));
const LEVELS = ['beginner', 'intermediate', 'advanced'].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }));

function Details() {
  const { user, role, refreshUser } = useAuth();
  const toast = useToast();
  const p = user.profile || {};
  const [f, setF] = useState({ full_name: user.full_name, phone: user.phone || '', goal: p.goal || '', experience_level: p.experience_level || '', date_of_birth: p.date_of_birth || '', height_cm: p.height_cm ?? '', weight_kg: p.weight_kg ?? '', preferences: p.preferences || '', share_measurements: Boolean(p.share_measurements), share_photos: Boolean(p.share_photos), specialization: p.specialization || '', bio: p.bio || '' });
  const [err, setErr] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e?.target ? e.target.value : e }));
  const num = (v) => (v === '' || v === null ? null : Number(v));

  const save = async (e) => {
    e.preventDefault(); setBusy(true); setErr({});
    const body = { full_name: f.full_name, phone: f.phone };
    if (role === 'client') body.profile = { goal: f.goal, experience_level: f.experience_level, date_of_birth: f.date_of_birth || null, height_cm: num(f.height_cm), weight_kg: num(f.weight_kg), preferences: f.preferences, share_measurements: f.share_measurements, share_photos: f.share_photos };
    if (role === 'trainer') body.profile = { specialization: f.specialization, bio: f.bio };
    try { await api.patch('/api/me/', body); await refreshUser(); toast.success('Profile saved'); }
    catch (x) { const fe = fieldErrors(x); setErr({ ...fe, ...(fe.profile || {}) }); toast.error(errMsg(x)); } finally { setBusy(false); }
  };
  return (
    <Card title="Your details" subtitle={`${user.email} - ${ROLE_LABEL[role]}`}>
      <form onSubmit={save} className="grid gap-4 sm:grid-cols-2" noValidate>
        <Field label="Full name" error={err.full_name} required>{(id) => <Input id={id} value={f.full_name} onChange={set('full_name')} />}</Field>
        <Field label="Phone" error={err.phone} hint="Contact number only. It is not used to sign in.">{(id) => <Input id={id} value={f.phone} onChange={set('phone')} inputMode="tel" autoComplete="tel" />}</Field>
        {role === 'client' && (
          <>
            <Field label="Fitness goal" error={err.goal}>{(id) => <Select id={id} value={f.goal} onChange={set('goal')} options={GOALS} />}</Field>
            <Field label="Experience level" error={err.experience_level}>{(id) => <Select id={id} value={f.experience_level} onChange={set('experience_level')} options={LEVELS} />}</Field>
            <Field label="Date of birth" error={err.date_of_birth}>{(id) => <Input id={id} type="date" value={f.date_of_birth} onChange={set('date_of_birth')} />}</Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Height (cm)" error={err.height_cm}>{(id) => <Input id={id} type="number" step="0.1" value={f.height_cm} onChange={set('height_cm')} />}</Field>
              <Field label="Weight (kg)" error={err.weight_kg}>{(id) => <Input id={id} type="number" step="0.1" value={f.weight_kg} onChange={set('weight_kg')} />}</Field>
            </div>
            <Field label="Preferences and notes" className="sm:col-span-2" error={err.preferences}>{(id) => <Textarea id={id} value={f.preferences} onChange={set('preferences')} placeholder="Equipment you like, injuries to mention, days you train..." />}</Field>
            <div className="sm:col-span-2">
              <Toggle checked={f.share_measurements} onChange={set('share_measurements')} label="Share my body measurements and recovery notes with my trainer" hint="Off by default. Your trainer sees them only while this is on. Administrators never see them." />
            </div>
            <div className="sm:col-span-2">
              <Toggle checked={f.share_photos} onChange={set('share_photos')} label="Share my progress photos with my trainer" hint="Off by default. Administrators and other trainers can never see your photos." />
            </div>
          </>
        )}
        {role === 'trainer' && (
          <>
            <Field label="Specialisation" error={err.specialization}>{(id) => <Input id={id} value={f.specialization} onChange={set('specialization')} />}</Field>
            <Field label="Bio" className="sm:col-span-2" error={err.bio}>{(id) => <Textarea id={id} value={f.bio} onChange={set('bio')} />}</Field>
          </>
        )}
        <div className="sm:col-span-2"><Button type="submit" icon={Save} loading={busy}>Save changes</Button></div>
      </form>
    </Card>
  );
}

function Password() {
  const { user, refreshUser } = useAuth();
  const toast = useToast();
  const [f, setF] = useState({ current_password: '', new_password: '', confirm: '' });
  const [err, setErr] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault(); setErr({});
    if (f.new_password !== f.confirm) { setErr({ confirm: 'The two passwords do not match.' }); return; }
    setBusy(true);
    try { await api.post('/api/auth/change-password/', { ...(user.has_password ? { current_password: f.current_password } : {}), new_password: f.new_password }); toast.success(user.has_password ? 'Password updated' : 'Password set'); setF({ current_password: '', new_password: '', confirm: '' }); await refreshUser(); }
    catch (x) { const fe = fieldErrors(x); setErr(fe); toast.error(errMsg(x)); } finally { setBusy(false); }
  };
  return (
    <Card title={user.has_password ? 'Password' : 'Set a password (optional)'} subtitle={user.has_password ? 'Use at least 10 characters. Avoid common words.' : 'You sign in with a one-time code. A password is optional and gives you a second way in.'}>
      {user.must_change_password && <div className="mb-4"><Note tone="orange" icon={ShieldCheck} title="Please set a new password">Your account was created with a temporary password.</Note></div>}
      <form onSubmit={submit} className="grid max-w-md gap-4" noValidate>
        {user.has_password && <Field label="Current password" error={err.current_password}>{(id) => <Input id={id} type="password" autoComplete="current-password" value={f.current_password} onChange={set('current_password')} />}</Field>}
        <Field label="New password" error={err.new_password}>{(id) => <Input id={id} type="password" autoComplete="new-password" value={f.new_password} onChange={set('new_password')} />}</Field>
        <Field label="Confirm new password" error={err.confirm}>{(id) => <Input id={id} type="password" autoComplete="new-password" value={f.confirm} onChange={set('confirm')} />}</Field>
        <div><Button type="submit" icon={KeyRound} loading={busy} disabled={(user.has_password && !f.current_password) || !f.new_password}>{user.has_password ? 'Update password' : 'Set password'}</Button></div>
      </form>
    </Card>
  );
}

function Appearance() {
  return (
    <Card title="Appearance" subtitle="Choose dark or light. Auto follows your phone or computer. This is remembered on this device.">
      <ThemePicker />
    </Card>
  );
}

export default function Profile() {
  return (
    <>
      <PageHeader title="Profile and security" subtitle="Keep your details current and your account safe." />
      <div className="space-y-6"><Appearance /><Details /><Password /></div>
    </>
  );
}
