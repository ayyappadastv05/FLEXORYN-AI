import { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AlertTriangle, Camera, CheckCircle2, Flag, Save, Sparkles, Trash2, Video, XCircle } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, ErrorBox, Note, PageHeader, Progress, Select, Spinner, useConfirm } from '../../../components/ui.jsx';
import { bodyMetrics, makeCounter, summarise } from '../../../lib/pose/engine.js';
import { demoFrame } from '../../../lib/pose/demo.js';
import { drawSkeleton, readouts } from '../../../lib/pose/draw.js';
import { startCamera } from '../../../lib/pose/runner.js';
import { AnalysisView, SafetyNote, mmss } from '../home/shared.jsx';

const TARGETS = [5, 8, 10, 12, 15, 20].map((n) => ({ value: String(n), label: `${n} reps` }));
const HOLD_TARGETS = [1, 2, 3, 4, 5].map((n) => ({ value: String(n), label: `${n} ${n === 1 ? 'hold' : 'holds'}` }));

function Session({ exercise, assignment, mode, facing, previous }) {
  const nav = useNavigate();
  const hold = exercise.config.mode === 'hold';
  // a simulated hold is shortened so the demo does not take minutes; it is saved as Simulated
  const config = mode === 'demo' && hold ? { ...exercise.config, hold_ms: 4000 } : exercise.config;
  const START_HINT = config.start_hint || 'Get into the starting position with your whole body in view.';
  const [run, saving] = useAction();
  const [confirm, dialog] = useConfirm();
  const [phase, setPhase] = useState('setup');          // setup > loading > countdown > live > summary
  const [error, setError] = useState(null);
  const [count, setCount] = useState(3);
  const [target, setTarget] = useState(String(assignment?.target_reps || (hold ? 3 : mode === 'demo' ? 5 : 10)));
  const [ui, setUi] = useState({ reps: 0, angle: null, issues: [], visible: true, armed: false, seconds: 0, chips: [], holding: false, holdMs: 0 });
  const [result, setResult] = useState(null);

  const video = useRef(null), canvas = useRef(null), counter = useRef(null), cam = useRef(null), lastLm = useRef(null);
  const live = useRef(false), liveT0 = useRef(0), startedAt = useRef(null), lastSeen = useRef(0), raf = useRef(0), finishing = useRef(false);
  const targetN = Math.max(1, Number(target) || 10);
  const targetRef = useRef(targetN);
  targetRef.current = targetN;

  const teardown = () => {
    live.current = false;
    cancelAnimationFrame(raf.current);
    cam.current?.stop();
    cam.current = null;
  };
  useEffect(() => teardown, []);   // leaving the page always turns the camera off

  const finish = () => {
    if (finishing.current) return;
    finishing.current = true;
    const seconds = Math.max(1, Math.round((performance.now() - liveT0.current) / 1000));
    const records = counter.current.reps.slice();
    teardown();
    setResult({ records, seconds, analysis: summarise(config, records), reached: records.length >= targetRef.current });
    setPhase('summary');
  };

  const onFrame = (t, lm, raw) => {
    const c = counter.current;
    if (!c) return;
    const key = hold ? config.hold.metric : config.joint;
    if (lm && bodyMetrics(lm)[key] != null) lastSeen.current = performance.now();
    if (live.current) c.update(t, lm || []);
    lastLm.current = lm;
    if (canvas.current) {
      if (raw && video.current && mode === 'camera' && canvas.current.width !== video.current.videoWidth) { canvas.current.width = video.current.videoWidth; canvas.current.height = video.current.videoHeight; }
      const bad = live.current ? c.badMetrics() : new Set();
      drawSkeleton(canvas.current, raw, { bad, mirror: mode === 'camera' && facing === 'user', show: readouts(config, lm, bad) });
    }
  };

  // loading: open the camera (or start the demo clock), then count down 3, 2, 1
  useEffect(() => {
    if (phase !== 'loading') return undefined;
    let dead = false;
    counter.current = makeCounter(config);
    finishing.current = false;
    (async () => {
      try {
        if (mode === 'camera') cam.current = await startCamera(video.current, onFrame, { facing, modelComplexity: 1 });
        if (dead) { cam.current?.stop(); return; }
        setPhase('countdown');
      } catch (e) { if (!dead) { setError(e.message || 'Could not start.'); setPhase('setup'); } }
    })();
    return () => { dead = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase === 'loading']);

  useEffect(() => {
    if (phase !== 'countdown') return undefined;
    setCount(3);
    const id = setInterval(() => setCount((n) => {
      if (n > 1) return n - 1;
      clearInterval(id);
      live.current = true; liveT0.current = performance.now(); startedAt.current = new Date(); lastSeen.current = performance.now();
      setPhase('live');
      return 0;
    }), 1000);
    if (mode === 'demo') startDemoClock();
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase === 'countdown']);

  // the simulated figure runs from the moment the countdown starts; its clock restarts at "go" so the first repetition is not cut short
  function startDemoClock() {
    let t0 = performance.now(), last = 0, wasLive = false;
    const loop = () => {
      const now = performance.now();
      if (live.current && !wasLive) { wasLive = true; t0 = now; }
      const t = now - t0;
      if (now - last >= 66) { last = now; const lm = demoFrame(config, wasLive ? t : 0, { repMs: 2600, restMs: 1200, slug: exercise.slug, view: exercise.camera_view }); lastSeen.current = now; onFrame(t, lm, lm); }
      raf.current = requestAnimationFrame(loop);
    };
    raf.current = requestAnimationFrame(loop);
  }

  // live: refresh the numbers on screen, and stop by itself when the target is reached
  useEffect(() => {
    if (phase !== 'live') return undefined;
    const id = setInterval(() => {
      const c = counter.current;
      const bad = c.badMetrics();
      setUi({ reps: c.reps.length, angle: c.lastAngle, issues: c.liveIssues, armed: c.armed, visible: performance.now() - lastSeen.current < 1500, seconds: (performance.now() - liveT0.current) / 1000,
        chips: readouts(config, lastLm.current, bad), holding: Boolean(c.holding), holdMs: c.holdMsNow || 0 });
      if (c.reps.length >= targetRef.current) setTimeout(finish, 700);
    }, 150);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase]);

  const save = () => run(() => api.post('/api/home-workout/sessions/', {
    exercise: exercise.id, assignment: assignment?.id || null, source: mode, started_at: startedAt.current.toISOString(), duration_seconds: result.seconds,
    target_reps: assignment ? null : targetN, status: result.reached ? 'completed' : 'stopped', records: result.records,
  }), { success: 'Workout saved', onDone: () => nav('/client/home-workout') });
  const discard = async () => { if (await confirm({ title: 'Discard this workout?', text: 'Nothing will be saved.', danger: true, confirmLabel: 'Discard' })) nav('/client/home-workout'); };
  const cancel = async () => { if (await confirm({ title: 'Stop without saving?', text: 'Your repetitions so far will be lost.', danger: true, confirmLabel: 'Stop' })) { teardown(); nav('/client/home-workout'); } };

  if (phase === 'summary') {
    const { records, seconds, analysis } = result;
    return (
      <div className="space-y-6">
        <Card title="Workout summary" subtitle={`${exercise.name}${mode === 'demo' ? ' · simulated' : ''}`}>
          {mode === 'demo' && <div className="mb-4"><Note tone="blue">This was a simulated workout with the guide figure. It will be saved as &ldquo;Simulated&rdquo;.</Note></div>}
          <AnalysisView config={config} analysis={analysis} records={records} reps={records.length} seconds={seconds} target={assignment?.target_reps || targetN} previous={previous} />
        </Card>
        <SafetyNote />
        <div className="flex flex-wrap gap-3">
          <Button icon={Save} size="lg" onClick={save} loading={saving} disabled={!records.length}>Save workout</Button>
          <Button icon={Trash2} size="lg" variant="secondary" onClick={discard} disabled={saving}>Discard</Button>
        </div>
        {!records.length && <p className="text-sm text-ink-400">{hold ? 'No full hold was counted' : 'No full repetition was counted'}, so there is nothing to save. Check the setup tips and try again.</p>}
        {dialog}
      </div>
    );
  }

  if (phase === 'setup') {
    return (
      <div className="mx-auto max-w-2xl space-y-6">
        {error && <ErrorBox error={error} />}
        <Card title={mode === 'camera' ? 'Camera workout' : 'Simulated workout'} subtitle={exercise.name}>
          <div className="space-y-4 text-sm text-ink-300">
            <p>{mode === 'camera' ? 'Place your phone so your whole body is in view, side-on. Good light helps. When you press start, the camera opens and a 3 second countdown begins.' : 'The guide figure will do the exercise by itself so you can see how counting and feedback work. No camera is used.'}</p>
            <p>{START_HINT}</p>
            {!assignment && <div className="w-40"><label className="label" htmlFor="tgt">{hold ? `Target (${Math.round(exercise.config.hold_ms / 1000)} s each)` : 'Target'}</label><Select id="tgt" value={target} onChange={(e) => setTarget(e.target.value)} options={hold ? HOLD_TARGETS : TARGETS} /></div>}
            {assignment && <Badge tone="blue">Target from your trainer: {assignment.target_reps} reps</Badge>}
            {mode === 'camera' && <p className="text-xs text-ink-500">Video is analysed on this device and never saved or uploaded. The first start can take a few seconds while the pose model loads.</p>}
          </div>
          <div className="mt-6 flex flex-wrap gap-3"><Button size="lg" icon={mode === 'camera' ? Camera : Sparkles} onClick={() => { setError(null); setPhase('loading'); }}>Start</Button><Button size="lg" variant="ghost" onClick={() => nav(`/client/home-workout/${exercise.slug}`)}>Back</Button></div>
        </Card>
        <SafetyNote />
      </div>
    );
  }

  // loading, countdown, live: the stage
  const sq = mode === 'demo';
  const msgs = config.messages || {};
  const status = !ui.visible && mode === 'camera' ? { tone: 'red', icon: XCircle, text: 'Step back so your whole body is in view.' }
    : phase === 'live' && !ui.armed ? { tone: 'orange', icon: AlertTriangle, text: START_HINT }
    : phase === 'live' && hold && !ui.holding ? { tone: 'orange', icon: AlertTriangle, text: `Get into position and hold. ${START_HINT}` }
    : ui.issues.length ? { tone: 'orange', icon: AlertTriangle, text: msgs[ui.issues[0]] || 'Adjust your position.' }
    : { tone: 'green', icon: CheckCircle2, text: 'Good. Keep it slow and controlled.' };
  const tone = { red: 'border-bad-500/50 bg-bad-500/10', orange: 'border-warn-500/50 bg-warn-500/10', green: 'border-ok-500/40 bg-ok-500/10' }[status.tone];
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
      <div className="relative mx-auto w-full max-w-2xl aspect-[3/4] lg:aspect-video overflow-hidden rounded-2xl border border-navy-600/60 bg-black">
        <div className="absolute inset-0">
          {mode === 'camera' && <video ref={video} className={`h-full w-full object-cover ${facing === 'user' ? '-scale-x-100' : ''}`} playsInline muted />}
          <canvas ref={canvas} width={sq ? 480 : 640} height={sq ? 480 : 480} className="absolute inset-0 h-full w-full" />
        </div>
        {phase === 'loading' && <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-black/70 text-sm text-white"><Spinner />{mode === 'camera' ? 'Opening the camera and loading the pose model...' : 'Getting ready...'}</div>}
        {phase === 'countdown' && <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/55 text-white"><p className="text-sm">Get into position</p><p className="h-display text-8xl font-bold text-lime-300">{count || 'Go'}</p></div>}
        {phase === 'live' && <span className="absolute left-3 top-3 flex items-center gap-1.5 rounded-full bg-black/60 px-2.5 py-1 text-xs font-semibold text-white"><span className="h-2 w-2 animate-pulse rounded-full bg-bad-500" />{mode === 'camera' ? 'LIVE' : 'SIMULATED'} {mmss(ui.seconds)}</span>}
      </div>
      <div className="space-y-4">
        <Card>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-400">{exercise.name}</p>
          <p className="h-display mt-1 text-6xl font-bold text-ink-100" data-testid="rep-count">{ui.reps}<span className="text-2xl font-medium text-ink-400"> / {assignment?.target_reps || targetN}</span>{hold && <span className="ml-2 text-base font-medium text-ink-400">holds</span>}</p>
          <Progress value={(ui.reps / (assignment?.target_reps || targetN)) * 100} tone="blue" className="mt-3" />
          {hold && <p className="mt-3 text-sm text-ink-400">Hold: <span className="font-semibold text-ink-100" data-testid="hold-time">{(ui.holdMs / 1000).toFixed(0)} s / {(config.hold_ms / 1000).toFixed(0)} s</span></p>}
          <ul className="mt-3 grid gap-1.5 text-sm" data-testid="angle-chips" aria-label="Angles">
            {ui.chips.filter((c) => c.value != null).map((c) => (
              <li key={c.metric} data-bad={c.bad ? '1' : '0'} className={`flex items-center justify-between rounded-lg border px-3 py-1.5 ${c.bad ? 'border-bad-500/60 bg-bad-500/10 text-bad-400' : 'border-ok-500/40 bg-ok-500/10 text-ok-400'}`}>
                <span className="flex items-center gap-1.5">{c.bad ? <XCircle className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}{c.label}</span>
                <span className="font-semibold">{Math.round(c.value)}&deg;</span>
              </li>
            ))}
            {!ui.chips.some((c) => c.value != null) && <li className="text-ink-500">Angles appear when the camera sees you.</li>}
          </ul>
          <p className="mt-2 text-xs text-ink-500">Green lines mean good form. A line turns red where the form is outside the reference range.</p>
        </Card>
        <div className={`flex items-start gap-3 rounded-xl border p-4 text-sm text-ink-100 ${tone}`} role="status" aria-live="polite"><status.icon className="mt-0.5 h-4 w-4 shrink-0" /><p>{phase === 'live' ? status.text : 'Stand ready. Counting starts after the countdown.'}</p></div>
        <div className="flex flex-wrap gap-3"><Button icon={Flag} size="lg" onClick={finish} disabled={phase !== 'live'}>Finish</Button><Button icon={Video} variant="ghost" size="lg" onClick={cancel}>Cancel</Button></div>
        <p className="text-xs text-ink-500">Stop if you feel pain or discomfort. Feedback is guidance only, not medical advice.</p>
      </div>
      {dialog}
    </div>
  );
}

export default function HomeLive() {
  const { slug } = useParams();
  const [sp] = useSearchParams();
  const ex = useFetch('/api/home-workout/exercises/');
  const ov = useFetch('/api/home-workout/overview/');
  const mode = sp.get('mode') === 'camera' ? 'camera' : 'demo';
  return (
    <>
      <PageHeader back={`/client/home-workout/${slug}`} title="Live workout" subtitle="Your phone follows your joints, counts repetitions and flags simple posture issues as you go." />
      <Async q={ex}>{(list) => (
        <Async q={ov}>{(o) => {
          const e = list.find((x) => x.slug === slug);
          if (!e) return <ErrorBox error="That exercise does not exist." />;
          if (mode === 'camera' && !o.settings.camera_consent) return <Note tone="orange" icon={AlertTriangle} title="Camera notice not accepted">Go back to the exercise page and accept the camera notice first.</Note>;
          const a = o.assignments.find((x) => String(x.id) === sp.get('assignment'));
          const previous = (o.recent || []).find((r) => r.exercise_slug === slug);
          return <Session key={`${slug}-${mode}`} exercise={e} previous={previous} assignment={a} mode={mode} facing={sp.get('facing') === 'environment' ? 'environment' : 'user'} />;
        }}</Async>
      )}</Async>
    </>
  );
}
