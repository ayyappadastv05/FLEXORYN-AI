import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Clock, Gauge, Repeat, Timer } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Card, EmptyState, Note, PageHeader, Select, StatCard, Table } from '../../../components/ui.jsx';
import { BarBlock } from '../../../components/charts.jsx';
import { usePortal } from '../../PortalContext.jsx';
import { fdatetime } from '../../../lib/format.js';

const PERIODS = [{ value: 30, label: 'Last 30 days' }, { value: 90, label: 'Last 90 days' }, { value: 180, label: 'Last 180 days' }, { value: 365, label: 'Last year' }];
const hrs = (h) => (h == null ? '-' : h >= 48 ? `${(h / 24).toFixed(1)} days` : `${h} h`);

export default function Downtime() {
  const { base } = usePortal();
  const [days, setDays] = useState(90);
  const q = useFetch('/api/analytics/downtime/', { params: { days } });
  return (
    <>
      <PageHeader title="Downtime and repairs" subtitle="How long machines are out of use and how fast they come back."
        actions={<Select value={days} onChange={(e) => setDays(Number(e.target.value))} options={PERIODS} aria-label="Period" />} />
      <Async q={q}>{(d) => (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Availability" value={`${d.availability_percent}%`} icon={Gauge} tone={d.availability_percent >= 95 ? 'green' : d.availability_percent >= 90 ? 'orange' : 'red'} hint={`${d.equipment_count} machines in service`} />
            <StatCard label="Mean time to repair" value={hrs(d.mttr_hours)} icon={Timer} tone="blue" hint={`${d.repairs_completed} completed in the period`} />
            <StatCard label="Machine-hours down" value={`${Math.round(d.downtime_hours)} h`} icon={Clock} tone="orange" hint={`${d.downtime_events} downtime periods`} />
            <StatCard label="Machines failing again" value={d.repeat_faults.length} icon={Repeat} tone={d.repeat_faults.length ? 'orange' : 'green'} hint="Several complaints in 90 days" />
          </div>
          <div className="grid gap-6 lg:grid-cols-5">
            <Card title="Out of use right now" padded={false} className="lg:col-span-3">
              <Table dense rows={d.open_now} rowKey="equipment_id" empty={<EmptyState title="Everything is in service" />}
                columns={[{ key: 'name', header: 'Machine', render: (r) => <Link className="font-medium text-lime-300 hover:underline" to={`${base}/equipment/${r.equipment_id}`}>{r.name}</Link> }, { key: 'status', header: 'Status' },
                  { key: 'since', header: 'Since', render: (r) => <span className="whitespace-nowrap">{fdatetime(r.since)}</span> }, { key: 'hours', header: 'Down for', render: (r) => <span className="whitespace-nowrap">{hrs(r.hours)}</span> }]} />
            </Card>
            <Card title="Most downtime in the period" subtitle="Hours spent out of use" className="lg:col-span-2">
              <BarBlock horizontal data={d.top_downtime} xKey="name" series={[{ key: 'hours', name: 'Hours down' }]} />
            </Card>
          </div>
          <Card title="Machines with repeat complaints" subtitle="Rule: two or more complaints in 90 days, dismissed ones ignored. A prompt to look closer, not a forecast." padded={false}>
            <Table dense rows={d.repeat_faults} rowKey="equipment_id" empty={<EmptyState title="No repeat complaints" text="No machine has had several separate complaints in the last 90 days." />}
              columns={[{ key: 'name', header: 'Machine', render: (r) => <Link className="font-medium text-lime-300 hover:underline" to={`${base}/equipment/${r.equipment_id}`}>{r.name} <span className="font-mono text-xs text-ink-500">{r.code}</span></Link> },
                { key: 'complaints', header: 'Complaints', render: (r) => <Badge tone="orange">{r.complaints}</Badge> }, { key: 'note', header: 'Pattern' }]} />
          </Card>
          <Note tone="blue" title="How these are measured">{d.method}</Note>
        </div>
      )}</Async>
    </>
  );
}
