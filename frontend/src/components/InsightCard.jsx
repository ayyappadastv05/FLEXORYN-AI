import { Badge, Note } from './ui.jsx';
import { fdate, fdatetime } from '../lib/format.js';

const TONE = { good: 'green', watch: 'orange', neutral: 'gray' };
const TONE_LABEL = { good: 'Going well', watch: 'Worth a look', neutral: 'Note' };
const SRC = { attendance_days: 'check-in days', workout_days: 'training days', meal_days: 'meal-log days', water_days: 'water-log days', measurements: 'measurements', recovery_days: 'recovery notes' };

/** One AI progress summary, always shown with where it came from, what it used and what it cannot tell you. */
export default function InsightCard({ ins, actions }) {
  return (
    <article className="space-y-4 rounded-2xl border border-navy-600/60 bg-navy-850 p-5" aria-label={`Progress summary ${fdate(ins.period_start)} to ${fdate(ins.period_end)}`}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div><h3 className="font-semibold text-ink-100">{fdate(ins.period_start)} to {fdate(ins.period_end)}</h3><p className="text-xs text-ink-400">Created {fdatetime(ins.created_at)}{ins.client_name ? ` for ${ins.client_name}` : ''}</p></div>
        <div className="flex flex-wrap gap-2"><Badge tone={ins.provider === 'gemini' ? 'blue' : 'gray'}>{ins.provider === 'gemini' ? 'Worded by AI' : 'Rule-based'}</Badge><Badge tone={ins.review_status === 'reviewed' ? 'green' : ins.review_status === 'dismissed' ? 'gray' : 'orange'} dot>{ins.review_label}</Badge></div>
      </header>
      <p className="text-sm text-ink-100">{ins.summary}</p>
      <ul className="space-y-2">
        {ins.findings.map((f, i) => <li key={i} className="flex flex-wrap items-start gap-2 text-sm"><Badge tone={TONE[f.tone]} className="shrink-0">{TONE_LABEL[f.tone]}</Badge><span className="min-w-0 flex-1 text-ink-200"><span className="font-semibold text-ink-100">{f.area}.</span> {f.text}</span></li>)}
      </ul>
      {ins.suggestions.length > 0 && <div><p className="label mb-1">Things to consider</p><ul className="list-disc space-y-1 pl-5 text-sm text-ink-200">{ins.suggestions.map((s, i) => <li key={i}>{s}</li>)}</ul></div>}
      {ins.trainer_comment && <Note tone="green" title={`${ins.reviewed_by_name || 'Trainer'} wrote`}>{ins.trainer_comment}</Note>}
      <div className="border-t border-navy-600/50 pt-3 text-xs text-ink-400">
        <p><span className="font-semibold text-ink-300">Built from:</span> {Object.entries(ins.source_records).filter(([, n]) => n > 0).map(([k, n]) => `${n} ${SRC[k]}`).join(', ') || 'no records'}.</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-5">{ins.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
      </div>
      {actions}
    </article>
  );
}
