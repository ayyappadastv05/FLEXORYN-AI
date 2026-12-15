import { Link } from 'react-router-dom';
import { Clock, GitPullRequest } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Card, EmptyState, PageHeader, StatCard, Table } from '../../../components/ui.jsx';
import { BarBlock } from '../../../components/charts.jsx';
import { titleCase } from '../../../lib/format.js';

const KIND_LINK = (r) => ({ task: `/admin/tasks/${r.id}`, fault: `/admin/faults/${r.id}`, complaint: `/admin/faults/${r.id}`, approval: '/admin/approvals', adaptation: null, payment: '/admin/payments' }[r.kind] || null);

export default function Workflow() {
  const q = useFetch('/api/analytics/workflow/', { interval: 120000 });
  return (
    <>
      <PageHeader title="Workflow tracker" subtitle="Follows each fault from the first report to a repaired machine and an updated workout plan, and shows where things are stuck." />
      <Async q={q}>{(d) => (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2">
            <StatCard label="Workout plans adapted" value={d.plans_adapted_7d} icon={GitPullRequest} hint="Last 7 days, each approved by a trainer" />
            <StatCard label="Repairs completed" value={d.repairs_completed_7d} icon={Clock} tone="green" hint="Last 7 days" />
          </div>
          <Card title="Where work sits right now" subtitle="Records at each stage from complaint to verified repair">
            <BarBlock data={d.stages} xKey="label" series={[{ key: 'count', name: 'Records' }]} height={280} />
          </Card>
          <Card title="Stuck items" subtitle="Waiting longer than expected at their stage" padded={false}>
            <Table rows={d.stuck.map((s, i) => ({ ...s, rid: i }))} rowKey="rid" empty={<EmptyState icon={Clock} title="Nothing is stuck" text="Every open item is moving." />} columns={[
              { key: 'kind', header: 'Type', render: (r) => <Badge tone="blue">{titleCase(r.kind)}</Badge> },
              { key: 'summary', header: 'What', render: (r) => { const to = KIND_LINK(r); return to ? <Link className="text-lime-300 hover:underline" to={to}>{r.summary}</Link> : r.summary; } },
              { key: 'age_hours', header: 'Waiting', render: (r) => <span className={r.age_hours >= 48 ? 'font-semibold text-warn-400' : ''}>{r.age_hours >= 48 ? `${Math.round(r.age_hours / 24)} days` : `${Math.round(r.age_hours)} hours`}</span> },
            ]} />
          </Card>
        </div>
      )}</Async>
    </>
  );
}
