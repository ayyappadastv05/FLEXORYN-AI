import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Users } from 'lucide-react';
import { useDebounced, useList } from '../../../hooks/useApi.js';
import { Badge, Card, EmptyState, ErrorBox, PageHeader, Pagination, SearchBox, Table } from '../../../components/ui.jsx';
import { titleCase, fdate } from '../../../lib/format.js';

export default function Clients() {
  const nav = useNavigate();
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const list = useList('/api/clients/', { filters: { search } });
  return (
    <>
      <PageHeader title="My clients" subtitle="Only clients assigned to you are shown." />
      <Card padded={false} title="Assigned clients" actions={<SearchBox value={q} onChange={setQ} placeholder="Search name or email" />}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={(r) => nav(`/trainer/clients/${r.id}`)} empty={<EmptyState icon={Users} title="No clients assigned" text="The front desk assigns clients to you." />} columns={[
            { key: 'full_name', header: 'Client', render: (r) => <><span className="font-medium text-ink-100">{r.full_name}</span><span className="block text-xs text-ink-500">{r.email}</span></> },
            { key: 'goal', header: 'Goal', render: (r) => titleCase(r.goal) }, { key: 'experience_level', header: 'Level', render: (r) => titleCase(r.experience_level) },
            { key: 'restriction_tags', header: 'Restrictions', render: (r) => (r.restriction_tags.length ? <div className="flex flex-wrap gap-1">{r.restriction_tags.map((t) => <Badge key={t} tone="orange">{titleCase(t)}</Badge>)}</div> : <span className="text-ink-500">None</span>) },
            { key: 'membership_status', header: 'Membership', render: (r) => <><Badge tone={r.membership_status === 'active' ? 'green' : 'red'}>{r.membership_status}</Badge><span className="block text-xs text-ink-500">to {fdate(r.membership_end)}</span></> },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
    </>
  );
}
