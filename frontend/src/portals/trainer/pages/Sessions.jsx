import { useState } from 'react';
import { CalendarCheck, CalendarX, Plus } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch, useList } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, Select, Table, Tabs, useConfirm } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdatetime } from '../../../lib/format.js';

const TONE = { scheduled: 'blue', completed: 'green', cancelled: 'gray', no_show: 'red' };
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((l, i) => ({ value: i, label: l }));

function SessionList() {
  const toast = useToast();
  const [status, setStatus] = useState('');
  const list = useList('/api/sessions/', { pageSize: 15, filters: { status } });
  const clients = useFetch('/api/clients/', { params: { page_size: 200 } });
  const [open, setOpen] = useState(false);
  const [run] = useAction();
  const [confirm, dialog] = useConfirm();
  const iso = (v) => (v ? new Date(v).toISOString() : v);
  return (
    <>
      <Card padded={false} title="Sessions" actions={<div className="flex gap-2"><Select className="w-auto" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="All" options={Object.keys(TONE).map((v) => ({ value: v, label: v.replace('_', ' ') }))} /><Button size="sm" icon={Plus} onClick={() => setOpen(true)}>Schedule</Button></div>}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} empty={<EmptyState title="No sessions" />} columns={[
            { key: 'starts_at', header: 'When', render: (r) => fdatetime(r.starts_at) }, { key: 'client_name', header: 'Client', render: (r) => <span className="font-medium text-ink-100">{r.client_name}</span> }, { key: 'title', header: 'Session' },
            { key: 'status', header: 'Status', render: (r) => <Badge tone={TONE[r.status]}>{r.status.replace('_', ' ')}</Badge> },
            { key: 'a', header: '', render: (r) => (r.status === 'scheduled' ? <div className="flex gap-1"><Button size="sm" variant="secondary" icon={CalendarCheck} onClick={() => run(() => api.post(`/api/sessions/${r.id}/complete/`), { success: 'Marked completed', onDone: list.reload })}>Complete</Button><Button size="sm" variant="ghost" className="text-bad-400" icon={CalendarX} onClick={async () => { if (await confirm({ title: 'Cancel this session?', confirmLabel: 'Cancel session', danger: true })) run(() => api.post(`/api/sessions/${r.id}/cancel/`), { success: 'Cancelled', onDone: list.reload }); }}>Cancel</Button></div> : null) },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      <FormModal open={open} onClose={() => setOpen(false)} title="Schedule a session" submitLabel="Schedule" initial={{ title: 'Training session' }} intro="The client is notified."
        fields={[{ name: 'client', label: 'Client', type: 'select', required: true, options: (clients.data?.results || []).map((c) => ({ value: c.id, label: c.full_name })) }, { name: 'title', label: 'Title', required: true }, { name: 'starts_at', label: 'Starts', type: 'datetime-local', required: true, span: 1 }, { name: 'ends_at', label: 'Ends', type: 'datetime-local', required: true, span: 1 }, { name: 'notes', label: 'Notes', type: 'textarea', rows: 2 }]}
        onSubmit={async (v) => { await post('/api/sessions/', { ...v, client: Number(v.client), starts_at: iso(v.starts_at), ends_at: iso(v.ends_at) }); toast.success('Session scheduled'); list.reload(); }} />
      {dialog}
    </>
  );
}

export default function Sessions() {
  const [tab, setTab] = useState('sessions');
  return (
    <>
      <PageHeader title="Sessions and availability" subtitle="Your one-to-one sessions and the weekly hours clients can book." />
      <Tabs value={tab} onChange={setTab} className="mb-4" tabs={[{ key: 'sessions', label: 'Sessions' }, { key: 'availability', label: 'My availability' }]} />
      {tab === 'sessions' ? <SessionList /> : (
        <CrudPage key="av" endpoint="/api/trainer-availability/" paginated={false} canDelete createLabel="Add hours" emptyText="No weekly hours published yet."
          fields={[{ name: 'weekday', label: 'Day', type: 'select', options: DAYS, required: true }, { name: 'start_time', label: 'From', type: 'time', required: true, span: 1 }, { name: 'end_time', label: 'Until', type: 'time', required: true, span: 1 }]}
          columns={[{ key: 'weekday', header: 'Day', render: (r) => DAYS[r.weekday].label }, { key: 'start_time', header: 'From', render: (r) => r.start_time.slice(0, 5) }, { key: 'end_time', header: 'Until', render: (r) => r.end_time.slice(0, 5) }]} />
      )}
    </>
  );
}
