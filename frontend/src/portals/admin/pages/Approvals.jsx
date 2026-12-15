import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, ShieldCheck, XCircle } from 'lucide-react';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Field, Modal, Note, PageHeader, Textarea } from '../../../components/ui.jsx';
import { post } from '../../../components/forms.jsx';
import { PRIORITY } from '../../../lib/status.js';
import { fdate, inr, titleCase } from '../../../lib/format.js';

function Decide({ task, approve, onClose, onDone }) {
  const [note, setNote] = useState('');
  const [run, busy] = useAction();
  return (
    <Modal open onClose={onClose} title={approve ? 'Approve this repair?' : 'Reject this repair?'} footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button>
      <Button variant={approve ? 'primary' : 'danger'} loading={busy} disabled={!approve && !note.trim()}
        onClick={() => run(() => post(`/api/tasks/${task.id}/decide/`, { approve, note: note.trim() }), { success: approve ? 'Repair approved' : 'Repair sent back', onDone: () => { onDone(); onClose(); } })}>{approve ? 'Approve' : 'Reject'}</Button></>}>
      <p className="text-sm text-ink-300">{task.title} on <strong className="text-ink-100">{task.equipment_name}</strong>, cost {inr(task.actual_cost)}.</p>
      <p className="mt-2 text-xs text-ink-500">{approve ? 'The machine can return to service once the work is verified.' : 'The technician sees your reason and the machine stays out of use.'}</p>
      <div className="mt-4"><Field label={approve ? 'Note (optional)' : 'Reason'} required={!approve}><Textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} /></Field></div>
    </Modal>
  );
}

export default function Approvals() {
  const q = useFetch('/api/tasks/', { params: { status: 'awaiting_approval', page_size: 50 } });
  const [dlg, setDlg] = useState(null);
  return (
    <>
      <PageHeader title="Repair approvals" subtitle="Repairs that cost more than the approval limit wait here. The machine stays out of use until you decide." />
      <Async q={q}>{(d) => {
        const rows = d.results || d;
        const limit = rows[0]?.needs_approval_over;
        return (
          <div className="space-y-4">
            {limit !== undefined && <Note tone="blue" icon={ShieldCheck} title={`Limit: ${inr(limit)}`}>You can change this limit under <Link className="font-semibold underline" to="/admin/settings">Settings</Link>.</Note>}
            {!rows.length ? <Card><EmptyState icon={CheckCircle2} title="Nothing waiting" text="Every repair is within the limit or already decided." /></Card> : rows.map((t) => (
              <Card key={t.id} title={t.title} subtitle={`${t.equipment_name} (${t.equipment_code}) - technician ${t.assigned_to_name || 'unassigned'}`}
                actions={<><Badge tone={PRIORITY[t.priority]}>{titleCase(t.priority)}</Badge><Badge tone="purple">Awaiting approval</Badge></>}>
                <div className="grid gap-4 md:grid-cols-3">
                  <div className="md:col-span-2 space-y-3 text-sm">
                    <p className="text-ink-300"><span className="text-xs uppercase text-ink-500">Technician notes</span><br />{t.resolution_notes || 'None'}</p>
                    {t.parts?.length > 0 && <ul className="text-ink-300">{t.parts.map((p) => <li key={p.id}>{p.quantity} x {p.name} ({inr(p.unit_cost)} each)</li>)}</ul>}
                    <Link className="text-lime-300 hover:underline" to={`/admin/tasks/${t.id}`}>Open full task</Link>
                  </div>
                  <div className="rounded-xl border border-navy-600 p-4">
                    <p className="text-xs uppercase text-ink-500">Actual cost</p><p className="h-display text-2xl font-bold text-ink-100">{inr(t.actual_cost)}</p>
                    <p className="text-xs text-ink-500">Completed {fdate(t.completed_at)}</p>
                    <div className="mt-3 flex gap-2"><Button icon={CheckCircle2} onClick={() => setDlg({ t, approve: true })}>Approve</Button><Button variant="danger" icon={XCircle} onClick={() => setDlg({ t, approve: false })}>Reject</Button></div>
                  </div>
                </div>
              </Card>))}
          </div>
        );
      }}</Async>
      {dlg && <Decide task={dlg.t} approve={dlg.approve} onClose={() => setDlg(null)} onDone={q.reload} />}
    </>
  );
}
