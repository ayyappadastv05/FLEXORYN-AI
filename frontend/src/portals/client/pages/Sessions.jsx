import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarPlus, CalendarX } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useAction, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, Table, useConfirm } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdatetime } from '../../../lib/format.js';

const TONE = { scheduled: 'blue', completed: 'green', cancelled: 'gray', no_show: 'red' };
export default function Sessions() {
  const { user } = useAuth();
  const toast = useToast();
  const list = useList('/api/sessions/', { pageSize: 15 });
  const [open, setOpen] = useState(false);
  const [confirm, dialog] = useConfirm();
  const [run] = useAction();
  const hasTrainer = Boolean(user.profile?.assigned_trainer);
  const cancel = async (s) => { if (await confirm({ title: 'Cancel this session?', text: `${fdatetime(s.starts_at)} with ${s.trainer_name}`, confirmLabel: 'Cancel session', danger: true })) run(() => api.post(`/api/sessions/${s.id}/cancel/`), { success: 'Session cancelled', onDone: list.reload }); };
  const toIso = (v) => (v ? new Date(v).toISOString() : v);
  return (
    <>
      <PageHeader title="Sessions" subtitle="One-to-one time with your trainer." actions={hasTrainer && <Button icon={CalendarPlus} onClick={() => setOpen(true)}>Book a session</Button>} />
      {!hasTrainer && <Card className="mb-6"><EmptyState title="You need a trainer first" text="Ask the front desk to assign one, then you can book sessions here." /></Card>}
      <Card padded={false}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} empty={<EmptyState icon={CalendarPlus} title="No sessions yet" />} columns={[
            { key: 'starts_at', header: 'When', render: (r) => <><span className="font-medium text-ink-100">{fdatetime(r.starts_at)}</span><span className="block text-xs text-ink-500">until {new Date(r.ends_at).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</span></> },
            { key: 'title', header: 'Session' }, { key: 'trainer_name', header: 'Trainer' }, { key: 'status', header: 'Status', render: (r) => <Badge tone={TONE[r.status]}>{r.status.replace('_', ' ')}</Badge> },
            { key: 'notes', header: 'Notes' },
            { key: 'a', header: '', render: (r) => (r.status === 'scheduled' ? <Button size="sm" variant="ghost" className="text-bad-400" icon={CalendarX} onClick={() => cancel(r)}>Cancel</Button> : null) },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      <FormModal open={open} onClose={() => setOpen(false)} title="Book a session" submitLabel="Book" intro="Pick a time within your trainer's usual hours (see the Trainer page). Your trainer is notified."
        fields={[{ name: 'title', label: 'Session', default: 'Training session', required: true }, { name: 'starts_at', label: 'Starts', type: 'datetime-local', required: true, span: 1 }, { name: 'ends_at', label: 'Ends', type: 'datetime-local', required: true, span: 1 }, { name: 'notes', label: 'What would you like to work on?', type: 'textarea', rows: 2 }]}
        initial={{ title: 'Training session' }}
        onSubmit={async (v) => { await post('/api/sessions/', { ...v, starts_at: toIso(v.starts_at), ends_at: toIso(v.ends_at) }); toast.success('Session booked'); list.reload(); }} />
      {dialog}
    </>
  );
}
