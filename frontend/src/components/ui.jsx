import { forwardRef, useEffect, useId, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { AlertCircle, ArrowRight, ChevronLeft, ChevronRight, Inbox, Loader2, X } from 'lucide-react';
import { errMsg } from '../api/client.js';
import { EQUIPMENT_STATUS } from '../lib/status.js';

const cx = (...a) => a.filter(Boolean).join(' ');
export { cx };

// ------------------------------------------------------------------ buttons and text
const BTN = {
  primary: 'bg-brand-500 text-black hover:bg-brand-400 hover:shadow-glow',
  secondary: 'border border-navy-500 bg-navy-700/70 text-ink-100 hover:border-brand-500/60 hover:bg-navy-600',
  ghost: 'text-ink-300 hover:bg-navy-700/70 hover:text-ink-100',
  danger: 'bg-bad-600 text-white hover:bg-bad-500',
  success: 'bg-ok-600 text-white hover:bg-ok-500',
  warn: 'bg-warn-500 text-black hover:bg-warn-400',
};
export function Button({ variant = 'primary', size = 'md', loading, icon: Icon, arrow, children, className, as: As = 'button', ...rest }) {
  const sz = size === 'sm' ? 'px-3 py-1.5 text-xs' : size === 'lg' ? 'px-6 py-3 text-base' : '';
  return (
    <As className={cx('btn', BTN[variant], sz, className)} disabled={loading || rest.disabled} {...(As === 'button' ? { type: rest.type || 'button' } : {})} {...rest}>
      {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : Icon ? <Icon className="h-4 w-4" /> : null}
      {children}
      {arrow && <span className="arrow-dot"><ArrowRight className="h-4 w-4" /></span>}
    </As>
  );
}

const TONES = {
  green: 'bg-ok-500/15 text-ok-400 ring-ok-500/30', orange: 'bg-warn-500/15 text-warn-400 ring-warn-500/30', red: 'bg-bad-500/15 text-bad-400 ring-bad-500/30',
  blue: 'bg-brand-500/15 text-lime-300 ring-brand-500/30', gray: 'bg-ink-500/15 text-ink-300 ring-ink-500/25', purple: 'bg-violet-500/15 text-plum-300 ring-violet-500/30',
};
export function Badge({ tone = 'gray', children, className, dot }) {
  return (
    <span className={cx('inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset', TONES[tone] || TONES.gray, className)}>
      {dot && <span className={cx('h-1.5 w-1.5 rounded-full bg-current')} />}
      {children}
    </span>
  );
}
export function StatusBadge({ status, label }) {
  const s = EQUIPMENT_STATUS[status] || { label: status, tone: 'gray' };
  return <Badge tone={s.tone} dot>{label || s.label}</Badge>;
}

// ------------------------------------------------------------------ containers
export function Card({ title, subtitle, actions, children, className, bodyClassName, padded = true }) {
  return (
    <section className={cx('card', className)}>
      {(title || actions) && (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-navy-600/50 px-5 py-4">
          <div className="min-w-0">
            {title && <h2 className="h-display text-base font-semibold text-ink-100">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-ink-400">{subtitle}</p>}
          </div>
          {actions && <div className="flex min-w-0 flex-1 flex-wrap items-center justify-end gap-2">{actions}</div>}
        </header>
      )}
      <div className={cx(padded && 'p-5', bodyClassName)}>{children}</div>
    </section>
  );
}

export function PageHeader({ title, subtitle, actions, back }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {back && <Link to={back} className="mb-2 inline-flex items-center gap-1 text-xs font-medium text-lime-300 hover:text-ink-100"><ChevronLeft className="h-3.5 w-3.5" />Back</Link>}
        <h1 className="h-display text-2xl font-bold text-ink-100 sm:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-sm text-ink-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({ label, value, hint, icon: Icon, tone = 'blue', to, trend }) {
  const ring = { blue: 'text-lime-300 bg-brand-500/15', green: 'text-ok-400 bg-ok-500/15', orange: 'text-warn-400 bg-warn-500/15', red: 'text-bad-400 bg-bad-500/15', gray: 'text-ink-300 bg-ink-500/15' }[tone];
  const body = (
    <div className={cx('card h-full p-5 transition', to && 'hover:border-brand-500/60 hover:shadow-glow')}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-ink-400">{label}</p>
        {Icon && <span className={cx('rounded-xl p-2', ring)}><Icon className="h-4 w-4" /></span>}
      </div>
      <p className="h-display mt-3 text-3xl font-bold text-ink-100">{value ?? '-'}</p>
      {(hint || trend) && <p className="mt-1 text-xs text-ink-400">{hint}{trend}</p>}
    </div>
  );
  return to ? <Link to={to} className="block h-full">{body}</Link> : body;
}

export function Progress({ value = 0, tone = 'blue', className }) {
  const bar = { blue: 'bg-brand-500', green: 'bg-ok-500', orange: 'bg-warn-500', red: 'bg-bad-500' }[tone];
  return (
    <div className={cx('h-2 w-full overflow-hidden rounded-full bg-navy-700', className)} role="progressbar" aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}>
      <div className={cx('h-full rounded-full transition-all', bar)} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  );
}

// ------------------------------------------------------------------ states
export function Spinner({ className }) { return <Loader2 className={cx('h-5 w-5 animate-spin text-lime-400', className)} aria-label="Loading" />; }
export function PageLoader({ text = 'Loading...' }) {
  return <div className="flex min-h-[40vh] items-center justify-center gap-3 text-sm text-ink-400"><Spinner />{text}</div>;
}
export function ErrorBox({ error, onRetry }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-bad-500/40 bg-bad-500/10 p-4 text-sm text-ink-200" role="alert">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-bad-400" />
      <div className="flex-1"><p>{typeof error === 'string' ? error : errMsg(error)}</p>{onRetry && <button onClick={onRetry} className="mt-2 text-xs font-semibold text-lime-300 hover:text-ink-100">Try again</button>}</div>
    </div>
  );
}
export function EmptyState({ icon: Icon = Inbox, title, text, action }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-10 text-center">
      <span className="mb-3 rounded-2xl bg-navy-700/70 p-3 text-ink-400"><Icon className="h-6 w-6" /></span>
      <p className="font-semibold text-ink-100">{title}</p>
      {text && <p className="mt-1 max-w-sm text-sm text-ink-400">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
/** Shows a spinner, an error with retry, an empty state, or the children, in that order. */
export function Async({ q, empty, isEmpty, children }) {
  if (q.loading && !q.data) return <PageLoader />;
  if (q.error) return <ErrorBox error={q.error} onRetry={q.reload} />;
  if (q.data === null || q.data === undefined) return null;
  if (isEmpty ? isEmpty(q.data) : false) return empty;
  return children(q.data);
}
export function Note({ tone = 'blue', title, children, icon: Icon }) {
  const box = { blue: 'border-brand-500/40 bg-brand-500/10', orange: 'border-warn-500/40 bg-warn-500/10', red: 'border-bad-500/40 bg-bad-500/10', green: 'border-ok-500/40 bg-ok-500/10' }[tone];
  return (
    <div className={cx('flex gap-3 rounded-xl border p-4 text-sm text-ink-200', box)}>
      {Icon && <Icon className="mt-0.5 h-4 w-4 shrink-0" />}
      <div>{title && <p className="font-semibold text-ink-100">{title}</p>}<div className={title ? 'mt-0.5 text-ink-300' : ''}>{children}</div></div>
    </div>
  );
}

// ------------------------------------------------------------------ form controls
export function Field({ label, hint, error, required, children, className }) {
  const id = useId();
  return (
    <div className={className}>
      {label && <label htmlFor={id} className="label">{label}{required && <span className="text-bad-400"> *</span>}</label>}
      {typeof children === 'function' ? children(id) : children}
      {hint && !error && <p className="mt-1 text-xs text-ink-500">{hint}</p>}
      {error && <p className="mt-1 text-xs text-bad-400" role="alert">{Array.isArray(error) ? error[0] : String(error)}</p>}
    </div>
  );
}
export const Input = forwardRef(function Input({ className, ...p }, ref) { return <input ref={ref} className={cx('input', className)} {...p} />; });
export const Textarea = forwardRef(function Textarea({ className, rows = 3, ...p }, ref) { return <textarea ref={ref} rows={rows} className={cx('input resize-y', className)} {...p} />; });
export const Select = forwardRef(function Select({ className, options = [], placeholder, children, ...p }, ref) {
  return (
    <select ref={ref} className={cx('input appearance-none bg-no-repeat pr-9', className)} style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%238a9bc4' stroke-width='2'%3E%3Cpath d='m4 6 4 4 4-4'/%3E%3C/svg%3E\")", backgroundPosition: 'right 12px center' }} {...p}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) => (typeof o === 'object' ? <option key={o.value} value={o.value}>{o.label}</option> : <option key={o} value={o}>{o}</option>))}
      {children}
    </select>
  );
});
export function Toggle({ checked, onChange, label, hint }) {
  return (
    <label className="flex cursor-pointer items-start gap-3">
      <button type="button" role="switch" aria-checked={checked} onClick={() => onChange(!checked)} className={cx('relative mt-0.5 h-6 w-11 shrink-0 rounded-full transition', checked ? 'bg-brand-500' : 'bg-navy-500')}>
        <span className={cx('absolute top-0.5 h-5 w-5 rounded-full bg-white transition', checked ? 'left-[22px]' : 'left-0.5')} />
      </button>
      <span className="text-sm text-ink-200">{label}{hint && <span className="block text-xs text-ink-500">{hint}</span>}</span>
    </label>
  );
}
export function SearchBox({ value, onChange, placeholder = 'Search...', className }) {
  return <Input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className={cx('max-w-xs', className)} aria-label={placeholder} />;
}

// ------------------------------------------------------------------ modal, tabs, table
export function Modal({ open, onClose, title, children, footer, size = 'md' }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => e.key === 'Escape' && onClose?.();
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow; document.body.style.overflow = 'hidden';
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prev; };
  }, [open, onClose]);
  if (!open) return null;
  const w = { sm: 'max-w-md', md: 'max-w-xl', lg: 'max-w-3xl', xl: 'max-w-5xl' }[size];
  // Rendered into <body> so it is always sized to the screen, never to a transformed/animated page container.
  return createPortal(
    <div className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-6" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-navy-950/80 backdrop-blur-sm" onClick={onClose} />
      <div className={cx('relative flex max-h-[92dvh] w-full animate-fadeIn flex-col rounded-t-2xl border border-navy-500/70 bg-navy-800 shadow-2xl sm:rounded-2xl', w)}>
        <header className="flex shrink-0 items-center justify-between gap-4 border-b border-navy-600/60 px-5 py-4">
          <h2 className="h-display text-lg font-semibold text-ink-100">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="rounded-lg p-1.5 text-ink-400 hover:bg-navy-700 hover:text-ink-100"><X className="h-5 w-5" /></button>
        </header>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-5">{children}</div>
        {footer && <footer className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-navy-600/60 px-5 py-4">{footer}</footer>}
      </div>
    </div>,
    document.body,
  );
}

/** Promise-style confirmation: const [confirm, dialog] = useConfirm(); if (await confirm({title, text})) ... and render {dialog}. */
export function useConfirm() {
  const [state, setState] = useState(null);
  const confirm = (opts) => new Promise((resolve) => setState({ ...opts, resolve }));
  const close = (v) => { state?.resolve(v); setState(null); };
  const dialog = (
    <Modal open={Boolean(state)} onClose={() => close(false)} title={state?.title || 'Are you sure?'} size="sm"
      footer={<><Button variant="ghost" onClick={() => close(false)}>Cancel</Button><Button variant={state?.danger ? 'danger' : 'primary'} onClick={() => close(true)}>{state?.confirmLabel || 'Confirm'}</Button></>}>
      <p className="text-sm text-ink-300">{state?.text}</p>
    </Modal>
  );
  return [confirm, dialog];
}

export function Tabs({ tabs, value, onChange, className }) {
  return (
    <div className={cx('flex gap-1 overflow-x-auto rounded-xl border border-navy-600/60 bg-navy-850 p-1', className)} role="tablist">
      {tabs.map((t) => (
        <button key={t.key} role="tab" aria-selected={value === t.key} onClick={() => onChange(t.key)}
          className={cx('flex items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition', value === t.key ? 'bg-brand-500 text-black shadow-glow' : 'text-ink-300 hover:bg-navy-700 hover:text-ink-100')}>
          {t.icon && <t.icon className="h-4 w-4" />}{t.label}
          {t.count !== undefined && t.count !== null && <span className={cx('rounded-full px-1.5 text-[11px]', value === t.key ? 'bg-white/20' : 'bg-navy-600')}>{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function Table({ columns, rows, onRowClick, empty, loading, rowKey = 'id', dense }) {
  if (loading && !rows.length) return <PageLoader />;
  if (!rows.length) return empty || <EmptyState title="Nothing here yet" />;
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] text-left text-sm">
        <thead>
          <tr className="border-b border-navy-600/60 text-xs uppercase tracking-wide text-ink-400">
            {columns.map((c) => <th key={c.key} className={cx('px-4 py-3 font-semibold', c.className)}>{c.header}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-navy-600/40">
          {rows.map((r, i) => (
            <tr key={r[rowKey] ?? i} onClick={onRowClick ? () => onRowClick(r) : undefined} className={cx('transition', onRowClick && 'cursor-pointer hover:bg-navy-700/50')}>
              {columns.map((c) => <td key={c.key} className={cx(dense ? 'px-4 py-2' : 'px-4 py-3.5', 'align-middle text-ink-200', c.className)}>{c.render ? c.render(r) : r[c.key] ?? '-'}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pagination({ page, count, pageSize, onPage }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return null;
  return (
    <div className="flex items-center justify-between gap-3 border-t border-navy-600/50 px-4 py-3 text-xs text-ink-400">
      <span>{count} records. Page {page} of {pages}</span>
      <div className="flex gap-1">
        <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page"><ChevronLeft className="h-4 w-4" /></Button>
        <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page"><ChevronRight className="h-4 w-4" /></Button>
      </div>
    </div>
  );
}

export function KeyValue({ items, cols = 2 }) {
  return (
    <dl className={cx('grid gap-x-6 gap-y-3 text-sm', cols === 3 ? 'sm:grid-cols-3' : 'sm:grid-cols-2')}>
      {items.filter((i) => i).map(([k, v]) => (<div key={k}><dt className="text-xs uppercase tracking-wide text-ink-500">{k}</dt><dd className="mt-0.5 break-words text-ink-100">{v ?? '-'}</dd></div>))}
    </dl>
  );
}
