import { useState } from 'react';
import { Home, Lock, Plus, X } from 'lucide-react';
import { api } from '../api/client.js';
import { useAction, useFetch } from '../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Modal, Table } from './ui.jsx';
import { FormModal, post } from './forms.jsx';
import { useToast } from './Toast.jsx';
import { fdate, fdatetime } from '../lib/format.js';
import { AnalysisView } from '../portals/client/home/shared.jsx';

/** Trainer view of one client's Flexoryn Home activity. Assignments are always visible; summaries only while the member shares them. */
export default function HomeWorkoutCard({ clientId }) {
  const q = useFetch('/api/home-workout/trainer/client/', { params: { client: clientId } });
  const ex = useFetch('/api/home-workout/exercises/');
  const toast = useToast();
  const [run] = useAction();
  const [assign, setAssign] = useState(false);
  const [view, setView] = useState(null);
  const exercises = ex.data || [];
  const cancel = (a) => run(() => api.delete(`/api/home-workout/assignments/${a.id}/`), { success: 'Assignment cancelled', onDone: q.reload });
  const config = view && exercises.find((e) => e.id === view.exercise)?.config;
  return (
    <Card title="Home workouts" subtitle="Flexoryn Home: camera-counted exercises done at home" actions={<Button size="sm" icon={Plus} onClick={() => setAssign(true)} disabled={!exercises.length}>Assign exercise</Button>}>
      <Async q={q}>{(d) => (
        <div className="space-y-5">
          <div>
            <p className="label">Assigned</p>
            {d.assignments.length ? (
              <ul className="space-y-2">
                {d.assignments.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-navy-600/60 px-4 py-3 text-sm">
                    <div className="min-w-0"><span className="font-semibold text-ink-100">{a.exercise_name}</span> <span className="text-ink-400">{a.sets} x {a.reps_per_set}{a.due_on && ` · due ${fdate(a.due_on)}`}</span>{a.note && <p className="text-xs text-ink-400">{a.note}</p>}</div>
                    <div className="flex items-center gap-2">{a.is_active ? <Badge tone="orange">To do</Badge> : a.completed_at ? <Badge tone="green">Done {fdate(a.completed_at)}</Badge> : <Badge>Cancelled</Badge>}
                      {a.is_active && <Button size="sm" variant="ghost" icon={X} onClick={() => cancel(a)} aria-label="Cancel assignment">Cancel</Button>}</div>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-ink-500">Nothing assigned. Pick an exercise and the member gets a notification.</p>}
          </div>
          {!d.shared ? (
            <div className="flex items-start gap-3 text-sm text-ink-300"><Lock className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" /><p>This member has switched off sharing of home workout summaries, so you cannot see their sessions. They can turn it back on from Flexoryn Home. You can still assign exercises.</p></div>
          ) : (
            <>
              <div className="flex flex-wrap gap-2 text-sm"><Badge tone="blue">{d.stats.sessions} workouts</Badge><Badge>{d.stats.week_sessions} this week</Badge><Badge>{d.stats.total_reps} reps total</Badge>{d.stats.avg_clean_percent != null && <Badge tone="green">{d.stats.avg_clean_percent}% within reference</Badge>}</div>
              <div className="overflow-hidden rounded-xl border border-navy-600/60">
                <Table dense rows={d.sessions} onRowClick={setView} empty={<EmptyState icon={Home} title="No home workouts yet" />}
                  columns={[{ key: 'started_at', header: 'When', render: (r) => fdatetime(r.started_at) }, { key: 'exercise_name', header: 'Exercise' },
                    { key: 'reps', header: 'Reps', render: (r) => (r.target_reps ? `${r.reps} / ${r.target_reps}` : r.reps) },
                    { key: 'clean', header: 'Within reference', render: (r) => (r.reps ? `${r.analysis?.clean_reps ?? 0} of ${r.reps}` : '-') },
                    { key: 'source', header: '', render: (r) => (r.source === 'demo' ? <Badge>Simulated</Badge> : <Badge tone="green" dot>Camera</Badge>) }]} />
              </div>
              <p className="text-xs text-ink-500">Counts and feedback come from simple joint-angle rules on the member&rsquo;s phone. They are not a diagnosis. Use them as a conversation starter, not a verdict.</p>
            </>
          )}
        </div>
      )}</Async>
      <FormModal open={assign} onClose={() => setAssign(false)} title="Assign a home exercise" intro="The member is notified and sees it at the top of Flexoryn Home. It finishes when they reach the target reps."
        fields={[{ name: 'exercise', label: 'Exercise', type: 'select', required: true, options: exercises.map((e) => ({ value: e.id, label: `${(e.body_part || '').charAt(0).toUpperCase()}${(e.body_part || '').slice(1)} · ${e.name}` })) },
          { name: 'sets', label: 'Sets', type: 'number', min: 1, max: 10, default: 3, required: true, span: 1 }, { name: 'reps_per_set', label: 'Reps per set', type: 'number', min: 1, max: 50, default: 10, required: true, span: 1 },
          { name: 'due_on', label: 'Due date (optional)', type: 'date' }, { name: 'note', label: 'Note for the member (optional)', type: 'text', maxLength: 200 }]}
        onSubmit={async (v) => { await post('/api/home-workout/assignments/', { ...v, client: Number(clientId), exercise: Number(v.exercise) }); toast.success('Assigned'); q.reload(); }} />
      <Modal open={Boolean(view)} onClose={() => setView(null)} title={view ? `${view.exercise_name} · ${fdatetime(view.started_at)}` : ''} size="lg" footer={<Button variant="secondary" onClick={() => setView(null)}>Close</Button>}>
        {view && <AnalysisView config={config} analysis={view.analysis} records={[]} reps={view.reps} seconds={view.duration_seconds} target={view.target_reps} />}
      </Modal>
    </Card>
  );
}
