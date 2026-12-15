import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, CheckCheck, Lock } from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useAction, useFetch, useList } from '../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, ErrorBox, Field, Input, Note, PageHeader, PageLoader, Pagination, Tabs, Toggle, cx } from '../../components/ui.jsx';
import { resolveLink } from '../../lib/links.js';
import { ago, titleCase } from '../../lib/format.js';

function Settings() {
  const q = useFetch('/api/notifications/preferences/');
  const log = useFetch('/api/notifications/delivery-log/');
  const [run, busy] = useAction();
  const [quiet, setQuiet] = useState(null);
  const save = (patch) => run(() => api.put('/api/notifications/preferences/', patch), { success: 'Saved', onDone: () => { q.reload(); log.reload(); } });
  return (
    <Async q={q}>{(p) => {
      const qs = quiet || { start: p.quiet_start || '', end: p.quiet_end || '' };
      const toggle = (c, on) => save({ muted_categories: on ? p.muted_categories.filter((x) => x !== c) : [...p.muted_categories, c] });
      return (
        <div className="space-y-6">
          <Card title="What you hear about" subtitle="Switch off categories you do not need">
            <div className="grid gap-3 sm:grid-cols-2">
              {p.categories.map((c) => (c.locked
                ? <div key={c.value} className="flex items-center gap-2 text-sm text-ink-300"><Lock className="h-4 w-4 text-ink-500" />{c.label} <span className="text-xs text-ink-500">(always on)</span></div>
                : <Toggle key={c.value} checked={!p.muted_categories.includes(c.value)} onChange={(on) => toggle(c.value, on)} label={c.label} />))}
            </div>
          </Card>
          <Card title="Quiet hours" subtitle="Reminders wait until after this window. Alerts about your account and machines still arrive.">
            <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => { e.preventDefault(); save({ quiet_start: qs.start || null, quiet_end: qs.end || null }); }}>
              <Field label="From">{(id) => <Input id={id} type="time" value={qs.start} onChange={(e) => setQuiet({ ...qs, start: e.target.value })} />}</Field>
              <Field label="Until">{(id) => <Input id={id} type="time" value={qs.end} onChange={(e) => setQuiet({ ...qs, end: e.target.value })} />}</Field>
              <Button type="submit" loading={busy}>Save</Button>
              {(p.quiet_start || p.quiet_end) && <Button variant="ghost" onClick={() => { setQuiet({ start: '', end: '' }); save({ quiet_start: null, quiet_end: null }); }}>Turn off</Button>}
            </form>
          </Card>
          <Card title="Recent delivery log" subtitle="Why something did or did not reach you" padded={false}>
            <Async q={log} isEmpty={(d) => !(d.results || []).length} empty={<EmptyState title="Nothing yet" />}>{(d) => (
              <ul className="divide-y divide-navy-600/40 text-sm">{d.results.slice(0, 15).map((r) => <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3"><span className="min-w-0 text-ink-100">{r.title}</span><span className="flex items-center gap-2"><Badge tone={r.outcome === 'delivered' ? 'green' : 'orange'}>{r.outcome_label}</Badge><span className="text-xs text-ink-500">{ago(r.created_at)}</span></span></li>)}</ul>
            )}</Async>
          </Card>
          <Note tone="blue" title="About push messages">{p.note}</Note>
        </div>
      );
    }}</Async>
  );
}

const TONE = { payment: 'green', membership: 'blue', maintenance: 'orange', equipment: 'orange', safety: 'red', workout: 'blue', system: 'gray' };

export default function Notifications() {
  const { role } = useAuth();
  const nav = useNavigate();
  const [tab, setTab] = useState('all');
  const list = useList('/api/notifications/', { pageSize: 20, filters: tab === 'unread' ? { is_read: 'false' } : {} });
  const [run, busy] = useAction();

  const open = async (n) => {
    if (!n.is_read) await run(() => api.post(`/api/notifications/${n.id}/read/`), { silent: true });
    const to = resolveLink(n.link, role);
    if (to) nav(to); else list.reload();
  };
  return (
    <>
      <PageHeader title="Notifications" subtitle="Alerts about your membership, sessions, equipment and approvals."
        actions={<Button variant="secondary" icon={CheckCheck} loading={busy} onClick={() => run(() => api.post('/api/notifications/read-all/'), { success: 'All notifications marked as read', onDone: list.reload })}>Mark all read</Button>} />
      <Tabs value={tab} onChange={setTab} className="mb-4" tabs={[{ key: 'all', label: 'All' }, { key: 'unread', label: 'Unread' }, { key: 'settings', label: 'Settings' }]} />
      {tab === 'settings' ? <Settings /> : <><Card padded={false}>
        {list.loading && !list.rows.length ? <PageLoader /> : list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div>
          : !list.rows.length ? <EmptyState icon={Bell} title="Nothing here" text={tab === 'unread' ? 'You have read everything.' : 'New alerts will appear here.'} />
            : list.rows.map((n) => (
              <button key={n.id} onClick={() => open(n)} className={cx('flex w-full items-start gap-3 border-b border-navy-600/40 px-5 py-4 text-left transition last:border-0 hover:bg-navy-700/40', !n.is_read && 'bg-brand-500/5')}>
                <span className={cx('mt-1.5 h-2 w-2 shrink-0 rounded-full', n.is_read ? 'bg-transparent' : 'bg-brand-400')} />
                <span className="min-w-0 flex-1">
                  <span className="flex flex-wrap items-center gap-2"><span className="font-semibold text-ink-100">{n.title}</span><Badge tone={TONE[n.category] || 'gray'}>{titleCase(n.category)}</Badge></span>
                  <span className="mt-1 block text-sm text-ink-300">{n.message}</span>
                  <span className="mt-1 block text-xs text-ink-500">{ago(n.created_at)}</span>
                </span>
              </button>
            ))}
      </Card>
      <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} /></>}
    </>
  );
}
