import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useFetch } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, PageHeader, StatusBadge } from '../../../components/ui.jsx';
import { equipmentStatusOptions, RISK } from '../../../lib/status.js';
import { inr } from '../../../lib/format.js';
import { usePortal } from '../../PortalContext.jsx';
import FindMachine from '../../../components/FindMachine.jsx';

export default function EquipmentList() {
  const nav = useNavigate();
  const { base } = usePortal();
  const { role } = useAuth();
  const types = useFetch('/api/equipment/types/');
  const typeOptions = types.data || [];
  const fields = [
    { name: 'code', label: 'Asset code', required: true, span: 1, hint: 'Short and unique, for example TM-03.' },
    { name: 'name', label: 'Name', required: true, span: 1 },
    { name: 'equipment_type', label: 'Type', type: 'select', options: typeOptions, required: true, span: 1 },
    { name: 'location', label: 'Location', required: true, span: 1, placeholder: 'Cardio zone' },
    { name: 'brand', label: 'Brand', span: 1 }, { name: 'model_number', label: 'Model', span: 1 },
    { name: 'serial_number', label: 'Serial number', span: 1 }, { name: 'installed_on', label: 'Installed on', type: 'date', span: 1 },
    { name: 'warranty_until', label: 'Warranty until', type: 'date', span: 1 }, { name: 'purchase_cost', label: 'Purchase cost (INR)', type: 'number', min: 0, step: '0.01', span: 1 },
    { name: 'notes', label: 'Notes', type: 'textarea' },
    { name: 'photo', label: 'Photo', type: 'file', accept: 'image/jpeg,image/png,image/webp' },
  ];
  return (
    <>
      <PageHeader title="Equipment" subtitle="Every machine, its live status and its QR identity. Open a machine for history, risk and the QR sticker. Search also finds the 5-digit number printed under the QR." actions={<FindMachine />} />
      <CrudPage endpoint="/api/equipment/" search="search" multipart size="lg" canEdit={false} canCreate createLabel="Add machine" newTitle="Add a machine" fields={fields}
        filters={[{ name: 'status', label: 'All statuses', options: equipmentStatusOptions }, { name: 'equipment_type', label: 'All types', options: typeOptions }]}
        onRowClick={(r) => nav(`${base}/equipment/${r.id}`)}
        columns={[
          { key: 'code', header: 'Code', render: (r) => <span className="whitespace-nowrap font-mono text-xs">{r.code}</span> },
          { key: 'backup_code_display', header: 'Backup no.', render: (r) => <span className="whitespace-nowrap font-mono text-xs text-ink-300">{r.backup_code_display || '-'}</span> },
          { key: 'name', header: 'Machine', render: (r) => <span className="font-medium text-ink-100">{r.name}</span> },
          { key: 'equipment_type_label', header: 'Type' }, { key: 'location', header: 'Location' },
          { key: 'status', header: 'Status', render: (r) => <StatusBadge status={r.status} label={r.status_label} /> },
          { key: 'risk_level', header: 'Risk', render: (r) => (r.risk_level ? <Badge tone={RISK[r.risk_level]}>{r.risk_score} {r.risk_level}</Badge> : '-') },
          { key: 'open_tasks', header: 'Open tasks' },
        ]}
        toBody={(v) => { const b = { ...v }; if (b.photo === null || b.photo === undefined) delete b.photo; return b; }} />
    </>
  );
}
