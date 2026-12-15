import { Link, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import { Badge, Card, PageHeader, Pagination, Select, SearchBox, Table, EmptyState, ErrorBox } from '../../../components/ui.jsx';
import { useDebounced, useList } from '../../../hooks/useApi.js';
import { usePortal } from '../../PortalContext.jsx';
import { FAULT_CATEGORIES, PRIORITY, PRIORITY_OPTIONS } from '../../../lib/status.js';
import { ago, titleCase } from '../../../lib/format.js';
import { ShieldCheck } from 'lucide-react';

export const CONFIRM = { pending: ['Waiting for review', 'orange'], confirmed: ['Confirmed', 'green'], modified: ['Modified', 'blue'], rejected: ['Rejected', 'gray'] };
export const catLabel = (v) => FAULT_CATEGORIES.find((c) => c.value === v)?.label || titleCase(v);

export default function Faults() {
  const { base } = usePortal();
  const nav = useNavigate();
  const [status, setStatus] = useState('pending');
  const [priority, setPriority] = useState('');
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const list = useList('/api/faults/', { filters: { confirmation_status: status, ai_priority: priority, search } });
  return (
    <>
      <PageHeader title="Fault queue" subtitle="Reports are sorted by an AI or rule-based suggestion. You confirm, change or reject each one after looking at the machine." />
      <Card padded={false} title="Reported faults" actions={<div className="flex flex-wrap gap-2">
        <SearchBox value={q} onChange={setQ} placeholder="Search machine or text" />
        <Select className="w-auto" aria-label="Review status" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="Any review status" options={Object.entries(CONFIRM).map(([value, v]) => ({ value, label: v[0] }))} />
        <Select className="w-auto" aria-label="Suggested priority" value={priority} onChange={(e) => setPriority(e.target.value)} placeholder="Any priority" options={PRIORITY_OPTIONS} />
      </div>}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={(r) => nav(`${base}/faults/${r.id}`)} empty={<EmptyState icon={ShieldCheck} title="Nothing in this queue" text="New complaints appear here with a suggested category." />}
            columns={[
              { key: 'equipment_name', header: 'Machine', render: (r) => <><span className="font-medium text-ink-100">{r.equipment_name}</span><span className="block font-mono text-xs text-ink-500">{r.equipment_code}</span></> },
              { key: 'description', header: 'Report', render: (r) => <span className="line-clamp-2 max-w-md text-ink-300">{r.description}</span> },
              { key: 'ai_category', header: 'Suggested', render: (r) => <><span>{catLabel(r.final_category)}</span><span className="block text-xs text-ink-500">{r.ai_source === 'gemini' ? 'Gemini suggestion' : 'Rule-based suggestion'}</span></> },
              { key: 'final_priority', header: 'Priority', render: (r) => <Badge tone={PRIORITY[r.final_priority]}>{titleCase(r.final_priority)}</Badge> },
              { key: 'safety_concern', header: '', render: (r) => (r.safety_concern ? <Badge tone="red">Safety</Badge> : null) },
              { key: 'confirmation_status', header: 'Review', render: (r) => <Badge tone={CONFIRM[r.confirmation_status]?.[1]}>{CONFIRM[r.confirmation_status]?.[0]}</Badge> },
              { key: 'created_at', header: 'Reported', render: (r) => ago(r.created_at) },
            ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
    </>
  );
}
