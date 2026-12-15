import { useEffect, useState } from 'react';
import { Button, Field, Input, Modal, Select, Textarea, Toggle } from './ui.jsx';
import { api, errMsg, fieldErrors } from '../api/client.js';
import { useToast } from './Toast.jsx';

/**
 * Field config: { name, label, type, options, required, hint, placeholder, min, max, step, span, show(values), parse(value), format(value) }
 * type: text | email | password | number | date | datetime-local | time | textarea | select | checkbox | tags | checkboxes | file
 * options for select/checkboxes: ['a','b'] or [{ value, label }]
 */
export function FormFields({ fields, values, onChange, errors = {} }) {
  const set = (name, v) => onChange({ ...values, [name]: v });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {fields.filter((f) => !f.show || f.show(values)).map((f) => {
        const err = errors[f.name];
        const span = f.span === 1 ? '' : 'sm:col-span-2';
        const v = values[f.name];
        if (f.type === 'checkbox') return <div key={f.name} className={span}><Toggle checked={Boolean(v)} onChange={(x) => set(f.name, x)} label={f.label} hint={f.hint} /></div>;
        if (f.type === 'checkboxes') {
          const opts = f.options.map((o) => (typeof o === 'object' ? o : { value: o, label: o }));
          const cur = Array.isArray(v) ? v : [];
          return (
            <Field key={f.name} label={f.label} hint={f.hint} error={err} className="sm:col-span-2">
              <div className="flex flex-wrap gap-2">
                {opts.map((o) => (
                  <label key={o.value} className={`cursor-pointer rounded-full border px-3 py-1.5 text-xs font-medium transition ${cur.includes(o.value) ? 'border-brand-500 bg-brand-500/20 text-ink-100' : 'border-navy-500 text-ink-300 hover:border-brand-400'}`}>
                    <input type="checkbox" className="sr-only" checked={cur.includes(o.value)} onChange={() => set(f.name, cur.includes(o.value) ? cur.filter((x) => x !== o.value) : [...cur, o.value])} />{o.label}
                  </label>
                ))}
              </div>
            </Field>
          );
        }
        return (
          <Field key={f.name} label={f.label} hint={f.hint} error={err} required={f.required} className={span}>
            {(id) => {
              if (f.type === 'select') return <Select id={id} value={v ?? ''} onChange={(e) => set(f.name, e.target.value)} options={f.options} placeholder={f.placeholder ?? (f.required ? 'Choose...' : 'None')} />;
              if (f.type === 'textarea') return <Textarea id={id} value={v ?? ''} rows={f.rows || 3} placeholder={f.placeholder} onChange={(e) => set(f.name, e.target.value)} />;
              if (f.type === 'tags') return <Input id={id} value={Array.isArray(v) ? v.join(', ') : v ?? ''} placeholder={f.placeholder || 'Separate with commas'} onChange={(e) => set(f.name, e.target.value.split(',').map((s) => s.trimStart()))} onBlur={() => set(f.name, (Array.isArray(v) ? v : []).map((s) => s.trim()).filter(Boolean))} />;
              if (f.type === 'file') return <Input id={id} type="file" accept={f.accept} onChange={(e) => set(f.name, e.target.files?.[0] || null)} />;
              return <Input id={id} type={f.type || 'text'} value={v ?? ''} min={f.min} max={f.max} step={f.step} maxLength={f.maxLength} placeholder={f.placeholder} autoComplete={f.autoComplete} onChange={(e) => set(f.name, e.target.value)} />;
            }}
          </Field>
        );
      })}
    </div>
  );
}

/** Values to send: drops empty optional strings, converts numbers, keeps arrays and booleans. */
export function cleanValues(fields, values) {
  const out = {};
  fields.forEach((f) => {
    if (f.show && !f.show(values)) return;
    let v = values[f.name];
    if (f.type === 'tags') v = (Array.isArray(v) ? v : String(v || '').split(',')).map((s) => s.trim()).filter(Boolean);
    if (f.type === 'number') v = v === '' || v === null || v === undefined ? null : Number(v);
    if (f.type !== 'checkbox' && f.type !== 'tags' && f.type !== 'checkboxes' && v === '') v = f.keepEmpty ? '' : null;
    if (f.parse) v = f.parse(v);
    if (v === null && !f.sendNull) return;
    if (v === undefined) return;
    out[f.name] = v;
  });
  return out;
}

export function initialValues(fields, initial = {}) {
  const out = {};
  fields.forEach((f) => {
    const raw = initial[f.name];
    out[f.name] = f.format ? f.format(raw, initial) : raw ?? (f.type === 'checkbox' ? false : f.type === 'tags' || f.type === 'checkboxes' ? [] : f.default ?? '');
  });
  return out;
}

/** A modal form. onSubmit(values) must return a promise; field errors from a 400 appear under the fields. */
export function FormModal({ open, onClose, title, fields, initial, onSubmit, submitLabel = 'Save', size = 'md', intro, multipart }) {
  const toast = useToast();
  const [values, setValues] = useState({});
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) { setValues(initialValues(fields, initial)); setErrors({}); } }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  const submit = async (e) => {
    e?.preventDefault();
    const missing = fields.filter((f) => f.required && (!f.show || f.show(values)) && (values[f.name] === '' || values[f.name] === null || values[f.name] === undefined || (Array.isArray(values[f.name]) && !values[f.name].length)));
    if (missing.length) { setErrors(Object.fromEntries(missing.map((f) => [f.name, 'This field is required.']))); return; }
    setBusy(true); setErrors({});
    try {
      const body = cleanValues(fields, values);
      await onSubmit(multipart ? toFormData(body) : body);
      onClose();
    } catch (err) {
      const fe = fieldErrors(err);
      if (Object.keys(fe).length) setErrors(fe);
      toast.error(errMsg(err));
    } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title={title} size={size}
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button onClick={submit} loading={busy}>{submitLabel}</Button></>}>
      <form onSubmit={submit} noValidate>
        {intro && <p className="mb-4 text-sm text-ink-400">{intro}</p>}
        <FormFields fields={fields} values={values} onChange={setValues} errors={errors} />
        <button type="submit" className="hidden" />
      </form>
    </Modal>
  );
}

export function toFormData(obj) {
  const fd = new FormData();
  Object.entries(obj).forEach(([k, v]) => {
    if (v === null || v === undefined) return;
    if (Array.isArray(v)) v.forEach((x) => fd.append(k, x)); else fd.append(k, v);
  });
  return fd;
}

export const post = (url, body, cfg) => api.post(url, body, cfg).then((r) => r.data);
export const patch = (url, body) => api.patch(url, body).then((r) => r.data);
export const del = (url) => api.delete(url).then((r) => r.data);
