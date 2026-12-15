import { useEffect, useState } from 'react';
import { Check, Save } from 'lucide-react';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, Input, Note, PageHeader, Toggle, cx } from '../../../components/ui.jsx';
import { patch } from '../../../components/forms.jsx';
import { equipmentStatusOptions } from '../../../lib/status.js';
import { titleCase } from '../../../lib/format.js';

const LABELS = {
  gym_name: 'Gym name', gym_hours: 'Opening hours', coupons_enabled: 'Offer codes at checkout', adaptation_trigger_statuses: 'Statuses that trigger a workout adaptation',
  risk_medium_threshold: 'Risk score for Medium', risk_high_threshold: 'Risk score for High', inspection_interval_days: 'Inspection interval (days)',
  expiry_reminder_days: 'Membership reminder (days before expiry)', chat_daily_limit: 'Assistant messages per person per day',
  repair_approval_threshold: 'Repair approval limit (INR)', ai_enabled: 'Allow Gemini AI calls',
};

function Row({ s, onSaved }) {
  const [val, setVal] = useState(s.value);
  const [run, busy] = useAction();
  useEffect(() => setVal(s.value), [s.value]);
  const changed = JSON.stringify(val) !== JSON.stringify(s.value);
  const save = () => run(() => patch(`/api/admin/settings/${s.key}/`, { value: val }), { success: 'Setting saved', onDone: onSaved });
  const t = typeof s.value;
  let control;
  if (t === 'boolean') control = <Toggle checked={val} onChange={setVal} label={val ? 'On' : 'Off'} />;
  else if (Array.isArray(s.value)) control = (
    <div className="flex flex-wrap gap-2">
      {equipmentStatusOptions.map((o) => { const on = val.includes(o.value); return (
        <label key={o.value} className={cx('cursor-pointer rounded-full border px-3 py-1.5 text-xs font-medium transition', on ? 'border-brand-500 bg-brand-500/20 text-ink-100' : 'border-navy-500 text-ink-300 hover:border-brand-400')}>
          <input type="checkbox" className="sr-only" checked={on} onChange={() => setVal(on ? val.filter((x) => x !== o.value) : [...val, o.value])} />{o.label}</label>); })}
    </div>);
  else if (t === 'number') control = <Input type="number" min={0} className="max-w-[10rem]" aria-label={LABELS[s.key] || s.key} value={val} onChange={(e) => setVal(e.target.value === '' ? '' : Number(e.target.value))} />;
  else control = <Input aria-label={LABELS[s.key] || s.key} value={val} onChange={(e) => setVal(e.target.value)} />;
  return (
    <div className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between" data-setting={s.key}>
      <div className="min-w-0 sm:max-w-md"><p className="font-medium text-ink-100">{LABELS[s.key] || titleCase(s.key)}{s.is_default && <Badge className="ml-2">Default</Badge>}</p><p className="text-xs text-ink-500">{s.description}</p></div>
      <div className="flex min-w-0 flex-1 items-center gap-3 sm:justify-end">
        <div className="min-w-0 flex-1 sm:max-w-sm">{control}</div>
        <Button size="sm" icon={changed ? Save : Check} variant={changed ? 'primary' : 'secondary'} disabled={!changed || val === ''} loading={busy} onClick={save}>{changed ? 'Save' : 'Saved'}</Button>
      </div>
    </div>
  );
}

export default function Settings() {
  const q = useFetch('/api/admin/settings/');
  const matrix = useFetch('/api/admin/permission-matrix/');
  return (
    <>
      <PageHeader title="Settings" subtitle="Rules the whole system follows. Every change is written to the audit log." />
      <Async q={q}>{(rows) => (
        <Card title="System settings" padded={false} bodyClassName="divide-y divide-navy-600/50 px-5">
          {rows.map((s) => <Row key={s.key} s={s} onSaved={q.reload} />)}
        </Card>
      )}</Async>
      <div className="mt-6">
        <Card title="Who can do what" subtitle="Enforced by the API on every request, not just hidden in the interface." padded={false}>
          <Async q={matrix}>{(m) => (
            <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-left text-sm">
              <thead><tr className="border-b border-navy-600/60 text-xs uppercase tracking-wide text-ink-400"><th className="px-4 py-3 font-semibold">Capability</th>{m.roles.map((r) => <th key={r} className="px-4 py-3 font-semibold">{titleCase(r)}</th>)}</tr></thead>
              <tbody className="divide-y divide-navy-600/40">{m.rows.map((r) => (
                <tr key={r.capability}><td className="px-4 py-3 text-ink-100">{r.capability}</td>{r.access.map((a, i) => <td key={i} className="px-4 py-3">{a === '-' ? <span className="text-ink-500">-</span> : a === 'yes' ? <Badge tone="green">Yes</Badge> : <Badge tone="blue">{a}</Badge>}</td>)}</tr>))}
              </tbody></table></div>
          )}</Async>
        </Card>
      </div>
    </>
  );
}
