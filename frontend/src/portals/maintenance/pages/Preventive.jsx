import { CalendarClock } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, Button, PageHeader } from '../../../components/ui.jsx';
import { fdate } from '../../../lib/format.js';

export default function Preventive() {
  const eq = useFetch('/api/equipment/', { params: { page_size: 200 } });
  const [run, busy] = useAction();
  const today = new Date().toISOString().slice(0, 10);
  const machines = (eq.data?.results || []).map((e) => ({ value: e.id, label: `${e.name} (${e.code})` }));
  return (
    <>
      <PageHeader title="Preventive maintenance" subtitle="Recurring services. Generate tasks for everything that is due." />
      <CrudPage endpoint="/api/preventive-schedules/" canDelete createLabel="Add schedule" emptyText="No preventive schedules yet."
        headerExtra={<Button variant="secondary" icon={CalendarClock} loading={busy} onClick={() => run(() => api.post('/api/preventive-schedules/generate-due/'), { success: (r) => `${r.data?.created ?? r.data?.count ?? 0} task(s) created from due schedules` })}>Generate due tasks</Button>}
        fields={[
          { name: 'equipment', label: 'Machine', type: 'select', options: machines, required: true }, { name: 'title', label: 'Service', required: true, placeholder: 'Belt lubrication and tension check' },
          { name: 'interval_days', label: 'Repeat every (days)', type: 'number', min: 1, required: true, span: 1 }, { name: 'next_due', label: 'Next due', type: 'date', required: true, span: 1 },
          { name: 'is_active', label: 'Active', type: 'checkbox', default: true },
        ]}
        transformInitial={(r) => ({ ...r })}
        columns={[
          { key: 'title', header: 'Service', render: (r) => <><span className="font-medium text-ink-100">{r.title}</span><span className="block text-xs text-ink-500">{r.equipment_name} ({r.equipment_code})</span></> },
          { key: 'interval_days', header: 'Every', render: (r) => `${r.interval_days} days` },
          { key: 'last_done', header: 'Last done', render: (r) => fdate(r.last_done) },
          { key: 'next_due', header: 'Next due', render: (r) => <span className={r.next_due && r.next_due <= today ? 'font-semibold text-warn-400' : ''}>{fdate(r.next_due)}</span> },
          { key: 'is_active', header: 'State', render: (r) => <Badge tone={r.is_active ? 'green' : 'gray'}>{r.is_active ? 'Active' : 'Paused'}</Badge> },
        ]} />
    </>
  );
}
