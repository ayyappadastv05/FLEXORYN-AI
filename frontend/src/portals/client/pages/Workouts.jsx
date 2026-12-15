import { useEffect, useState } from 'react';
import { AlertTriangle, Dumbbell, Repeat, Timer } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, ErrorBox, Modal, Note, PageHeader, Select, Table, Tabs, Spinner } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdate, titleCase, toISODate } from '../../../lib/format.js';

function Alternatives({ item, onClose }) {
  const q = useFetch(`/api/exercises/${item?.exercise}/alternatives/`, { enabled: Boolean(item) });
  return (
    <Modal open={Boolean(item)} onClose={onClose} title={`Instead of ${item?.exercise_name || ''}`} size="md" footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      <p className="mb-3 text-sm text-ink-400">These are suggestions only. Your trainer decides what replaces it in your plan, so check with them before changing your routine.</p>
      {q.loading && !q.data ? <Spinner /> : q.error ? <ErrorBox error={q.error} /> : !q.data?.length ? <p className="text-sm text-ink-400">No alternatives are listed for this exercise.</p> : (
        <ul className="space-y-3">{q.data.map((a) => <li key={a.id} className="rounded-xl border border-navy-600/60 p-3"><p className="font-semibold text-ink-100">{a.name}</p><p className="text-xs text-ink-500">{a.equipment} - {a.muscle_group}</p><p className="mt-1 text-sm text-ink-300">{a.rationale}</p></li>)}</ul>
      )}
    </Modal>
  );
}

export default function Workouts() {
  const toast = useToast();
  const plans = useFetch('/api/workout-plans/');
  const [planId, setPlanId] = useState('');
  const [day, setDay] = useState(1);
  const [logItem, setLogItem] = useState(null);
  const [alt, setAlt] = useState(null);
  const rows = plans.data?.results || [];
  useEffect(() => { if (rows.length && !planId) setPlanId(String((rows.find((p) => p.status === 'active') || rows[0]).id)); }, [rows.length]); // eslint-disable-line
  const plan = useFetch(`/api/workout-plans/${planId}/`, { enabled: Boolean(planId) });
  const log = useList('/api/workout-progress/', { pageSize: 8 });

  const items = plan.data?.items || [];
  const days = [...new Set(items.map((i) => i.day))].sort((a, b) => a - b);
  useEffect(() => { if (days.length && !days.includes(day)) setDay(days[0]); }, [days.join(',')]); // eslint-disable-line
  const dayItems = items.filter((i) => i.day === day).sort((a, b) => a.order - b.order);

  return (
    <>
      <PageHeader title="My workouts" subtitle="Your trainer's plan, day by day. Log what you did so progress and adherence stay accurate."
        actions={rows.length > 1 && <Select className="w-auto" aria-label="Plan" value={planId} onChange={(e) => setPlanId(e.target.value)} options={rows.map((p) => ({ value: p.id, label: `${p.title} (${p.status})` }))} />} />
      <Async q={plans} isEmpty={(d) => !d.results?.length} empty={<Card><EmptyState icon={Dumbbell} title="No workout plan yet" text="Your trainer will create one for you. You can message them from the Trainer page." /></Card>}>{() => (
        <div className="space-y-6">
          <Async q={plan}>{(p) => (
            <>
              <Card title={p.title} subtitle={`Version ${p.version} - ${titleCase(p.level)} - ${titleCase(p.goal)} - by ${p.trainer_name || 'your trainer'}`} actions={<Badge tone={p.status === 'active' ? 'green' : 'gray'}>{p.status}</Badge>}>
                {p.notes && <p className="mb-3 text-sm text-ink-300">{p.notes}</p>}
                {p.pending_adaptations > 0 && <Note tone="blue" title="Your trainer is reviewing a change">A machine in your plan is out of use. A replacement has been suggested to your trainer. Your plan stays as it is until they approve something.</Note>}
                {p.disclaimer && <p className="mt-3 text-xs text-ink-500">{p.disclaimer}</p>}
              </Card>
              {!items.length ? <Card><EmptyState icon={Dumbbell} title="This plan has no exercises yet" /></Card> : (
                <Card padded={false}>
                  <div className="border-b border-navy-600/50 p-3"><Tabs value={day} onChange={setDay} tabs={days.map((d) => ({ key: d, label: `Day ${d}`, count: items.filter((i) => i.day === d).length }))} /></div>
                  <ul className="divide-y divide-navy-600/40">
                    {dayItems.map((i) => (
                      <li key={i.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                        <div className="min-w-0 flex-1">
                          <p className="flex flex-wrap items-center gap-2 font-semibold text-ink-100">{i.exercise_name}{!i.available && <Badge tone="red"><AlertTriangle className="mr-1 inline h-3 w-3" />Machine out of use</Badge>}{i.original_exercise_name && <Badge tone="blue">Replaced {i.original_exercise_name}</Badge>}</p>
                          <p className="mt-0.5 text-sm text-ink-300">{i.sets} sets x {i.reps}{i.weight_kg ? ` at ${i.weight_kg} kg` : ''} - rest {i.rest_seconds}s - {titleCase(i.muscle_group)}</p>
                          {i.instructions && <p className="mt-1 text-xs text-ink-500">{i.instructions}</p>}
                          {i.notes && <p className="mt-1 text-xs text-warn-400">Trainer note: {i.notes}</p>}
                        </div>
                        <div className="flex gap-2">
                          {!i.available && <Button size="sm" variant="secondary" icon={Repeat} onClick={() => setAlt(i)}>Alternatives</Button>}
                          <Button size="sm" icon={Timer} onClick={() => setLogItem(i)}>Log it</Button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
            </>
          )}</Async>
          <Card title="Recent workout log" padded={false}>
            <Table rows={log.rows} loading={log.loading} dense empty={<EmptyState title="Nothing logged yet" />} columns={[
              { key: 'logged_on', header: 'Date', render: (r) => fdate(r.logged_on) }, { key: 'exercise_name', header: 'Exercise' },
              { key: 'sets_done', header: 'Sets x reps', render: (r) => `${r.sets_done} x ${r.reps_done}` }, { key: 'weight_kg', header: 'Weight', render: (r) => (r.weight_kg ? `${r.weight_kg} kg` : '-') },
              { key: 'effort', header: 'Effort', render: (r) => (r.effort ? `${r.effort}/10` : '-') }, { key: 'completed', header: 'Done', render: (r) => (r.completed ? <Badge tone="green">Yes</Badge> : <Badge tone="orange">Partly</Badge>) },
            ]} />
          </Card>
        </div>
      )}</Async>
      <Alternatives item={alt} onClose={() => setAlt(null)} />
      <FormModal open={Boolean(logItem)} onClose={() => setLogItem(null)} title={`Log: ${logItem?.exercise_name || ''}`} submitLabel="Save log" size="md"
        fields={[
          { name: 'logged_on', label: 'Date', type: 'date', required: true, span: 1, max: toISODate() }, { name: 'duration_minutes', label: 'Minutes', type: 'number', min: 1, span: 1 },
          { name: 'sets_done', label: 'Sets done', type: 'number', min: 0, required: true, span: 1 }, { name: 'reps_done', label: 'Reps per set', type: 'number', min: 0, required: true, span: 1 },
          { name: 'weight_kg', label: 'Weight (kg)', type: 'number', min: 0, step: '0.5', span: 1 }, { name: 'effort', label: 'Effort (1 easy - 10 maximum)', type: 'number', min: 1, max: 10, span: 1 },
          { name: 'completed', label: 'I finished all planned sets', type: 'checkbox', default: true }, { name: 'notes', label: 'Notes (pain, machine problems...)', type: 'textarea', rows: 2 },
        ]}
        initial={logItem ? { logged_on: toISODate(), sets_done: logItem.sets, reps_done: parseInt(logItem.reps, 10) || '', weight_kg: logItem.weight_kg ?? '', completed: true } : {}}
        intro="If something hurt or a machine felt wrong, say so in the notes - your trainer sees it."
        onSubmit={async (v) => { await post('/api/workout-progress/', { ...v, plan_item: logItem.id }); toast.success('Workout logged'); log.reload(); }} />
    </>
  );
}
