import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ClipboardCheck } from 'lucide-react';
import { useList } from '../../../hooks/useApi.js';
import { Badge, Card, EmptyState, ErrorBox, Note, PageHeader, Pagination, Select, Table } from '../../../components/ui.jsx';
import { StatusBadge } from '../../../components/ui.jsx';
import { ago } from '../../../lib/format.js';

export const ADAPT_TONE = { pending: 'orange', approved: 'green', modified: 'blue', rejected: 'gray', expired: 'gray' };
export default function Adaptations() {
  const nav = useNavigate();
  const [status, setStatus] = useState('pending');
  const list = useList('/api/adaptations/', { filters: { status } });
  return (
    <>
      <PageHeader title="Plan change suggestions" subtitle="When a machine in a client's plan goes out of use, the system suggests safe substitutes. Nothing reaches the client until you decide." />
      <div className="mb-4"><Note tone="blue">Suggestions come from curated alternatives and simple rules (muscle group, goal, level, restrictions, available equipment). They are not medical advice and not an automatic change.</Note></div>
      <Card padded={false} title="Suggestions" actions={<Select className="w-auto" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="All" options={['pending', 'approved', 'modified', 'rejected', 'expired'].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }))} />}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={(r) => nav(`/trainer/adaptations/${r.id}`)} empty={<EmptyState icon={ClipboardCheck} title="Nothing to review" text="You will be notified when a machine goes down." />} columns={[
            { key: 'client_name', header: 'Client', render: (r) => <><span className="font-medium text-ink-100">{r.client_name}</span><span className="block text-xs text-ink-500">{r.plan_title}</span></> },
            { key: 'equipment_name', header: 'Machine', render: (r) => <><span>{r.equipment_name}</span> <StatusBadge status={r.equipment_status} /></> },
            { key: 'items', header: 'Exercises affected', render: (r) => r.items.map((i) => i.original_name).join(', ') },
            { key: 'status', header: 'Decision', render: (r) => <Badge tone={ADAPT_TONE[r.status]}>{r.status}</Badge> }, { key: 'created_at', header: 'Proposed', render: (r) => ago(r.created_at) },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
    </>
  );
}
