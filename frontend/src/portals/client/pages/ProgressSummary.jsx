import { useState } from 'react';
import { Sparkles } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Button, Card, EmptyState, Note, PageHeader, Select } from '../../../components/ui.jsx';
import InsightCard from '../../../components/InsightCard.jsx';

const PERIODS = [{ value: 14, label: 'Last 14 days' }, { value: 30, label: 'Last 30 days' }, { value: 60, label: 'Last 60 days' }, { value: 90, label: 'Last 90 days' }];

export default function ProgressSummary() {
  const q = useFetch('/api/ai/insights/');
  const [days, setDays] = useState(30);
  const [run, busy] = useAction();
  const make = () => run(() => api.post('/api/ai/insights/', { days }), { success: 'Summary ready', onDone: q.reload });
  return (
    <>
      <PageHeader title="Progress summary" subtitle="A plain-language look at your recent visits, training, meals and water."
        actions={<><Select value={days} onChange={(e) => setDays(Number(e.target.value))} options={PERIODS} aria-label="Period" /><Button icon={Sparkles} loading={busy} onClick={make}>Create summary</Button></>} />
      <div className="space-y-6">
        <Note tone="blue" title="What this is">It describes the records you have entered, and your trainer can review it. It does not look at your photos, judge your body, predict results or give medical advice. If there are too few records it will say so instead of guessing.</Note>
        <Async q={q} isEmpty={(d) => !(d.results || d).length} empty={<Card><EmptyState icon={Sparkles} title="No summaries yet" text="Check in, log a few sessions or meals, then create your first summary." /></Card>}>
          {(d) => <div className="space-y-4">{(d.results || d).map((i) => <InsightCard key={i.id} ins={i} />)}</div>}
        </Async>
      </div>
    </>
  );
}
