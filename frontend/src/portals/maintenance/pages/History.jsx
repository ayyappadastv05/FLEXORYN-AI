import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge, Card, EmptyState, ErrorBox, PageHeader, Pagination, SearchBox, Select, Table } from '../../../components/ui.jsx';
import { useDebounced, useList } from '../../../hooks/useApi.js';
import { usePortal } from '../../PortalContext.jsx';
import { fdatetime, inr, titleCase } from '../../../lib/format.js';

const KINDS = ['complaint', 'fault', 'inspection', 'task', 'repair', 'preventive', 'part', 'approval', 'risk'].map((v) => ({ value: v, label: titleCase(v) }));
export default function History() {
  const { base } = usePortal();
  const [kind, setKind] = useState('');
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const list = useList('/api/maintenance-history/', { pageSize: 30, filters: { kind, search } });
  return (
    <>
      <PageHeader title="Maintenance history" subtitle="Everything that has happened to every machine, newest first." />
      <Card padded={false} title="Log" actions={<div className="flex gap-2"><SearchBox value={q} onChange={setQ} placeholder="Search" /><Select className="w-auto" aria-label="Kind" value={kind} onChange={(e) => setKind(e.target.value)} options={KINDS} placeholder="All kinds" /></div>}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} empty={<EmptyState title="No history" />} columns={[
            { key: 'occurred_at', header: 'When', render: (r) => fdatetime(r.occurred_at) },
            { key: 'equipment_name', header: 'Machine', render: (r) => <Link className="text-lime-300 hover:underline" to={`${base}/equipment/${r.equipment}`}>{r.equipment_name}</Link> },
            { key: 'kind', header: 'Kind', render: (r) => <Badge>{titleCase(r.kind)}</Badge> },
            { key: 'summary', header: 'What happened', render: (r) => <span className="line-clamp-2 max-w-lg">{r.summary}</span> },
            { key: 'performed_by_name', header: 'By', render: (r) => r.performed_by_name || 'System' },
            { key: 'cost', header: 'Cost', render: (r) => (Number(r.cost) > 0 ? inr(r.cost) : '-') },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
    </>
  );
}
