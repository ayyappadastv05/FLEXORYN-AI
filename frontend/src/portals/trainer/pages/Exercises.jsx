import { useState } from 'react';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useFetch } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, PageHeader, Tabs } from '../../../components/ui.jsx';
import { titleCase } from '../../../lib/format.js';

const opt = (list) => list.map((v) => ({ value: v, label: titleCase(v) }));
const MUSCLES = opt(['chest', 'back', 'shoulders', 'biceps', 'triceps', 'legs', 'glutes', 'core', 'full_body', 'cardio']);
const EQUIP = opt(['bodyweight', 'treadmill', 'elliptical', 'stationary_bike', 'rowing_machine', 'bench_press', 'incline_bench', 'squat_rack', 'smith_machine', 'leg_press', 'leg_extension', 'leg_curl', 'lat_pulldown', 'seated_row', 'chest_press', 'shoulder_press', 'cable_machine', 'pec_deck', 'dumbbells', 'barbell', 'kettlebell', 'pull_up_bar', 'dip_station', 'battle_ropes', 'medicine_ball', 'other']);
const LEVELS = opt(['beginner', 'intermediate', 'advanced']);
const GOALS = opt(['weight_loss', 'muscle_building', 'strength', 'general_fitness', 'endurance']);
const STRESS = opt(['knee', 'lower_back', 'shoulder', 'wrist', 'ankle', 'neck', 'hip', 'elbow', 'cardiac']);

export default function Exercises() {
  const { role } = useAuth();
  const [tab, setTab] = useState('exercises');
  const all = useFetch('/api/exercises/', { params: { page_size: 200 } });
  const exOpts = (all.data?.results || []).map((e) => ({ value: e.id, label: e.name }));
  return (
    <>
      <PageHeader title="Exercise library" subtitle="The exercises plans are built from, and the curated alternatives used when a machine is out of use." />
      <Tabs value={tab} onChange={setTab} className="mb-4" tabs={[{ key: 'exercises', label: 'Exercises' }, { key: 'alts', label: 'Alternatives' }]} />
      {tab === 'exercises' ? (
        <CrudPage key="ex" endpoint="/api/exercises/" search="search" canDelete={role === 'admin'} size="lg" createLabel="Add exercise" onChanged={all.reload}
          filters={[{ name: 'muscle_group', label: 'All muscles', options: MUSCLES }, { name: 'equipment_type', label: 'All equipment', options: EQUIP }, { name: 'difficulty', label: 'All levels', options: LEVELS }]}
          fields={[{ name: 'name', label: 'Name', required: true }, { name: 'muscle_group', label: 'Main muscle', type: 'select', options: MUSCLES, required: true, span: 1 }, { name: 'equipment_type', label: 'Equipment', type: 'select', options: EQUIP, required: true, span: 1 }, { name: 'difficulty', label: 'Level', type: 'select', options: LEVELS, span: 1 }, { name: 'video_url', label: 'Video link', span: 1 }, { name: 'description', label: 'Description', type: 'textarea', rows: 2 }, { name: 'instructions', label: 'How to do it', type: 'textarea', rows: 3 }, { name: 'goal_tags', label: 'Good for goals', type: 'checkboxes', options: GOALS }, { name: 'stress_tags', label: 'Stresses these areas (used to avoid risky picks)', type: 'checkboxes', options: STRESS }, { name: 'is_active', label: 'Active', type: 'checkbox', default: true }]}
          columns={[{ key: 'name', header: 'Exercise', render: (r) => <span className="font-medium text-ink-100">{r.name}</span> }, { key: 'muscle_group_label', header: 'Muscle' }, { key: 'equipment_label', header: 'Equipment' }, { key: 'difficulty', header: 'Level', render: (r) => titleCase(r.difficulty) }, { key: 'available', header: 'Machine now', render: (r) => <Badge tone={r.available ? 'green' : 'red'}>{r.available ? 'Available' : 'Out of use'}</Badge> }]} />
      ) : (
        <CrudPage key="alt" endpoint="/api/exercise-alternatives/" canDelete createLabel="Add alternative"
          fields={[{ name: 'exercise', label: 'When this is unavailable', type: 'select', options: exOpts, required: true }, { name: 'alternative', label: 'Offer this instead', type: 'select', options: exOpts, required: true }, { name: 'rationale', label: 'Why it works', required: true }, { name: 'priority', label: 'Priority (1 = first choice)', type: 'number', min: 1, default: 1 }]}
          columns={[{ key: 'exercise_name', header: 'Exercise' }, { key: 'alternative_name', header: 'Alternative', render: (r) => <span className="text-ink-100">{r.alternative_name}</span> }, { key: 'rationale', header: 'Why' }, { key: 'priority', header: 'Priority' }]} />
      )}
    </>
  );
}
