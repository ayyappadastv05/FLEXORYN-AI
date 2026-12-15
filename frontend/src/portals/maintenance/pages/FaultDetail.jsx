import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Bot, Check, ClipboardCheck, Pencil, UserCheck, X } from 'lucide-react';
import Evidence from '../../../pages/shared/Evidence.jsx';
import { api } from '../../../api/client.js';
import { useAction } from '../../../hooks/useApi.js';
import { useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, KeyValue, Note, PageHeader, Progress } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { usePortal } from '../../PortalContext.jsx';
import { FAULT_CATEGORIES, PRIORITY, PRIORITY_OPTIONS, SEVERITY_OPTIONS } from '../../../lib/status.js';
import { fdatetime, titleCase } from '../../../lib/format.js';
import { CONFIRM, catLabel } from './Faults.jsx';

export default function FaultDetail() {
  const { id } = useParams();
  const { base } = usePortal();
  const nav = useNavigate();
  const toast = useToast();
  const q = useFetch(`/api/faults/${id}/`);
  const [mode, setMode] = useState(null); // 'confirm' | 'modify' | 'reject' | 'inspect'
  const [run, busy] = useAction();
  const inspectFields = [
    { name: 'findings', label: 'What did you find?', type: 'textarea', required: true, rows: 3 },
    { name: 'damage_type', label: 'Type of damage', type: 'text', placeholder: 'For example worn belt, loose bolt, cracked weld', span: 1 },
    { name: 'severity', label: 'Severity', type: 'select', options: SEVERITY_OPTIONS, required: true, span: 1 },
    { name: 'safe_to_use', label: 'Safe for members to use right now', type: 'checkbox', hint: 'Untick and the machine is marked Unavailable immediately.' },
    { name: 'priority', label: 'Repair priority', type: 'select', options: PRIORITY_OPTIONS, span: 1 },
    { name: 'eta_at', label: 'Estimated completion', type: 'datetime-local', span: 1, hint: 'Members and trainers are told. It is an estimate.' },
    { name: 'photo', label: 'Photo of the damage (optional)', type: 'file', accept: 'image/jpeg,image/png,image/webp' },
  ];

  const fields = (m) => [
    ...(m === 'reject' ? [] : [
      { name: 'category', label: 'Fault category', type: 'select', options: FAULT_CATEGORIES, required: true, span: 1 },
      { name: 'priority', label: 'Priority', type: 'select', options: PRIORITY_OPTIONS, required: true, span: 1 },
    ]),
    { name: 'notes', label: m === 'reject' ? 'Why is this not a fault? (required)' : 'Inspection notes', type: 'textarea', required: m === 'reject', rows: 3 },
  ];
  return (
    <Async q={q}>{(f) => {
      const pending = f.confirmation_status === 'pending';
      const conf = Math.round((f.ai_confidence || 0) * 100);
      return (
        <>
          <PageHeader back={`${base}/faults`} title={`Fault report: ${f.equipment_name}`} subtitle={`Reported ${fdatetime(f.created_at)} by ${f.reporter_name || 'unknown'} (${f.reporter_role || '-'})`}
            actions={<><Badge tone={CONFIRM[f.confirmation_status]?.[1]}>{CONFIRM[f.confirmation_status]?.[0]}</Badge>{f.safety_concern && <Badge tone="red">Safety concern</Badge>}<Button as={Link} variant="secondary" to={`${base}/equipment/${f.equipment}`}>Open machine</Button></>} />
          <div className="grid gap-6 lg:grid-cols-5">
            <div className="space-y-6 lg:col-span-3">
              <Card title="What was reported"><p className="whitespace-pre-wrap text-sm text-ink-100">{f.description}</p>
                <p className="mt-3 text-xs text-ink-400">{f.complaint_id} - {f.reporter_category || 'Uncategorised'}{f.urgency_note ? ` - "${f.urgency_note}"` : ''}</p>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  <Evidence path={f.has_photo ? `/api/faults/${id}/evidence/photo/` : null} alt="Photo supplied by the reporter" empty={<p className="text-xs text-ink-500">No photo was attached.</p>} />
                  {f.has_video && <Evidence path={`/api/faults/${id}/evidence/video/`} kind="video" />}
                </div>
                <div className="mt-4"><Note tone="orange">A photo shows the outside of a machine only. It cannot show a worn bearing, a failing motor or an electrical fault inside. Inspect the machine before you decide.</Note></div>
              </Card>
              <Card title="Inspection" subtitle={f.accepted_by_name ? `Accepted by ${f.accepted_by_name} - ${fdatetime(f.accepted_at)}` : 'Accept the complaint to take ownership. The machine moves to Under inspection.'}
                actions={<div className="flex gap-2">
                  {f.complaint && !f.accepted_by_name && f.confirmation_status !== 'rejected' && <Button size="sm" icon={UserCheck} loading={busy} onClick={() => run(() => api.post(`/api/faults/${id}/accept/`), { success: 'Complaint accepted', onDone: q.reload })}>Accept</Button>}
                  {f.confirmation_status !== 'rejected' && <Button size="sm" variant="secondary" icon={ClipboardCheck} onClick={() => setMode('inspect')}>Record inspection</Button>}
                </div>}>
                {f.inspections?.length ? <ul className="space-y-3 text-sm">{f.inspections.map((i) => <li key={i.id} className="rounded-xl border border-navy-600/60 p-3"><div className="flex flex-wrap items-center gap-2"><Badge tone={i.safe_to_use ? 'green' : 'red'}>{i.safe_to_use ? 'Safe to use' : 'Not safe'}</Badge>{i.severity && <Badge tone="orange">{titleCase(i.severity)}</Badge>}{i.damage_type && <span className="text-ink-300">{i.damage_type}</span>}<span className="ml-auto text-xs text-ink-500">{i.inspector} - {fdatetime(i.at)}</span></div><p className="mt-2 text-ink-100">{i.findings}</p></li>)}</ul> : <p className="text-sm text-ink-400">No inspection recorded yet.</p>}
              </Card>
              <Card title="Your decision" subtitle={pending ? 'Nothing changes on the machine until you decide.' : 'Reviewed'}>
                {pending ? (
                  <div className="flex flex-wrap gap-2">
                    <Button variant="success" icon={Check} onClick={() => setMode('confirm')}>Confirm suggestion</Button>
                    <Button variant="secondary" icon={Pencil} onClick={() => setMode('modify')}>Change category or priority</Button>
                    <Button variant="danger" icon={X} onClick={() => setMode('reject')}>Reject - not a fault</Button>
                  </div>
                ) : (
                  <div className="space-y-4">
                    <KeyValue items={[['Final category', catLabel(f.final_category)], ['Final priority', titleCase(f.final_priority)], ['Reviewed by', f.confirmed_by_name], ['Reviewed at', fdatetime(f.confirmed_at)], ['Notes', f.staff_notes || '-']]} />
                    {f.task_ids?.length > 0 ? <div className="flex flex-wrap gap-2">{f.task_ids.map((t) => <Button key={t} as={Link} size="sm" to={`${base}/tasks/${t}`}>Open task #{t}</Button>)}</div>
                      : f.confirmation_status !== 'rejected' && <Button as={Link} to={`${base}/tasks?new=${f.equipment}&fault=${f.id}`}>Create repair task</Button>}
                  </div>
                )}
              </Card>
            </div>
            <div className="lg:col-span-2">
              <Card title="AI suggestion" actions={<Badge tone={f.ai_source === 'gemini' ? 'blue' : 'gray'}>{f.ai_source === 'gemini' ? 'Gemini' : 'Keyword rules'}</Badge>}>
                <p className="mb-4 flex items-start gap-2 text-xs text-ink-400"><Bot className="mt-0.5 h-4 w-4 shrink-0" />{f.disclaimer}</p>
                <KeyValue cols={2} items={[['Suggested category', catLabel(f.ai_category)], ['Suggested priority', <Badge key="p" tone={PRIORITY[f.ai_priority]}>{titleCase(f.ai_priority)}</Badge>]]} />
                <div className="mt-4"><div className="mb-1 flex justify-between text-xs text-ink-400"><span>Confidence</span><span>{conf}%</span></div><Progress value={conf} tone={conf > 70 ? 'green' : 'orange'} /></div>
                {f.ai_reasoning && <div className="mt-4"><p className="label">Why</p><p className="text-sm text-ink-200">{f.ai_reasoning}</p></div>}
                {f.ai_possible_causes?.length > 0 && <div className="mt-4"><p className="label">Possible causes to check</p><ul className="list-disc space-y-1 pl-5 text-sm text-ink-200">{f.ai_possible_causes.map((c, i) => <li key={i}>{c}</li>)}</ul></div>}
                {f.ai_safety_note && <div className="mt-4"><Note tone="red" title="Safety note">{f.ai_safety_note}</Note></div>}
                {f.image_quality?.note && <p className="mt-4 text-xs text-ink-500">Photo check: {f.image_quality.note}</p>}
              </Card>
            </div>
          </div>
          <FormModal open={mode === 'inspect'} onClose={() => setMode(null)} title="Record inspection" fields={inspectFields} multipart submitLabel="Save inspection" initial={{ safe_to_use: true, severity: 'moderate' }}
            intro="Findings go into the machine's history. If it is not safe, trainers and members are told straight away."
            onSubmit={async (fd) => { await api.post(`/api/faults/${id}/inspect/`, fd); toast.success('Inspection recorded'); q.reload(); }} />
          <FormModal open={Boolean(mode) && mode !== 'inspect'} onClose={() => setMode(null)} title={{ confirm: 'Confirm the suggestion', modify: 'Change the suggestion', reject: 'Reject this report' }[mode] || ''} fields={fields(mode)}
            initial={{ category: f.final_category, priority: f.final_priority }} submitLabel={{ confirm: 'Confirm', modify: 'Save change', reject: 'Reject report' }[mode]}
            onSubmit={async (v) => { await post(`/api/faults/${id}/review/`, { decision: mode, ...v }); toast.success(mode === 'reject' ? 'Report rejected' : 'Fault confirmed'); q.reload(); }} />
        </>
      );
    }}</Async>
  );
}
