import { useSearchParams } from 'react-router-dom';
import { ArrowLeft, MessageCircle } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Card, EmptyState, PageHeader, cx } from '../../../components/ui.jsx';
import ChatThread from '../../../components/ChatThread.jsx';
import { fdatetime } from '../../../lib/format.js';

export default function Messages() {
  const [sp, setSp] = useSearchParams();
  const selected = sp.get('client');
  const threads = useFetch('/api/chat/threads/', { interval: 8000 });
  const current = (threads.data || []).find((t) => String(t.client) === selected);
  return (
    <>
      <PageHeader title="Messages" subtitle="Talk to your clients one to one. Only you and the client can read a conversation." />
      <Async q={threads} isEmpty={(d) => !d.length} empty={<Card><EmptyState icon={MessageCircle} title="No clients yet" text="Clients assigned to you appear here, and you can message them." /></Card>}>{(rows) => (
        <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
          <Card padded={false} className={cx(selected && 'hidden lg:block')} title="Clients">
            <ul className="max-h-[calc(100dvh-20rem)] divide-y divide-navy-600/50 overflow-y-auto">
              {rows.map((t) => (
                <li key={t.client}>
                  <button onClick={() => setSp({ client: t.client })} className={cx('flex w-full items-start gap-3 px-5 py-3 text-left transition hover:bg-navy-700/50', String(t.client) === selected && 'bg-brand-500/10')}>
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-navy-600 text-sm font-semibold text-ink-100">{t.name[0]}</span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center justify-between gap-2"><span className="truncate text-sm font-medium text-ink-100">{t.name}</span>{t.unread > 0 && <Badge tone="blue">{t.unread}</Badge>}</span>
                      <span className="block truncate text-xs text-ink-400">{t.last_message ? `${t.last_from_me ? 'You: ' : ''}${t.last_message}` : 'No messages yet'}</span>
                      {t.last_at && <span className="block text-[10px] text-ink-500">{fdatetime(t.last_at)}</span>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
          <Card padded={false} className={cx(!selected && 'hidden lg:block')} title={current?.name || 'Select a client'}
            actions={selected && <div className="flex gap-3 text-xs"><button className="inline-flex items-center gap-1 text-ink-300 hover:text-ink-100 lg:hidden" onClick={() => setSp({})}><ArrowLeft className="h-3.5 w-3.5" />All clients</button><Link className="text-lime-300 hover:underline" to={`/trainer/clients/${selected}`}>View client</Link></div>}>
            {selected ? <ChatThread key={selected} clientId={selected} onChange={threads.reload} className="h-[calc(100dvh-20rem)] min-h-[360px]" />
              : <EmptyState icon={MessageCircle} title="Choose a client" text="Pick a client on the left to read or send messages." />}
          </Card>
        </div>
      )}</Async>
    </>
  );
}
