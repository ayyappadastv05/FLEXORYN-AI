import { useState } from 'react';
import { Columns2, Eye, Trash2 } from 'lucide-react';
import { useBlobUrl } from '../hooks/useApi.js';
import { Badge, Button, EmptyState, Modal } from './ui.jsx';
import { fdate } from '../lib/format.js';

/** A photo that needs the bearer token, so it is fetched as a blob. No image URL ever exists that works without signing in. */
export function PhotoImg({ photo, className = '', onClick }) {
  const src = useBlobUrl(photo.image_path);
  if (!src) return <div className={`animate-pulse bg-navy-700 ${className}`} />;
  return <img src={src} alt={`${photo.type_label} photo from ${fdate(photo.captured_on)}`} className={className} onClick={onClick} draggable={false} />;
}

const monthName = (m) => new Date(`${m}-01T00:00:00`).toLocaleDateString('en-IN', { month: 'long', year: 'numeric' });
const dayGap = (a, b) => Math.abs(Math.round((new Date(`${a}T00:00:00`) - new Date(`${b}T00:00:00`)) / 86400000));

function Compare({ pair, onClose }) {
  const [a, b] = [...pair].sort((x, y) => x.captured_on.localeCompare(y.captured_on));
  const dw = a?.context?.weight_kg != null && b?.context?.weight_kg != null ? (Number(b.context.weight_kg) - Number(a.context.weight_kg)).toFixed(1) : null;
  return (
    <Modal open onClose={onClose} title="Compare photos" size="xl">
      <div className="grid gap-4 sm:grid-cols-2">
        {[a, b].map((p, i) => (
          <figure key={p.id} className="space-y-2">
            <PhotoImg photo={p} className="mx-auto max-h-[60vh] w-full rounded-xl object-contain bg-navy-900" />
            <figcaption className="text-center text-sm"><span className="label">{i === 0 ? 'Earlier' : 'Later'}</span><br />{fdate(p.captured_on)} - {p.type_label}{p.context?.weight_kg != null && <span className="text-ink-400"> - {Number(p.context.weight_kg)} kg</span>}</figcaption>
          </figure>
        ))}
      </div>
      <p className="mt-4 text-center text-xs text-ink-400">{dayGap(a.captured_on, b.captured_on)} days apart{dw !== null && `, weight change ${dw > 0 ? '+' : ''}${dw} kg`}. Lighting, pose and time of day change how a photo looks, so use it alongside your measurements.</p>
    </Modal>
  );
}

/** Month-by-month grid. `onDelete` is only passed for the owner. Up to two photos can be picked to compare. */
export default function PhotoGallery({ months, onDelete, empty }) {
  const [view, setView] = useState(null);
  const [picked, setPicked] = useState([]);
  const [comparing, setComparing] = useState(false);
  if (!months?.length) return empty || <EmptyState title="No photos yet" text="Photos you add appear here, grouped by month." />;
  const toggle = (p) => setPicked((s) => (s.some((x) => x.id === p.id) ? s.filter((x) => x.id !== p.id) : [...s.slice(-1), p]));
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-ink-400">Tick two photos to compare them side by side.</p>
        <Button size="sm" variant="secondary" icon={Columns2} disabled={picked.length !== 2} onClick={() => setComparing(true)}>Compare {picked.length}/2</Button>
      </div>
      {months.map((m) => (
        <section key={m.month} aria-label={monthName(m.month)}>
          <h3 className="h-display mb-3 text-sm text-lime-400">{monthName(m.month)}</h3>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {m.photos.map((p) => {
              const on = picked.some((x) => x.id === p.id);
              return (
                <figure key={p.id} className={`overflow-hidden rounded-xl border bg-navy-850 ${on ? 'border-brand-400' : 'border-navy-600/60'}`}>
                  <button type="button" className="block w-full" onClick={() => setView(p)} aria-label={`Open ${p.type_label} photo from ${fdate(p.captured_on)}`}><PhotoImg photo={p} className="aspect-[3/4] w-full object-cover" /></button>
                  <figcaption className="space-y-1 p-2 text-xs">
                    <div className="flex items-center justify-between gap-1"><span className="font-semibold text-ink-100">{fdate(p.captured_on)}</span><Badge tone="gray">{p.type_label}</Badge></div>
                    {p.context?.weight_kg != null && <p className="text-ink-400">{Number(p.context.weight_kg)} kg{p.context.waist_cm != null && ` - waist ${Number(p.context.waist_cm)} cm`}</p>}
                    <div className="flex items-center justify-between pt-1">
                      <label className="flex cursor-pointer items-center gap-1 text-ink-300"><input type="checkbox" className="accent-brand-400" checked={on} onChange={() => toggle(p)} />Compare</label>
                      {onDelete && <button type="button" onClick={() => onDelete(p)} className="rounded p-1 text-ink-400 hover:bg-navy-700 hover:text-bad-400" aria-label={`Delete photo from ${fdate(p.captured_on)}`}><Trash2 className="h-4 w-4" /></button>}
                    </div>
                  </figcaption>
                </figure>
              );
            })}
          </div>
        </section>
      ))}
      <Modal open={Boolean(view)} onClose={() => setView(null)} title={view ? `${view.type_label} - ${fdate(view.captured_on)}` : ''} size="lg">
        {view && <><PhotoImg photo={view} className="mx-auto max-h-[62vh] rounded-xl object-contain" />{view.note && <p className="mt-3 text-sm text-ink-300">{view.note}</p>}</>}
      </Modal>
      {comparing && picked.length === 2 && <Compare pair={picked} onClose={() => setComparing(false)} />}
    </div>
  );
}
