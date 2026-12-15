import { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api, errMsg, fieldErrors } from '../api/client.js';
import { Button, Field, Input, Modal, Note, Select, Textarea } from './ui.jsx';
import { useToast } from './Toast.jsx';
import { toISODate } from '../lib/format.js';

const SLOTS = [{ value: 'breakfast', label: 'Breakfast' }, { value: 'lunch', label: 'Lunch' }, { value: 'dinner', label: 'Dinner' }, { value: 'snack', label: 'Snack' }];
const blankItem = () => ({ slot: 'breakfast', time: '', description: '', est_calories: '' });
const blankSupp = () => ({ name: '', instruction: '', time: '' });
const nn = (v) => (v === '' || v === null || v === undefined ? null : Number(v));
const hhmm = (t) => (t ? String(t).slice(0, 5) : '');

/** Trainer's editor for a member's meal structure. Supplements are reminders only: a name, a note to follow the label, a time. */
export default function NutritionPlanModal({ open, onClose, clientId, plan, onSaved }) {
  const toast = useToast();
  const [f, setF] = useState({});
  const [items, setItems] = useState([]);
  const [supps, setSupps] = useState([]);
  const [err, setErr] = useState({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    setErr({});
    setF({ title: plan?.title || 'Weekly meal structure', start_date: plan?.start_date || toISODate(), end_date: plan?.end_date || '', calorie_target: plan?.calorie_target ?? '', water_goal_ml: plan?.water_goal_ml ?? 2500, notes: plan?.notes || '' });
    setItems(plan?.items?.map((i) => ({ slot: i.slot, time: hhmm(i.time), description: i.description, est_calories: i.est_calories ?? '' })) || [blankItem()]);
    setSupps(plan?.supplements?.map((s) => ({ name: s.name, instruction: s.instruction, time: hhmm(s.time) })) || []);
  }, [open, plan]);
  const set = (k) => (e) => setF((s) => ({ ...s, [k]: e.target.value }));
  const upd = (list, setList, i, k, v) => setList(list.map((x, j) => (j === i ? { ...x, [k]: v } : x)));
  const save = async () => {
    setBusy(true); setErr({});
    const body = { title: f.title, start_date: f.start_date, end_date: f.end_date || null, calorie_target: nn(f.calorie_target), water_goal_ml: nn(f.water_goal_ml) ?? 2500, notes: f.notes,
      items: items.filter((i) => i.description.trim()).map((i) => ({ slot: i.slot, time: i.time || null, description: i.description.trim(), est_calories: nn(i.est_calories) })),
      supplements: supps.filter((s) => s.name.trim()).map((s) => ({ name: s.name.trim(), instruction: s.instruction || 'Follow the product label.', time: s.time || null })) };
    try {
      if (plan) await api.patch(`/api/nutrition/plans/${plan.id}/`, body); else await api.post('/api/nutrition/plans/', { ...body, client: clientId });
      toast.success('Plan saved and shared with the member'); onSaved?.(); onClose();
    } catch (e) { setErr(fieldErrors(e)); toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title={plan ? 'Edit nutrition plan' : 'New nutrition plan'} size="lg"
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button onClick={save} loading={busy}>Save plan</Button></>}>
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Title" error={err.title} required className="sm:col-span-2">{(id) => <Input id={id} value={f.title || ''} onChange={set('title')} />}</Field>
          <Field label="Starts" error={err.start_date} required>{(id) => <Input id={id} type="date" value={f.start_date || ''} onChange={set('start_date')} />}</Field>
          <Field label="Ends (optional)" error={err.end_date}>{(id) => <Input id={id} type="date" value={f.end_date || ''} onChange={set('end_date')} />}</Field>
          <Field label="Calorie guide (kcal)" error={err.calorie_target} hint="A rough daily guide, not a prescription.">{(id) => <Input id={id} type="number" min="800" max="6000" value={f.calorie_target ?? ''} onChange={set('calorie_target')} />}</Field>
          <Field label="Water goal (ml)" error={err.water_goal_ml}>{(id) => <Input id={id} type="number" min="500" max="8000" step="100" value={f.water_goal_ml ?? ''} onChange={set('water_goal_ml')} />}</Field>
          <Field label="Notes for the member" className="sm:col-span-2">{(id) => <Textarea id={id} value={f.notes || ''} onChange={set('notes')} />}</Field>
        </div>
        <section>
          <div className="mb-2 flex items-center justify-between"><h3 className="label">Meals</h3><Button size="sm" variant="secondary" icon={Plus} onClick={() => setItems([...items, blankItem()])}>Add meal</Button></div>
          <div className="space-y-2">
            {items.map((it, i) => (
              <div key={i} className="grid items-end gap-2 rounded-xl border border-navy-600/60 p-3 sm:grid-cols-[8rem_6rem_1fr_6rem_auto]">
                <Select aria-label="Meal" value={it.slot} onChange={(e) => upd(items, setItems, i, 'slot', e.target.value)} options={SLOTS} />
                <Input aria-label="Time" type="time" value={it.time} onChange={(e) => upd(items, setItems, i, 'time', e.target.value)} />
                <Input aria-label="Description" placeholder="What to eat" value={it.description} onChange={(e) => upd(items, setItems, i, 'description', e.target.value)} />
                <Input aria-label="Estimated calories" type="number" min="0" placeholder="kcal" value={it.est_calories} onChange={(e) => upd(items, setItems, i, 'est_calories', e.target.value)} />
                <button type="button" aria-label="Remove meal" className="rounded p-2 text-ink-400 hover:text-bad-400" onClick={() => setItems(items.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4" /></button>
              </div>
            ))}
          </div>
        </section>
        <section>
          <div className="mb-2 flex items-center justify-between"><h3 className="label">Supplement reminders (optional)</h3><Button size="sm" variant="secondary" icon={Plus} onClick={() => setSupps([...supps, blankSupp()])}>Add reminder</Button></div>
          <div className="space-y-2">
            {supps.map((s, i) => (
              <div key={i} className="grid items-end gap-2 rounded-xl border border-navy-600/60 p-3 sm:grid-cols-[1fr_1fr_6rem_auto]">
                <Input aria-label="Name" placeholder="Name, e.g. whey protein" value={s.name} onChange={(e) => upd(supps, setSupps, i, 'name', e.target.value)} />
                <Input aria-label="Instruction" placeholder="Follow the product label" value={s.instruction} onChange={(e) => upd(supps, setSupps, i, 'instruction', e.target.value)} />
                <Input aria-label="Time" type="time" value={s.time} onChange={(e) => upd(supps, setSupps, i, 'time', e.target.value)} />
                <button type="button" aria-label="Remove reminder" className="rounded p-2 text-ink-400 hover:text-bad-400" onClick={() => setSupps(supps.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4" /></button>
              </div>
            ))}
          </div>
        </section>
        <Note tone="orange" title="Keep it general">Flexoryn shows these as reminders. Do not use them to prescribe doses or treat a medical condition. Send members with a medical diet need to a doctor or dietitian.</Note>
      </div>
    </Modal>
  );
}
