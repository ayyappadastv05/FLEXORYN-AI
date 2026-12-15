import { useFetch } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, PageHeader } from '../../../components/ui.jsx';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { inr } from '../../../lib/format.js';

export default function Parts() {
  const { role } = useAuth();
  const types = useFetch('/api/equipment/types/');
  return (
    <>
      <PageHeader title="Spare parts" subtitle="Stock used by repairs. Parts at or below the reorder level are flagged." />
      <CrudPage endpoint="/api/spare-parts/" search="search" canDelete={role === 'admin'} createLabel="Add part" size="lg"
        filters={[]} emptyText="No spare parts recorded."
        fields={[
          { name: 'sku', label: 'SKU', required: true, span: 1 }, { name: 'name', label: 'Part name', required: true, span: 1 },
          { name: 'quantity', label: 'In stock', type: 'number', min: 0, required: true, span: 1 }, { name: 'reorder_level', label: 'Reorder level', type: 'number', min: 0, span: 1 },
          { name: 'unit_cost', label: 'Unit cost (INR)', type: 'number', min: 0, step: '0.01', span: 1 }, { name: 'supplier', label: 'Supplier', span: 1 },
          { name: 'compatible_types', label: 'Fits these machine types', type: 'checkboxes', options: types.data || [] },
        ]}
        columns={[
          { key: 'name', header: 'Part', render: (r) => <><span className="font-medium text-ink-100">{r.name}</span><span className="block font-mono text-xs text-ink-500">{r.sku}</span></> },
          { key: 'quantity', header: 'In stock', render: (r) => <span className={r.is_low ? 'font-semibold text-warn-400' : ''}>{r.quantity}</span> },
          { key: 'reorder_level', header: 'Reorder at' },
          { key: 'is_low', header: 'Stock', render: (r) => (r.is_low ? <Badge tone="orange">Low - reorder</Badge> : <Badge tone="green">OK</Badge>) },
          { key: 'unit_cost', header: 'Unit cost', render: (r) => inr(r.unit_cost) }, { key: 'supplier', header: 'Supplier' },
        ]} />
    </>
  );
}
