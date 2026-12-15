import { useState } from 'react';
import { Megaphone, Send } from 'lucide-react';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Button, Card, EmptyState, Field, Input, Select, Textarea, PageHeader, Async } from '../../../components/ui.jsx';
import { post } from '../../../components/forms.jsx';
import { fdatetime, titleCase } from '../../../lib/format.js';

const AUDIENCES = [{ value: 'all', label: 'Everyone' }, { value: 'client', label: 'Members' }, { value: 'trainer', label: 'Trainers' }, { value: 'maintenance', label: 'Maintenance team' }, { value: 'admin', label: 'Administrators' }];

export default function Broadcast() {
  const sent = useFetch('/api/admin/notifications/broadcasts/');
  const [f, setF] = useState({ audience: 'all', title: '', message: '' });
  const [run, busy] = useAction();
  const send = (e) => {
    e.preventDefault();
    run(() => post('/api/admin/notifications/broadcast/', { ...f, title: f.title.trim(), message: f.message.trim() }), {
      success: (r) => `Sent to ${r.sent} ${r.sent === 1 ? 'person' : 'people'}`, onDone: () => { setF({ ...f, title: '', message: '' }); sent.reload(); },
    });
  };
  return (
    <>
      <PageHeader title="Announcements" subtitle="Send an in-app notification to a group. It appears in their notification bell straight away." />
      <div className="grid gap-6 lg:grid-cols-5">
        <Card title="New announcement" className="lg:col-span-2">
          <form onSubmit={send} className="space-y-4">
            <Field label="Send to" required><Select value={f.audience} onChange={(e) => setF({ ...f, audience: e.target.value })} options={AUDIENCES} /></Field>
            <Field label="Title" required><Input value={f.title} maxLength={160} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
            <Field label="Message" required><Textarea rows={5} maxLength={2000} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} /></Field>
            <Button type="submit" icon={Send} loading={busy} disabled={!f.title.trim() || !f.message.trim()}>Send announcement</Button>
          </form>
        </Card>
        <Card title="Recently sent" subtitle="From the audit log" className="lg:col-span-3">
          <Async q={sent}>{(rows) => (!rows.length ? <EmptyState icon={Megaphone} title="Nothing sent yet" /> : (
            <ul className="divide-y divide-navy-600/50">
              {rows.map((r, i) => (
                <li key={i} className="py-3 text-sm"><p className="font-medium text-ink-100">{r.title}</p>
                  <p className="text-xs text-ink-500">{fdatetime(r.at)} - to {titleCase(AUDIENCES.find((a) => a.value === r.audience)?.label || r.audience)} ({r.recipients} recipients) - by {r.by}</p></li>))}
            </ul>))}</Async>
        </Card>
      </div>
    </>
  );
}
