import { useState } from 'react';
import { CalendarPlus, Plus, XCircle } from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import { useAction, useFetch, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, Modal, PageHeader, Pagination, Select, Table, Textarea, Field, Input, Note } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { fdate } from '../../../lib/format.js';

const STATE = { active: 'green', expired: 'red', cancelled: 'gray', pending: 'blue' };

function ReasonModal({ row, onClose, onDone }) {
  const [reason, setReason] = useState('');
  const [run, busy] = useAction();
  if (!row) return null;
  return (
    <Modal open onClose={onClose} title={`Cancel ${row.client_name}'s membership`} footer={<><Button variant="ghost" onClick={onClose}>Keep membership</Button>
      <Button variant="danger" loading={busy} disabled={!reason.trim()} onClick={() => run(() => post(`/api/memberships/${row.id}/cancel/`, { reason: reason.trim() }), { success: 'Membership cancelled', onDone: () => { onDone(); onClose(); } })}>Cancel membership</Button></>}>
      <Note tone="orange" title="This ends access immediately">Cancelling does not refund money. To refund, open the payment under Payments.</Note>
      <div className="mt-4"><Field label="Reason (recorded in the audit log)" required><Textarea value={reason} maxLength={200} onChange={(e) => setReason(e.target.value)} rows={3} /></Field></div>
    </Modal>
  );
}

export default function Memberships() {
  const [sp] = useSearchParams();
  const [status, setStatus] = useState('');
  const [plan, setPlan] = useState('');
  const client = sp.get('client') || '';
  const plans = useFetch('/api/plans/');
  const list = useList('/api/memberships/', { filters: { status, plan, client } });
  const [extend, setExtend] = useState(null);
  const [cancel, setCancel] = useState(null);
  const [manual, setManual] = useState(false);
  return (
    <>
      <PageHeader title="Memberships" subtitle="Who has access, until when. Extensions and cancellations are recorded in the audit log."
        actions={<Button icon={Plus} onClick={() => setManual(true)}>Record counter payment</Button>} />
      {client && <Note tone="blue" title="Filtered to one member">Showing memberships for member #{client}. <Link className="font-semibold underline" to="/admin/memberships">Show everyone</Link></Note>}
      <div className={client ? 'mt-4' : ''}>
        <Card padded={false} title={`${list.count} membership${list.count === 1 ? '' : 's'}`} actions={
          <div className="flex flex-wrap gap-2">
            <Select className="w-auto min-w-[9rem]" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="Any status" options={['active', 'expired', 'cancelled'].map((s) => ({ value: s, label: s[0].toUpperCase() + s.slice(1) }))} />
            <Select className="w-auto min-w-[9rem]" aria-label="Plan" value={plan} onChange={(e) => setPlan(e.target.value)} placeholder="Any plan" options={(plans.data || []).map((p) => ({ value: String(p.id), label: p.name }))} />
          </div>}>
          {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
            <Table rows={list.rows} loading={list.loading} empty={<EmptyState title="No memberships match" />} columns={[
              { key: 'client_name', header: 'Member', render: (r) => <><span className="font-medium text-ink-100">{r.client_name}</span><span className="block text-xs text-ink-500">Receipt {r.receipt_no || '-'}</span></> },
              { key: 'plan_name', header: 'Plan' },
              { key: 'period', header: 'Period', render: (r) => `${fdate(r.start_date)} to ${fdate(r.end_date)}` },
              { key: 'status', header: 'Status', render: (r) => <><Badge tone={STATE[r.status]} dot>{r.status}</Badge>{r.status === 'active' && <span className="block text-xs text-ink-500">{r.days_left} days left</span>}{r.cancelled_reason && <span className="block text-xs text-ink-500">{r.cancelled_reason}</span>}</> },
              { key: 'a', header: '', className: 'text-right', render: (r) => (
                <div className="flex justify-end gap-1.5">
                  <Button size="sm" variant="secondary" icon={CalendarPlus} disabled={r.status === 'cancelled'} onClick={() => setExtend(r)}>Extend</Button>
                  {r.status === 'active' && <Button size="sm" variant="ghost" icon={XCircle} className="text-bad-400 hover:text-bad-400" onClick={() => setCancel(r)}>Cancel</Button>}
                </div>) },
            ]} />
            <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
          </>}
        </Card>
      </div>
      <FormModal open={Boolean(extend)} onClose={() => setExtend(null)} title={`Extend ${extend?.client_name || ''}`} intro="Adds free days to the end date, for example as goodwill after a machine was out of use."
        fields={[{ name: 'days', label: 'Days to add', type: 'number', min: 1, max: 365, required: true }]} initial={{ days: 7 }}
        onSubmit={async (v) => { await post(`/api/memberships/${extend.id}/extend/`, v); list.reload(); }} submitLabel="Extend" />
      <ReasonModal row={cancel} onClose={() => setCancel(null)} onDone={list.reload} />
      <ManualPayment open={manual} onClose={() => setManual(false)} onDone={list.reload} />
    </>
  );
}

/** Counter payment recorded by the front desk. The server prices it from the plan; nothing is typed in by hand. */
export function ManualPayment({ open, onClose, onDone }) {
  const plans = useFetch('/api/plans/', { enabled: open });
  const clients = useFetch('/api/clients/', { params: { page_size: 100 }, enabled: open });
  const crows = Array.isArray(clients.data) ? clients.data : clients.data?.results || [];
  return (
    <FormModal open={open} onClose={onClose} title="Record counter payment" intro="For members who pay cash, card or UPI at the desk. The price comes from the plan, and the membership starts as soon as it is saved."
      fields={[
        { name: 'client', label: 'Member', type: 'select', required: true, options: crows.map((c) => ({ value: String(c.id), label: `${c.full_name} (${c.email})` })) },
        { name: 'plan', label: 'Plan', type: 'select', required: true, span: 1, options: (plans.data || []).filter((p) => p.is_active).map((p) => ({ value: String(p.id), label: `${p.name} - ${p.duration_days} days` })) },
        { name: 'method', label: 'Paid by', type: 'select', required: true, span: 1, options: [{ value: 'cash', label: 'Cash' }, { value: 'card', label: 'Card' }, { value: 'upi', label: 'UPI' }] },
      ]} initial={{ method: 'cash' }}
      onSubmit={async (v) => { await post('/api/payments/manual/', { client: Number(v.client), plan: Number(v.plan), method: v.method }); onDone?.(); }} submitLabel="Record payment" />
  );
}
