import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertTriangle, Archive, History, Pencil, Play, Plus, RotateCcw, Trash2 } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Modal, Note, PageHeader, Tabs, Table, useConfirm } from '../../../components/ui.jsx';
import { FormModal, patch, post, del } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdatetime, titleCase } from '../../../lib/format.js';
import { PLAN_TONE } from './Plans.jsx';

export default function PlanDetail() {
  const { id } = useParams();
  const toast = useToast();
  const q = useFetch(`/api/workout-plans/${id}/`);
  const revs = useFetch(`/api/workout-plans/${id}/revisions/`);
  const ex = useFetch('/api/exercises/', { params: { page_size: 200, active: 1 } });
  const [run, busy] = useAction();
  const [confirm, dialog] = useConfirm();
  const [day, setDay] = useState(1);
  const [item, setItem] = useState(null); // {} for new, object for edit
  const [editPlan, setEditPlan] = useState(false);
  const [showRev, setShowRev] = useState(false);
  const reload = () => { q.reload(); revs.reload(); };
  const exOpts = (ex.data?.results || []).map((e) => ({ value: e.id, label: `${e.name} - ${e.muscle_group_label}${e.available ? '' : ' (machine out of use)'}` }));

  return (
    <Async q={q}>{(p) => {
      const days = [...new Set(p.items.map((i) => i.day))].sort((a, b) => a - b);
      const cur = days.includes(day) ? day : days[0] || 1;
      const rows = p.items.filter((i) => i.day === cur);
      const down = p.items.filter((i) => !i.available);
      const replaced = p.items.filter((i) => i.original_exercise_name);
      return (
        <>
          <PageHeader back="/trainer/plans" title={p.title} subtitle={`${p.client_name} - ${titleCase(p.goal)} - ${titleCase(p.level)} - version ${p.version}`}
            actions={<><Badge tone={PLAN_TONE[p.status]}>{p.status}</Badge>
              <Button variant="secondary" icon={Pencil} onClick={() => setEditPlan(true)}>Edit details</Button>
              {p.status !== 'active' && <Button variant="success" icon={Play} loading={busy} onClick={async () => { if (await confirm({ title: 'Activate this plan?', text: 'The client will see it immediately. Any other active plan for this client is archived.', confirmLabel: 'Activate' })) run(() => api.post(`/api/workout-plans/${id}/activate/`), { success: 'Plan activated', onDone: reload }); }}>Activate</Button>}
              {p.status !== 'archived' && <Button variant="ghost" icon={Archive} onClick={() => run(() => api.post(`/api/workout-plans/${id}/archive/`), { success: 'Plan archived', onDone: reload })}>Archive</Button>}</>} />
          <div className="space-y-6">
            {p.ai_generated && p.status === 'draft' && <Note tone="blue" title="AI-assisted draft">{p.disclaimer || 'Built from rules over the exercise library. Check every exercise against this client, then activate.'}</Note>}
            {p.pending_adaptations > 0 && <Note tone="orange" title="A change is waiting for your decision"><Link to="/trainer/adaptations" className="font-semibold underline">Review {p.pending_adaptations} suggestion(s)</Link>. The client's plan does not change until you approve.</Note>}
            {down.length > 0 && <Note tone="red" icon={AlertTriangle} title="Machines in this plan are out of use">{down.map((i) => i.exercise_name).join(', ')}. Replace them or wait for the repair.</Note>}
            <Card padded={false} title="Exercises" actions={<div className="flex gap-2">{replaced.length > 0 && <Button size="sm" variant="secondary" icon={RotateCcw} onClick={async () => { if (await confirm({ title: 'Restore original exercises?', text: 'Replaced exercises go back to the originals now that machines are working again.', confirmLabel: 'Restore' })) run(() => api.post(`/api/workout-plans/${id}/restore-original/`), { success: (r) => `${r.data.restored} exercise(s) restored`, onDone: reload }); }}>Restore originals</Button>}<Button size="sm" icon={Plus} onClick={() => setItem({ day: cur, order: rows.length + 1 })}>Add exercise</Button></div>}>
              {p.items.length === 0 ? <EmptyState title="No exercises yet" text="Add the first exercise." action={<Button icon={Plus} onClick={() => setItem({ day: 1, order: 1 })}>Add exercise</Button>} /> : <>
                <div className="border-b border-navy-600/50 p-3"><Tabs value={cur} onChange={setDay} tabs={days.map((d) => ({ key: d, label: `Day ${d}`, count: p.items.filter((i) => i.day === d).length }))} /></div>
                <ul className="divide-y divide-navy-600/40">{rows.map((i) => (
                  <li key={i.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                    <div className="min-w-0 flex-1"><p className="flex flex-wrap items-center gap-2 font-semibold text-ink-100">{i.exercise_name}{!i.available && <Badge tone="red">Machine out of use</Badge>}{i.original_exercise_name && <Badge tone="blue">Replaced {i.original_exercise_name}</Badge>}</p>
                      <p className="text-sm text-ink-300">{i.sets} x {i.reps}{i.weight_kg ? ` @ ${i.weight_kg} kg` : ''} - rest {i.rest_seconds}s - {titleCase(i.muscle_group)}</p>{i.notes && <p className="text-xs text-warn-400">{i.notes}</p>}</div>
                    <div className="flex gap-1"><Button size="sm" variant="ghost" icon={Pencil} onClick={() => setItem(i)} aria-label={`Edit ${i.exercise_name}`} /><Button size="sm" variant="ghost" className="text-bad-400" icon={Trash2} aria-label={`Remove ${i.exercise_name}`} onClick={async () => { if (await confirm({ title: `Remove ${i.exercise_name}?`, confirmLabel: 'Remove', danger: true })) run(() => api.delete(`/api/workout-plans/${id}/items/${i.id}/`), { success: 'Removed', onDone: reload }); }} /></div>
                  </li>))}</ul></>}
            </Card>
            <Card title="Version history" subtitle="Every change is recorded." actions={<Button size="sm" variant="ghost" icon={History} onClick={() => setShowRev((s) => !s)}>{showRev ? 'Hide' : 'Show'}</Button>} padded={false}>
              {showRev && <Async q={revs} isEmpty={(d) => !d.length} empty={<EmptyState title="No revisions" />}>{(r) => <Table dense rows={r} columns={[{ key: 'version', header: 'Version', render: (x) => `v${x.version}` }, { key: 'reason', header: 'Change' }, { key: 'changed_by_name', header: 'By' }, { key: 'created_at', header: 'When', render: (x) => fdatetime(x.created_at) }]} />}</Async>}
            </Card>
          </div>
          <FormModal open={Boolean(item)} onClose={() => setItem(null)} title={item?.id ? `Edit ${item.exercise_name}` : 'Add exercise'} size="md" submitLabel="Save" initial={item?.id ? item : { sets: 3, reps: '8-12', rest_seconds: 60, ...item }}
            fields={[{ name: 'exercise', label: 'Exercise', type: 'select', options: exOpts, required: true }, { name: 'day', label: 'Day', type: 'number', min: 1, max: 7, required: true, span: 1 }, { name: 'order', label: 'Order', type: 'number', min: 1, span: 1 }, { name: 'sets', label: 'Sets', type: 'number', min: 1, max: 10, span: 1 }, { name: 'reps', label: 'Reps', required: true, span: 1, hint: '8-12, 15 or 30s' }, { name: 'weight_kg', label: 'Weight (kg)', type: 'number', step: '0.5', span: 1 }, { name: 'rest_seconds', label: 'Rest (s)', type: 'number', min: 0, span: 1 }, { name: 'notes', label: 'Notes for the client', type: 'textarea', rows: 2 }]}
            onSubmit={async (v) => { const body = { ...v, exercise: Number(v.exercise) }; if (item.id) await patch(`/api/workout-plans/${id}/items/${item.id}/`, body); else await post(`/api/workout-plans/${id}/items/`, body); toast.success('Saved'); reload(); }} />
          <FormModal open={editPlan} onClose={() => setEditPlan(false)} title="Plan details" initial={p} submitLabel="Save" fields={[{ name: 'title', label: 'Title', required: true }, { name: 'notes', label: 'Notes', type: 'textarea', rows: 3 }, { name: 'start_date', label: 'Start', type: 'date', span: 1 }, { name: 'end_date', label: 'End', type: 'date', span: 1 }]}
            onSubmit={async (v) => { await patch(`/api/workout-plans/${id}/`, { title: v.title, notes: v.notes, start_date: v.start_date || null, end_date: v.end_date || null }); toast.success('Saved'); reload(); }} />
          {dialog}
        </>
      );
    }}</Async>
  );
}
