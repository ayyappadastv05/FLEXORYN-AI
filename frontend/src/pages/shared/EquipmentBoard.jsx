import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertTriangle, Dumbbell, Megaphone, ScanLine } from 'lucide-react';
import QRScanner, { machineTargetFrom } from '../../components/QRScanner.jsx';
import { useDebounced, useFetch, useList } from '../../hooks/useApi.js';
import { api } from '../../api/client.js';
import { Modal, Badge, Card, EmptyState, ErrorBox, PageHeader, PageLoader, Pagination, SearchBox, Select, StatCard, StatusBadge, Button, Note } from '../../components/ui.jsx';
import { FormModal } from '../../components/forms.jsx';
import { equipmentStatusOptions } from '../../lib/status.js';
import { useToast } from '../../components/Toast.jsx';
import { COMPLAINT_CATEGORIES } from '../../lib/status.js';
import { ago } from '../../lib/format.js';

export const COMPLAINT_FIELDS = (equipmentFixed) => [
  ...(equipmentFixed ? [] : [{ name: 'equipment', label: 'Machine', type: 'select', required: true, options: [] }]),
  { name: 'category', label: 'What kind of problem is it?', type: 'select', required: true, options: COMPLAINT_CATEGORIES, default: 'other' },
  { name: 'description', label: 'What is wrong?', type: 'textarea', required: true, rows: 4, hint: 'At least 10 characters. Say what you saw, heard or felt - for example a grinding noise or a loose belt.' },
  { name: 'urgency_note', label: 'How urgent is it? (optional)', type: 'text', placeholder: 'For example: it stopped suddenly while I was using it' },
  { name: 'safety_concern', label: 'This could hurt someone (loose part, sharp edge, unstable)', type: 'checkbox' },
  { name: 'photo', label: 'Photo (optional)', type: 'file', accept: 'image/jpeg,image/png,image/webp' },
  { name: 'video', label: 'Short video (optional)', type: 'file', accept: 'video/mp4,video/webm,video/quicktime' },
];

/** The report-a-problem form for one machine. Staff review it; the AI only suggests a category. */
export function ReportModal({ equipment, token, machineCode, open, onClose, onDone }) {
  const toast = useToast();
  return (
    <FormModal open={open} onClose={onClose} title={`Report a problem - ${equipment?.name || ''}`} fields={COMPLAINT_FIELDS(true)} multipart submitLabel="Send report"
      intro="A technician will review your report. A photo helps, but it cannot show what is inside the machine, so please describe what you noticed."
      onSubmit={async (fd) => { if (token) fd.append('qr_token', token); else if (machineCode) fd.append('machine_code', machineCode); else fd.append('equipment', equipment.id); await api.post('/api/complaints/', fd); toast.success('Thanks - the maintenance team has been told.'); onDone?.(); }} />
  );
}

/** Live machine status for everyone. detailBase makes rows link to a detail page (staff only). */
export default function EquipmentBoard({ detailBase, canReport, title = 'Equipment status', subtitle = 'What is available on the floor right now.' }) {
  const [q, setQ] = useState('');
  const [scanning, setScanning] = useState(false);
  const nav = useNavigate();
  const toast = useToast();
  const [status, setStatus] = useState('');
  const search = useDebounced(q);
  const summary = useFetch('/api/equipment/summary/', { interval: 60000 });
  const list = useList('/api/equipment/', { pageSize: 24, filters: { search, status } });
  const [report, setReport] = useState(null);
  const a = summary.data?.availability;

  return (
    <>
      <PageHeader title={title} subtitle={subtitle} actions={<Button icon={ScanLine} onClick={() => setScanning(true)}>Scan machine QR</Button>} />
      <Modal open={scanning} onClose={() => setScanning(false)} title="Scan a machine" size="sm">
        <QRScanner label="Scan the QR sticker on the machine" manualPlaceholder="Type the 5-digit number under the QR" slowHint="Not scanning? Type the 5-digit number printed under the QR code on the machine and press Go." onResult={(text) => { const to = machineTargetFrom(text); if (!to) { toast.error('That is not a machine QR code or a 5-digit machine number.'); return; } setScanning(false); nav(to); }} />
      </Modal>
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <StatCard label="Available" value={a?.available} icon={Dumbbell} tone="green" />
        <StatCard label="Limited use" value={a?.limited} icon={AlertTriangle} tone="orange" hint="Flagged by maintenance" />
        <StatCard label="Out of use" value={a?.unavailable} icon={AlertTriangle} tone="red" />
      </div>
      <div className="mb-4 flex flex-wrap gap-3">
        <SearchBox value={q} onChange={setQ} placeholder="Search machine, code, 5-digit number or room" className="min-w-[220px] flex-1" />
        <Select value={status} onChange={(e) => setStatus(e.target.value)} options={equipmentStatusOptions} placeholder="All statuses" className="w-52" aria-label="Filter by status" />
      </div>
      {list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : list.loading && !list.rows.length ? <PageLoader />
        : !list.rows.length ? <Card><EmptyState icon={Dumbbell} title="No machines match" text="Try a different search or status." /></Card> : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {list.rows.map((e) => {
                const body = (
                  <div className="card h-full p-4 transition hover:border-brand-500/60">
                    <div className="min-w-0"><p className="truncate font-semibold text-ink-100">{e.name}</p><p className="truncate text-xs text-ink-400">{e.equipment_type_label} - {e.location}</p></div>
                    <div className="mt-2"><StatusBadge status={e.status} label={e.status_label} /></div>
                    <div className="mt-3 flex items-center justify-between text-xs text-ink-500"><span className="font-mono">{e.code}</span><span>Updated {ago(e.status_changed_at)}</span></div>
                    {e.availability === 'unavailable' && <p className="mt-3 rounded-lg bg-bad-500/10 px-3 py-2 text-xs text-bad-400">Out of use - pick another machine.</p>}
                    {e.availability === 'limited' && <p className="mt-3 rounded-lg bg-warn-500/10 px-3 py-2 text-xs text-warn-400">Usable with care - report anything unusual.</p>}
                  </div>
                );
                return (
                  <div key={e.id} className="flex flex-col gap-2">
                    {detailBase ? <Link to={`${detailBase}/${e.id}`} className="block flex-1">{body}</Link> : body}
                    {canReport && e.status !== 'retired' && <Button size="sm" variant="ghost" icon={Megaphone} onClick={() => setReport(e)}>Report a problem</Button>}
                  </div>
                );
              })}
            </div>
            <Card className="mt-4" padded={false}><Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} /></Card>
          </>
        )}
      {canReport && <div className="mt-6"><Note tone="blue">Tip: scan the QR sticker on any machine with your phone to see its status and report a problem without searching.</Note></div>}
      <ReportModal equipment={report} open={Boolean(report)} onClose={() => setReport(null)} onDone={() => setReport(null)} />
    </>
  );
}
