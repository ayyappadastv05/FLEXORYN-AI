import { Link } from 'react-router-dom';
import { AlertTriangle, ClipboardCheck, CreditCard, GitPullRequest, IndianRupee, ShieldCheck, Users, Wrench } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Note, PageHeader, StatCard, Table } from '../../../components/ui.jsx';
import { BarBlock, Donut, TrendLine } from '../../../components/charts.jsx';
import Insights from '../../../pages/shared/Insights.jsx';
import { inr, monthLabel, num } from '../../../lib/format.js';

const AVAIL_COLORS = ['#22c55e', '#f59e0b', '#ef4444'];

export default function AdminDashboard() {
  const q = useFetch('/api/analytics/admin/', { interval: 120000 });
  return (
    <>
      <PageHeader title="Gym overview" subtitle="Live figures from your members, payments, equipment and repairs."
        actions={<Button as={Link} to="/admin/workflow" variant="secondary" icon={GitPullRequest}>Workflow tracker</Button>} />
      <Async q={q}>{(d) => (
        <div className="space-y-6">
          {d.approvals_waiting > 0 && (
            <Note tone="orange" icon={ShieldCheck} title={`${d.approvals_waiting} repair${d.approvals_waiting === 1 ? '' : 's'} waiting for your approval`}>
              The machine stays out of use until you decide. <Link to="/admin/approvals" className="font-semibold underline">Review now</Link>
            </Note>
          )}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Members" value={num(d.members_total)} icon={Users} to="/admin/members" hint={`${num(d.members_new_this_month)} joined this month`} />
            <StatCard label="Active memberships" value={num(d.memberships_active)} icon={CreditCard} tone="green" to="/admin/memberships" hint={`${num(d.memberships_expiring_7d)} expire within 7 days`} />
            <StatCard label="Revenue this month" value={inr(d.revenue_this_month)} icon={IndianRupee} tone="green" to="/admin/payments" hint={`${inr(d.refunds_30d)} refunded in 30 days`} />
            <StatCard label="Approvals waiting" value={num(d.approvals_waiting)} icon={ClipboardCheck} tone={d.approvals_waiting ? 'orange' : 'gray'} to="/admin/approvals" hint="High-cost repairs" />
            <StatCard label="Open complaints" value={num(d.complaints_open)} icon={AlertTriangle} tone={d.complaints_open ? 'orange' : 'gray'} to="/admin/faults" hint="Reported by members and staff" />
            <StatCard label="Open repair tasks" value={num(d.tasks_open)} icon={Wrench} tone="blue" to="/admin/tasks" hint="Assigned or in progress" />
            <StatCard label="Plan changes pending" value={num(d.adaptations_pending)} icon={GitPullRequest} tone="blue" to="/admin/workflow" hint="Waiting for a trainer" />
            <StatCard label="Machines out of use" value={num(d.equipment_availability.unavailable)} icon={Wrench} tone={d.equipment_availability.unavailable ? 'red' : 'green'} to="/admin/equipment" hint={`${num(d.equipment_availability.available)} available`} />
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Revenue by month" subtitle="Paid payments, INR" className="lg:col-span-2">
              <TrendLine area data={d.revenue_by_month} xKey="month" series={[{ key: 'revenue', name: 'Revenue (INR)' }]} formatX={monthLabel} formatY={(v) => new Intl.NumberFormat('en-IN', { notation: 'compact', style: 'currency', currency: 'INR', maximumFractionDigits: 1 }).format(v)} />
            </Card>
            <Card title="Active members by plan">
              <Donut data={d.plan_distribution.map((p) => ({ name: p.plan, value: p.active }))} centre={{ value: d.memberships_active, label: 'active' }} />
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Training minutes by type" subtitle="Last 30 days">
              <BarBlock horizontal data={d.usage_by_type_30d.map((u) => ({ name: u.type, minutes: u.minutes }))} xKey="name" series={[{ key: 'minutes', name: 'Minutes' }]} />
            </Card>
            <Card title="Most used machines" subtitle="Minutes logged, last 30 days">
              <BarBlock horizontal data={d.most_used_30d.map((m) => ({ name: m.name, minutes: m.minutes }))} xKey="name" series={[{ key: 'minutes', name: 'Minutes' }]} />
            </Card>
            <Card title="Machine availability" subtitle="Right now" actions={<Button as={Link} to="/admin/equipment" size="sm" variant="secondary">Open</Button>}>
              <Donut colors={AVAIL_COLORS} data={[
                { name: 'Available', value: d.equipment_availability.available },
                { name: 'Limited', value: d.equipment_availability.limited },
                { name: 'Out of use', value: d.equipment_availability.unavailable },
              ]} />
            </Card>
          </div>

          <div className="space-y-6">
            <Card title="Trainers" subtitle="Clients assigned and average client rating" padded={false}>
              <Table rows={d.trainers.map((t, i) => ({ ...t, id: i }))} empty={<EmptyState title="No trainers yet" />} columns={[
                { key: 'name', header: 'Trainer', render: (t) => <span className="font-medium text-ink-100">{t.name || t.trainer}</span> },
                { key: 'clients', header: 'Clients' },
                { key: 'rating', header: 'Rating', render: (t) => (t.ratings ? <><Badge tone={t.rating >= 4 ? 'green' : 'orange'}>{Number(t.rating).toFixed(1)} / 5</Badge><span className="ml-2 text-xs text-ink-500">{t.ratings} rating{t.ratings === 1 ? '' : 's'}</span></> : <span className="text-ink-500">No ratings yet</span>) },
              ]} />
            </Card>
            <Insights />
          </div>
        </div>
      )}</Async>
    </>
  );
}
