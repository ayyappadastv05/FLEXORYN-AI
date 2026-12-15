import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Check, CheckCheck, Send } from 'lucide-react';
import { api, errMsg } from '../api/client.js';
import { Spinner, cx } from './ui.jsx';
import { useToast } from './Toast.jsx';

const MAX = 1000;
const time = (d) => new Date(d).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
const dayLabel = (d) => {
  const x = new Date(d), t = new Date(), y = new Date(Date.now() - 864e5);
  if (x.toDateString() === t.toDateString()) return 'Today';
  if (x.toDateString() === y.toDateString()) return 'Yesterday';
  return x.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
};

/** One conversation between a member and their trainer. Text only. Polls for new messages while the tab is visible.
 *  `clientId` is needed on the trainer side (which client); the member side leaves it out. */
export default function ChatThread({ clientId, onChange, className }) {
  const toast = useToast();
  const [msgs, setMsgs] = useState([]);
  const [who, setWho] = useState('');
  const [state, setState] = useState('loading');   // loading | ready | error
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const box = useRef(null);
  const stick = useRef(true);
  const lastId = useRef(0);
  const params = clientId ? { client: clientId } : {};

  const merge = useCallback((rows) => {
    if (!rows.length) return;
    setMsgs((cur) => {
      const byId = new Map(cur.map((m) => [m.id, m]));
      rows.forEach((m) => byId.set(m.id, m));
      const out = [...byId.values()].sort((a, b) => a.id - b.id);
      lastId.current = out[out.length - 1].id;
      return out;
    });
  }, []);

  const markRead = useCallback(() => api.post('/api/chat/read/', params).then(() => onChange?.()).catch(() => {}), [clientId]); // eslint-disable-line react-hooks/exhaustive-deps

  // switching conversation: start clean
  useEffect(() => {
    let live = true;
    setMsgs([]); lastId.current = 0; setState('loading'); stick.current = true;
    api.get('/api/chat/messages/', { params }).then((r) => {
      if (!live) return;
      setWho(r.data.counterpart); merge(r.data.results); setState('ready'); markRead();
    }).catch((e) => { if (live) { setState(e.response?.status === 409 ? 'none' : 'error'); } });
    return () => { live = false; };
  }, [clientId]); // eslint-disable-line react-hooks/exhaustive-deps

  // poll for new messages every 4 seconds while this tab is showing
  useEffect(() => {
    if (state !== 'ready') return undefined;
    const t = setInterval(() => {
      if (document.hidden) return;
      api.get('/api/chat/messages/', { params: { ...params, after: lastId.current } }).then((r) => {
        const fresh = r.data.results;
        if (fresh.length) { merge(fresh); if (fresh.some((m) => !m.mine)) markRead(); }
      }).catch(() => {});
    }, 4000);
    return () => clearInterval(t);
  }, [state, clientId, merge, markRead]); // eslint-disable-line react-hooks/exhaustive-deps

  // keep "Seen" ticks fresh for messages I sent
  useEffect(() => {
    if (state !== 'ready') return undefined;
    const t = setInterval(() => {
      if (document.hidden) return;
      api.get('/api/chat/messages/', { params }).then((r) => setMsgs((cur) => (cur.length && r.data.results.length ? r.data.results : cur))).catch(() => {});
    }, 20000);
    return () => clearInterval(t);
  }, [state, clientId]); // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => { const el = box.current; if (el && stick.current) el.scrollTop = el.scrollHeight; }, [msgs, state]);

  const send = async () => {
    const body = text.trim();
    if (!body || sending) return;
    setSending(true);
    try {
      const r = await api.post('/api/chat/messages/', { ...params, body });
      stick.current = true; merge([r.data]); setText('');
    } catch (e) { toast.error(errMsg(e)); } finally { setSending(false); }
  };

  if (state === 'loading') return <div className="flex h-64 items-center justify-center"><Spinner /></div>;
  if (state === 'none') return <p className="p-6 text-sm text-ink-300">You do not have a trainer yet. Ask the front desk to assign one, then you can message them here.</p>;
  if (state === 'error') return <p className="p-6 text-sm text-bad-400">Messages could not be loaded. Check your connection and try again.</p>;

  let prevDay = '';
  return (
    <div className={cx('flex min-h-0 flex-col', className)}>
      <div ref={box} onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80; }}
        className="min-h-0 flex-1 space-y-2 overflow-y-auto overscroll-contain px-4 py-4" role="log" aria-live="polite" aria-label={`Conversation with ${who}`}>
        {msgs.length === 0 && <p className="py-10 text-center text-sm text-ink-400">No messages yet. Say hello to {who}.</p>}
        {msgs.map((m) => {
          const d = dayLabel(m.created_at); const showDay = d !== prevDay; prevDay = d;
          return (
            <div key={m.id}>
              {showDay && <p className="my-3 text-center text-[11px] font-semibold uppercase tracking-wider text-ink-500">{d}</p>}
              <div className={cx('flex', m.mine ? 'justify-end' : 'justify-start')}>
                <div className={cx('max-w-[82%] rounded-2xl px-3.5 py-2 text-sm', m.mine ? 'rounded-br-md bg-brand-400 text-black' : 'rounded-bl-md border border-navy-500/70 bg-navy-700 text-ink-100')}>
                  <p className="whitespace-pre-wrap break-words">{m.body}</p>
                  <p className={cx('mt-1 flex items-center justify-end gap-1 text-[10px]', m.mine ? 'text-black/70' : 'text-ink-400')}>
                    {time(m.created_at)}
                    {m.mine && (m.read_at ? <CheckCheck className="h-3 w-3" aria-label="Seen" /> : <Check className="h-3 w-3" aria-label="Sent" />)}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
      <form onSubmit={(e) => { e.preventDefault(); send(); }} className="shrink-0 border-t border-navy-600/60 p-3">
        <div className="flex items-end gap-2">
          <textarea value={text} onChange={(e) => setText(e.target.value.slice(0, MAX))} rows={1} maxLength={MAX} aria-label={`Message ${who}`}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
            onInput={(e) => { e.currentTarget.style.height = 'auto'; e.currentTarget.style.height = `${Math.min(e.currentTarget.scrollHeight, 120)}px`; }}
            placeholder={`Message ${who}...`} className="input max-h-28 min-h-[44px] flex-1 resize-none py-2.5" />
          <button type="submit" disabled={!text.trim() || sending} aria-label="Send message" className="btn btn-primary h-11 w-11 shrink-0 !p-0 disabled:opacity-50"><Send className="h-4 w-4" /></button>
        </div>
        <p className="mt-1.5 text-[11px] text-ink-500">Enter to send, Shift+Enter for a new line. Only you and {who} can read this. Text only: for medical concerns, see a doctor.</p>
      </form>
    </div>
  );
}
