import { useState } from 'react';
import { Apple, Droplets, Flame, Pill, Plus, Search, Trash2, Utensils } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useDebounced, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Input, Note, PageHeader, Progress, StatCard, Table, useConfirm } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { BarBlock } from '../../../components/charts.jsx';
import { shortDate, toISODate } from '../../../lib/format.js';

export const SLOTS = [{ value: 'breakfast', label: 'Breakfast' }, { value: 'lunch', label: 'Lunch' }, { value: 'dinner', label: 'Dinner' }, { value: 'snack', label: 'Snack' }];
const SLOT_LABEL = Object.fromEntries(SLOTS.map((s) => [s.value, s.label]));
const GLASSES = [250, 500, 750];

export function PlanView({ plan, loggedSlots, onLog }) {
  if (!plan) return <EmptyState icon={Utensils} title="No plan from your trainer yet" text="You can still log meals and water. Your trainer can add a meal structure whenever you are ready." />;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2"><h3 className="font-semibold text-ink-100">{plan.title}</h3>{plan.calorie_target && <Badge tone="blue">Target about {plan.calorie_target} kcal</Badge>}<Badge tone="gray">Water {plan.water_goal_ml} ml</Badge></div>
      {plan.notes && <p className="text-sm text-ink-300">{plan.notes}</p>}
      <ul className="divide-y divide-navy-600/50 rounded-xl border border-navy-600/60">
        {plan.items.map((i) => (
          <li key={i.id} className="flex flex-wrap items-start justify-between gap-2 px-4 py-3 text-sm">
            <div className="min-w-0"><p className="font-medium text-ink-100">{i.slot_label}{i.time && <span className="ml-2 text-xs text-ink-400">{String(i.time).slice(0, 5)}</span>}</p><p className="text-ink-300">{i.description}</p></div>
            <div className="flex items-center gap-3">
            {i.est_calories != null && <span className="text-xs text-ink-400">about {i.est_calories} kcal</span>}
              {onLog && (loggedSlots?.includes(i.slot) ? <Badge tone="green">Logged</Badge> : <Button size="sm" variant="secondary" icon={Plus} onClick={() => onLog(i)}>Log this meal</Button>)}
            </div>
          </li>
        ))}
        {!plan.items.length && <li className="px-4 py-3 text-sm text-ink-400">No meals scheduled.</li>}
      </ul>
      {plan.supplements.length > 0 && (
        <div className="rounded-xl border border-navy-600/60 p-4">
          <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-ink-100"><Pill className="h-4 w-4 text-lime-400" />Reminders</p>
          <ul className="space-y-1 text-sm text-ink-300">{plan.supplements.map((s) => <li key={s.id}>{s.name}{s.time && ` at ${String(s.time).slice(0, 5)}`} - {s.instruction || 'Follow the product label.'}</li>)}</ul>
          <p className="mt-2 text-xs text-ink-500">These are reminders only. Flexoryn does not recommend products or doses. Check supplements with a doctor or dietitian.</p>
        </div>
      )}
    </div>
  );
}

export default function Nutrition() {
  const q = useFetch('/api/nutrition/me/');
  const [search, setSearch] = useState('');
  const dq = useDebounced(search);
  const foods = useFetch('/api/nutrition/foods/', { params: { q: dq }, enabled: dq.length >= 2 });
  const [meal, setMeal] = useState(null);       // null closed, object = prefill
  const [custom, setCustom] = useState('');
  const [confirm, dialog] = useConfirm();
  const [run, busy] = useAction();
  const reload = q.reload;
  const addWater = (ml) => run(() => api.post('/api/nutrition/hydration/', { amount_ml: ml }), { success: `Added ${ml} ml`, onDone: () => { setCustom(''); reload(); } });
  const removeMeal = async (m) => {
    if (!(await confirm({ title: 'Remove this meal?', text: m.description, danger: true, confirmLabel: 'Remove' }))) return;
    run(() => api.delete(`/api/nutrition/meal-logs/${m.id}/`), { success: 'Removed', onDone: reload });
  };
  const fields = [
    { name: 'slot', label: 'Meal', type: 'select', options: SLOTS, required: true, default: 'breakfast', span: 1 },
    { name: 'logged_on', label: 'Date', type: 'date', required: true, default: toISODate(), max: toISODate(), span: 1 },
    { name: 'description', label: 'What did you eat?', type: 'text', required: true, maxLength: 200 },
    { name: 'calories', label: 'Calories (estimate)', type: 'number', min: 0, max: 5000, span: 1 },
    { name: 'protein_g', label: 'Protein (g)', type: 'number', min: 0, max: 500, step: 0.1, span: 1 },
    { name: 'carbs_g', label: 'Carbs (g)', type: 'number', min: 0, max: 800, step: 0.1, span: 1 },
    { name: 'fat_g', label: 'Fat (g)', type: 'number', min: 0, max: 400, step: 0.1, span: 1 },
  ];
  return (
    <>
      <PageHeader title="Nutrition and water" subtitle="Your trainer's plan first, then what you ate and drank." actions={<Button icon={Plus} onClick={() => setMeal({})}>Log a meal</Button>} />
      <Async q={q}>{(d) => {
        const t = d.today; const w = d.week;
        return (
          <div className="space-y-6">
            <Card title="My plan from my trainer" subtitle={d.plan ? 'Start here. Log each meal against your trainer\'s plan.' : undefined}>
              <PlanView plan={d.plan} loggedSlots={t.slots_logged} onLog={(i) => setMeal({ slot: i.slot, description: i.description, calories: i.est_calories ?? undefined })} />
            </Card>
            <Card title="What I ate today" subtitle="Your meals, logged against the plan above" padded={false}>
              <Table dense rows={d.meals_today} empty={<EmptyState title="Nothing logged today" text="Log a meal to see your totals." />}
                columns={[{ key: 'slot', header: 'Meal', render: (r) => SLOT_LABEL[r.slot] }, { key: 'description', header: 'Food' },
                  { key: 'calories', header: 'Calories', render: (r) => (r.calories == null ? '-' : <>{r.calories}{r.is_estimate && <span className="ml-1 text-xs text-ink-500">est.</span>}</>) },
                  { key: 'protein_g', header: 'Protein', render: (r) => (r.protein_g == null ? '-' : `${r.protein_g} g`) },
                  { key: 'x', header: '', className: 'text-right', render: (r) => <button type="button" className="rounded p-1 text-ink-400 hover:bg-navy-700 hover:text-bad-400" onClick={() => removeMeal(r)} aria-label={`Remove ${r.description}`}><Trash2 className="h-4 w-4" /></button> }]} />
            </Card>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatCard label="Calories today" value={t.calories} hint={t.calorie_target ? `of about ${t.calorie_target} (estimate)` : 'estimate from your entries'} icon={Flame} tone="orange" />
              <StatCard label="Protein today" value={`${t.protein_g} g`} hint={`Carbs ${t.carbs_g} g, fat ${t.fat_g} g`} icon={Apple} tone="blue" />
              <StatCard label="Meal plan followed" value={t.meal_adherence == null ? '-' : `${t.meal_adherence}%`} hint={t.slots_scheduled.length ? `${t.slots_logged.length} of ${t.slots_scheduled.length} planned meals logged` : 'No plan scheduled'} icon={Utensils} tone="green" />
              <StatCard label="Water today" value={`${(t.water_ml / 1000).toFixed(2)} L`} hint={`${t.water_percent}% of ${(t.water_goal_ml / 1000).toFixed(1)} L goal`} icon={Droplets} tone="blue" />
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Water" subtitle="Tap to add what you just drank">
                <Progress value={t.water_percent} tone={t.water_percent >= 100 ? 'green' : 'blue'} className="mb-4 h-3" />
                <div className="flex flex-wrap items-center gap-2">
                  {GLASSES.map((ml) => <Button key={ml} variant="secondary" size="sm" icon={Droplets} loading={busy} onClick={() => addWater(ml)}>{ml} ml</Button>)}
                  <form className="flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); if (custom) addWater(Number(custom)); }}>
                    <Input type="number" min="50" max="2000" step="50" value={custom} onChange={(e) => setCustom(e.target.value)} placeholder="Other ml" aria-label="Other amount in millilitres" className="w-28" />
                    <Button type="submit" size="sm" disabled={!custom} loading={busy}>Add</Button>
                  </form>
                </div>
                <p className="mt-3 text-xs text-ink-500">Each entry can be 50 to 2000 ml. Needs vary with weather, training and health, so treat the goal as a guide.</p>
              </Card>
              <Card title="Quick add a common food" subtitle="Approximate values you can change">
                <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-500" /><Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Try dosa, dal, banana..." className="pl-9" aria-label="Search foods" /></div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {dq.length >= 2 && foods.data?.map((f) => <button key={f.name} type="button" onClick={() => setMeal({ description: f.name, calories: f.calories, protein_g: f.protein_g, carbs_g: f.carbs_g, fat_g: f.fat_g })} className="rounded-full border border-navy-500 px-3 py-1.5 text-xs text-ink-200 hover:border-brand-400">{f.name} <span className="text-ink-500">{f.calories} kcal</span></button>)}
                  {dq.length >= 2 && foods.data?.length === 0 && <p className="text-xs text-ink-400">No match. Use Log a meal and type your own numbers.</p>}
                </div>
              </Card>
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Last 7 days: calories" subtitle={`Average ${w.avg_calories ?? '-'} kcal on days you logged meals`}><BarBlock data={w.days.map((x) => ({ ...x, label: shortDate(x.date) }))} xKey="label" series={[{ key: 'calories', name: 'Calories (estimate)' }]} /></Card>
              <Card title="Last 7 days: water" subtitle={`Goal met on ${w.days_water_goal_met} of 7 days`}><BarBlock data={w.days.map((x) => ({ ...x, label: shortDate(x.date) }))} xKey="label" series={[{ key: 'water_percent', name: 'Water goal (%)' }]} unit="%" /></Card>
            </div>
            <Note tone="blue" title="Guidance, not medical advice">{d.disclaimer}</Note>
          </div>
        );
      }}</Async>
      <FormModal open={meal !== null} onClose={() => setMeal(null)} title="Log a meal" fields={fields} initial={meal || {}} submitLabel="Save meal" intro="Numbers are your own estimate. Leave them blank if you are unsure." onSubmit={(b) => post('/api/nutrition/meal-logs/', b).then(reload)} />
      {dialog}
    </>
  );
}
