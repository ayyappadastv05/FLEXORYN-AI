import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, Bot, Send, ShieldAlert, Trash2, User } from 'lucide-react';
import { api, errMsg } from '../../api/client.js';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useFetch } from '../../hooks/useApi.js';
import { useToast } from '../../components/Toast.jsx';
import { Badge, Button, Card, Note, PageHeader, Spinner, useConfirm, cx } from '../../components/ui.jsx';

const SUGGEST = {
  client: ['How do I warm up before leg day?', 'Which machine is free for chest today?', 'How long should I rest between sets?'],
  trainer: ['Which of my clients need attention?', 'Suggest an alternative to the leg press for a knee restriction.'],
  maintenance: ['What does the manual say about treadmill belt tension?', 'Which machines are high risk right now?'],
  admin: ['Summarise equipment health.', 'How many machines are out of use?'],
};
const SOURCE = { gemini: ['Gemini AI', 'blue'], rules: ['Rule-based answer', 'gray'], safety: ['Safety reply', 'red'] };

function Bubble({ m, role }) {
  const mine = m.speaker === 'user';
  const [label, tone] = SOURCE[m.source] || SOURCE.rules;
  return (
    <div className={cx('flex gap-3', mine && 'flex-row-reverse')}>
      <span className={cx('mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full', mine ? 'bg-brand-500/25 text-lime-300' : 'bg-navy-600 text-ink-200')}>{mine ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}</span>
      <div className={cx('max-w-[85%] rounded-2xl px-4 py-3 text-sm', mine ? 'bg-brand-500 font-medium text-black' : m.source === 'safety' ? 'border border-bad-500/40 bg-bad-500/10 text-ink-100' : 'border border-navy-600/70 bg-navy-700/60 text-ink-100')}>
        <p className="whitespace-pre-wrap">{m.content}</p>
        {!mine && (
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge tone={tone}>{label}</Badge>
            {(m.citations || []).map((c) => (
              <span key={`${c.type}-${c.id}`} className="inline-flex items-center gap-1 rounded-full bg-navy-900/70 px-2 py-0.5 text-[11px] text-ink-300"><BookOpen className="h-3 w-3" />{c.title}</span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function Assistant() {
  const { role } = useAuth();
  const toast = useToast();
  const status = useFetch('/api/ai/status/');
  const hist = useFetch('/api/ai/chat/history/');
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [left, setLeft] = useState(null);
  const end = useRef(null);
  const [confirm, dialog] = useConfirm();

  useEffect(() => { if (hist.data) setMsgs(hist.data); }, [hist.data]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [msgs, busy]);

  const send = async (q) => {
    const message = (q ?? text).trim();
    if (!message || busy) return;
    setText(''); setBusy(true);
    setMsgs((m) => [...m, { id: `u${Date.now()}`, speaker: 'user', content: message }]);
    try {
      const r = (await api.post('/api/ai/chat/', { message })).data;
      setMsgs((m) => [...m, { id: `a${Date.now()}`, speaker: 'assistant', content: r.reply, source: r.source, citations: r.citations }]);
      setLeft(r.remaining_today);
    } catch (e) {
      toast.error(errMsg(e));
      setMsgs((m) => m.filter((x) => !String(x.id).startsWith('u') || x.content !== message));
      setText(message);
    } finally { setBusy(false); }
  };
  const clear = async () => {
    if (!(await confirm({ title: 'Clear chat history?', text: 'This deletes your saved conversation with the assistant.', confirmLabel: 'Clear', danger: true }))) return;
    try { await api.delete('/api/ai/chat/history/'); setMsgs([]); } catch (e) { toast.error(errMsg(e)); }
  };
  const s = status.data;
  const remaining = left ?? s?.remaining_today;

  return (
    <>
      <PageHeader title="Flexoryn Assistant" subtitle="Ask about workouts, machines and your gym. It suggests; trainers and technicians decide."
        actions={msgs.length > 0 && <Button variant="ghost" icon={Trash2} onClick={clear}>Clear chat</Button>} />
      {s && (
        <div className="mb-4 flex flex-wrap items-center gap-2 text-xs text-ink-400">
          <Badge tone={s.gemini_available ? 'green' : 'orange'} dot>{s.gemini_available ? 'Gemini AI connected' : 'Gemini not configured - using rule-based answers'}</Badge>
          {remaining !== undefined && remaining !== null && <span>{remaining} of {s.daily_limit} questions left today</span>}
        </div>
      )}
      {s?.notice && <div className="mb-4"><Note tone="blue">{s.notice}</Note></div>}
      <Card padded={false} className="flex h-[65vh] min-h-[420px] flex-col">
        <div className="flex-1 space-y-4 overflow-y-auto p-5" aria-live="polite">
          {hist.loading && !msgs.length ? <div className="flex justify-center py-10"><Spinner /></div>
            : !msgs.length ? (
              <div className="mx-auto max-w-md py-8 text-center">
                <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-500/20 text-lime-300"><Bot className="h-6 w-6" /></span>
                <p className="font-semibold text-ink-100">How can I help?</p>
                <div className="mt-4 flex flex-col gap-2">{(SUGGEST[role] || []).map((q) => <button key={q} onClick={() => send(q)} className="rounded-xl border border-navy-500/70 px-4 py-2.5 text-left text-sm text-ink-300 transition hover:border-brand-500 hover:text-ink-100">{q}</button>)}</div>
              </div>
            ) : msgs.map((m) => <Bubble key={m.id} m={m} role={role} />)}
          {busy && <div className="flex items-center gap-2 pl-11 text-sm text-ink-400"><Spinner className="h-4 w-4" />Thinking...</div>}
          <div ref={end} />
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(); }} className="flex items-end gap-2 border-t border-navy-600/60 p-3">
          <textarea value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }} rows={1} maxLength={1000} placeholder="Type your question..." aria-label="Message" className="input max-h-32 min-h-[44px] resize-none" />
          <Button type="submit" icon={Send} loading={busy} disabled={!text.trim()}>Send</Button>
        </form>
      </Card>
      <p className="mt-3 flex items-start gap-2 text-xs text-ink-500"><ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />General fitness information only - not medical advice. For pain, injury or health conditions, speak to a doctor. {role === 'client' && <>Need a person? <Link to="/client/trainer" className="text-lime-300 hover:underline">Contact your trainer</Link>.</>}</p>
      {dialog}
    </>
  );
}
