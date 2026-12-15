import { useState } from 'react';
import { Link } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, Note, PageHeader, Progress, Select, StatusBadge, Table } from '../../../components/ui.jsx';
import { usePortal } from '../../PortalContext.jsx';
import { RISK } from '../../../lib/status.js';
import { fdatetime } from '../../../lib/format.js';

export default function Risk() {
  const { base } = usePortal();
  const [level, setLevel] = useState('');
  const q = useFetch('/api/risk/', { params: level ? { level } : {} });
  const [run, busy] = useAction();
  return (
    <>
      <PageHeader title="Risk board" subtitle="Which machines to look at first. Scores come from transparent rules over complaints, faults, age, inspections and use."
        actions={<><Select className="w-auto" aria-label="Level" value={level} onChange={(e) => setLevel(e.target.value)} placeholder="All levels" options={[{ value: 'high', label: 'High' }, { value: 'medium', label: 'Medium' }, { value: 'low', label: 'Low' }]} /><Button icon={RefreshCw} loading={busy} onClick={() => run(() => api.post('/api/risk/refresh/'), { success: (r) => `${r.data.scored} machines scored, ${r.data.high} high risk`, onDone: q.reload })}>Refresh scores</Button></>} />
      <div className="mb-4"><Note tone="blue" title="How to read this">Each point on the score is explained by a named factor. High risk means a machine has several warning signs together - it is a prompt to inspect, not a diagnosis. A high score creates one inspection task and alerts staff.</Note></div>
      <Card padded={false}>
        <Async q={q} isEmpty={(d) => !d.length} empty={<EmptyState title="No scores yet" action={<Button onClick={() => run(() => api.post('/api/risk/refresh/'), { onDone: q.reload })}>Calculate</Button>} />}>
          {(rows) => <Table rows={rows} columns={[
            { key: 'equipment_name', header: 'Machine', render: (r) => <Link className="font-medium text-lime-300 hover:underline" to={`${base}/equipment/${r.equipment}`}>{r.equipment_name}</Link> },
            { key: 'equipment_status', header: 'Status', render: (r) => <StatusBadge status={r.equipment_status} /> },
            { key: 'score', header: 'Score', render: (r) => <div className="flex w-40 items-center gap-2"><span className="w-8 font-semibold text-ink-100">{r.score}</span><Progress value={r.score} tone={RISK[r.level] === 'red' ? 'red' : RISK[r.level] === 'orange' ? 'orange' : 'green'} /></div> },
            { key: 'level', header: 'Level', render: (r) => <Badge tone={RISK[r.level]}>{r.level}</Badge> },
            { key: 'factors', header: 'Main factors', render: (r) => <span className="text-xs text-ink-300">{[...r.factors].sort((a, b) => b.points - a.points).filter((f) => f.points > 0).slice(0, 3).map((f) => f.name).join(', ') || 'None'}</span> },
            { key: 'created_at', header: 'Scored', render: (r) => fdatetime(r.created_at) },
          ]} />}
        </Async>
      </Card>
    </>
  );
}
