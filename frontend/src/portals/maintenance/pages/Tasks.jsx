import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Plus, Wrench } from 'lucide-react';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useDebounced, useFetch, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, SearchBox, Select, Table, Toggle } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { usePortal } from '../../PortalContext.jsx';
import { PRIORITY, PRIORITY_OPTIONS, TASK_STATUS, TASK_STATUS_OPTIONS, TASK_TYPES } from '../../../lib/status.js';
import { fdate, inr, titleCase } from '../../../lib/format.js';

export const statusBadge = (s) => <Badge tone={TASK_STATUS[s]?.[1]}>{TASK_STATUS[s]?.[0] || titleCase(s)}</Badge>;

export default function Tasks() {
  const { base } = usePortal();
  const { role } = useAuth();
  const nav = useNavigate();
  const toast = useToast();
  const [sp, setSp] = useSearchParams();
  const [status, setStatus] = useState(sp.get('status') || '');
  const [priority, setPriority] = useState('');
  const [type, setType] = useState('');
  const [mine, setMine] = useState(false);
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const list = useList('/api/tasks/', { filters: { status, priority, task_type: type, search, ...(mine ? { mine: 1 } : {}) } });
  const eq = useFetch('/api/equipment/', { params: { page_size: 200 } });
  const [creating, setCreating] = useState(false);
  const preEquip = sp.get('new');
  useEffect(() => { if (preEquip) setCreating(true); }, [preEquip]);
  const closeNew = () => { setCreating(false); if (sp.get('new')) { sp.delete('new'); sp.delete('fault'); setSp(sp, { replace: true }); } };
  const machines = (eq.data?.results || []).map((e) => ({ value: e.id, label: `${e.name} (${e.code})` }));

  return (
    <>
      <PageHeader title="Repair tasks" subtitle="Every repair, inspection and service. A machine stays out of use while its repair is open." actions={<Button icon={Plus} onClick={() => setCreating(true)}>New task</Button>} />
      <Card padded={false} title="Tasks" actions={<div className="flex flex-wrap items-center gap-2">
        <SearchBox value={q} onChange={setQ} placeholder="Search title or machine" />
        <Select className="w-auto" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} options={TASK_STATUS_OPTIONS} placeholder="Any status" />
        <Select className="w-auto" aria-label="Priority" value={priority} onChange={(e) => setPriority(e.target.value)} options={PRIORITY_OPTIONS} placeholder="Any priority" />
        <Select className="w-auto" aria-label="Type" value={type} onChange={(e) => setType(e.target.value)} options={TASK_TYPES} placeholder="Any type" />
        {role === 'maintenance' && <Toggle checked={mine} onChange={setMine} label="Mine only" />}
      </div>}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={(r) => nav(`${base}/tasks/${r.id}`)} empty={<EmptyState icon={Wrench} title="No tasks match" />}
            columns={[
              { key: 'title', header: 'Task', render: (r) => <><span className="font-medium text-ink-100">{r.title}</span><span className="block text-xs text-ink-500">{titleCase(r.task_type)} - {r.equipment_name}</span></> },
              { key: 'priority', header: 'Priority', render: (r) => <Badge tone={PRIORITY[r.priority]}>{titleCase(r.priority)}</Badge> },
              { key: 'status', header: 'Status', render: (r) => statusBadge(r.status) },
              { key: 'assigned_to_name', header: 'Technician', render: (r) => r.assigned_to_name || <span className="text-ink-500">Unassigned</span> },
              { key: 'due_date', header: 'Due', render: (r) => fdate(r.due_date) },
              { key: 'estimated_cost', header: 'Estimate', render: (r) => inr(r.estimated_cost) },
            ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      <FormModal open={creating} onClose={closeNew} title="New maintenance task" size="lg" submitLabel="Create task"
        fields={[
          { name: 'equipment', label: 'Machine', type: 'select', options: machines, required: true },
          { name: 'title', label: 'Title', required: true, span: 1 }, { name: 'task_type', label: 'Type', type: 'select', options: TASK_TYPES, default: 'repair', span: 1 },
          { name: 'priority', label: 'Priority', type: 'select', options: PRIORITY_OPTIONS, default: 'medium', span: 1 }, { name: 'due_date', label: 'Due date', type: 'date', span: 1 },
          { name: 'estimated_cost', label: 'Estimated cost (INR)', type: 'number', min: 0, step: '0.01', span: 1 },
          { name: 'description', label: 'What needs doing', type: 'textarea' },
        ]}
        initial={{ equipment: preEquip ? Number(preEquip) : '', task_type: 'repair', priority: 'medium' }}
        onSubmit={async (v) => { const t = await post('/api/tasks/', { ...v, ...(sp.get('fault') ? { fault_report: Number(sp.get('fault')) } : {}) }); toast.success('Task created'); list.reload(); nav(`${base}/tasks/${t.id}`); }} />
    </>
  );
}
