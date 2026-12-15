import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Ban, CalendarClock, CheckCircle2, Hand, PackageMinus, Pause, Play, ShieldCheck, ThumbsDown, ThumbsUp, UserPlus } from 'lucide-react';
import Evidence from '../../../pages/shared/Evidence.jsx';
import { api } from '../../../api/client.js';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, KeyValue, Note, PageHeader, Table, EmptyState } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { usePortal } from '../../PortalContext.jsx';
import { PRIORITY } from '../../../lib/status.js';
import { fdate, fdatetime, inr, titleCase } from '../../../lib/format.js';
import { statusBadge } from './Tasks.jsx';

export default function TaskDetail() {
  const { id } = useParams();
  const { base } = usePortal();
  const { role } = useAuth();
  const toast = useToast();
  const q = useFetch(`/api/tasks/${id}/`);
  const hist = useFetch(`/api/tasks/${id}/history/`);
  const parts = useFetch('/api/spare-parts/', { params: { page_size: 200 } });
  const staff = useFetch('/api/users/', { params: { role: 'maintenance', page_size: 100 }, enabled: role === 'admin' });
  const [run, busy] = useAction();
  const [modal, setModal] = useState(null);
  const reload = () => { q.reload(); hist.reload(); };
  const act = (path, body, msg) => run(() => api.post(`/api/tasks/${id}/${path}/`, body || {}), { success: msg, onDone: reload });

  return (
    <Async q={q}>{(t) => {
      const live = !['completed', 'cancelled'].includes(t.status);
      const approval = t.status === 'awaiting_approval';
      const verifying = t.status === 'awaiting_verification';
      const staffOpts = (staff.data?.results || []).filter((u) => u.is_active && u.profile?.id).map((u) => ({ value: u.profile.id, label: u.full_name }));
      return (
        <>
          <PageHeader back={`${base}/tasks`} title={t.title} subtitle={`${titleCase(t.task_type)} on ${t.equipment_name} (${t.equipment_code})`}
            actions={<>{statusBadge(t.status)}<Badge tone={PRIORITY[t.priority]}>{titleCase(t.priority)} priority</Badge></>} />
          {approval && <div className="mb-4"><Note tone="orange" title="Waiting for admin approval">The repair cost is above the approval limit ({inr(t.needs_approval_over)}). The machine stays out of use until an administrator decides.{role !== 'admin' && ' You will be notified.'}</Note></div>}
          {verifying && <div className="mb-4"><Note tone="orange" title="Repair finished, waiting for a safety check">The machine stays out of service until someone other than {t.completed_by_name || 'the technician'} verifies it.{t.can_verify ? ' That can be you.' : ' You cannot verify your own work.'}</Note></div>}
          {t.approval_status === 'rejected' && <div className="mb-4"><Note tone="red" title="Cost rejected by admin">{t.approval_note || 'Rework the repair or reduce the cost, then complete it again.'}</Note></div>}
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-6 lg:col-span-2">
              <Card title="Workflow" subtitle="Each step is recorded in the machine's history.">
                <div className="flex flex-wrap gap-2">
                  {live && !t.assigned_to && role === 'maintenance' && <Button icon={Hand} loading={busy} onClick={() => act('claim', null, 'Task claimed')}>Claim task</Button>}
                  {live && role === 'admin' && <Button variant="secondary" icon={UserPlus} onClick={() => setModal('assign')}>{t.assigned_to ? 'Reassign' : 'Assign'}</Button>}
                  {['open', 'assigned', 'awaiting_parts'].includes(t.status) && t.assigned_to && <Button variant="success" icon={Play} loading={busy} onClick={() => act('start', null, 'Work started - machine marked accordingly')}>{t.status === 'awaiting_parts' ? 'Resume work' : 'Start work'}</Button>}
                  {t.status === 'in_progress' && <Button variant="secondary" icon={Pause} onClick={() => setModal('hold')}>Wait for parts</Button>}
                  {['in_progress', 'awaiting_parts'].includes(t.status) && <Button variant="secondary" icon={PackageMinus} onClick={() => setModal('part')}>Use spare part</Button>}
                  {live && !verifying && t.assigned_to && <Button variant="secondary" icon={CalendarClock} onClick={() => setModal('eta')}>{t.eta_at ? 'Change ETA' : 'Set ETA'}</Button>}
                  {verifying && t.can_verify && <><Button variant="success" icon={ShieldCheck} onClick={() => setModal('pass')}>Verify - safe to use</Button><Button variant="danger" icon={ThumbsDown} onClick={() => setModal('fail')}>Failed - send back</Button></>}
                  {t.status === 'in_progress' && <Button icon={CheckCircle2} onClick={() => setModal('complete')}>Complete repair</Button>}
                  {approval && role === 'admin' && <><Button variant="success" icon={ThumbsUp} onClick={() => setModal('approve')}>Approve cost</Button><Button variant="danger" icon={ThumbsDown} onClick={() => setModal('reject')}>Reject cost</Button></>}
                  {live && <Button variant="ghost" icon={Ban} className="text-bad-400" onClick={() => setModal('cancel')}>Cancel task</Button>}
                  {!live && <p className="text-sm text-ink-400">This task is {t.status}. No further actions.</p>}
                </div>
                {live && !t.assigned_to && role === 'maintenance' && <p className="mt-3 text-xs text-ink-500">Claim the task before starting work.</p>}
              </Card>
              <Card title="Details"><KeyValue cols={2} items={[['Machine', <Link key="m" className="text-lime-300 hover:underline" to={`${base}/equipment/${t.equipment}`}>{t.equipment_name} - {t.equipment_status.replace(/_/g, ' ')}</Link>], ['Technician', t.assigned_to_name || 'Unassigned'], ['Due', fdate(t.due_date)], ['Started', fdatetime(t.started_at)], ['Completed', fdatetime(t.completed_at)], ['Expected done', t.eta_at ? fdatetime(t.eta_at) : '-'], ['Finished by', t.completed_by_name || '-'], ['Complaint', t.complaint_id || '-'], ['Estimated cost', inr(t.estimated_cost)], ['Actual cost', inr(t.actual_cost)], ['Fault category', t.fault_category ? titleCase(t.fault_category) : '-'], ['Fault report', t.fault_report ? <Link key="f" className="text-lime-300 hover:underline" to={`${base}/faults/${t.fault_report}`}>Report #{t.fault_report}</Link> : '-']]} />
                {t.description && <p className="mt-4 whitespace-pre-wrap text-sm text-ink-200">{t.description}</p>}
                {t.resolution_notes && <div className="mt-4"><p className="label">Resolution</p><p className="whitespace-pre-wrap text-sm text-ink-100">{t.resolution_notes}</p></div>}
                {t.has_evidence && <div className="mt-4"><p className="label">Repair evidence</p><Evidence path={`/api/tasks/${id}/evidence/`} alt="Photo of the finished repair" /></div>}
                {t.verifications?.length > 0 && <div className="mt-4"><p className="label">Verification</p><ul className="space-y-2 text-sm">{t.verifications.map((v) => <li key={v.id} className="flex flex-wrap items-center gap-2"><Badge tone={v.outcome === 'passed' ? 'green' : 'red'}>{v.outcome === 'passed' ? 'Passed' : 'Failed'}</Badge><span className="text-ink-200">{v.verifier} - {fdatetime(v.at)}</span>{v.notes && <span className="text-ink-400">{v.notes}</span>}</li>)}</ul></div>}
              </Card>
              <Card title="Spare parts used" padded={false}>
                <Table dense rows={t.parts} empty={<EmptyState icon={PackageMinus} title="No parts used" />} columns={[{ key: 'name', header: 'Part' }, { key: 'sku', header: 'SKU' }, { key: 'quantity', header: 'Qty' }, { key: 'unit_cost', header: 'Unit cost', render: (r) => inr(r.unit_cost) }]} />
              </Card>
            </div>
            <Card title="History">
              <Async q={hist} isEmpty={(d) => !d.length} empty={<p className="text-sm text-ink-400">Nothing yet.</p>}>{(rows) => (
                <ol className="space-y-4 border-l border-navy-500/70 pl-5">{rows.map((h) => <li key={h.id} className="relative"><span className="absolute -left-[26px] top-1.5 h-2.5 w-2.5 rounded-full bg-brand-400" /><p className="text-sm text-ink-100">{h.summary}</p><p className="text-xs text-ink-500">{titleCase(h.kind)} - {h.performed_by_name || 'System'} - {fdatetime(h.occurred_at)}</p></li>)}</ol>
              )}</Async>
            </Card>
          </div>

          <FormModal open={modal === 'assign'} onClose={() => setModal(null)} title="Assign technician" submitLabel="Assign" fields={[{ name: 'staff', label: 'Technician', type: 'select', options: staffOpts, required: true }]} initial={{ staff: t.assigned_to || '' }} onSubmit={async (v) => { await post(`/api/tasks/${id}/assign/`, { staff: Number(v.staff) }); toast.success('Technician assigned'); reload(); }} />
          <FormModal open={modal === 'hold'} onClose={() => setModal(null)} title="Wait for parts" submitLabel="Mark waiting" intro="The machine stays out of use. Say which part you need." fields={[{ name: 'note', label: 'Part needed', type: 'textarea', rows: 2 }]} onSubmit={async (v) => { await post(`/api/tasks/${id}/hold/`, v); toast.success('Task is waiting for parts'); reload(); }} />
          <FormModal open={modal === 'part'} onClose={() => setModal(null)} title="Use a spare part" submitLabel="Record use" intro="Stock is reduced and the cost is added to this task." fields={[{ name: 'part', label: 'Part', type: 'select', required: true, options: (parts.data?.results || []).map((p) => ({ value: p.id, label: `${p.name} (${p.sku}) - ${p.quantity} in stock` })) }, { name: 'quantity', label: 'Quantity', type: 'number', min: 1, required: true, default: 1 }]} initial={{ quantity: 1 }} onSubmit={async (v) => { await post(`/api/tasks/${id}/use-part/`, { part: Number(v.part), quantity: Number(v.quantity) }); toast.success('Part recorded'); reload(); parts.reload(); }} />
          <FormModal open={modal === 'complete'} onClose={() => setModal(null)} title="Complete repair" submitLabel="Complete" multipart intro="A repair is not final yet. Someone else must verify it is safe before the machine returns to service." fields={[{ name: 'resolution_notes', label: 'What did you do?', type: 'textarea', required: true, rows: 4 }, { name: 'actual_cost', label: 'Total cost (INR)', type: 'number', min: 0, step: '0.01', hint: t.needs_approval_over ? `Above ${inr(t.needs_approval_over)} needs admin approval and the machine stays out of use until then.` : undefined }, { name: 'evidence', label: 'Photo of the finished repair (optional)', type: 'file', accept: 'image/jpeg,image/png,image/webp' }]}
            onSubmit={async (fd) => { const r = (await api.post(`/api/tasks/${id}/complete/`, fd)).data; toast.success(r.status === 'awaiting_approval' ? 'Sent to admin for cost approval' : r.status === 'awaiting_verification' ? 'Repair finished - waiting for safety verification' : 'Repair completed'); reload(); }} />
          <FormModal open={modal === 'eta'} onClose={() => setModal(null)} title="Estimated completion" submitLabel="Save estimate" intro="The reporter, trainers and admins are told. It is an estimate and you can change it." fields={[{ name: 'eta_at', label: 'Expected back in service', type: 'datetime-local', required: true }]} onSubmit={async (v) => { await post(`/api/tasks/${id}/eta/`, { eta_at: new Date(v.eta_at).toISOString() }); toast.success('Estimate saved'); reload(); }} />
          <FormModal open={modal === 'pass' || modal === 'fail'} onClose={() => setModal(null)} title={modal === 'pass' ? 'Verify the repair' : 'Verification failed'} submitLabel={modal === 'pass' ? 'Return to service' : 'Send back for rework'}
            intro={modal === 'pass' ? 'Test the machine yourself. Confirming returns it to service and closes the complaint.' : 'Say what is still wrong. The machine stays out of service and the technician is told.'}
            fields={modal === 'pass' ? [{ name: 'safety_confirmed', label: 'I tested the machine and it is safe to use', type: 'checkbox' }, { name: 'notes', label: 'Notes (optional)', type: 'textarea', rows: 2 }] : [{ name: 'notes', label: 'What failed?', type: 'textarea', required: true, rows: 3 }]}
            onSubmit={async (v) => { await post(`/api/tasks/${id}/verify/`, { outcome: modal === 'pass' ? 'passed' : 'failed', safety_confirmed: Boolean(v.safety_confirmed), notes: v.notes || '' }); toast.success(modal === 'pass' ? 'Verified - machine back in service' : 'Sent back for rework'); reload(); }} />
          <FormModal open={modal === 'approve' || modal === 'reject'} onClose={() => setModal(null)} title={modal === 'approve' ? 'Approve repair cost' : 'Reject repair cost'} submitLabel={modal === 'approve' ? 'Approve' : 'Reject'} fields={[{ name: 'note', label: 'Note', type: 'textarea', rows: 2, required: modal === 'reject' }]} onSubmit={async (v) => { await post(`/api/tasks/${id}/decide/`, { approve: modal === 'approve', note: v.note || '' }); toast.success(modal === 'approve' ? 'Cost approved - machine restored' : 'Cost rejected'); reload(); }} />
          <FormModal open={modal === 'cancel'} onClose={() => setModal(null)} title="Cancel this task" submitLabel="Cancel task" fields={[{ name: 'reason', label: 'Reason', type: 'textarea', required: true, rows: 2 }]} onSubmit={async (v) => { await post(`/api/tasks/${id}/cancel/`, v); toast.success('Task cancelled'); reload(); }} />
        </>
      );
    }}</Async>
  );
}
