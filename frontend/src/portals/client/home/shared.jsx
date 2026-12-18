import { useEffect, useRef } from 'react';
import { ShieldAlert } from 'lucide-react';
import { Badge, Note } from '../../../components/ui.jsx';
import { demoFrame } from '../../../lib/pose/demo.js';
import { drawSkeleton, readouts } from '../../../lib/pose/draw.js';
import { improve as improveList } from '../../../lib/pose/engine.js';

export const SAFETY_TEXT = 'Stop if you feel pain or discomfort. Flexoryn Home gives basic movement feedback only. It is not medical advice and cannot detect injuries.';

export function SafetyNote({ className }) {
  return <div className={className}><Note tone="orange" icon={ShieldAlert} title="Train safely">{SAFETY_TEXT}</Note></div>;
}

/** A looping stick-figure that shows the movement, drawn with the same code as the live skeleton. Decorative guide, not a person. */
export function ExerciseFigure({ config, slug, view, className = '' }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !config) return undefined;
    let raf; const t0 = performance.now();
    const loop = () => { const lm = demoFrame(config, performance.now() - t0, { repMs: 3000, slug, view }); drawSkeleton(canvas, lm, { show: readouts(config, lm) }); raf = requestAnimationFrame(loop); };
    loop();
    return () => cancelAnimationFrame(raf);
  }, [config, slug, view]);
  return <canvas ref={ref} width={360} height={360} role="img" aria-label="Animated guide of the movement" className={`aspect-square w-full rounded-2xl border border-navy-600/60 bg-[#0b0b0b] ${className}`} />;
}

export const issueText = (config, code) => config?.messages?.[code] || code;
export const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}`;

function Tile({ label, value, sub }) {
  return (
    <div className="rounded-xl border border-navy-600/60 bg-navy-850 p-3">
      <p className="text-xs text-ink-400">{label}</p>
      <p className="h-display text-2xl font-semibold text-ink-100">{value}</p>
      {sub && <p className="text-xs text-ink-500">{sub}</p>}
    </div>
  );
}

/** Totals, feedback lines and the repetition table for one workout. `analysis` is the same shape from the browser engine and the server. */
export function AnalysisView({ config, analysis, records, reps, seconds, target, previous }) {
  const clean = analysis?.clean_reps ?? 0;
  const hold = config?.mode === 'hold';
  const unit = hold ? 'hold' : 'rep';
  const fixes = improveList(config || {}, analysis?.issue_counts || {}, records || []);
  const prev = previous?.analysis;
  const pct = reps ? Math.round((100 * clean) / reps) : 0;
  const prevPct = previous?.reps ? Math.round((100 * (prev?.clean_reps ?? 0)) / previous.reps) : null;
  const next = !reps ? null : pct >= 80 ? `Good session. Next time try ${hold ? 'a little longer hold' : `${reps + 2} reps`} with the same clean form.`
    : `Next time aim for fewer red ${unit}s: slow down and fix the first point below before adding more ${unit}s.`;
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile label={hold ? 'Holds' : 'Repetitions'} value={reps} sub={target ? `of ${target}` : undefined} />
        <Tile label="Time" value={mmss(seconds)} />
        <Tile label="Within the reference" value={reps ? `${clean} of ${reps}` : '-'} sub="no flagged condition" />
        <Tile label={config?.direction === 'up' ? 'Average highest angle' : hold ? 'Average angle' : 'Average lowest angle'} value={analysis?.avg_min_angle != null ? `${Math.round(analysis.avg_min_angle)}°` : '-'} sub={analysis?.best_min_angle != null ? `best ${Math.round(analysis.best_min_angle)}°` : undefined} />
      </div>
      {reps > 0 && (
        <div className="rounded-xl border border-brand-500/40 bg-brand-500/10 p-4" data-testid="improve">
          <p className="label">What to improve next time</p>
          {fixes.length ? (
            <ol className="mt-1 space-y-2 text-sm text-ink-100">
              {fixes.map((f, i) => (
                <li key={f.id} className="flex gap-3"><span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-bad-500/20 text-xs font-bold text-bad-400">{i + 1}</span>
                  <span><span className="font-semibold">{f.tip}</span><span className="block text-xs text-ink-400">Flagged in {f.count} of {reps} {unit}s{f.reps?.length ? ` (${unit} ${f.reps.join(', ')})` : ''}.</span></span></li>
              ))}
            </ol>
          ) : <p className="mt-1 text-sm text-ink-100">Nothing to fix. Every {unit} stayed inside the reference range.</p>}
          {next && <p className="mt-3 border-t border-brand-500/30 pt-3 text-sm text-ink-200"><span className="font-semibold">Next goal: </span>{next}</p>}
          {prevPct != null && <p className="mt-1 text-xs text-ink-400">Last time: {prev?.clean_reps ?? 0} of {previous.reps} {unit}s clean ({prevPct}%). Today: {clean} of {reps} ({pct}%){pct > prevPct ? ', better.' : pct < prevPct ? '.' : ', the same.'}</p>}
        </div>
      )}
      <div>
        <p className="label">Feedback</p>
        {analysis?.feedback?.length ? <ul className="space-y-1.5 text-sm text-ink-200">{analysis.feedback.map((f) => <li key={f} className="rounded-lg border border-navy-600/60 bg-navy-850 px-3 py-2">{f}</li>)}</ul>
          : <p className="text-sm text-ink-400">No full repetition was counted, so there is nothing to review.</p>}
        <p className="mt-2 text-xs text-ink-500">Each line comes from a fixed rule on joint angles. It is guidance for technique, not a medical assessment.</p>
      </div>
      {records.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-navy-600/60">
          <table className="w-full text-sm">
            <thead className="bg-navy-850 text-left text-xs uppercase tracking-wide text-ink-400"><tr><th className="px-3 py-2">Rep</th><th className="px-3 py-2">{config?.direction === 'up' ? 'Highest angle' : hold ? 'Angle' : 'Lowest angle'}</th><th className="px-3 py-2">Time</th><th className="px-3 py-2">Result</th></tr></thead>
            <tbody className="divide-y divide-navy-600/50">
              {records.map((r) => (
                <tr key={r.index}>
                  <td className="px-3 py-2 text-ink-200">{r.index}</td>
                  <td className="px-3 py-2 text-ink-200">{Math.round(r.min_angle)}&deg;</td>
                  <td className="px-3 py-2 text-ink-200">{(r.duration_ms / 1000).toFixed(1)} s</td>
                  <td className="px-3 py-2"><div className="flex flex-wrap gap-1">{r.issues.length ? r.issues.map((i) => <Badge key={i} tone="orange">{issueText(config, i)}</Badge>) : <Badge tone="green">Good</Badge>}</div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
