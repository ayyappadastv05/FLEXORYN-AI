import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Plus, Receipt, Undo2 } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, ErrorBox, Field, KeyValue, Modal, Note, PageHeader, Pagination, Select, Table, Textarea } from '../../../components/ui.jsx';
import { post } from '../../../components/forms.jsx';
import { PAYMENT_STATUS } from '../../../lib/status.js';
import { fdate, fdatetime, inr, inr2, titleCase } from '../../../lib/format.js';
import { ManualPayment } from './Memberships.jsx';

const GATEWAY = { mock: 'Test gateway', razorpay: 'Razorpay', manual: 'Counter' };

function Detail({ id, onClose, onChanged }) {
  const q = useFetch(`/api/payments/${id}/`);
  const [receipt, setReceipt] = useState(null);
  const [refunding, setRefunding] = useState(false);
  const [reason, setReason] = useState('');
  const [run, busy] = useAction();
  const openReceipt = () => run(() => api.get(`/api/payments/${id}/receipt/`).then((r) => setReceipt(r.data)));
  const refund = () => run(() => post(`/api/payments/${id}/refund/`, { reason: reason.trim() }), { success: 'Payment refunded', onDone: () => { setRefunding(false); setReason(''); q.reload(); onChanged(); } });
  return (
    <Modal open onClose={onClose} size="lg" title="Payment details" footer={<Button variant="ghost" onClick={onClose}>Close</Button>}>
      <Async q={q}>{(p) => (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={PAYMENT_STATUS[p.status]} dot>{titleCase(p.status)}</Badge><Badge tone="gray">{GATEWAY[p.gateway] || p.gateway}</Badge>
            {p.gateway === 'mock' && <span className="text-xs text-ink-500">Test mode: no real money moved.</span>}
          </div>
          <KeyValue items={[
            ['Receipt', p.receipt_no || '-'], ['Member', p.client_name], ['Plan', p.plan_name], ['Offer code', p.offer_code || 'None'],
            ['List price', inr2(p.original_amount)], ['Discount', inr2(p.discount_amount)], ['Charged', inr2(p.amount)], ['Paid at', fdatetime(p.paid_at)],
            ['Gateway order', <span className="font-mono text-xs">{p.gateway_order_id || '-'}</span>], ['Gateway payment', <span className="font-mono text-xs">{p.gateway_payment_id || '-'}</span>],
            p.refunded_at && ['Refunded at', fdatetime(p.refunded_at)], p.failure_reason && ['Failure', p.failure_reason], p.method_note && ['Note', p.method_note],
          ]} />
          <div>
            <h3 className="mb-2 text-sm font-semibold text-ink-100">Event trail</h3>
            <ol className="space-y-1.5 border-l border-navy-500 pl-4 text-sm">
              {(p.events || []).map((e, i) => <li key={i} className="text-ink-300"><span className="font-medium text-ink-100">{titleCase(e.event)}</span> <span className="text-ink-500">- {fdatetime(e.at)}{e.source ? `, ${e.source}` : ''}{e.reason ? `, ${e.reason}` : ''}</span></li>)}
            </ol>
          </div>
          <div className="flex flex-wrap gap-2">
            {['paid', 'refunded'].includes(p.status) && <Button variant="secondary" icon={Receipt} onClick={openReceipt} loading={busy}>View receipt</Button>}
            {p.status === 'paid' && <Button variant="danger" icon={Undo2} onClick={() => setRefunding(true)}>Refund</Button>}
          </div>
          {refunding && (
            <div className="rounded-xl border border-bad-500/40 bg-bad-500/10 p-4">
              <p className="mb-3 text-sm text-ink-200">Refunding ends the membership this payment bought. The reason is recorded in the audit log.</p>
              <Field label="Reason" required><Textarea rows={2} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
              <div className="mt-3 flex gap-2"><Button variant="danger" disabled={!reason.trim()} loading={busy} onClick={refund}>Confirm refund of {inr2(p.amount)}</Button><Button variant="ghost" onClick={() => setRefunding(false)}>Cancel</Button></div>
            </div>
          )}
          {receipt && (
            <div className="rounded-xl border border-navy-500 bg-navy-900 p-4 text-sm" data-testid="receipt">
              <p className="h-display text-base font-semibold text-ink-100">{receipt.gym}</p>
              <p className="text-xs text-ink-400">Receipt {receipt.receipt_no}</p>
              <div className="mt-3"><KeyValue items={[['Member', `${receipt.client} (${receipt.email})`], ['Plan', receipt.plan], ['Period', receipt.period || '-'], ['Paid via', receipt.gateway], ['List price', inr2(receipt.original_amount)], ['Discount', inr2(receipt.discount)], ['Amount paid', inr2(receipt.amount_paid)], ['Date', fdatetime(receipt.paid_at)]]} /></div>
            </div>
          )}
        </div>
      )}</Async>
    </Modal>
  );
}

export default function Payments() {
  const [sp] = useSearchParams();
  const [status, setStatus] = useState('');
  const [gateway, setGateway] = useState('');
  const client = sp.get('client') || '';
  const list = useList('/api/payments/', { filters: { status, gateway, client } });
  const [open, setOpen] = useState(null);
  const [manual, setManual] = useState(false);
  const stats = useFetch('/api/analytics/admin/');
  return (
    <>
      <PageHeader title="Payments" subtitle="Every payment is created and confirmed by the server. The browser never marks a payment as paid."
        actions={<Button icon={Plus} onClick={() => setManual(true)}>Record counter payment</Button>} />
      {stats.data && <p className="mb-4 text-sm text-ink-300">Revenue this month <span className="font-semibold text-ink-100">{inr(stats.data.revenue_this_month)}</span> - refunded in the last 30 days <span className="font-semibold text-ink-100">{inr(stats.data.refunds_30d)}</span></p>}
      {client && <div className="mb-4"><Note tone="blue" title="Filtered to one member">Showing payments for member #{client}. <Link className="font-semibold underline" to="/admin/payments">Show everyone</Link></Note></div>}
      <Card padded={false} title={`${list.count} payment${list.count === 1 ? '' : 's'}`} actions={
        <div className="flex flex-wrap gap-2">
          <Select className="w-auto min-w-[9rem]" aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)} placeholder="Any status" options={Object.keys(PAYMENT_STATUS).map((s) => ({ value: s, label: titleCase(s) }))} />
          <Select className="w-auto min-w-[9rem]" aria-label="Gateway" value={gateway} onChange={(e) => setGateway(e.target.value)} placeholder="Any gateway" options={Object.entries(GATEWAY).map(([value, label]) => ({ value, label }))} />
        </div>}>
        {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
          <Table rows={list.rows} loading={list.loading} onRowClick={(r) => setOpen(r.id)} empty={<EmptyState icon={Receipt} title="No payments match" />} columns={[
            { key: 'receipt_no', header: 'Receipt', render: (r) => <span className="font-mono text-xs text-ink-300">{r.receipt_no || `#${r.id}`}</span> },
            { key: 'client_name', header: 'Member', render: (r) => <span className="font-medium text-ink-100">{r.client_name}</span> },
            { key: 'plan_name', header: 'Plan', render: (r) => <>{r.plan_name}{r.offer_code && <Badge tone="blue" className="ml-2">{r.offer_code}</Badge>}</> },
            { key: 'amount', header: 'Amount', render: (r) => <span className="font-semibold text-ink-100">{inr2(r.amount)}</span> },
            { key: 'status', header: 'Status', render: (r) => <Badge tone={PAYMENT_STATUS[r.status]} dot>{titleCase(r.status)}</Badge> },
            { key: 'gateway', header: 'Via', render: (r) => GATEWAY[r.gateway] || r.gateway },
            { key: 'paid_at', header: 'Date', render: (r) => fdate(r.paid_at || r.created_at) },
          ]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </>}
      </Card>
      {open && <Detail id={open} onClose={() => setOpen(null)} onChanged={list.reload} />}
      <ManualPayment open={manual} onClose={() => setManual(false)} onDone={list.reload} />
    </>
  );
}
