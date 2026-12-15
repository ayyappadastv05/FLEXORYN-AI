import { useState } from 'react';
import { Megaphone } from 'lucide-react';
import { useFetch, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, PageHeader, Pagination, Select, Table } from '../../../components/ui.jsx';
import { FormModal, post, toFormData } from '../../../components/forms.jsx';
import { COMPLAINT_FIELDS } from '../../../pages/shared/EquipmentBoard.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { api } from '../../../api/client.js';
import { ago } from '../../../lib/format.js';
import { StatusBadge } from '../../../components/ui.jsx';
import { Check } from 'lucide-react';

/** The reporter's progress: reported, accepted, inspected, repair, verified, closed. */
function Steps({ steps = [] }) {
  return (
    <ol className="flex flex-wrap items-center gap-x-1 gap-y-1 text-xs">
      {steps.map((s, i) => (
        <li key={s.key} className="flex items-center gap-1">
          <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-semibold ring-1 ring-inset ${s.state === 'done' ? 'bg-ok-500/15 text-ok-400 ring-ok-500/30' : s.state === 'current' ? 'bg-brand-500/20 text-lime-300 ring-brand-500/40' : 'bg-transparent text-ink-500 ring-ink-500/20'}`}>{s.state === 'done' && <Check className="h-3 w-3" />}{s.label}</span>
          {i < steps.length - 1 && <span className="text-ink-500">-</span>}
        </li>
      ))}
    </ol>
  );
}

const TONE = { open: 'orange', in_review: 'blue', resolved: 'green', dismissed: 'gray' };
export default function Reports() {
  const toast = useToast();
  const list = useList('/api/complaints/', { pageSize: 10 });
  const eq = useFetch('/api/equipment/', { params: { page_size: 200 } });
  const [open, setOpen] = useState(false);
  const fields = COMPLAINT_FIELDS(false).map((f) => (f.name === 'equipment' ? { ...f, options: (eq.data?.results || []).filter((e) => e.status !== 'retired').map((e) => ({ value: e.id, label: `${e.name} (${e.code})` })) } : f));
  return (
    <>
      <PageHeader title="My problem reports" subtitle="Machines you reported and what has happened since." actions={<Button icon={Megaphone} onClick={() => setOpen(true)}>Report a problem</Button>} />
      <Card padded={false}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} empty={<EmptyState icon={Megaphone} title="You have not reported anything" text="If a machine looks or sounds wrong, tell us. Safety problems are looked at first." />} columns={[
            { key: 'complaint_id', header: 'Complaint', render: (r) => <><span className="font-mono text-xs font-semibold text-lime-300">{r.complaint_id}</span><span className="block text-xs text-ink-500">{ago(r.created_at)}</span></> },
            { key: 'equipment_name', header: 'Machine', render: (r) => <><span className="font-medium text-ink-100">{r.equipment_name}</span><span className="mt-1 block"><StatusBadge status={r.equipment_status} label={r.equipment_status_label} /></span></> },
            { key: 'description', header: 'What you said', render: (r) => <><span className="text-xs font-semibold uppercase tracking-wide text-ink-400">{r.category_label}</span><span className="line-clamp-2 block max-w-xs">{r.description}</span></> },
            { key: 'status', header: 'Progress', render: (r) => <div className="min-w-[260px] space-y-1.5"><Steps steps={r.timeline} /><p className="text-xs text-ink-400">{r.progress}{r.eta_at ? ` - expected back ${new Date(r.eta_at).toLocaleDateString()}` : ''}</p></div> },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      <FormModal open={open} onClose={() => setOpen(false)} title="Report a problem" fields={fields} multipart submitLabel="Send report" intro="A technician reviews every report. A photo helps, but please also describe what you noticed."
        onSubmit={async (fd) => { await api.post('/api/complaints/', fd); toast.success('Thanks - the maintenance team has been told.'); list.reload(); }} />
    </>
  );
}
