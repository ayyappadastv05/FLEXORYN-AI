import { Link } from 'react-router-dom';
import { AlertTriangle, CalendarClock, ClipboardList, Star, Users, Wrench } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Card, EmptyState, PageHeader, Progress, StatCard } from '../../../components/ui.jsx';
import { BarBlock } from '../../../components/charts.jsx';
import Insights from '../../../pages/shared/Insights.jsx';

export default function TrainerDashboard() {
  const q = useFetch('/api/analytics/trainer/', { interval: 120000 });
  return (
    <>
      <PageHeader title="Trainer dashboard" subtitle="Your clients, the changes waiting for your decision, and machines that affect your plans." />
      <Async q={q}>{(d) => {
        const attention = d.clients.filter((c) => c.adherence_pct < 50 || (c.days_since_last_workout ?? 99) >= 7 || !c.has_active_plan);
        return (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Plan changes to review" value={d.pending_adaptations} icon={ClipboardList} tone={d.pending_adaptations ? 'orange' : 'green'} to="/trainer/adaptations" hint="AI suggestions waiting for you" />
              <StatCard label="My clients" value={d.clients_total} icon={Users} tone="blue" to="/trainer/clients" hint={`${d.clients_with_plan} with an active plan`} />
              <StatCard label="Not trained in 7 days" value={d.clients_inactive_7d} icon={AlertTriangle} tone={d.clients_inactive_7d ? 'orange' : 'green'} hint="Worth a check-in" />
              <StatCard label="Machines out of use" value={d.equipment_down} icon={Wrench} tone={d.equipment_down ? 'red' : 'green'} to="/trainer/equipment" />
              <StatCard label="Average adherence" value={`${d.average_adherence_pct}%`} icon={Users} tone={d.average_adherence_pct >= 70 ? 'green' : 'orange'} hint="Planned days actually trained" />
              <StatCard label="Upcoming sessions (7 days)" value={d.sessions_upcoming_7d} icon={CalendarClock} tone="blue" to="/trainer/sessions" hint={`${d.sessions_completed_30d} completed in 30 days`} />
              <StatCard label="My rating" value={d.rating_count ? `${d.rating_average} / 5` : '-'} icon={Star} tone="blue" to="/trainer/feedback" hint={`${d.rating_count} ratings`} />
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Adherence by client" subtitle="Share of planned training days completed"><BarBlock horizontal data={d.clients.map((c) => ({ name: c.name, adherence: c.adherence_pct }))} xKey="name" series={[{ key: 'adherence', name: 'Adherence %' }]} unit="%" domain={[0, 100]} /></Card>
              <Card title="Clients needing attention" subtitle="Low adherence, no recent workout or no plan">
                {attention.length === 0 ? <EmptyState title="Everyone is on track" /> : (
                  <ul className="divide-y divide-navy-600/40">{attention.map((c) => (
                    <li key={c.client}><Link to={`/trainer/clients/${c.client}`} className="flex items-center justify-between gap-3 py-3 hover:text-ink-100"><span><span className="block font-medium text-ink-100">{c.name}</span><span className="text-xs text-ink-500">{c.goal} - last workout {c.days_since_last_workout ?? 'never'} {c.days_since_last_workout != null && 'days ago'}</span></span><Badge tone={c.adherence_pct < 40 ? 'red' : 'orange'}>{c.adherence_pct}%</Badge></Link></li>
                  ))}</ul>
                )}
              </Card>
            </div>
            <Insights />
          </div>
        );
      }}</Async>
    </>
  );
}
