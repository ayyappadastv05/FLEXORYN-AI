import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Percent, Tag } from 'lucide-react';
import { useFetch } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, PageHeader, Tabs, Note } from '../../../components/ui.jsx';
import { fdate, inr } from '../../../lib/format.js';

export default function Plans() {
  const [tab, setTab] = useState('plans');
  const plans = useFetch('/api/plans/');
  return (
    <>
      <PageHeader title="Plans and offers" subtitle="What members can buy, and the discount codes that apply at checkout. Prices are always applied by the server." />
      <Tabs className="mb-5" value={tab} onChange={setTab} tabs={[{ key: 'plans', label: 'Membership plans', icon: Tag }, { key: 'offers', label: 'Offers and coupons', icon: Percent }]} />
      {tab === 'plans' ? (
        <>
          <Note tone="blue" title="Retire, don't delete">Switch a plan off to hide it from new buyers. Existing members keep what they paid for.</Note>
          <div className="mt-4">
            <CrudPage key="plans" title="Membership plans" endpoint="/api/plans/" createLabel="New plan" newTitle="New membership plan" editTitle="Edit plan" canDelete={false} pageSize={50}
              fields={[
                { name: 'name', label: 'Plan name', required: true, span: 1 }, { name: 'duration_days', label: 'Length (days)', type: 'number', min: 1, required: true, span: 1 },
                { name: 'price', label: 'Price (INR)', type: 'number', min: 0, step: '0.01', required: true, span: 1 },
                { name: 'description', label: 'Description', type: 'textarea' }, { name: 'features', label: 'What is included', type: 'tags', hint: 'Separate items with commas' },
                { name: 'is_featured', label: 'Highlight as best value', type: 'checkbox' }, { name: 'is_active', label: 'On sale', type: 'checkbox', format: (v) => v ?? true },
              ]} transformInitial={(r) => ({ ...r })} 
              onChanged={plans.reload}
              columns={[
                { key: 'name', header: 'Plan', render: (r) => <><span className="font-medium text-ink-100">{r.name}</span>{r.is_featured && <Badge tone="blue" className="ml-2">Best value</Badge>}<span className="block text-xs text-ink-500">{(r.features || []).join(' - ')}</span></> },
                { key: 'duration_days', header: 'Length', render: (r) => `${r.duration_days} days` }, { key: 'price', header: 'Price', render: (r) => inr(r.price) },
                { key: 'active_members', header: 'Active members', render: (r) => <Link className="text-lime-300 hover:underline" to="/admin/memberships">{r.active_members}</Link> },
                { key: 'is_active', header: 'Status', render: (r) => <Badge tone={r.is_active ? 'green' : 'gray'} dot>{r.is_active ? 'On sale' : 'Retired'}</Badge> },
              ]} />
          </div>
        </>
      ) : (
        <CrudPage key="offers" title="Offers and coupons" endpoint="/api/offers/" createLabel="New offer" newTitle="New offer" editTitle="Edit offer" canDelete={false} pageSize={50} size="lg"
          fields={[
            { name: 'code', label: 'Code', required: true, span: 1, hint: 'Members type this at checkout' }, { name: 'title', label: 'Title', required: true, span: 1 },
            { name: 'description', label: 'Description', type: 'textarea' },
            { name: 'discount_type', label: 'Discount type', type: 'select', required: true, span: 1, options: [{ value: 'percent', label: 'Percentage off' }, { value: 'flat', label: 'Flat amount off (INR)' }] },
            { name: 'value', label: 'Discount value', type: 'number', min: 0, step: '0.01', required: true, span: 1 },
            { name: 'valid_from', label: 'Starts', type: 'date', required: true, span: 1 }, { name: 'valid_to', label: 'Ends', type: 'date', required: true, span: 1 },
            { name: 'max_redemptions', label: 'Total uses allowed', type: 'number', min: 1, span: 1, hint: 'Blank means unlimited' }, { name: 'per_client_limit', label: 'Uses per member', type: 'number', min: 1, span: 1 },
            { name: 'applicable_plans', label: 'Only for these plans', type: 'checkboxes', options: (plans.data || []).map((p) => ({ value: p.id, label: p.name })), hint: 'Leave all unticked for every plan' },
            { name: 'is_active', label: 'Active', type: 'checkbox', format: (v) => v ?? true },
          ]} toBody={(v) => ({ ...v, code: String(v.code || '').trim().toUpperCase() })}
          columns={[
            { key: 'code', header: 'Code', render: (r) => <><span className="font-mono font-semibold text-ink-100">{r.code}</span><span className="block text-xs text-ink-500">{r.title}</span></> },
            { key: 'value', header: 'Discount', render: (r) => (r.discount_type === 'percent' ? `${Number(r.value)}% off` : `${inr(r.value)} off`) },
            { key: 'valid', header: 'Valid', render: (r) => `${fdate(r.valid_from)} to ${fdate(r.valid_to)}` },
            { key: 'redemptions', header: 'Used', render: (r) => `${r.redemptions}${r.max_redemptions ? ` of ${r.max_redemptions}` : ''}` },
            { key: 'is_current', header: 'Status', render: (r) => <Badge tone={r.is_current ? 'green' : r.is_active ? 'orange' : 'gray'} dot>{r.is_current ? 'Live' : r.is_active ? 'Outside dates' : 'Off'}</Badge> },
          ]} />
      )}
    </>
  );
}
