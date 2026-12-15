import { useState } from 'react';
import { ScrollText } from 'lucide-react';
import { useDebounced, useList } from '../../../hooks/useApi.js';
import { Badge, Card, EmptyState, ErrorBox, PageHeader, Pagination, SearchBox, Table } from '../../../components/ui.jsx';
import { fdatetime } from '../../../lib/format.js';

const detailText = (d) => Object.entries(d || {}).map(([k, v]) => `${k.replace(/_/g, ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`).join(' - ');

export default function Audit() {
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const list = useList('/api/admin/audit-logs/', { pageSize: 30, filters: { search } });
  return (
    <>
      <PageHeader title="Audit log" subtitle="Who did what, and when. Entries cannot be edited or deleted." />
      <Card padded={false} title={`${list.count} entries`} actions={<SearchBox value={q} onChange={setQ} placeholder="Search person or action" />}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} empty={<EmptyState icon={ScrollText} title="No entries match" />} columns={[
            { key: 'created_at', header: 'When', render: (r) => <span className="whitespace-nowrap">{fdatetime(r.created_at)}</span> },
            { key: 'actor_label', header: 'Who', render: (r) => <span className="text-ink-100">{r.actor_label}</span> },
            { key: 'action', header: 'Action', render: (r) => <Badge tone="blue">{r.action}</Badge> },
            { key: 'target', header: 'Target', render: (r) => `${r.target_type}${r.target_id ? ` #${r.target_id}` : ''}` },
            { key: 'detail', header: 'Detail', render: (r) => <span className="text-xs text-ink-400">{detailText(r.detail) || '-'}</span> },
            { key: 'ip_address', header: 'IP', render: (r) => <span className="font-mono text-xs text-ink-500">{r.ip_address || '-'}</span> },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
    </>
  );
}
