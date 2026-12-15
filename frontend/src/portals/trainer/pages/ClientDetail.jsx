import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Camera, Lock, MessageCircle, Pencil, Plus, Sparkles } from 'lucide-react';
import { api, errMsg } from '../../../api/client.js';
import { useAction, useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, KeyValue, Note, PageHeader, StatCard, Table } from '../../../components/ui.jsx';
import { FormModal, patch } from '../../../components/forms.jsx';
import { TrendLine, BarBlock } from '../../../components/charts.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdate, shortDate, titleCase } from '../../../lib/format.js';
import InsightCard from '../../../components/InsightCard.jsx';
import { Textarea } from '../../../components/ui.jsx';
import PhotoGallery from '../../../components/PhotoGallery.jsx';
import HomeWorkoutCard from '../../../components/HomeWorkoutCard.jsx';
import NutritionPlanModal from '../../../components/NutritionPlanModal.jsx';
import { PlanView } from '../../client/pages/Nutrition.jsx';

const TAGS = ['knee', 'lower_back', 'shoulder', 'wrist', 'ankle', 'neck', 'hip', 'elbow', 'cardiac_clearance_needed'].map((v) => ({ value: v, label: titleCase(v) }));

function AttendanceCard({ id }) {
  const q = useFetch(`/api/attendance/clients/${id}/`);
  return (
    <Card title="Gym attendance" subtitle="Entrance check-ins for this client">
      <Async q={q}>{(d) => { const s = d.summary; return (
        <div className="grid gap-4 sm:grid-cols-4"><StatCard label="Days visited (30)" value={s.visits} tone="blue" /><StatCard label="Attendance" value={`${s.attendance_percent}%`} tone="green" /><StatCard label="Streak" value={`${s.current_streak} days`} tone="orange" /><StatCard label="Last visit" value={s.days_since_last_visit == null ? 'Never' : s.days_since_last_visit === 0 ? 'Today' : `${s.days_since_last_visit}d ago`} hint={d.inside ? 'Inside now' : undefined} tone={s.inactive ? 'red' : 'gray'} /></div>
      ); }}</Async>
    </Card>
  );
}

function InsightsCard({ id, shared }) {
  const q = useFetch('/api/ai/insights/', { params: { client: id } });
  const [run, busy] = useAction();
  const [comment, setComment] = useState({});
  const rows = q.data ? (q.data.results || q.data) : [];
  const make = () => run(() => api.post('/api/ai/insights/', { client: Number(id), days: 30 }), { success: 'Summary created', onDone: q.reload });
  const review = (i, decision) => run(() => api.post(`/api/ai/insights/${i.id}/review/`, { decision, comment: comment[i.id] || '' }), { success: decision === 'reviewed' ? 'Marked reviewed' : 'Dismissed', onDone: q.reload });
  return (
    <Card title="Progress summaries" subtitle={shared ? 'Rule-based, from attendance, logs, measurements and recovery.' : 'Built without measurements or recovery notes, which this client has not shared.'}
      actions={<Button size="sm" icon={Sparkles} loading={busy} onClick={make}>Create summary</Button>}>
      <Async q={q} isEmpty={() => !rows.length} empty={<EmptyState title="No summaries yet" text="Create one to see how the last 30 days line up. It needs a few logged records." />}>{() => (
        <div className="space-y-4">{rows.slice(0, 3).map((i) => (
          <InsightCard key={i.id} ins={i} actions={i.review_status === 'pending' && (
            <div className="space-y-2 border-t border-navy-600/50 pt-3"><Textarea aria-label="Your note to the member" rows={2} maxLength={600} placeholder="Add a note for the member (optional)" value={comment[i.id] || ''} onChange={(e) => setComment({ ...comment, [i.id]: e.target.value })} />
              <div className="flex gap-2"><Button size="sm" loading={busy} onClick={() => review(i, 'reviewed')}>Mark reviewed</Button><Button size="sm" variant="ghost" onClick={() => review(i, 'dismissed')}>Dismiss</Button></div></div>)} />
        ))}</div>
      )}</Async>
    </Card>
  );
}

function PhotosCard({ id, shared }) {
  const q = useFetch('/api/progress-photos/timeline/', { params: { client: id }, enabled: shared });
  if (!shared) return <Card title="Progress photos"><div className="flex items-start gap-3 text-sm text-ink-300"><Lock className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" /><p>This client keeps their progress photos private. They can share them with you from their Progress photos page, and can stop at any time.</p></div></Card>;
  return (
    <Card title="Progress photos" subtitle="Shared by the client. Viewing is recorded.">
      <Async q={q} isEmpty={(d) => !d.months.length} empty={<EmptyState icon={Camera} title="No photos yet" text="They have not added any photos." />}>{(d) => <PhotoGallery months={d.months} />}</Async>
    </Card>
  );
}

function NutritionCard({ id }) {
  const q = useFetch(`/api/nutrition/clients/${id}/`);
  const [open, setOpen] = useState(false);
  return (
    <Card title="Nutrition and water" subtitle="Plan, and what the client has logged. Figures are estimates." actions={q.data && <Button size="sm" icon={q.data.plan ? Pencil : Plus} onClick={() => setOpen(true)}>{q.data.plan ? 'Edit plan' : 'New plan'}</Button>}>
      <Async q={q}>{(d) => { const w = d.week; return (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-4"><StatCard label="Meal plan followed (7d)" value={w.avg_meal_adherence == null ? '-' : `${w.avg_meal_adherence}%`} tone="green" /><StatCard label="Days with meals logged" value={`${w.days_with_meals} / 7`} tone="blue" /><StatCard label="Avg water goal (7d)" value={`${w.avg_water_percent}%`} tone="blue" /><StatCard label="Avg calories (est.)" value={w.avg_calories ?? '-'} tone="orange" /></div>
          <PlanView plan={d.plan} />
          <NutritionPlanModal open={open} onClose={() => setOpen(false)} clientId={Number(id)} plan={d.plan} onSaved={q.reload} />
        </div>
      ); }}</Async>
    </Card>
  );
}

function Private({ id, shared }) {
  const trend = useFetch(`/api/measurements/trend/`, { params: { client: id }, enabled: shared });
  const rec = useList('/api/recovery/', { pageSize: 7, filters: { client: id } });
  if (!shared) return <Card title="Measurements and recovery"><div className="flex items-start gap-3 text-sm text-ink-300"><Lock className="mt-0.5 h-4 w-4 shrink-0 text-ink-500" /><p>This client has not shared body measurements or recovery notes with you. They can switch sharing on in their profile. Training logs and adherence are still visible below.</p></div></Card>;
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card title="Weight and waist"><Async q={trend}>{(d) => <TrendLine data={d.points} xKey="date" formatX={shortDate} series={[{ key: 'weight_kg', name: 'Weight (kg)' }, { key: 'waist_cm', name: 'Waist (cm)' }]} yDomain={['dataMin - 2', 'dataMax + 2']} />}</Async></Card>
      <Card title="Recent recovery" padded={false}><Table dense rows={rec.rows} loading={rec.loading} empty={<EmptyState title="Nothing logged" />} columns={[{ key: 'recorded_on', header: 'Date', render: (r) => fdate(r.recorded_on) }, { key: 'sleep_hours', header: 'Sleep', render: (r) => `${r.sleep_hours} h` }, { key: 'soreness', header: 'Soreness', render: (r) => `${r.soreness}/5` }, { key: 'fatigue', header: 'Fatigue', render: (r) => `${r.fatigue}/5` }]} /></Card>
    </div>
  );
}

/** What the client actually did: a daily chart, their most-logged exercises, and the latest log lines. Visible to the assigned trainer without extra consent: it is training data, not body data. */
function WorkoutProgressCard({ id, s }) {
  const log = useList('/api/workout-progress/', { pageSize: 10, filters: { client: id, ordering: '-logged_on' } });
  return (
    <Card title="Workout progress" subtitle="What the client logged in the last 30 days">
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <p className="label mb-2">Exercises logged per day</p>
          {s.by_day.length ? <BarBlock data={s.by_day} xKey="date" series={[{ key: 'count', name: 'Exercises logged' }]} formatX={shortDate} height={200} /> : <p className="py-10 text-center text-sm text-ink-400">No workouts logged in the last 30 days.</p>}
        </div>
        <div>
          <p className="label mb-2">Most logged</p>
          {s.top_exercises.length ? <ul className="space-y-1.5 text-sm">{s.top_exercises.map((t) => <li key={t.exercise__name} className="flex justify-between gap-3 text-ink-200"><span className="truncate">{t.exercise__name}</span><span className="text-ink-400">{t.n}x</span></li>)}</ul> : <p className="text-sm text-ink-500">Nothing yet</p>}
          <p className="label mb-1 mt-5">Total lifted (30 days)</p>
          <p className="text-lg font-semibold text-ink-100">{s.volume_kg_30.toLocaleString('en-IN')} kg</p>
          <p className="text-xs text-ink-500">Sets x reps x weight, for weighted exercises</p>
        </div>
      </div>
      <p className="label mb-2 mt-6">Latest entries</p>
      <div className="-mx-5 -mb-5 border-t border-navy-600/50">
        <Table dense rows={log.rows} loading={log.loading} empty={<EmptyState title="No entries yet" text="Entries appear here as the client logs workouts." />} columns={[
          { key: 'logged_on', header: 'Date', render: (r) => <span className="whitespace-nowrap">{fdate(r.logged_on)}</span> },
          { key: 'exercise_name', header: 'Exercise' },
          { key: 'sets', header: 'Sets x reps', render: (r) => `${r.sets_done} x ${r.reps_done}` },
          { key: 'weight_kg', header: 'Weight', render: (r) => (r.weight_kg ? `${r.weight_kg} kg` : '-') },
          { key: 'effort', header: 'Effort', render: (r) => (r.effort ? `${r.effort}/10` : '-') },
          { key: 'completed', header: 'Done', render: (r) => <Badge tone={r.completed ? 'green' : 'orange'}>{r.completed ? 'Completed' : 'Partly'}</Badge> },
        ]} />
      </div>
    </Card>
  );
}

export default function ClientDetail() {
  const { id } = useParams();
  const toast = useToast();
  const q = useFetch(`/api/clients/${id}/`);
  const plans = useFetch('/api/workout-plans/', { params: { client: id } });
  const sum = useFetch('/api/workout-progress/summary/', { params: { client: id } });
  const [edit, setEdit] = useState(false);
  return (
    <Async q={q}>{(c) => (
      <>
        <PageHeader back="/trainer/clients" title={c.full_name} subtitle={`${c.email} - ${c.phone || 'no phone'}`} actions={<><Badge tone={c.membership_status === 'active' ? 'green' : 'red'}>Membership {c.membership_status}</Badge><Button as={Link} to={`/trainer/messages?client=${id}`} icon={MessageCircle}>Message</Button><Button variant="secondary" icon={Pencil} onClick={() => setEdit(true)}>Restrictions and notes</Button></>} />
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Profile" className="lg:col-span-2"><KeyValue cols={3} items={[['Goal', titleCase(c.goal)], ['Level', titleCase(c.experience_level)], ['Born', fdate(c.date_of_birth)], ['Height', c.height_cm ? `${c.height_cm} cm` : '-'], ['Weight', c.weight_kg ? `${c.weight_kg} kg` : '-'], ['Membership ends', fdate(c.membership_end)]]} />
              {c.preferences && <p className="mt-4 text-sm text-ink-300">Client note: {c.preferences}</p>}</Card>
            <Card title="Restrictions and your notes"><div className="flex flex-wrap gap-1.5">{c.restriction_tags.length ? c.restriction_tags.map((t) => <Badge key={t} tone="orange">{titleCase(t)}</Badge>) : <span className="text-sm text-ink-500">No restrictions recorded</span>}</div><p className="mt-3 whitespace-pre-wrap text-sm text-ink-300">{c.trainer_notes || 'No notes yet.'}</p><p className="mt-3 text-xs text-ink-500">Restrictions steer exercise suggestions away from risky movements. You set them; AI never does.</p></Card>
          </div>
          <Async q={sum}>{(s) => (
            <div className="grid gap-4 sm:grid-cols-4"><StatCard label="Active days (30)" value={s.active_days_30} tone="blue" /><StatCard label="Exercises logged (30)" value={s.exercises_logged_30} tone="blue" /><StatCard label="Streak" value={`${s.streak_days} days`} tone="orange" /><StatCard label="Planned / week" value={s.planned_days_per_week} tone="gray" /></div>
          )}</Async>
          <Async q={sum}>{(s) => <WorkoutProgressCard id={id} s={s} />}</Async>
          <HomeWorkoutCard clientId={id} />
          <AttendanceCard id={id} />
          <Private id={id} shared={c.share_measurements} />
          <InsightsCard id={id} shared={c.share_measurements} />
          <PhotosCard id={id} shared={c.share_photos} />
          <NutritionCard id={id} />
          <Card title="Workout plans" actions={<Button as={Link} size="sm" icon={Plus} to={`/trainer/plans?new=${id}`}>New plan</Button>} padded={false}>
            <Async q={plans} isEmpty={(d) => !d.results?.length} empty={<EmptyState title="No plan yet" action={<Button as={Link} to={`/trainer/plans?new=${id}`}>Create one</Button>} />}>{(d) => <Table dense rows={d.results} columns={[{ key: 'title', header: 'Plan', render: (r) => <Link className="font-medium text-lime-300 hover:underline" to={`/trainer/plans/${r.id}`}>{r.title}</Link> }, { key: 'status', header: 'Status', render: (r) => <Badge tone={r.status === 'active' ? 'green' : r.status === 'draft' ? 'orange' : 'gray'}>{r.status}</Badge> }, { key: 'version', header: 'Version' }, { key: 'pending_adaptations', header: 'Pending changes', render: (r) => (r.pending_adaptations ? <Badge tone="orange">{r.pending_adaptations}</Badge> : '-') }]} />}</Async>
          </Card>
        </div>
        <FormModal open={edit} onClose={() => setEdit(false)} title="Restrictions and notes" initial={{ restriction_tags: c.restriction_tags, trainer_notes: c.trainer_notes }} intro="Based on what the client told you or a doctor advised. These guide plan drafts and substitutions."
          fields={[{ name: 'restriction_tags', label: 'Movement restrictions', type: 'checkboxes', options: TAGS }, { name: 'trainer_notes', label: 'Private trainer notes', type: 'textarea', rows: 4 }]}
          onSubmit={async (v) => { await patch(`/api/clients/${id}/`, v); toast.success('Saved'); q.reload(); }} />
      </>
    )}</Async>
  );
}
