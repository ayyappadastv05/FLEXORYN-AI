import { useState } from 'react';
import { CheckCircle2, CreditCard, FileText, Star, Tag } from 'lucide-react';
import { api, errMsg } from '../../../api/client.js';
import { useAction, useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Field, Input, KeyValue, Modal, Note, PageHeader, Pagination, Spinner, Table, useConfirm } from '../../../components/ui.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { MEMBERSHIP_STATE, PAYMENT_STATUS } from '../../../lib/status.js';
import { fdate, fdatetime, inr, inr2 } from '../../../lib/format.js';

let razorpayLoading;
const loadRazorpay = () => {
  if (window.Razorpay) return Promise.resolve();
  razorpayLoading ||= new Promise((resolve, reject) => { const s = document.createElement('script'); s.src = 'https://checkout.razorpay.com/v1/checkout.js'; s.onload = resolve; s.onerror = () => reject(new Error('Could not load the payment window. Check your connection.')); document.body.appendChild(s); });
  return razorpayLoading;
};

/** The browser never decides a payment worked. It collects a result from the gateway and the server verifies it. */
function BuyModal({ plan, open, onClose, onPaid }) {
  const toast = useToast();
  const [code, setCode] = useState('');
  const [quote, setQuote] = useState(null);
  const [applied, setApplied] = useState('');
  const [qErr, setQErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState('');
  const [mockOrder, setMockOrder] = useState(null);
  const offers = useFetch('/api/offers/active/', { enabled: open });

  const getQuote = async (c = code) => {
    setQErr(''); setBusy(true);
    try { setQuote((await api.post('/api/payments/quote/', { plan: plan.id, ...(c ? { coupon_code: c } : {}) })).data); setApplied(c); } catch (e) { setQuote(null); setApplied(''); setQErr(errMsg(e)); } finally { setBusy(false); }
  };
  const verify = async (r) => {
    setPhase('Confirming with the server...');
    const res = await api.post('/api/payments/verify/', { order_id: r.order_id, payment_id: r.payment_id, signature: r.signature });
    toast.success(`Payment confirmed. Your receipt ${res.data.receipt_no || ''} is on its way to your email.`); onPaid(); onClose();
  };
  const pay = async () => {
    setBusy(true); setPhase('Creating your order...');
    try {
      const o = (await api.post('/api/payments/create-order/', { plan: plan.id, ...(applied ? { coupon_code: applied } : {}) })).data;
      if (o.gateway.mode === 'mock') {
        setMockOrder(o);
        setPhase('');
      } else {
        await loadRazorpay();
        await new Promise((resolve, reject) => {
          const rz = new window.Razorpay({
            key: o.gateway.key_id, amount: o.amount_paise, currency: o.currency, order_id: o.order_id, name: 'Flexoryn AI', description: o.plan_name, prefill: o.prefill, theme: { color: '#c3f400' },
            handler: (r) => verify({ order_id: r.razorpay_order_id, payment_id: r.razorpay_payment_id, signature: r.razorpay_signature }).then(resolve, reject),
            modal: { ondismiss: () => { api.post('/api/payments/report-failure/', { order_id: o.order_id, reason: 'Window closed' }).catch(() => {}); reject(new Error('Payment was cancelled. You were not charged.')); } },
          });
          rz.on('payment.failed', (f) => { api.post('/api/payments/report-failure/', { order_id: o.order_id, reason: f.error?.description || 'Failed' }).catch(() => {}); reject(new Error(f.error?.description || 'The payment failed.')); });
          rz.open();
        });
      }
    } catch (e) { toast.error(errMsg(e, e.message)); } finally { setBusy(false); setPhase(''); }
  };
  const completeDemoPayment = async (outcome) => {
    if (!mockOrder) return;
    setBusy(true);
    setPhase(outcome === 'success' ? 'Processing demo payment...' : 'Cancelling demo payment...');
    try {
      if (outcome === 'failure') {
        await api.post('/api/payments/report-failure/', { order_id: mockOrder.order_id, reason: 'Demo payment cancelled by user' });
        setMockOrder(null);
        toast.info('Demo payment cancelled. No money was charged.');
        return;
      }
      const result = (await api.post('/api/payments/mock-checkout/', { order_id: mockOrder.order_id, outcome: 'success' })).data;
      if (result.outcome !== 'success') throw new Error(result.error || 'Demo payment failed.');
      await verify(result);
      setMockOrder(null);
    } catch (e) {
      toast.error(errMsg(e, e.message));
    } finally {
      setBusy(false);
      setPhase('');
    }
  };
  const total = quote?.amount ?? plan?.price;
  return (
    <Modal open={open} onClose={busy ? () => {} : onClose} title={`Buy ${plan?.name || ''}`} size="md" footer={<><Button variant="ghost" onClick={onClose} disabled={busy}>Cancel</Button><Button icon={CreditCard} loading={busy} onClick={pay} disabled={Boolean(mockOrder)}>Pay {inr2(total)}</Button></>}>
      {plan && (
        <div className="space-y-4">
          <KeyValue items={[['Plan', plan.name], ['Duration', `${plan.duration_days} days`], ['Price', inr2(plan.price)]]} cols={3} />
          <Field label="Coupon code" error={qErr}><div className="flex gap-2"><Input value={code} onChange={(e) => { setCode(e.target.value.toUpperCase()); setApplied(''); setQuote(null); }} placeholder="WELCOME10" /><Button variant="secondary" onClick={() => getQuote()} loading={busy && !phase} disabled={!code}>Apply</Button></div></Field>
          {offers.data?.length > 0 && <div className="flex flex-wrap gap-2">{(Array.isArray(offers.data) ? offers.data : offers.data.results || []).filter((o) => !o.applicable_plans?.length || o.applicable_plans.includes(plan.id)).map((o) => <button key={o.id} onClick={() => { setCode(o.code); getQuote(o.code); }} className="inline-flex items-center gap-1 rounded-full border border-navy-500 px-3 py-1 text-xs text-ink-300 hover:border-brand-400"><Tag className="h-3 w-3" />{o.code} - {o.title}</button>)}</div>}
          {quote && <div className="rounded-xl border border-ok-500/40 bg-ok-500/10 p-3 text-sm"><div className="flex justify-between"><span>Original</span><span>{inr2(quote.original_amount)}</span></div>{quote.discount_amount > 0 && <div className="flex justify-between text-ok-400"><span>Discount ({quote.offer})</span><span>-{inr2(quote.discount_amount)}</span></div>}<div className="mt-1 flex justify-between border-t border-ok-500/30 pt-1 font-semibold text-ink-100"><span>You pay</span><span>{inr2(quote.amount)}</span></div></div>}
          <p className="text-xs text-ink-500">The price is calculated by the server. Your membership starts only after the payment is verified.</p>
          {mockOrder && <div className="space-y-3 rounded-2xl border border-brand-400/40 bg-brand-400/10 p-4" data-testid="demo-payment-panel">
            <div className="flex items-center justify-between gap-2"><p className="font-semibold text-ink-100">Flexoryn Demo Payment</p><span className="rounded-full bg-brand-400/20 px-2 py-1 text-[10px] font-bold uppercase text-brand-300">Test mode</span></div>
            <p className="text-sm text-ink-300">This is a simulated checkout. No real money will be charged.</p>
            <p className="text-lg font-bold text-ink-100">{inr2(mockOrder.amount)} <span className="text-xs font-normal text-ink-400"> · {mockOrder.plan_name}</span></p>
            <div className="flex flex-wrap gap-2"><Button loading={busy} onClick={() => completeDemoPayment('success')}>Complete demo payment</Button><Button variant="secondary" disabled={busy} onClick={() => completeDemoPayment('failure')}>Cancel payment</Button></div>
          </div>}
          {phase && <p className="flex items-center gap-2 text-sm text-lime-300"><Spinner className="h-4 w-4" />{phase}</p>}
        </div>
      )}
    </Modal>
  );
}

function Receipt({ id, onClose }) {
  const q = useFetch(`/api/payments/${id}/receipt/`, { enabled: Boolean(id) });
  const [run, busy] = useAction();
  const r = q.data;
  const download = () => run(async () => {
    const res = await api.get(`/api/payments/${id}/receipt-pdf/`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a'); a.href = url; a.download = `Receipt-${r.receipt_no}.pdf`; a.click(); URL.revokeObjectURL(url);
  });
  const email = () => run(() => api.post(`/api/payments/${id}/email-receipt/`), { success: 'Receipt sent to your email', onDone: () => {} });
  const row = (k, v) => v ? <div className="flex justify-between gap-4 py-1.5 text-sm"><span className="text-neutral-500">{k}</span><span className="text-right font-medium text-neutral-900">{v}</span></div> : null;
  return (
    <Modal open={Boolean(id)} onClose={onClose} title="Receipt" size="md"
      footer={<div className="flex flex-wrap gap-2"><Button variant="secondary" onClick={() => window.print()}>Print</Button><Button variant="secondary" loading={busy} onClick={email} disabled={r?.status !== 'paid'}>Email me a copy</Button><Button loading={busy} onClick={download}>Download PDF</Button></div>}>
      {q.loading && !r ? <Spinner /> : r && (
        <div className="overflow-hidden rounded-2xl bg-white text-neutral-900 shadow-card" data-testid="receipt-paper">
          <div className="flex items-start justify-between gap-3 bg-black px-5 py-4"><div><p className="text-lg font-semibold text-white">{r.gym}</p><p className="text-xs text-neutral-400">Membership receipt</p></div><div className="text-right"><p className="text-xs font-semibold text-brand-400">{r.receipt_no}</p><p className="text-xs text-neutral-400">{r.paid_on}</p></div></div>
          <div className="px-5 py-4">
            <p className="text-xs font-semibold text-neutral-500">Billed to</p>
            <p className="font-semibold">{r.client}</p><p className="mb-3 text-sm text-neutral-500">{r.email}</p>
            <div className="divide-y divide-neutral-200 border-y border-neutral-200">
              {row('Plan', `${r.plan} (${r.plan_days} days)`)}{row('Valid', r.period)}{row('Price', inr2(r.original_amount))}
              {Number(r.discount) > 0 && row(`Discount${r.offer ? ` (${r.offer})` : ''}`, `- ${inr2(r.discount)}`)}
              {row('Paid by', r.gateway + (r.method_note ? ` (${r.method_note})` : ''))}{row('Reference', r.reference)}
            </div>
            <div className="mt-4 flex items-end justify-between rounded-xl bg-black px-4 py-3"><span className="text-xs font-semibold text-neutral-300">Total paid</span><span className="text-2xl font-semibold text-brand-400">{inr2(r.amount_paid)}</span></div>
            <p className={`mt-3 text-xs font-semibold ${r.status === 'refunded' ? 'text-red-700' : 'text-emerald-700'}`}>{r.status === 'refunded' ? 'REFUNDED' : 'PAID IN FULL'}</p>
            <p className="mt-1 text-xs text-neutral-500">A copy of this receipt was emailed to {r.email} when the payment was confirmed.</p>
          </div>
        </div>
      )}
    </Modal>
  );
}

export default function Membership() {
  const mem = useFetch('/api/me/membership/');
  const plans = useFetch('/api/plans/');
  const pays = useList('/api/payments/', { pageSize: 10 });
  const [buy, setBuy] = useState(null);
  const [receipt, setReceipt] = useState(null);
  const reload = () => { mem.reload(); pays.reload(); };
  return (
    <>
      <PageHeader title="Membership" subtitle="Your plan, payments and receipts. Payments are confirmed by the server before your membership starts or renews." />
      <div className="space-y-6">
        <Async q={mem}>{(m) => {
          const [label, tone] = MEMBERSHIP_STATE[m.state] || MEMBERSHIP_STATE.none; const c = m.current;
          return (
            <Card title="Current membership" actions={<Badge tone={tone} dot>{label}</Badge>}>
              {c ? <div className="flex flex-wrap items-end justify-between gap-4"><KeyValue cols={3} items={[['Plan', c.plan_name], ['Starts', fdate(c.start_date)], ['Ends', `${fdate(c.end_date)} (${m.days_left} days left)`]]} />{c.status === 'active' && <p className="max-w-xs text-xs text-ink-500">To cancel or pause, ask the front desk. They can also arrange refunds.</p>}</div>
                : <p className="text-sm text-ink-400">You do not have a membership yet. Pick a plan below to start training.</p>}
              {m.state === 'expiring' && <div className="mt-4"><Note tone="orange">Renewing now adds the new period after your current end date, so you lose no days.</Note></div>}
            </Card>
          );
        }}</Async>
        <section aria-labelledby="plans"><h2 id="plans" className="h-display mb-4 text-lg font-semibold text-ink-100">Plans</h2>
          <Async q={plans} isEmpty={(d) => !d.length} empty={<EmptyState title="No plans available" />}>{(rows) => (
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">{rows.filter((p) => p.is_active).map((p) => (
              <div key={p.id} className={`card flex flex-col p-5 ${p.is_featured ? 'border-brand-500/70 shadow-glow' : ''}`}>
                {p.is_featured && <Badge tone="blue" className="mb-3 self-start"><Star className="mr-1 inline h-3 w-3" />Most popular</Badge>}
                <h3 className="h-display text-lg font-semibold text-ink-100">{p.name}</h3><p className="mt-1 text-sm text-ink-400">{p.description}</p>
                <p className="h-display mt-4 text-3xl font-bold text-ink-100">{inr(p.price)}<span className="text-sm font-normal text-ink-400"> / {p.duration_days} days</span></p>
                <ul className="mt-4 flex-1 space-y-2 text-sm text-ink-300">{p.features.map((f) => <li key={f} className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-ok-400" />{f}</li>)}</ul>
                <Button className="mt-5" onClick={() => setBuy(p)}>{mem.data?.current ? 'Renew with this plan' : 'Choose plan'}</Button>
              </div>))}</div>
          )}</Async>
        </section>
        <Card title="Payment history" padded={false}>
          <Table rows={pays.rows} loading={pays.loading} empty={<EmptyState icon={FileText} title="No payments yet" />} columns={[
            { key: 'created_at', header: 'Date', render: (r) => fdatetime(r.created_at) }, { key: 'plan_name', header: 'Plan' }, { key: 'amount', header: 'Amount', render: (r) => inr2(r.amount) },
            { key: 'status', header: 'Status', render: (r) => <Badge tone={PAYMENT_STATUS[r.status]}>{r.status}</Badge> }, { key: 'receipt_no', header: 'Receipt', render: (r) => (r.status === 'paid' || r.status === 'refunded' ? <button className="text-lime-300 hover:underline" onClick={() => setReceipt(r.id)}>{r.receipt_no}</button> : '-') },
          ]} />
          <Pagination page={pays.page} count={pays.count} pageSize={pays.pageSize} onPage={pays.setPage} />
        </Card>
      </div>
      <BuyModal plan={buy} open={Boolean(buy)} onClose={() => setBuy(null)} onPaid={reload} />
      <Receipt id={receipt} onClose={() => setReceipt(null)} />
    </>
  );
}
