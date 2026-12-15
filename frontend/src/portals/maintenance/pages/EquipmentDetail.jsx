import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ClipboardCheck, Pencil, Plus, Printer, RefreshCw, Repeat2, Wrench } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Field, KeyValue, Modal, Note, PageHeader, Progress, Select, StatusBadge, Table, Tabs, Textarea, Toggle, Input } from '../../../components/ui.jsx';
import { FormModal, patch, post } from '../../../components/forms.jsx';
import QRCard from '../../../pages/shared/QRCard.jsx';
import { usePortal } from '../../PortalContext.jsx';
import { equipmentStatusOptions, PRIORITY, RISK, TASK_STATUS } from '../../../lib/status.js';
import { fdate, fdatetime, inr, titleCase } from '../../../lib/format.js';
import { useToast } from '../../../components/Toast.jsx';
import { errMsg } from '../../../api/client.js';

const CHECKLIST = ['Safety key / guards', 'Moving parts and belts', 'Cables, chains and pulleys', 'Console and electrical', 'Frame and stability', 'Cleanliness and lubrication'];

function InspectionModal({ open, onClose, equipment, onDone }) {
  const toast = useToast();
  const [result, setResult] = useState('pass');
  const [notes, setNotes] = useState('');
  const [items, setItems] = useState(() => CHECKLIST.map((item) => ({ item, ok: true })));
  const [setStatus, setSetStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true);
    try {
      await post(`/api/equipment/${equipment.id}/inspections/`, { result, notes, checklist: items, ...(setStatus ? { set_status: setStatus } : {}) });
      toast.success('Inspection recorded'); onDone(); onClose();
    } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title={`Inspect ${equipment.name}`} size="lg" footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button loading={busy} onClick={submit}>Save inspection</Button></>}>
      <div className="space-y-4">
        <div className="grid gap-2 sm:grid-cols-2">{items.map((it, i) => <Toggle key={it.item} checked={it.ok} onChange={(ok) => setItems((l) => l.map((x, j) => (j === i ? { ...x, ok } : x)))} label={`${it.item}: ${it.ok ? 'OK' : 'Problem'}`} />)}</div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Overall result"><Select value={result} onChange={(e) => setResult(e.target.value)} options={[{ value: 'pass', label: 'Pass' }, { value: 'attention', label: 'Needs attention' }, { value: 'fail', label: 'Fail' }]} /></Field>
          <Field label="Change machine status (optional)" hint="Leave blank to keep the current status."><Select value={setStatus} onChange={(e) => setSetStatus(e.target.value)} options={equipmentStatusOptions} placeholder="Keep current" /></Field>
        </div>
        <Field label="Notes"><Textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="What you checked, measured or heard" /></Field>
      </div>
    </Modal>
  );
}

function RiskPanel({ id }) {
  const { role } = useAuth();
  const q = useFetch(`/api/equipment/${id}/risk/`);
  const [run, busy] = useAction();
  return (
    <Async q={q} isEmpty={(d) => !d?.length} empty={<EmptyState title="No risk score yet" text="Scores are calculated when risk is refreshed." action={<Button loading={busy} onClick={() => run(() => api.post('/api/risk/refresh/'), { success: 'Risk scores refreshed', onDone: q.reload })}>Calculate now</Button>} />}>
      {(rows) => {
        const cur = rows[0];
        return (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3"><span className="h-display text-4xl font-bold text-ink-100">{cur.score}</span><div><Badge tone={RISK[cur.level]}>{cur.level} risk</Badge><p className="mt-1 text-xs text-ink-500">Out of 100 - {cur.model_version} - {fdatetime(cur.created_at)}</p></div></div>
              <Button size="sm" variant="secondary" icon={RefreshCw} loading={busy} onClick={() => run(() => api.post('/api/risk/refresh/'), { success: 'Risk scores refreshed', onDone: q.reload })}>Recalculate</Button>
            </div>
            <Note tone="blue">These are fixed, weighted rules over this machine's own records. They point to where to look first; they do not diagnose faults or predict a failure date.</Note>
            <ul className="space-y-3">
              {cur.factors.map((f) => (
                <li key={f.key}>
                  <div className="mb-1 flex items-center justify-between gap-3 text-sm"><span className="font-medium text-ink-100">{f.name}</span><span className="text-ink-300">{Number(f.points).toFixed(1)} / {f.max}</span></div>
                  <Progress value={(f.points / f.max) * 100} tone={f.points / f.max > 0.66 ? 'red' : f.points / f.max > 0.33 ? 'orange' : 'blue'} />
                  <p className="mt-1 text-xs text-ink-500">{f.detail}</p>
                </li>
              ))}
            </ul>
            {cur.ml_score !== undefined && cur.ml_score !== null && <Note tone="orange" title="Experimental model score">{cur.ml_score} - shown for comparison only. Decisions use the rules above.</Note>}
          </div>
        );
      }}
    </Async>
  );
}

export default function EquipmentDetail() {
  const { id } = useParams();
  const { base } = usePortal();
  const { role } = useAuth();
  const toast = useToast();
  const q = useFetch(`/api/equipment/${id}/`);
  const [tab, setTab] = useState('timeline');
  const [statusOpen, setStatusOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [inspect, setInspect] = useState(false);
  const [usageOpen, setUsageOpen] = useState(false);
  const timeline = useFetch(`/api/equipment/${id}/timeline/`, { enabled: tab === 'timeline' });
  const history = useFetch(`/api/equipment/${id}/status-history/`, { enabled: tab === 'status' });
  const usage = useFetch(`/api/equipment/${id}/usage/`, { enabled: tab === 'usage' });
  const insp = useFetch(`/api/equipment/${id}/inspections/`, { enabled: tab === 'inspections' });
  const tasks = useFetch('/api/tasks/', { params: { equipment: id, page_size: 50 } });
  const types = useFetch('/api/equipment/types/');

  const reloadAll = () => { q.reload(); timeline.reload(); history.reload(); insp.reload(); tasks.reload(); };
  const taskRows = tasks.data?.results || [];

  const editFields = [
    { name: 'name', label: 'Name', required: true, span: 1 }, { name: 'code', label: 'Asset code', required: true, span: 1 },
    { name: 'equipment_type', label: 'Type', type: 'select', options: types.data || [], required: true, span: 1 }, { name: 'location', label: 'Location', required: true, span: 1 },
    { name: 'brand', label: 'Brand', span: 1 }, { name: 'model_number', label: 'Model', span: 1 }, { name: 'serial_number', label: 'Serial number', span: 1 },
    { name: 'installed_on', label: 'Installed on', type: 'date', span: 1 }, { name: 'warranty_until', label: 'Warranty until', type: 'date', span: 1 },
    { name: 'purchase_cost', label: 'Purchase cost (INR)', type: 'number', step: '0.01', min: 0, span: 1 }, { name: 'notes', label: 'Notes', type: 'textarea' },
  ];
  const statusFields = [
    { name: 'status', label: 'New status', type: 'select', required: true, options: equipmentStatusOptions.filter((o) => role === 'admin' || o.value !== 'retired') },
    { name: 'reason', label: 'Reason', type: 'textarea', rows: 2, hint: 'Shown in the history. Say what you found.' },
  ];

  return (
    <Async q={q}>{(e) => (
      <>
        <PageHeader back={`${base}/equipment`} title={e.name} subtitle={`${e.equipment_type_label} - ${e.location} - ${e.code}`}
          actions={<>
            <StatusBadge status={e.status} label={e.status_label} />
            <Button variant="secondary" icon={Repeat2} onClick={() => setStatusOpen(true)}>Change status</Button>
            <Button variant="secondary" icon={ClipboardCheck} onClick={() => setInspect(true)}>Inspect</Button>
            <Button variant="secondary" icon={Pencil} onClick={() => setEditOpen(true)}>Edit</Button>
          </>} />
        <div className="grid gap-6 xl:grid-cols-3">
          <div className="space-y-6 xl:col-span-1">
            <Card title="Details"><KeyValue cols={2} items={[['Brand', e.brand], ['Model', e.model_number], ['Serial', e.serial_number], ['Installed', fdate(e.installed_on)], ['Warranty until', fdate(e.warranty_until)], ['Purchase cost', e.purchase_cost ? inr(e.purchase_cost) : '-'], ['Last inspection', e.last_inspection_at ? fdate(e.last_inspection_at) : 'Never'], ['Risk', e.risk_level ? `${e.risk_score} (${e.risk_level})` : '-']]} />{e.notes && <p className="mt-4 text-sm text-ink-300">{e.notes}</p>}</Card>
            <QRCard equipment={e} canRegenerate onChanged={reloadAll} />
            <div className="no-print"><Button variant="secondary" className="w-full" icon={Printer} onClick={() => window.print()}>Print this page (QR sticker)</Button></div>
          </div>
          <div className="space-y-6 xl:col-span-2">
            <Card title="Repair tasks" actions={<Button as={Link} size="sm" variant="secondary" icon={Plus} to={`${base}/tasks?new=${e.id}`}>New task</Button>} padded={false}>
              <Table rows={taskRows} loading={tasks.loading} empty={<EmptyState icon={Wrench} title="No tasks for this machine" />}
                columns={[{ key: 'title', header: 'Task', render: (t) => <Link to={`${base}/tasks/${t.id}`} className="font-medium text-lime-300 hover:underline">{t.title}</Link> },
                  { key: 'priority', header: 'Priority', render: (t) => <Badge tone={PRIORITY[t.priority]}>{titleCase(t.priority)}</Badge> },
                  { key: 'status', header: 'Status', render: (t) => <Badge tone={TASK_STATUS[t.status]?.[1]}>{TASK_STATUS[t.status]?.[0] || t.status}</Badge> }]} />
            </Card>
            <Card padded={false}>
              <div className="border-b border-navy-600/50 p-3"><Tabs value={tab} onChange={setTab} tabs={[{ key: 'timeline', label: 'Timeline' }, { key: 'risk', label: 'Risk' }, { key: 'status', label: 'Status log' }, { key: 'inspections', label: 'Inspections' }, { key: 'usage', label: 'Usage' }]} /></div>
              <div className="p-5">
                {tab === 'timeline' && <Async q={timeline} isEmpty={(d) => !d.length} empty={<EmptyState title="No history yet" />}>{(rows) => (
                  <ol className="space-y-4 border-l border-navy-500/70 pl-5">{rows.map((r, i) => (<li key={i} className="relative"><span className="absolute -left-[26px] top-1.5 h-2.5 w-2.5 rounded-full bg-brand-400" /><p className="text-sm text-ink-100">{r.summary}</p><p className="text-xs text-ink-500">{titleCase(r.type)} - {r.by} - {fdatetime(r.at)}{r.cost > 0 && ` - ${inr(r.cost)}`}</p></li>))}</ol>
                )}</Async>}
                {tab === 'risk' && <RiskPanel id={id} />}
                {tab === 'status' && <Async q={history} isEmpty={(d) => !d.length} empty={<EmptyState title="No status changes" />}>{(rows) => <Table dense rows={rows} columns={[{ key: 'changed_at', header: 'When', render: (r) => fdatetime(r.changed_at) }, { key: 'new_label', header: 'Change', render: (r) => `${r.old_label || 'New'} to ${r.new_label}` }, { key: 'changed_by_name', header: 'By', render: (r) => r.changed_by_name || r.source }, { key: 'reason', header: 'Reason' }]} />}</Async>}
                {tab === 'inspections' && <Async q={insp} isEmpty={(d) => !d.length} empty={<EmptyState icon={ClipboardCheck} title="No inspections yet" action={<Button onClick={() => setInspect(true)}>Record an inspection</Button>} />}>{(rows) => <Table dense rows={rows} columns={[{ key: 'inspected_at', header: 'When', render: (r) => fdatetime(r.inspected_at) }, { key: 'result', header: 'Result', render: (r) => <Badge tone={{ pass: 'green', attention: 'orange', fail: 'red' }[r.result]}>{titleCase(r.result)}</Badge> }, { key: 'inspector_name', header: 'By' }, { key: 'notes', header: 'Notes' }]} />}</Async>}
                {tab === 'usage' && <><div className="mb-3 flex justify-end"><Button size="sm" variant="secondary" icon={Plus} onClick={() => setUsageOpen(true)}>Log usage</Button></div><Async q={usage} isEmpty={(d) => !d.length} empty={<EmptyState title="No usage recorded" />}>{(rows) => <Table dense rows={rows.slice(0, 30)} columns={[{ key: 'used_on', header: 'Date', render: (r) => fdate(r.used_on) }, { key: 'minutes', header: 'Minutes' }, { key: 'sessions', header: 'Sessions' }, { key: 'source', header: 'Source', render: (r) => titleCase(r.source) }]} />}</Async></>}
              </div>
            </Card>
          </div>
        </div>
        <FormModal open={statusOpen} onClose={() => setStatusOpen(false)} title="Change machine status" fields={statusFields} initial={{ status: e.status }} submitLabel="Update status"
          intro="Clients see the new status immediately. Setting a machine to out of use also tells trainers to swap it in plans." onSubmit={async (v) => { await post(`/api/equipment/${id}/set-status/`, v); toast.success('Status updated'); reloadAll(); }} />
        <FormModal open={editOpen} onClose={() => setEditOpen(false)} title="Edit machine" fields={editFields} initial={e} size="lg" onSubmit={async (v) => { await patch(`/api/equipment/${id}/`, v); toast.success('Machine updated'); reloadAll(); }} />
        <FormModal open={usageOpen} onClose={() => setUsageOpen(false)} title="Log usage" fields={[{ name: 'minutes', label: 'Minutes', type: 'number', required: true, min: 1, max: 600, span: 1 }, { name: 'sessions', label: 'Sessions', type: 'number', min: 1, default: 1, span: 1 }, { name: 'used_on', label: 'Date', type: 'date', span: 1 }]} onSubmit={async (v) => { await post(`/api/equipment/${id}/usage/`, v); usage.reload(); }} />
        {inspect && <InspectionModal open equipment={e} onClose={() => setInspect(false)} onDone={reloadAll} />}
      </>
    )}</Async>
  );
}
