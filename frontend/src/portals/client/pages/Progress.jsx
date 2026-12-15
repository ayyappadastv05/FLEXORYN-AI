import { useState } from 'react';
import { Link } from 'react-router-dom';
import { HeartPulse, Plus, Ruler } from 'lucide-react';
import { useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Note, PageHeader, StatCard, Table } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { TrendLine } from '../../../components/charts.jsx';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdate, shortDate, toISODate } from '../../../lib/format.js';

const LEVEL = { easy: ['Go easy today', 'orange'], rest: ['Rest day', 'red'], normal: ['Train as planned', 'green'], push: ['Good day to push', 'green'] };
export default function Progress() {
  const { user } = useAuth();
  const toast = useToast();
  const trend = useFetch('/api/measurements/trend/');
  const meas = useList('/api/measurements/', { pageSize: 6 });
  const today = useFetch('/api/recovery/today/');
  const rec = useList('/api/recovery/', { pageSize: 14 });
  const sum = useFetch('/api/workout-progress/summary/');
  const [mOpen, setMOpen] = useState(false);
  const [rOpen, setROpen] = useState(false);
  const shared = user.profile?.share_measurements;
  const t = today.data;
  const g = t?.recorded ? (t.guidance || t.record?.guidance) : null;
  return (
    <>
      <PageHeader title="My progress" subtitle="Body measurements, recovery and training volume." actions={<><Button variant="secondary" icon={HeartPulse} onClick={() => setROpen(true)}>Log recovery</Button><Button icon={Plus} onClick={() => setMOpen(true)}>Add measurements</Button></>} />
      <div className="mb-4"><Note tone={shared ? 'green' : 'blue'} title={shared ? 'Your trainer can see measurements and recovery' : 'Your measurements are private'}>{shared ? 'You chose to share them so your plan can adapt.' : 'Only you can see them. Turn sharing on in your profile if you want your trainer to use them.'} <Link to="/client/profile" className="font-semibold underline">Change in profile</Link></Note></div>
      <div className="space-y-6">
        <Async q={sum}>{(s) => (
          <div className="grid gap-4 sm:grid-cols-3"><StatCard label="Active days (30)" value={s.active_days_30} tone="blue" /><StatCard label="Exercises logged (30)" value={s.exercises_logged_30} tone="blue" /><StatCard label="Planned days / week" value={s.planned_days_per_week} tone="gray" /></div>
        )}</Async>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Weight and waist" subtitle="From your measurements">
            <Async q={trend}>{(d) => <TrendLine data={d.points} xKey="date" formatX={shortDate} series={[{ key: 'weight_kg', name: 'Weight (kg)' }, { key: 'waist_cm', name: 'Waist (cm)' }]} yDomain={['dataMin - 2', 'dataMax + 2']} />}</Async>
          </Card>
          <Card title="Today's recovery">
            {t?.recorded ? <div className="space-y-3"><Badge tone={(LEVEL[g?.level] || [])[1]}>{(LEVEL[g?.level] || [g?.level])[0]}</Badge><p className="text-sm text-ink-100">{g?.message}</p><p className="text-xs text-ink-500">General guidance from your own sleep and soreness numbers. It is not medical advice.</p></div>
              : <EmptyState icon={HeartPulse} title="Not logged today" text={t?.message} action={<Button size="sm" onClick={() => setROpen(true)}>Log how you feel</Button>} />}
          </Card>
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Measurement history" padded={false}><Table dense rows={meas.rows} loading={meas.loading} empty={<EmptyState icon={Ruler} title="No measurements yet" />} columns={[{ key: 'measured_on', header: 'Date', render: (r) => fdate(r.measured_on) }, { key: 'weight_kg', header: 'Weight', render: (r) => (r.weight_kg ? `${r.weight_kg} kg` : '-') }, { key: 'waist_cm', header: 'Waist', render: (r) => (r.waist_cm ? `${r.waist_cm} cm` : '-') }, { key: 'body_fat_pct', header: 'Body fat', render: (r) => (r.body_fat_pct ? `${r.body_fat_pct}%` : '-') }]} /></Card>
          <Card title="Recovery history" padded={false}><Table dense rows={rec.rows} loading={rec.loading} empty={<EmptyState icon={HeartPulse} title="Nothing logged yet" />} columns={[{ key: 'recorded_on', header: 'Date', render: (r) => fdate(r.recorded_on) }, { key: 'sleep_hours', header: 'Sleep', render: (r) => `${r.sleep_hours} h` }, { key: 'soreness', header: 'Soreness', render: (r) => `${r.soreness}/5` }, { key: 'fatigue', header: 'Fatigue', render: (r) => `${r.fatigue}/5` }]} /></Card>
        </div>
      </div>
      <FormModal open={mOpen} onClose={() => setMOpen(false)} title="Add measurements" submitLabel="Save" fields={[
        { name: 'measured_on', label: 'Date', type: 'date', required: true, max: toISODate(), span: 1 }, { name: 'weight_kg', label: 'Weight (kg)', type: 'number', step: '0.1', min: 25, max: 300, span: 1 },
        { name: 'waist_cm', label: 'Waist (cm)', type: 'number', step: '0.1', span: 1 }, { name: 'chest_cm', label: 'Chest (cm)', type: 'number', step: '0.1', span: 1 }, { name: 'hip_cm', label: 'Hip (cm)', type: 'number', step: '0.1', span: 1 }, { name: 'body_fat_pct', label: 'Body fat (%)', type: 'number', step: '0.1', span: 1 }]}
        initial={{ measured_on: toISODate() }} onSubmit={async (v) => { await post('/api/measurements/', v); toast.success('Measurements saved'); trend.reload(); meas.reload(); }} />
      <FormModal open={rOpen} onClose={() => setROpen(false)} title="How do you feel today?" submitLabel="Save" intro="Logging again on the same day updates today's entry." fields={[
        { name: 'recorded_on', label: 'Day', type: 'date', required: true, max: toISODate(), span: 1 }, { name: 'sleep_hours', label: 'Sleep (hours)', type: 'number', step: '0.5', min: 0, max: 16, required: true, span: 1 },
        { name: 'soreness', label: 'Muscle soreness (1 none - 5 severe)', type: 'number', min: 1, max: 5, required: true, span: 1 }, { name: 'fatigue', label: 'Fatigue (1 fresh - 5 exhausted)', type: 'number', min: 1, max: 5, required: true, span: 1 },
        { name: 'hydration_glasses', label: 'Glasses of water', type: 'number', min: 0, max: 30, span: 1 }, { name: 'notes', label: 'Notes', type: 'textarea', rows: 2 }]}
        initial={{ recorded_on: toISODate() }} onSubmit={async (v) => { await post('/api/recovery/', v); toast.success('Recovery logged'); today.reload(); rec.reload(); }} />
    </>
  );
}
