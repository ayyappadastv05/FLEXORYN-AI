import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Camera, CheckCircle2, ClipboardList, Dumbbell, Flame, PlayCircle, ShieldCheck, Target, Timer, Trash2, UserRound } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Modal, Note, PageHeader, StatCard, Table, Toggle, useConfirm } from '../../../components/ui.jsx';
import { fdate, fdatetime } from '../../../lib/format.js';
import { AnalysisView, ExerciseFigure, SafetyNote, mmss } from '../home/shared.jsx';

const LEVEL = { beginner: 'green', intermediate: 'orange' };
export const PARTS = [['legs', 'Legs'], ['glutes', 'Glutes'], ['chest', 'Chest'], ['back', 'Back'], ['shoulders', 'Shoulders'], ['arms', 'Arms'], ['core', 'Core']];
export const EQUIPMENT = { none: 'No equipment', dumbbell: 'Dumbbells', band: 'Band', chair: 'Chair', wall: 'Wall', table: 'Table', towel: 'Towel' };

function ExerciseMenu({ list }) {
  const [part, setPart] = useState('legs');
  const [bodyweightOnly, setBodyweightOnly] = useState(false);
  const shown = list.filter((e) => e.body_part === part && (!bodyweightOnly || e.config.equipment === 'none'));
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Body part">
          {PARTS.map(([k, label]) => {
            const n = list.filter((e) => e.body_part === k).length;
            return (
              <button key={k} type="button" role="tab" aria-selected={part === k} data-testid={`part-${k}`} onClick={() => setPart(k)}
                className={`rounded-full border px-4 py-1.5 text-sm font-semibold transition ${part === k ? 'border-brand-500 bg-brand-500 text-black' : 'border-navy-600/60 text-ink-300 hover:border-brand-500/60 hover:text-ink-100'}`}>
                {label} <span className="opacity-70">{n}</span>
              </button>
            );
          })}
        </div>
        <Toggle checked={bodyweightOnly} onChange={setBodyweightOnly} label="No equipment only" />
      </div>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3" data-testid="exercise-list">
        {shown.map((e) => (
          <Link key={e.id} to={`/client/home-workout/${e.slug}`} className="group rounded-2xl border border-navy-600/60 p-4 transition hover:border-brand-500/60 hover:shadow-glow">
            <div className="mb-2 flex items-start justify-between gap-2"><h3 className="h-display text-lg font-semibold text-ink-100">{e.name}</h3><Badge tone={LEVEL[e.difficulty] || 'gray'}>{e.difficulty}</Badge></div>
            <p className="text-xs text-ink-400">{e.muscles.join(', ')}</p>
            <p className="mt-2 text-sm text-ink-300">{e.description}</p>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-ink-500">
              <Badge tone="gray">{EQUIPMENT[e.config.equipment] || e.config.equipment}</Badge>
              <span>{e.config.mode === 'hold' ? 'Timed hold' : 'Rep count'} · {e.camera_view}-on camera</span>
            </div>
            <p className="mt-3 text-sm font-semibold text-lime-300 group-hover:text-ink-100">View guide and start</p>
          </Link>
        ))}
        {!shown.length && <p className="col-span-full text-sm text-ink-400">No exercises here without equipment. Turn the filter off to see them all.</p>}
      </div>
    </div>
  );
}

export function ConsentModal({ open, notice, onAccept, onClose, busy }) {
  return (
    <Modal open={open} onClose={onClose} title="Before you use the camera" size="md"
      footer={<><Button variant="ghost" onClick={onClose}>Not now</Button><Button icon={ShieldCheck} onClick={onAccept} loading={busy}>I understand, allow camera use</Button></>}>
      <div className="space-y-3 text-sm text-ink-300">
        <p>{notice}</p>
        <ul className="list-disc space-y-1 pl-5">
          <li>Your phone analyses the video live. No video or photos are saved or uploaded.</li>
          <li>Only a summary is stored: repetitions, joint angles, timing and the feedback shown.</li>
          <li>Your trainer sees the summary only while sharing is on. You can turn it off any time.</li>
          <li>The gym admin and technicians cannot see any of it.</li>
        </ul>
      </div>
    </Modal>
  );
}

function SessionModal({ id, exercises, onClose, onDeleted }) {
  const q = useFetch(id ? `/api/home-workout/sessions/${id}/` : null, { enabled: Boolean(id) });
  const [confirm, dialog] = useConfirm();
  const [run, busy] = useAction();
  const s = q.data;
  const config = s && exercises.find((e) => e.id === s.exercise)?.config;
  const del = async () => {
    if (!(await confirm({ title: 'Delete this workout?', text: 'The summary is removed from your history and from what your trainer can see.', danger: true, confirmLabel: 'Delete' }))) return;
    run(() => api.delete(`/api/home-workout/sessions/${id}/`), { success: 'Deleted', onDone: onDeleted });
  };
  return (
    <>
      <Modal open={Boolean(id)} onClose={onClose} title={s ? `${s.exercise_name} · ${fdatetime(s.started_at)}` : 'Workout'} size="lg"
        footer={<><Button variant="danger" icon={Trash2} onClick={del} loading={busy}>Delete</Button><Button variant="secondary" onClick={onClose}>Close</Button></>}>
        <Async q={q}>{() => (
          <div className="space-y-3">
            {s.source === 'demo' && <Note tone="blue">This was a simulated workout (no camera), made with the demo figure.</Note>}
            <AnalysisView config={config} analysis={s.analysis} records={s.records} reps={s.reps} seconds={s.duration_seconds} target={s.target_reps} />
          </div>
        )}</Async>
      </Modal>
      {dialog}
    </>
  );
}

export default function HomeWorkout() {
  const ov = useFetch('/api/home-workout/overview/');
  const ex = useFetch('/api/home-workout/exercises/');
  const [consentOpen, setConsentOpen] = useState(false);
  const [open, setOpen] = useState(null);
  const [run, busy] = useAction();
  const reload = ov.reload;
  const exercises = ex.data || [];

  const accept = () => run(() => api.post('/api/home-workout/consent/'), { success: 'Camera notice accepted', onDone: () => { setConsentOpen(false); reload(); } });
  const withdraw = () => run(() => api.delete('/api/home-workout/consent/'), { success: 'Camera permission withdrawn', onDone: reload });
  const share = (v) => run(() => api.patch('/api/home-workout/settings/', { share_with_trainer: v }), { success: v ? 'Your trainer can see your summaries' : 'Sharing is off', onDone: reload });

  return (
    <>
      <PageHeader title="Flexoryn Home" subtitle="Work out at home. Your phone camera counts repetitions and gives simple posture feedback. You decide what is saved and who sees it." />
      <SafetyNote className="mb-6" />
      <Async q={ov}>{(o) => (
        <div className="space-y-6">
          {!o.settings.camera_consent && (
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-start gap-3"><span className="rounded-xl bg-brand-500/15 p-2 text-lime-300"><Camera className="h-5 w-5" /></span>
                  <div><p className="font-semibold text-ink-100">Allow camera use first</p><p className="text-sm text-ink-400">Read a short privacy notice, then you can start. You can also try a simulated workout without a camera.</p></div></div>
                <Button onClick={() => setConsentOpen(true)}>Read the notice</Button>
              </div>
            </Card>
          )}

          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatCard label="Workouts" value={o.stats.sessions} icon={Dumbbell} hint={`${o.stats.week_sessions} this week`} />
            <StatCard label="Total reps" value={o.stats.total_reps} icon={Flame} tone="orange" hint={`${o.stats.week_reps} this week`} />
            <StatCard label="Time trained" value={`${o.stats.total_minutes} min`} icon={Timer} tone="gray" />
            <StatCard label="Within reference" value={o.stats.avg_clean_percent == null ? '-' : `${o.stats.avg_clean_percent}%`} icon={Target} tone="green" hint="reps with no flagged condition" />
          </div>

          {o.assignments.length > 0 && (
            <Card title="From your trainer" subtitle="Exercises your trainer asked you to do" actions={<Badge tone="blue">{o.assignments.length} to do</Badge>}>
              <ul className="space-y-3">
                {o.assignments.map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-navy-600/60 p-4">
                    <div className="min-w-0"><p className="font-semibold text-ink-100">{a.exercise_name} <span className="font-normal text-ink-400">{a.sets} sets of {a.reps_per_set} ({a.target_reps} reps)</span></p>
                      <p className="text-xs text-ink-400"><UserRound className="mr-1 inline h-3 w-3" />{a.trainer_name}{a.due_on && ` · due ${fdate(a.due_on)}`}</p>
                      {a.note && <p className="mt-1 text-sm text-ink-300">{a.note}</p>}</div>
                    <Button as={Link} to={`/client/home-workout/${a.exercise_slug}?assignment=${a.id}`} icon={PlayCircle}>Start</Button>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <Card title="Choose an exercise" subtitle="12 focused exercises. Each targets a different movement or muscle purpose, with no duplicate variations.">
            <Async q={ex}>{(list) => <ExerciseMenu list={list} />}</Async>
          </Card>

          <Card title="Your recent workouts" padded={false}>
            <Table rows={o.recent} onRowClick={(r) => setOpen(r.id)} empty={<EmptyState icon={ClipboardList} title="No home workouts yet" text="Pick an exercise above. Try the simulated demo if you want to see how it works first." />}
              columns={[
                { key: 'started_at', header: 'When', render: (r) => fdatetime(r.started_at) },
                { key: 'exercise_name', header: 'Exercise' },
                { key: 'reps', header: 'Reps', render: (r) => (r.target_reps ? `${r.reps} / ${r.target_reps}` : r.reps) },
                { key: 'clean', header: 'Within reference', render: (r) => (r.reps ? `${r.analysis?.clean_reps ?? 0} of ${r.reps}` : '-') },
                { key: 'time', header: 'Time', render: (r) => mmss(r.duration_seconds) },
                { key: 'source', header: '', render: (r) => (r.source === 'demo' ? <Badge tone="gray">Simulated</Badge> : <Badge tone="green" dot>Camera</Badge>) },
              ]} />
          </Card>

          <Card title="Privacy" subtitle="You are in control of your home workout data">
            <div className="space-y-4">
              <Toggle checked={o.settings.share_with_trainer} onChange={share} label="Let my trainer see my home workout summaries"
                hint={o.settings.has_trainer ? 'Only your assigned trainer. Turn this off and they will see nothing, even past workouts.' : 'You have no trainer yet. This applies once one is assigned.'} />
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-navy-600/50 pt-4">
                <p className="text-sm text-ink-300">{o.settings.camera_consent ? <><CheckCircle2 className="mr-1 inline h-4 w-4 text-ok-400" />Camera notice accepted on {fdate(o.settings.camera_consent_at)}</> : 'Camera notice not accepted yet'}</p>
                {o.settings.camera_consent && <Button variant="secondary" size="sm" onClick={withdraw} loading={busy}>Withdraw camera permission</Button>}
              </div>
            </div>
          </Card>
          <SessionModal id={open} exercises={exercises} onClose={() => setOpen(null)} onDeleted={() => { setOpen(null); reload(); }} />
          <ConsentModal open={consentOpen} notice={o.settings.notice} onAccept={accept} onClose={() => setConsentOpen(false)} busy={busy} />
        </div>
      )}</Async>
    </>
  );
}
