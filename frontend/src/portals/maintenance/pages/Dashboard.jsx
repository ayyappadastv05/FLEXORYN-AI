import { AlertTriangle, ClipboardList, Clock, IndianRupee, Package, ShieldAlert, Wrench } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useFetch } from '../../../hooks/useApi.js';
import { usePortal } from '../../PortalContext.jsx';
import { Async, Badge, Card, PageHeader, StatCard } from '../../../components/ui.jsx';
import { BarBlock, Donut, TrendLine } from '../../../components/charts.jsx';
import { STATUS_HEX, FAULT_CATEGORIES, PRIORITY, RISK, TASK_STATUS } from '../../../lib/status.js';
import { inr, shortDate, titleCase } from '../../../lib/format.js';
import Insights from '../../../pages/shared/Insights.jsx';

export default function MaintenanceDashboard() {
  const { base } = usePortal();
  const q = useFetch('/api/analytics/maintenance/', { interval: 60000 });
  return (
    <>
      <PageHeader title="Maintenance dashboard" subtitle="Machine health, repair workload and what needs a technician first." />
      <Async q={q}>{(d) => {
        const openTasks = Object.entries(d.tasks_by_status).filter(([k]) => !['completed', 'cancelled'].includes(k)).reduce((a, [, v]) => a + v, 0);
        const catName = Object.fromEntries(FAULT_CATEGORIES.map((c) => [c.value, c.label]));
        return (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label="Faults waiting review" value={d.faults_waiting_review} icon={AlertTriangle} tone={d.faults_waiting_review ? 'orange' : 'green'} to={`${base}/faults`} hint="AI suggestions need a human decision" />
              <StatCard label="Open repair tasks" value={openTasks} icon={ClipboardList} tone="blue" to={`${base}/tasks`} hint={`${d.tasks_overdue} overdue`} />
              <StatCard label="High-risk machines" value={d.risk_levels?.high ?? 0} icon={ShieldAlert} tone={d.risk_levels?.high ? 'red' : 'green'} to={`${base}/risk`} hint={`${d.risk_levels?.medium ?? 0} medium`} />
              <StatCard label="Low-stock parts" value={d.low_stock_parts} icon={Package} tone={d.low_stock_parts ? 'orange' : 'green'} to={`${base}/parts`} />
              <StatCard label="Downtime, last 30 days" value={`${Math.round(d.downtime_hours_30d)} h`} icon={Clock} tone="orange" hint="Machine-hours out of use" />
              <StatCard label="Hands-on repair time" value={`${d.avg_repair_hours_90d ?? '-'} h`} icon={Wrench} tone="blue" hint={`Per repair task, ${d.repairs_completed_90d} repairs in 90 days`} />
              <StatCard label="Repair cost, 90 days" value={inr(d.repair_cost_90d)} icon={IndianRupee} tone="gray" />
              <StatCard label="Awaiting admin approval" value={d.tasks_by_status?.awaiting_approval ?? 0} icon={ClipboardList} tone={d.tasks_by_status?.awaiting_approval ? 'orange' : 'gray'} to={`${base}/tasks?status=awaiting_approval`} />
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Machines by status" subtitle="Colour means state: green in service, amber needs attention, purple awaiting verification, red out of use.">
                <Donut data={d.equipment_by_status} nameKey="label" valueKey="count" colors={d.equipment_by_status.map((s) => STATUS_HEX[s.status] || '#6477a3')} />
              </Card>
              <Card title="Complaints per week" subtitle="Reports from clients and trainers.">
                <TrendLine data={d.complaints_per_week} xKey="week" series={[{ key: 'count', name: 'Complaints' }]} formatX={shortDate} area />
              </Card>
              <Card title="Faults by category" subtitle="Confirmed by staff.">
                <BarBlock horizontal data={d.faults_by_category.map((f) => ({ ...f, name: catName[f.category] || titleCase(f.category) }))} xKey="name" series={[{ key: 'count', name: 'Faults' }]} />
              </Card>
              <Card title="Open tasks by priority">
                <BarBlock data={['critical', 'high', 'medium', 'low'].map((p) => ({ priority: titleCase(p), count: d.open_tasks_by_priority?.[p] || 0 }))} xKey="priority" series={[{ key: 'count', name: 'Tasks' }]} colors={['#ef4444', '#f59e0b', '#c3f400', '#6a6a6a']} />
              </Card>
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Highest risk machines" subtitle="Rule-based score out of 100. Open a machine to see every factor.">
                {d.risk_top.length === 0 ? <p className="text-sm text-ink-400">No risk scores yet.</p> : (
                  <ul className="divide-y divide-navy-600/40">
                    {d.risk_top.map((r) => (
                      <li key={r.equipment}><Link to={`${base}/equipment/${r.equipment}`} className="flex items-center justify-between gap-3 py-3 hover:text-ink-100"><span className="min-w-0"><span className="block truncate font-medium text-ink-100">{r.name}</span><span className="font-mono text-xs text-ink-500">{r.code}</span></span><Badge tone={RISK[r.level]}>{r.score} - {r.level}</Badge></Link></li>
                    ))}
                  </ul>
                )}
              </Card>
              <Insights />
            </div>
          </div>
        );
      }}</Async>
    </>
  );
}
