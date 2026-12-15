import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarCheck, Clock, Flame, LogOut, ScanLine, TrendingUp } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useBlobUrl, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Note, PageHeader, Select, StatCard, Table } from '../../../components/ui.jsx';
import { BarBlock } from '../../../components/charts.jsx';
import QRScanner, { tokenFrom } from '../../../components/QRScanner.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdatetime, shortDate } from '../../../lib/format.js';

const PERIODS = [{ value: 'week', label: 'Last 7 days' }, { value: 'month', label: 'Last 30 days' }, { value: 'quarter', label: 'Last 90 days' }];
export const SOURCE_TONE = { open: 'green', closed: 'gray', auto_closed: 'orange' };

export default function Attendance() {
  const toast = useToast();
  const [period, setPeriod] = useState('month');
  const q = useFetch('/api/attendance/me/', { params: { period } });
  const qr = useBlobUrl('/api/attendance/me/pass-qr/');
  const [run, busy] = useAction();
  const scan = (text) => {
    const token = tokenFrom(text, 'checkin');
    if (!token) { toast.error('That does not look like an entrance QR code.'); return; }
    run(() => api.post('/api/attendance/scan/', { token }).then((r) => r.data), { onDone: (r) => { toast.success(r.action === 'checked_out' ? 'Checked out. See you next time.' : r.action === 'already_inside' ? 'You are already checked in.' : 'Checked in. Have a great session.'); q.reload(); } });
  };
  return (
    <>
      <PageHeader title="Attendance" subtitle="Your gym visits, your member pass and entrance check-in." actions={<Select value={period} onChange={(e) => setPeriod(e.target.value)} options={PERIODS} aria-label="Period" />} />
      <Async q={q}>{(d) => {
        const s = d.summary;
        return (
          <div className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="My member pass" subtitle="Show it to reception if you cannot scan">
                <div className="flex items-center gap-5">
                  {qr ? <img src={qr} alt={`QR for ${d.member_code}`} className="h-32 w-32 rounded-2xl" /> : <div className="h-32 w-32 animate-pulse rounded-2xl bg-navy-700" />}
                  <div><p className="label">Member code</p><p className="h-display text-3xl text-lime-400">{d.member_code}</p><p className="mt-1 text-xs text-ink-400">{d.member_name}</p></div>
                </div>
              </Card>
              <Card title={d.inside ? 'You are inside' : 'Check in'} className="lg:col-span-2" subtitle={d.inside ? `Since ${fdatetime(d.inside.checked_in_at)}` : 'Scan the QR code shown at the entrance. It changes every two minutes.'}>
                {d.inside ? (
                  <div className="flex flex-wrap items-center gap-3">
                    <Badge tone="green" dot>Checked in</Badge>
                    <Button variant="secondary" icon={LogOut} loading={busy} onClick={() => run(() => api.post('/api/attendance/check-out/'), { success: 'Checked out', onDone: q.reload })}>Check out</Button>
                    <p className="text-xs text-ink-400">Or scan the exit QR at the door.</p>
                  </div>
                ) : <QRScanner label="Scan entrance QR" manualPlaceholder="Paste the entrance link" onResult={scan} />}
              </Card>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Days visited" value={s.visits} hint={`of the last ${s.period_days} days`} icon={CalendarCheck} tone="blue" />
              <StatCard label="Attendance" value={`${s.attendance_percent}%`} hint="days visited / days in period" icon={TrendingUp} tone="green" />
              <StatCard label="Current streak" value={`${s.current_streak} ${s.current_streak === 1 ? 'day' : 'days'}`} icon={Flame} tone="orange" />
              <StatCard label="Average session" value={s.avg_minutes ? `${s.avg_minutes} min` : '-'} hint={s.last_visit ? `Last visit ${fdatetime(s.last_visit)}` : 'No visits yet'} icon={Clock} tone="gray" />
            </div>
            {s.inactive && <Note tone="orange" title="You have not visited in a while">{s.days_since_last_visit == null ? 'No visits recorded yet.' : `Your last visit was ${s.days_since_last_visit} days ago.`} Even a short session keeps the habit going. <Link to="/client/workouts" className="font-semibold underline">Open today's workout</Link></Note>}
            <div className="grid gap-6 lg:grid-cols-5">
              <Card title="Visits per week" className="lg:col-span-2"><BarBlock data={s.weekly} xKey="week_start" formatX={shortDate} series={[{ key: 'visits', name: 'Days visited' }]} /></Card>
              <Card title="History" className="lg:col-span-3" padded={false}>
                <Table dense rows={d.history} empty={<EmptyState icon={ScanLine} title="No visits yet" text="Scan the entrance QR on your next visit." />} columns={[
                  { key: 'checked_in_at', header: 'In', render: (r) => fdatetime(r.checked_in_at) },
                  { key: 'checked_out_at', header: 'Out', render: (r) => r.checked_out_at && r.status !== 'auto_closed' ? fdatetime(r.checked_out_at) : r.status === 'open' ? 'Inside' : 'Not recorded' },
                  { key: 'minutes', header: 'Time', render: (r) => (r.minutes != null ? `${r.minutes} min` : '-') },
                  { key: 'source_label', header: 'How', render: (r) => (r.status === 'auto_closed' ? <Badge tone="orange">Auto-closed</Badge> : r.source_label) },
                ]} />
              </Card>
            </div>
          </div>
        );
      }}</Async>
    </>
  );
}
