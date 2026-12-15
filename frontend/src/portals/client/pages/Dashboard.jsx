import { Link } from 'react-router-dom';
import { Activity, CalendarDays, CreditCard, Dumbbell, Flame, Megaphone, Scale } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { Async, Badge, Button, Card, EmptyState, Note, PageHeader, Progress, StatCard } from '../../../components/ui.jsx';
import { BarBlock, TrendLine } from '../../../components/charts.jsx';
import { MEMBERSHIP_STATE } from '../../../lib/status.js';
import { fdate, fdatetime, shortDate, titleCase } from '../../../lib/format.js';

export default function ClientDashboard() {
  const { user } = useAuth();
  const q = useFetch('/api/analytics/client/', { interval: 120000 });
  const plans = useFetch('/api/workout-plans/', { params: { status: 'active' } });
  const sessions = useFetch('/api/sessions/', { params: { status: 'scheduled', page_size: 3 } });
  const eq = useFetch('/api/equipment/summary/');
  const plan = plans.data?.results?.[0];
  const next = (sessions.data?.results || []).filter((s) => new Date(s.starts_at) > new Date())[0];
  return (
    <>
      <PageHeader title={`Hello, ${user.full_name.split(' ')[0]}`} subtitle="Your training at a glance." actions={<Button as={Link} to="/client/equipment" variant="secondary" icon={Megaphone}>Machine status</Button>} />
      <Async q={q}>{(d) => {
        const [mLabel, mTone] = MEMBERSHIP_STATE[d.membership.state] || MEMBERSHIP_STATE.none;
        return (
          <div className="space-y-6">
            {d.membership.state === 'expiring' && <Note tone="orange" icon={CreditCard} title="Your membership ends soon">{d.membership.days_left} days left. <Link to="/client/membership" className="font-semibold underline">Renew now</Link> to keep training without a gap.</Note>}
            {['expired', 'none'].includes(d.membership.state) && <Note tone="red" icon={CreditCard} title={d.membership.state === 'none' ? 'You have no membership' : 'Your membership has expired'}><Link to="/client/membership" className="font-semibold underline">Choose a plan</Link> to unlock workouts and sessions.</Note>}
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Membership" value={mLabel} icon={CreditCard} tone={mTone} to="/client/membership" hint={d.membership.ends ? `Ends ${fdate(d.membership.ends)} - ${d.membership.days_left} days left` : 'No active plan'} />
              <StatCard label="Plan adherence" value={`${d.adherence_pct}%`} icon={Activity} tone={d.adherence_pct >= 70 ? 'green' : 'orange'} hint={`${d.active_days_30} active days in 30`} />
              <StatCard label="Current streak" value={`${d.streak_days} day${d.streak_days === 1 ? '' : 's'}`} icon={Flame} tone={d.streak_days ? 'orange' : 'gray'} hint="Consecutive days trained" />
              <StatCard label="Weight change" value={d.weight_change_kg === null ? '-' : `${d.weight_change_kg > 0 ? '+' : ''}${d.weight_change_kg} kg`} icon={Scale} tone="blue" hint={d.goal ? `Goal: ${d.goal}` : undefined} />
            </div>
            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="Days trained per week" subtitle="Last 8 weeks" className="lg:col-span-2"><BarBlock data={d.weekly_sessions} xKey="week" series={[{ key: 'days_trained', name: 'Days trained' }]} formatX={shortDate} /></Card>
              <Card title="Your plan" actions={<Button as={Link} to="/client/workouts" size="sm" variant="secondary">Open</Button>}>
                {plan ? <div className="space-y-3"><p className="font-semibold text-ink-100">{plan.title}</p><p className="text-sm text-ink-400">Version {plan.version} - set by {plan.trainer_name}</p>
                  {plan.pending_adaptations > 0 && <Note tone="blue">Your trainer is reviewing a suggested change to this plan. Nothing changes until they approve it.</Note>}
                  <Progress value={d.adherence_pct} tone={d.adherence_pct >= 70 ? 'green' : 'orange'} /><p className="text-xs text-ink-500">{d.adherence_pct}% of planned days done recently</p></div>
                  : <EmptyState icon={Dumbbell} title="No active plan yet" text="Your trainer will assign one." />}
              </Card>
            </div>
            <div className="grid gap-6 lg:grid-cols-3">
              <Card title="Weight trend"><TrendLine data={d.weight_trend} xKey="date" series={[{ key: 'weight_kg', name: 'Weight (kg)' }]} formatX={shortDate} yDomain={['dataMin - 1', 'dataMax + 1']} unit=" kg" /></Card>
              <Card title="Muscle groups trained" subtitle="Exercises logged, last 30 days"><BarBlock horizontal data={d.muscle_balance.map((m) => ({ name: titleCase(m.exercise__muscle_group), count: m.count }))} xKey="name" series={[{ key: 'count', name: 'Exercises' }]} /></Card>
              <Card title="Recovery, last 14 days">
                {d.recovery_14d.days_logged ? <dl className="grid grid-cols-2 gap-4 text-sm"><div><dt className="text-xs uppercase text-ink-500">Avg sleep</dt><dd className="h-display text-2xl font-bold text-ink-100">{d.recovery_14d.avg_sleep_hours} h</dd></div><div><dt className="text-xs uppercase text-ink-500">Avg fatigue</dt><dd className="h-display text-2xl font-bold text-ink-100">{d.recovery_14d.avg_fatigue}/5</dd></div><div className="col-span-2 text-xs text-ink-500">{d.recovery_14d.days_logged} days logged. <Link className="text-lime-300 hover:underline" to="/client/progress">Log today</Link></div></dl>
                  : <EmptyState icon={Activity} title="No recovery logged" action={<Button as={Link} to="/client/progress" size="sm">Log today</Button>} />}
              </Card>
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Next session" actions={<Button as={Link} to="/client/sessions" size="sm" variant="secondary">All sessions</Button>}>
                {next ? <div className="flex items-center gap-3"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-500/15 text-lime-300"><CalendarDays className="h-5 w-5" /></span><div><p className="font-semibold text-ink-100">{next.title}</p><p className="text-sm text-ink-400">{fdatetime(next.starts_at)} with {next.trainer_name}</p></div></div>
                  : <EmptyState icon={CalendarDays} title="No session booked" action={<Button as={Link} to="/client/sessions" size="sm">Book a session</Button>} />}
              </Card>
              <Card title="Gym floor right now" actions={<Button as={Link} to="/client/equipment" size="sm" variant="secondary">See machines</Button>}>
                {eq.data && <div className="flex flex-wrap gap-3"><Badge tone="green" dot>{eq.data.availability.available} available</Badge><Badge tone="orange" dot>{eq.data.availability.limited} limited</Badge><Badge tone="red" dot>{eq.data.availability.unavailable} out of use</Badge></div>}
                <p className="mt-3 text-sm text-ink-400">Scan the QR sticker on any machine to check it or report a problem.</p>
              </Card>
            </div>
          </div>
        );
      }}</Async>
    </>
  );
}
