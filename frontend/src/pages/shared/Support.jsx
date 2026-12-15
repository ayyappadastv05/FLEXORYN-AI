import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Clock, LifeBuoy, Plus, Star, UserX } from 'lucide-react';
import { useFetch, useList } from '../../hooks/useApi.js';
import { useAuth } from '../../auth/AuthContext.jsx';
import { Async, Badge, Button, Card, EmptyState, Note, PageHeader, Pagination, Select, StatCard, Table } from '../../components/ui.jsx';
import { FormModal, post } from '../../components/forms.jsx';
import { usePortal } from '../../portals/PortalContext.jsx';
import { ago, fdatetime } from '../../lib/format.js';

export const STATUS_TONE = { open: 'orange', assigned: 'blue', in_progress: 'blue', waiting_member: 'orange', resolved: 'green', closed: 'gray' };
export const PRIORITY_TONE = { low: 'gray', normal: 'blue', high: 'orange', urgent: 'red' };
export const STATUSES = [['open', 'Open'], ['assigned', 'Assigned'], ['in_progress', 'In progress'], ['waiting_member', 'Waiting for member'], ['resolved', 'Resolved'], ['closed', 'Closed']];
const opt = (rows) => rows.map(([value, label]) => ({ value, label }));

export default function Support() {
  const { role } = useAuth();
  const { base } = usePortal();
  const [status, setStatus] = useState('');
  const [category, setCategory] = useState('');
  const [open, setOpen] = useState(false);
  const meta = useFetch('/api/support/meta/');
  const stats = useFetch('/api/support/stats/', { enabled: role === 'admin' });
  const filters = useMemo(() => ({ ...(status ? { status } : {}), ...(category ? { category } : {}) }), [status, category]);
  const list = useList('/api/support/tickets/', { pageSize: 15, filters });
  const cats = meta.data?.categories || [];
  const fields = [
    { name: 'category', label: 'What is it about?', type: 'select', options: cats, required: true, hint: 'A broken machine? Scan the QR code on the machine instead. It reaches the maintenance team directly.' },
    { name: 'subject', label: 'Subject', type: 'text', required: true, maxLength: 140, placeholder: 'A few words' },
    { name: 'description', label: 'Details', type: 'textarea', rows: 5, required: true, maxLength: 3000, placeholder: 'What happened, and what would you like us to do?' },
  ];
  const s = stats.data;
  return (
    <>
      <PageHeader title="Support" subtitle={role === 'client' ? 'Ask us for help and follow the answer here.' : role === 'admin' ? 'Every support ticket, who owns it and how fast it is answered.' : 'Tickets routed to you.'}
        actions={role === 'client' && <Button icon={Plus} onClick={() => setOpen(true)}>New ticket</Button>} />
      <div className="space-y-6">
        {role === 'admin' && s && (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <StatCard label="Open tickets" value={s.open} icon={LifeBuoy} tone="blue" />
            <StatCard label="Unassigned" value={s.unassigned} icon={UserX} tone={s.unassigned ? 'orange' : 'green'} />
            <StatCard label="Overdue" value={s.overdue} icon={AlertTriangle} tone={s.overdue ? 'red' : 'green'} />
            <StatCard label="Average first reply" value={s.avg_first_response_hours == null ? '-' : `${s.avg_first_response_hours} h`} icon={Clock} tone="gray" hint={s.avg_resolution_hours == null ? undefined : `Resolved in ${s.avg_resolution_hours} h on average`} />
            <StatCard label="Member rating" value={s.avg_rating == null ? '-' : `${s.avg_rating} / 5`} icon={Star} tone="green" hint={`${s.rated} rated`} />
          </div>
        )}
        <div className="flex flex-wrap gap-3">
          <Select value={status} onChange={(e) => { setStatus(e.target.value); list.setPage(1); }} options={opt(STATUSES)} placeholder="All statuses" aria-label="Status" />
          <Select value={category} onChange={(e) => { setCategory(e.target.value); list.setPage(1); }} options={cats} placeholder="All categories" aria-label="Category" />
        </div>
        <Card padded={false}>
          <Table rows={list.rows} loading={list.loading && !list.rows.length}
            empty={<EmptyState icon={LifeBuoy} title="No tickets" text={role === 'client' ? 'Need help with your membership, billing, trainer or the app? Raise a ticket.' : 'Nothing here.'} action={role === 'client' && <Button icon={Plus} onClick={() => setOpen(true)}>New ticket</Button>} />}
            columns={[
              { key: 'ticket_number', header: 'Ticket', render: (r) => <Link to={`${base}/support/${r.id}`} className="font-mono text-xs font-semibold text-lime-300 hover:underline">{r.ticket_number}</Link> },
              { key: 'subject', header: 'Subject', render: (r) => <Link to={`${base}/support/${r.id}`} className="font-medium text-ink-100 hover:underline">{r.subject}</Link> },
              ...(role !== 'client' ? [{ key: 'requester_name', header: 'Member' }] : []),
              { key: 'category_label', header: 'Category' },
              { key: 'status', header: 'Status', render: (r) => <Badge tone={STATUS_TONE[r.status]} dot>{r.status_label}</Badge> },
              { key: 'priority', header: 'Priority', render: (r) => <Badge tone={PRIORITY_TONE[r.priority]}>{r.priority}</Badge> },
              ...(role !== 'client' ? [{ key: 'owner_name', header: 'Owner', render: (r) => r.owner_name || <span className="text-warn-400">Unassigned</span> }] : []),
              { key: 'due_at', header: role === 'client' ? 'Updated' : 'Due', render: (r) => (role === 'client' ? ago(r.updated_at) : <span className={r.overdue ? 'font-semibold text-bad-400' : ''}>{r.overdue ? 'Overdue - ' : ''}{fdatetime(r.due_at)}</span>) },
            ]} />
        </Card>
        <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        {role === 'client' && <Note tone="blue" title="Machine problems go through the QR code">To report a faulty machine, scan the QR code on it or open Machine status. Support tickets are for everything else.</Note>}
      </div>
      <FormModal open={open} onClose={() => setOpen(false)} title="New support ticket" fields={fields} submitLabel="Send ticket" onSubmit={(b) => post('/api/support/tickets/', b).then(() => list.reload())} />
    </>
  );
}
