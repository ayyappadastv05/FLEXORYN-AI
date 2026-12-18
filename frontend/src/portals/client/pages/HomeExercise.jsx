import { useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Camera, CheckCircle2, Eye, PlayCircle, Sparkles } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, ErrorBox, Note, PageHeader, Select } from '../../../components/ui.jsx';
import { cameraSupport } from '../../../lib/pose/runner.js';
import { ExerciseFigure, SafetyNote } from '../home/shared.jsx';
import { ConsentModal, EQUIPMENT } from './HomeWorkout.jsx';
import { METRIC_LABEL } from '../../../lib/pose/draw.js';



export default function HomeExercise() {
  const { slug } = useParams();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const ex = useFetch('/api/home-workout/exercises/');
  const ov = useFetch('/api/home-workout/overview/');
  const [facing, setFacing] = useState('user');
  const [consentOpen, setConsentOpen] = useState(false);
  const [run, busy] = useAction();
  const assignment = sp.get('assignment');
  const support = cameraSupport();

  const go = (mode) => nav(`/client/home-workout/${slug}/live?mode=${mode}&facing=${facing}${assignment ? `&assignment=${assignment}` : ''}`);
  const startCamera = (o) => (o.settings.camera_consent ? go('camera') : setConsentOpen(true));
  const accept = () => run(() => api.post('/api/home-workout/consent/'), { success: 'Camera notice accepted', onDone: () => { setConsentOpen(false); ov.reload(); go('camera'); } });

  return (
    <Async q={ex}>{(list) => {
      const e = list.find((x) => x.slug === slug);
      if (!e) return <ErrorBox error="That exercise does not exist." />;
      const c = e.config;
      const a = ov.data?.assignments.find((x) => String(x.id) === assignment);
      return (
        <>
          <PageHeader back="/client/home-workout" title={e.name} subtitle={e.description} actions={<Badge tone={e.difficulty === 'beginner' ? 'green' : 'orange'}>{e.difficulty}</Badge>} />
          {a && <div className="mb-6"><Note tone="blue" icon={CheckCircle2} title="Assigned by your trainer">{a.sets} sets of {a.reps_per_set} ({a.target_reps} reps).{a.note && ` ${a.note}`}</Note></div>}
          <div className="grid gap-6 lg:grid-cols-[minmax(0,360px)_1fr]">
            <div className="space-y-3">
              <ExerciseFigure config={c} slug={e.slug} view={e.camera_view} />
              <p className="text-center text-xs text-ink-500">Guide animation: a simple figure showing the movement.</p>
            </div>
            <div className="space-y-6">
              <Card title="How to do it" subtitle={`${EQUIPMENT[c.equipment] || c.equipment} · camera view: ${e.camera_view}-on`}>
                <ol className="list-decimal space-y-2 pl-5 text-sm text-ink-200">{e.instructions.map((s) => <li key={s}>{s}</li>)}</ol>
                <p className="label mt-5">Muscles worked</p>
                <div className="flex flex-wrap gap-2">{e.muscles.map((m) => <Badge key={m}>{m}</Badge>)}</div>
              </Card>
              <Card title="Set up your phone">
                <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink-300">{e.tips.map((t) => <li key={t}>{t}</li>)}</ul>
              </Card>
              <Card title="What the camera checks" subtitle="Simple rules on joint angles, the same numbers every time">
                <ul className="space-y-1.5 text-sm text-ink-300">
                  {c.mode === 'hold' ? (
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />A hold counts when your {METRIC_LABEL[c.hold.metric].toLowerCase()} stays between {c.hold.min}&deg; and {c.hold.max}&deg; for {Math.round(c.hold_ms / 1000)} seconds.</li>
                  ) : c.direction === 'up' ? (<>
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />A repetition counts when your {c.joint} angle opens above {c.count_above}&deg; and you return below {c.top + 10}&deg;.</li>
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />Range: the highest angle should reach about {c.good_above}&deg; or more.</li>
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />Pace: a repetition shorter than {(c.min_rep_ms / 1000).toFixed(1)} s is flagged as too fast.</li>
                  </>) : (<>
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />A repetition counts when your {c.joint} angle bends below {c.count_below}&deg; and you return above {c.top - 10}&deg;.</li>
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />Range: the lowest angle should reach about {c.good_below}&deg; or less.</li>
                    <li><Eye className="mr-1.5 inline h-4 w-4 text-lime-300" />Pace: a repetition shorter than {(c.min_rep_ms / 1000).toFixed(1)} s is flagged as too fast.</li>
                  </>)}
                  {c.checks.map((k) => <li key={k.id}><Eye className="mr-1.5 inline h-4 w-4 text-red-400" />{METRIC_LABEL[k.metric]}: its line turns red {k.op === 'gt' ? 'above' : 'below'} {k.limit}&deg;. {k.tip}</li>)}
                </ul>
                <p className="mt-3 text-xs text-ink-400">On the camera screen each tracked angle is shown in degrees next to its joint. <span className="font-semibold text-ok-400">Green</span> means good form; <span className="font-semibold text-bad-400">red</span> means that part is outside the reference range.</p>
                <p className="mt-3 text-xs text-ink-500">These are starting rules, not medical standards. Your own range and body are different, so treat the feedback as a guide.</p>
              </Card>
              <SafetyNote />
              <Card title="Ready?">
                {!support.ok && <div className="mb-4"><Note tone="orange">{support.reason} You can still try the simulated workout.</Note></div>}
                <div className="flex flex-wrap items-end gap-3">
                  <div className="w-44"><label className="label" htmlFor="facing">Camera</label>
                    <Select id="facing" value={facing} onChange={(ev) => setFacing(ev.target.value)} options={[{ value: 'user', label: 'Front (selfie)' }, { value: 'environment', label: 'Back camera' }]} /></div>
                  <Button icon={Camera} size="lg" disabled={!support.ok || !ov.data} onClick={() => startCamera(ov.data)}>Start with camera</Button>
                  <Button icon={Sparkles} size="lg" variant="secondary" onClick={() => go('demo')}>Try simulated demo</Button>
                </div>
                <p className="mt-3 text-xs text-ink-500">The simulated demo moves the guide figure through the exercise so you can see counting and feedback without a camera. It is saved as &ldquo;Simulated&rdquo;.</p>
              </Card>
            </div>
          </div>
          <ConsentModal open={consentOpen} notice={ov.data?.settings.notice} onAccept={accept} onClose={() => setConsentOpen(false)} busy={busy} />
        </>
      );
    }}</Async>
  );
}
