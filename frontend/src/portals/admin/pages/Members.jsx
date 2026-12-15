import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { UserCheck, Users } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useDebounced, useFetch, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, KeyValue, Modal, PageHeader, Pagination, SearchBox, Select, Table } from '../../../components/ui.jsx';
import { fdate, titleCase } from '../../../lib/format.js';
import { post } from '../../../components/forms.jsx';

/** Front-desk view of members. Measurements, recovery notes and trainer notes are never shown here. */
function MemberModal({ row, onClose, onChanged }) {
  const trainers = useFetch('/api/trainers/', { enabled: Boolean(row) });
  const [trainer, setTrainer] = useState('');
  const [run, busy] = useAction();
  useEffect(() => { setTrainer(row?.assigned_trainer ? String(row.assigned_trainer) : ''); }, [row]);
  if (!row) return null;
  const tlist = Array.isArray(trainers.data) ? trainers.data : trainers.data?.results || [];
  const save = () => run(() => post(`/api/clients/${row.id}/assign-trainer/`, { trainer: trainer ? Number(trainer) : null }), {
    success: trainer ? 'Trainer assigned' : 'Trainer removed', onDone: () => { onChanged(); onClose(); },
  });
  return (
    <Modal open onClose={onClose} title={row.full_name} footer={<><Button variant="ghost" onClick={onClose}>Close</Button><Button onClick={save} loading={busy} icon={UserCheck}>Save trainer</Button></>}>
      <KeyValue items={[
        ['Email', row.email], ['Phone', row.phone || '-'], ['Goal', titleCase(row.goal) || '-'], ['Level', titleCase(row.experience_level) || '-'],
        ['Membership', <Badge tone={row.membership_status === 'active' ? 'green' : 'red'}>{row.membership_status}</Badge>], ['Ends', fdate(row.membership_end)],
      ]} />
      <div className="mt-5">
        <label className="mb-1.5 block text-sm font-medium text-ink-200" htmlFor="trainer-pick">Assigned trainer</label>
        <Select id="trainer-pick" value={trainer} onChange={(e) => setTrainer(e.target.value)} placeholder="No trainer" options={tlist.map((t) => ({ value: String(t.id), label: `${t.full_name} (${t.client_count} clients)` }))} />
        <p className="mt-2 text-xs text-ink-500">The trainer sees this client's plans and, only if the client allows it, their body measurements. Admins never see measurements.</p>
      </div>
      <div className="mt-5 flex flex-wrap gap-2 text-sm">
        <Link className="text-lime-300 hover:underline" to={`/admin/memberships?client=${row.id}`}>Membership history</Link>
        <span className="text-ink-500">-</span>
        <Link className="text-lime-300 hover:underline" to={`/admin/payments?client=${row.id}`}>Payments</Link>
      </div>
    </Modal>
  );
}

export default function Members() {
  const [sp] = useSearchParams();
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const [goal, setGoal] = useState('');
  const [trainer, setTrainer] = useState(sp.get('trainer') || '');
  const trainers = useFetch('/api/trainers/');
  const tlist = Array.isArray(trainers.data) ? trainers.data : trainers.data?.results || [];
  const list = useList('/api/clients/', { filters: { search, goal, assigned_trainer: trainer } });
  const [open, setOpen] = useState(null);
  return (
    <>
      <PageHeader title="Members" subtitle="Everyone who has joined the gym. Open a member to assign a trainer." />
      <Card padded={false} title={`${list.count} member${list.count === 1 ? '' : 's'}`} actions={
        <div className="flex flex-wrap items-center gap-2">
          <SearchBox value={q} onChange={setQ} placeholder="Search name or email" />
          <Select className="w-auto min-w-[9rem]" aria-label="Goal" value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="All goals" options={['weight_loss', 'muscle_building', 'strength', 'endurance', 'general_fitness'].map((g) => ({ value: g, label: titleCase(g) }))} />
          <Select className="w-auto min-w-[9rem]" aria-label="Trainer" value={trainer} onChange={(e) => setTrainer(e.target.value)} placeholder="All trainers" options={tlist.map((t) => ({ value: String(t.id), label: t.full_name }))} />
        </div>}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={setOpen} empty={<EmptyState icon={Users} title="No members found" text="Try a different search or filter." />} columns={[
            { key: 'full_name', header: 'Member', render: (r) => <><span className="font-medium text-ink-100">{r.full_name}</span><span className="block text-xs text-ink-500">{r.email}</span></> },
            { key: 'goal', header: 'Goal', render: (r) => titleCase(r.goal) || '-' },
            { key: 'assigned_trainer_name', header: 'Trainer', render: (r) => r.assigned_trainer_name || <span className="text-ink-500">Not assigned</span> },
            { key: 'membership_status', header: 'Membership', render: (r) => <><Badge tone={r.membership_status === 'active' ? 'green' : 'red'}>{r.membership_status}</Badge><span className="block text-xs text-ink-500">to {fdate(r.membership_end)}</span></> },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      <MemberModal row={open} onClose={() => setOpen(null)} onChanged={list.reload} />
    </>
  );
}
