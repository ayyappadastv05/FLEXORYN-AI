import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { CheckCircle2, Lock, Send, Star } from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useAction, useFetch } from '../../hooks/useApi.js';
import { Async, Badge, Button, Card, Field, KeyValue, Note, PageHeader, Select, Textarea, Toggle, cx } from '../../components/ui.jsx';
import { usePortal } from '../../portals/PortalContext.jsx';
import { fdatetime } from '../../lib/format.js';
import { PRIORITY_TONE, STATUS_TONE } from './Support.jsx';

const FLOW = ['open', 'assigned', 'in_progress', 'waiting_member', 'resolved', 'closed'];
const LABEL = { open: 'Open', assigned: 'Assigned', in_progress: 'In progress', waiting_member: 'Waiting for member', resolved: 'Resolved', closed: 'Closed' };
const NEXT = { open: ['in_progress', 'resolved'], assigned: ['in_progress', 'waiting_member', 'resolved'], in_progress: ['waiting_member', 'resolved'], waiting_member: ['in_progress', 'resolved'], resolved: ['in_progress', 'closed'], closed: [] };

function Steps({ t }) {
  const reached = new Set(t.events.filter((e) => e.to_status).map((e) => e.to_status));
  return (
    <ol className="flex flex-wrap gap-2" aria-label="Ticket progress">
      {FLOW.map((s) => <li key={s} className={cx('rounded-full border px-3 py-1 text-xs font-semibold', t.status === s ? 'border-brand-400 bg-brand-400 text-black' : reached.has(s) ? 'border-brand-500/50 text-lime-300' : 'border-navy-500 text-ink-500')} aria-current={t.status === s ? 'step' : undefined}>{LABEL[s]}</li>)}
    </ol>
  );
}

export default function SupportDetail() {
  const { id } = useParams();
  const { role } = useAuth();
  const { base } = usePortal();
  const q = useFetch(`/api/support/tickets/${id}/`);
  const meta = useFetch('/api/support/meta/');
  const [run, busy] = useAction();
  const [body, setBody] = useState('');
  const [internal, setInternal] = useState(false);
  const [note, setNote] = useState('');
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState('');
  const call = (path, data, success) => run(() => api.post(`/api/support/tickets/${id}/${path}/`, data).then((r) => r.data), { success, onDone: () => {
    q.reload();
    if (path === 'reply') { setBody(''); setInternal(false); }              // a reply clears only the reply box, never a note being typed for a status change
    else if (path === 'status') setNote('');
  } });
  return (
    <Async q={q}>{(t) => {
      const handler = t.can_handle;
      const canReply = t.status !== 'closed';
      const owners = (meta.data?.owners || []).filter((o) => o.role === 'admin' || t.category === 'trainer_support');
      return (
        <>
          <PageHeader back={`${base}/support`} title={t.subject} subtitle={`${t.ticket_number} - ${t.category_label} - raised ${fdatetime(t.created_at)}${role !== 'client' ? ` by ${t.requester_name}` : ''}`}
            actions={<><Badge tone={STATUS_TONE[t.status]} dot>{t.status_label}</Badge><Badge tone={PRIORITY_TONE[t.priority]}>{t.priority}</Badge></>} />
          <div className="space-y-6">
            <Steps t={t} />
            <div className="grid gap-6 lg:grid-cols-3">
              <div className="space-y-6 lg:col-span-2">
                <Card title="Conversation">
                  <div className="space-y-4">
                    <div className="rounded-xl bg-navy-850 p-4 text-sm"><p className="label mb-1">{t.requester_name} wrote</p><p className="whitespace-pre-wrap text-ink-100">{t.description}</p></div>
                    {t.messages.map((m) => (
                      <div key={m.id} className={cx('rounded-xl border p-4 text-sm', m.is_internal ? 'border-warn-500/40 bg-warn-500/10' : m.author_role === 'client' ? 'border-navy-600/60 bg-navy-850' : 'border-brand-500/30 bg-brand-500/5')}>
                        <p className="mb-1 flex flex-wrap items-center gap-2 text-xs text-ink-400"><span className="font-semibold text-ink-100">{m.author_name}</span><span>{fdatetime(m.created_at)}</span>{m.is_internal && <Badge tone="orange"><Lock className="mr-1 inline h-3 w-3" />Staff note, member cannot see</Badge>}</p>
                        <p className="whitespace-pre-wrap text-ink-100">{m.body}</p>
                      </div>
                    ))}
                    {t.resolution_note && <Note tone="green" title="Resolution">{t.resolution_note}</Note>}
                  </div>
                  {canReply && (
                    <form className="mt-5 space-y-3" onSubmit={(e) => { e.preventDefault(); if (body.trim()) call('reply', { body, is_internal: internal }, internal ? 'Note added' : 'Reply sent'); }}>
                      <Field label={t.status === 'resolved' && !handler ? 'Not fixed? Reply to reopen this ticket' : 'Your reply'}>{(fid) => <Textarea id={fid} value={body} onChange={(e) => setBody(e.target.value)} rows={3} maxLength={3000} />}</Field>
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        {handler ? <Toggle checked={internal} onChange={setInternal} label="Staff note only" hint="The member will not see it." /> : <span />}
                        <Button type="submit" icon={Send} loading={busy} disabled={!body.trim()}>{internal ? 'Add note' : 'Send reply'}</Button>
                      </div>
                    </form>
                  )}
                </Card>
                {(t.status === 'resolved' || t.status === 'closed') && role === 'client' && (
                  <Card title="Did this help?">
                    {t.feedback_rating ? <p className="text-sm text-ink-300">You rated this {t.feedback_rating} out of 5. Thank you.{t.feedback_comment && ` "${t.feedback_comment}"`}</p> : (
                      <div className="space-y-3">
                        <div className="flex gap-1" role="radiogroup" aria-label="Rating">{[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={rating === n} aria-label={`${n} out of 5`} onClick={() => setRating(n)} className="rounded p-1"><Star className={cx('h-7 w-7', n <= rating ? 'fill-lime-400 text-lime-400' : 'text-ink-500')} /></button>)}</div>
                        <Textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={2} maxLength={500} placeholder="Anything we could do better? (optional)" aria-label="Comment" />
                        <Button disabled={!rating} loading={busy} onClick={() => call('feedback', { rating, comment }, 'Thanks for the feedback')}>Send feedback</Button>
                      </div>
                    )}
                  </Card>
                )}
              </div>
              <div className="space-y-6">
                <Card title="Details"><KeyValue cols={1} items={[['Owner', t.owner_name || 'Not assigned yet'], ['Due', t.due_at ? fdatetime(t.due_at) : '-'], ['First reply', t.first_response_at ? fdatetime(t.first_response_at) : 'Not yet'], ['Resolved', t.resolved_at ? fdatetime(t.resolved_at) : '-']]} /></Card>
                {role === 'client' && t.status === 'resolved' && <Button variant="secondary" icon={CheckCircle2} loading={busy} onClick={() => call('close', undefined, 'Ticket closed')}>Close this ticket</Button>}
                {handler && t.status !== 'closed' && (
                  <Card title="Handle this ticket">
                    <div className="space-y-4">
                      {role === 'admin' && (
                        <>
                          <Field label="Owner">{(fid) => <Select id={fid} value={t.owner || ''} placeholder="Choose owner" onChange={(e) => e.target.value && call('assign', { owner: Number(e.target.value) }, 'Owner set')} options={owners.map((o) => ({ value: o.id, label: `${o.name} (${o.role})` }))} />}</Field>
                          <Field label="Priority" hint="Changing it resets the due date.">{(fid) => <Select id={fid} value={t.priority} onChange={(e) => call('assign', { priority: e.target.value }, 'Priority updated')} options={['low', 'normal', 'high', 'urgent'].map((v) => ({ value: v, label: v[0].toUpperCase() + v.slice(1) }))} />}</Field>
                        </>
                      )}
                      <Field label="Note for the member" hint="Required when you resolve.">{(fid) => <Textarea id={fid} value={note} onChange={(e) => setNote(e.target.value)} rows={2} />}</Field>
                      <div className="flex flex-wrap gap-2">
                        {NEXT[t.status].filter((s) => s !== 'closed' || role === 'admin').map((s) => <Button key={s} size="sm" variant={s === 'resolved' ? 'primary' : 'secondary'} loading={busy} onClick={() => call('status', { to: s, note }, `Moved to ${LABEL[s].toLowerCase()}`)}>{s === 'resolved' ? 'Resolve' : s === 'closed' ? 'Close' : `Mark ${LABEL[s].toLowerCase()}`}</Button>)}
                      </div>
                    </div>
                  </Card>
                )}
                <Card title="Timeline">
                  <ol className="space-y-3 text-sm">
                    {t.events.map((e) => <li key={e.id} className="border-l-2 border-navy-500 pl-3"><p className="text-ink-100">{e.kind === 'status' ? `${LABEL[e.from_status] || e.from_status} to ${LABEL[e.to_status] || e.to_status}` : e.kind === 'created' ? 'Ticket raised' : e.note}</p><p className="text-xs text-ink-400">{e.actor_name} - {fdatetime(e.created_at)}{e.kind === 'status' && e.note ? ` - ${e.note}` : ''}</p></li>)}
                  </ol>
                </Card>
              </div>
            </div>
          </div>
        </>
      );
    }}</Async>
  );
}
