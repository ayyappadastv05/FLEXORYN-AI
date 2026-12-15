import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Clock, MessageCircle, MessageSquareHeart, UserRound } from 'lucide-react';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Button, Card, EmptyState, KeyValue, PageHeader, Table } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdatetime } from '../../../lib/format.js';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
export default function TrainerPage() {
  const { user } = useAuth();
  const toast = useToast();
  const p = user.profile || {};
  const avail = useFetch('/api/trainer-availability/', { enabled: Boolean(p.assigned_trainer) });
  const fb = useList('/api/feedback/', { pageSize: 5 });
  const [rate, setRate] = useState(false);
  return (
    <>
      <PageHeader title="My trainer" subtitle="Who guides your plan, when they are in, and how to tell us how it is going." />
      {!p.assigned_trainer ? <Card><EmptyState icon={UserRound} title="No trainer assigned yet" text="Ask the front desk to assign a trainer. Until then you can still view machines and log workouts." /></Card> : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title={p.assigned_trainer_name} subtitle="Your assigned trainer" actions={<><Button as={Link} to="/client/chat" size="sm" icon={MessageCircle}>Message</Button><Button as={Link} to="/client/sessions" size="sm" variant="secondary">Book a session</Button></>}>
            <p className="label">Usually available</p>
            <Async q={avail} isEmpty={(d) => !d.length} empty={<p className="text-sm text-ink-400">No availability published yet. Request a time and your trainer will confirm.</p>}>{(rows) => (
              <ul className="space-y-1.5 text-sm">{rows.map((a) => <li key={a.id} className="flex items-center gap-2 text-ink-200"><Clock className="h-4 w-4 text-ink-500" /><span className="w-24">{DAYS[a.weekday]}</span>{a.start_time.slice(0, 5)} - {a.end_time.slice(0, 5)}</li>)}</ul>
            )}</Async>
          </Card>
          <Card title="Rate your trainer" subtitle="Ratings help your trainer improve. Only they and the gym admin see them." actions={<Button size="sm" variant="secondary" icon={MessageSquareHeart} onClick={() => setRate(true)}>Leave feedback</Button>} padded={false}>
            <Table dense rows={fb.rows} loading={fb.loading} empty={<EmptyState title="No feedback sent yet" />} columns={[{ key: 'created_at', header: 'Date', render: (r) => fdatetime(r.created_at) }, { key: 'rating', header: 'Rating', render: (r) => <Badge tone={r.rating >= 4 ? 'green' : r.rating >= 3 ? 'orange' : 'red'}>{r.rating} / 5</Badge> }, { key: 'comment', header: 'Comment' }]} />
          </Card>
        </div>
      )}
      <FormModal open={rate} onClose={() => setRate(false)} title="Feedback for your trainer" submitLabel="Send feedback" fields={[{ name: 'rating', label: 'Rating', type: 'select', required: true, options: [5, 4, 3, 2, 1].map((n) => ({ value: n, label: `${n} - ${['', 'Poor', 'Fair', 'Good', 'Very good', 'Excellent'][n]}` })) }, { name: 'comment', label: 'Comment', type: 'textarea', rows: 3 }]}
        onSubmit={async (v) => { await post('/api/feedback/', { ...v, rating: Number(v.rating) }); toast.success('Thank you for the feedback'); fb.reload(); }} />
    </>
  );
}
