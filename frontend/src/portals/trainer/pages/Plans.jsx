import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Plus, Sparkles } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useFetch, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, Note, PageHeader, Pagination, Select, Table } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { titleCase } from '../../../lib/format.js';

export const PLAN_TONE = { active: 'green', draft: 'orange', archived: 'gray' };
const GOALS = ['weight_loss', 'muscle_building', 'strength', 'general_fitness', 'endurance'].map((v) => ({ value: v, label: titleCase(v) }));
const LEVELS = ['beginner', 'intermediate', 'advanced'].map((v) => ({ value: v, label: titleCase(v) }));

export default function Plans() {
  const nav = useNavigate();
  const toast = useToast();
  const [sp, setSp] = useSearchParams();
  const [status, setStatus] = useState('');
  const list = useList('/api/workout-plans/', { filters: { status } });
  const clients = useFetch('/api/clients/', { params: { page_size: 200 } });
  const [mode, setMode] = useState(null);
  const pre = sp.get('new');
  useEffect(() => { if (pre) setMode('new'); }, [pre]);
  const close = () => { setMode(null); if (sp.get('new')) { sp.delete('new'); setSp(sp, { replace: true }); } };
  const clientOpts = (clients.data?.results || []).map((c) => ({ value: c.id, label: c.full_name }));
  return (
    <>
      <PageHeader title="Workout plans" subtitle="Build plans by hand or start from an AI draft. Clients only see a plan once you activate it."
        actions={<><Button variant="secondary" icon={Sparkles} onClick={() => setMode('draft')}>AI draft</Button><Button icon={Plus} onClick={() => setMode('new')}>New plan</Button></>} />
      <Card padded={false} title="Plans" actions={<Select className="w-auto" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="All statuses" options={['draft', 'active', 'archived'].map((v) => ({ value: v, label: titleCase(v) }))} />}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={(r) => nav(`/trainer/plans/${r.id}`)} empty={<EmptyState title="No plans yet" text="Create one for a client, or generate an AI draft to edit." />} columns={[
            { key: 'title', header: 'Plan', render: (r) => <><span className="font-medium text-ink-100">{r.title}</span><span className="block text-xs text-ink-500">{r.client_name} - {titleCase(r.goal)}</span></> },
            { key: 'status', header: 'Status', render: (r) => <Badge tone={PLAN_TONE[r.status]}>{r.status}</Badge> },
            { key: 'ai_generated', header: 'Origin', render: (r) => (r.ai_generated ? <Badge tone="blue">AI draft</Badge> : <span className="text-ink-400">Manual</span>) },
            { key: 'version', header: 'Version' },
            { key: 'pending_adaptations', header: 'Pending changes', render: (r) => (r.pending_adaptations ? <Badge tone="orange">{r.pending_adaptations}</Badge> : '-') },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      <FormModal open={mode === 'new'} onClose={close} title="New workout plan" size="md" submitLabel="Create plan" initial={{ client: pre ? Number(pre) : '', goal: 'general_fitness', level: 'beginner' }}
        fields={[{ name: 'client', label: 'Client', type: 'select', options: clientOpts, required: true }, { name: 'title', label: 'Title', required: true }, { name: 'goal', label: 'Goal', type: 'select', options: GOALS, span: 1 }, { name: 'level', label: 'Level', type: 'select', options: LEVELS, span: 1 }, { name: 'notes', label: 'Notes for the client', type: 'textarea', rows: 2 }]}
        onSubmit={async (v) => { const p = await post('/api/workout-plans/', { ...v, client: Number(v.client) }); toast.success('Plan created. Add exercises next.'); nav(`/trainer/plans/${p.id}`); }} />
      <FormModal open={mode === 'draft'} onClose={close} title="Generate an AI draft" submitLabel="Generate draft"
        intro="The draft is built from the exercise library using the client's goal, level, restrictions and the machines that are working today. It is saved as a draft the client cannot see until you review and activate it."
        initial={{ days_per_week: 3 }} fields={[{ name: 'client', label: 'Client', type: 'select', options: clientOpts, required: true }, { name: 'days_per_week', label: 'Days per week', type: 'number', min: 1, max: 6, required: true }]}
        onSubmit={async (v) => { const p = await post('/api/workout-plans/generate-draft/', { client: Number(v.client), days_per_week: Number(v.days_per_week) }); toast.success('Draft created - review it before activating'); nav(`/trainer/plans/${p.id}`); }} />
    </>
  );
}
