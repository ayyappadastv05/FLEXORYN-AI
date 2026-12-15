import { useEffect, useState } from 'react';
import { DoorOpen, LogIn, LogOut, UserCheck, Users } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useBlobUrl, useFetch } from '../../../hooks/useApi.js';
import { Async, Button, Card, EmptyState, Input, Note, PageHeader, Select, StatCard, Table } from '../../../components/ui.jsx';
import { BarBlock, TrendLine } from '../../../components/charts.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdatetime, shortDate } from '../../../lib/format.js';

const REFRESH_MS = 60000;

/** The two QR codes for the entrance screen. They are reissued every minute and stop working after two, so a saved photo is useless. */
function GateDisplay() {
  const [n, setN] = useState(0);
  const [left, setLeft] = useState(REFRESH_MS / 1000);
  useEffect(() => { const t = setInterval(() => setN((x) => x + 1), REFRESH_MS); return () => clearInterval(t); }, []);
  useEffect(() => { setLeft(REFRESH_MS / 1000); const t = setInterval(() => setLeft((s) => Math.max(0, s - 1)), 1000); return () => clearInterval(t); }, [n]);
  const inQ = useBlobUrl(`/api/attendance/gate/qr/in/?v=${n}`);
  const outQ = useBlobUrl(`/api/attendance/gate/qr/out/?v=${n}`);
  return (
    <Card title="Entrance screen" subtitle={`Show this at the door. Codes refresh in ${left}s and expire after two minutes.`} actions={<DoorOpen className="h-5 w-5 text-lime-400" />}>
      <div className="grid gap-6 sm:grid-cols-2">
        {[['Check in', inQ, LogIn], ['Check out', outQ, LogOut]].map(([label, src, Icon]) => (
          <div key={label} className="text-center">
            {src ? <img src={src} alt={`${label} QR`} className="mx-auto w-full max-w-[240px] rounded-3xl" /> : <div className="mx-auto aspect-square w-full max-w-[240px] animate-pulse rounded-3xl bg-navy-700" />}
            <p className="h-display mt-3 flex items-center justify-center gap-2 text-2xl text-ink-100"><Icon className="h-5 w-5 text-lime-400" />{label}</p>
          </div>
        ))}
      </div>
    </Card>
  );
}

export default function Attendance() {
  const toast = useToast();
  const q = useFetch('/api/attendance/summary/', { params: { days: 14 }, interval: 30000 });
  const events = useFetch('/api/attendance/events/', { interval: 30000 });
  const [run, busy] = useAction();
  const [code, setCode] = useState('');
  const [dir, setDir] = useState('in');
  const submit = (e) => {
    e.preventDefault();
    run(() => api.post('/api/attendance/manual/', { member_code: code, direction: dir, note: dir === 'in' ? 'Reception check-in' : '' }).then((r) => r.data),
      { onDone: (r) => { toast.success(r.action === 'checked_in' ? 'Checked in' : r.action === 'already_inside' ? 'Already inside' : 'Checked out'); setCode(''); q.reload(); events.reload(); } });
  };
  return (
    <>
      <PageHeader title="Attendance" subtitle="Who is in the gym, who has gone quiet, and a manual check-in for reception." />
      <Async q={q}>{(d) => (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard label="Inside now" value={d.inside_now} icon={Users} tone="green" />
            <StatCard label="Members today" value={d.today} icon={UserCheck} tone="blue" />
            <StatCard label="Visits (14 days)" value={d.total_visits} hint={`${d.unique_members} different members`} tone="blue" />
            <StatCard label="Gone quiet" value={d.inactive_count} hint={`No visit in ${d.inactive_days} days`} tone="orange" />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <GateDisplay />
            <Card title="Manual check-in" subtitle="For a member whose phone is dead. Membership is still checked, and the entry is audited.">
              <form onSubmit={submit} className="space-y-3">
                <div><label className="label" htmlFor="mc">Member code</label><Input id="mc" value={code} onChange={(e) => setCode(e.target.value)} placeholder="FLX-M-0001" required /></div>
                <div><label className="label" htmlFor="md">Action</label><Select id="md" value={dir} onChange={(e) => setDir(e.target.value)} options={[{ value: 'in', label: 'Check in' }, { value: 'out', label: 'Check out' }]} /></div>
                <Button type="submit" loading={busy} icon={UserCheck}>Record</Button>
              </form>
              <div className="mt-4"><Note tone="blue">Staff do not use the entrance QR. Their access is managed by the gym.</Note></div>
            </Card>
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Members per day"><TrendLine data={d.by_day} xKey="date" formatX={shortDate} area series={[{ key: 'members', name: 'Members' }]} /></Card>
            <Card title="Busiest hours" subtitle="Check-ins by hour of day, last 14 days"><BarBlock data={d.by_hour.filter((h) => h.hour >= 5 && h.hour <= 23)} xKey="hour" formatX={(h) => `${h % 12 || 12}${h < 12 ? 'a' : 'p'}`} series={[{ key: 'visits', name: 'Check-ins' }]} /></Card>
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Active members who have gone quiet" subtitle="For the trainer to follow up. It is a prompt, not a judgement." padded={false}>
              <Table dense rows={d.inactive} empty={<EmptyState icon={UserCheck} title="Everyone has visited recently" />} columns={[{ key: 'name', header: 'Member', render: (r) => <>{r.name}<span className="block font-mono text-[11px] text-ink-500">{r.member_code}</span></> }, { key: 'trainer', header: 'Trainer', render: (r) => r.trainer || 'Not assigned' }]} />
            </Card>
            <Card title="Latest events" subtitle="Raw check-ins that the numbers above are built from" padded={false}>
              <Async q={events} isEmpty={(r) => !r.length}>{(rows) => <Table dense rows={rows.slice(0, 12)} columns={[{ key: 'member_name', header: 'Member', render: (r) => <>{r.member_name}<span className="block font-mono text-[11px] text-ink-500">{r.member_code}</span></> }, { key: 'checked_in_at', header: 'In', render: (r) => fdatetime(r.checked_in_at) }, { key: 'source_label', header: 'How' }, { key: 'minutes', header: 'Time', render: (r) => (r.minutes != null ? `${r.minutes} min` : r.status_label) }]} />}</Async>
            </Card>
          </div>
        </div>
      )}</Async>
    </>
  );
}
