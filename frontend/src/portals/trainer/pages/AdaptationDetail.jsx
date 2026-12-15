import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Check, Pencil, X } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, Field, KeyValue, Note, PageHeader, StatusBadge, Textarea } from '../../../components/ui.jsx';
import { post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { errMsg } from '../../../api/client.js';
import { fdatetime } from '../../../lib/format.js';
import { ADAPT_TONE } from './Adaptations.jsx';

export default function AdaptationDetail() {
  const { id } = useParams();
  const toast = useToast();
  const q = useFetch(`/api/adaptations/${id}/`);
  const [choice, setChoice] = useState({}); // itemId -> 'suggested' | candidate id | 'keep' | 'remove'
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState('');
  const a = q.data;
  useEffect(() => { if (a) setChoice(Object.fromEntries(a.items.map((i) => [i.id, 'suggested']))); }, [a?.id]); // eslint-disable-line

  const decide = async (decision) => {
    setBusy(decision);
    try {
      const items = decision === 'modify' ? a.items.map((i) => { const c = choice[i.id]; if (c === 'keep' || c === 'remove') return { item: i.id, action: c }; return { item: i.id, action: 'substitute', exercise: c === 'suggested' ? i.suggested_exercise : Number(c) }; }) : undefined;
      await post(`/api/adaptations/${id}/decide/`, { decision, note, ...(items ? { items } : {}) });
      toast.success({ approve: 'Approved - the plan was updated and the client notified', modify: 'Your changes were applied to the plan', reject: 'Rejected - the plan is unchanged' }[decision]); q.reload();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(''); }
  };
  return (
    <Async q={q}>{(a) => {
      const pending = a.status === 'pending';
      return (
        <>
          <PageHeader back="/trainer/adaptations" title={`${a.equipment_name} - ${a.client_name}`} subtitle={a.plan_title} actions={<Badge tone={ADAPT_TONE[a.status]}>{a.status}</Badge>} />
          <div className="space-y-6">
            <Card title="Why this was suggested"><p className="text-sm text-ink-100">{a.reason}</p><div className="mt-3 flex items-center gap-2 text-sm text-ink-400">Machine now: <StatusBadge status={a.equipment_status} /></div><div className="mt-4"><Note tone="blue">{a.note}</Note></div></Card>
            {a.items.map((i) => (
              <Card key={i.id} title={`Day ${i.day}: replace ${i.original_name}`} subtitle="Pick what should happen to this exercise">
                <div className="space-y-2">
                  {i.candidates.map((c) => (
                    <label key={c.exercise_id} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 ${String(choice[i.id]) === String(c.exercise_id) || (choice[i.id] === 'suggested' && c.exercise_id === i.suggested_exercise) ? 'border-brand-500 bg-brand-500/10' : 'border-navy-600/60'}`}>
                      <input type="radio" name={`i${i.id}`} disabled={!pending} className="mt-1 accent-brand-500" checked={choice[i.id] === 'suggested' ? c.exercise_id === i.suggested_exercise : String(choice[i.id]) === String(c.exercise_id)} onChange={() => setChoice((s) => ({ ...s, [i.id]: c.exercise_id }))} />
                      <span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-2 font-medium text-ink-100">{c.name}{c.exercise_id === i.suggested_exercise && <Badge tone="blue">Suggested</Badge>}<span className="text-xs text-ink-500">fit score {c.score}/100 - {c.equipment}</span></span><ul className="mt-1 list-disc pl-5 text-xs text-ink-300">{c.reasons.map((r) => <li key={r}>{r}</li>)}</ul></span>
                    </label>))}
                  <div className="flex flex-wrap gap-4 pt-1 text-sm text-ink-300">
                    {['keep', 'remove'].map((k) => <label key={k} className="flex items-center gap-2"><input type="radio" name={`i${i.id}`} disabled={!pending} className="accent-brand-500" checked={choice[i.id] === k} onChange={() => setChoice((s) => ({ ...s, [i.id]: k }))} />{k === 'keep' ? 'Keep the original (I will wait for the repair)' : 'Remove it from the plan'}</label>)}
                  </div>
                  {!pending && <p className="pt-2 text-sm text-ink-400">Final decision: <span className="text-ink-100">{i.final_action === 'substitute' ? `replaced with ${i.final_name}` : i.final_action || 'none'}</span></p>}
                </div>
              </Card>
            ))}
            {pending ? (
              <Card title="Your decision" subtitle="The client's plan changes only when you press approve or apply.">
                <Field label="Note (optional, saved with the decision)"><Textarea rows={2} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button variant="success" icon={Check} loading={busy === 'approve'} disabled={Boolean(busy)} onClick={() => decide('approve')}>Approve suggestions</Button>
                  <Button variant="secondary" icon={Pencil} loading={busy === 'modify'} disabled={Boolean(busy)} onClick={() => decide('modify')}>Apply my choices</Button>
                  <Button variant="danger" icon={X} loading={busy === 'reject'} disabled={Boolean(busy)} onClick={() => decide('reject')}>Reject</Button>
                </div>
              </Card>
            ) : <Card title="Decision"><KeyValue cols={2} items={[['Decided by', a.decided_by_name], ['When', fdatetime(a.decided_at)], ['Note', a.decision_note || '-'], ['New plan version', a.resulting_version ? <Link key="v" className="text-lime-300 hover:underline" to={`/trainer/plans/${a.plan}`}>v{a.resulting_version}</Link> : '-']]} /></Card>}
          </div>
        </>
      );
    }}</Async>
  );
}
