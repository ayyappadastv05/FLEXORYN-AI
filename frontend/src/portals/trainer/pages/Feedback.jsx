import { Star } from 'lucide-react';
import { useFetch, useList } from '../../../hooks/useApi.js';
import { Async, Badge, Card, EmptyState, PageHeader, Pagination, StatCard, Table } from '../../../components/ui.jsx';
import { BarBlock } from '../../../components/charts.jsx';
import { fdatetime } from '../../../lib/format.js';

export default function Feedback() {
  const sum = useFetch('/api/feedback/summary/');
  const list = useList('/api/feedback/', { pageSize: 15 });
  return (
    <>
      <PageHeader title="Client feedback" subtitle="Ratings and comments your clients sent about your coaching." />
      <div className="space-y-6">
        <Async q={sum}>{(s) => (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="grid gap-4"><StatCard label="Average rating" value={s.count ? `${s.average} / 5` : '-'} icon={Star} tone={s.average >= 4 ? 'green' : 'orange'} /><StatCard label="Ratings received" value={s.count} tone="blue" /></div>
            <Card title="Rating distribution" className="lg:col-span-2"><BarBlock data={[1, 2, 3, 4, 5].map((n) => ({ stars: `${n} star${n > 1 ? 's' : ''}`, count: s.distribution[n] || 0 }))} xKey="stars" series={[{ key: 'count', name: 'Ratings' }]} /></Card>
          </div>
        )}</Async>
        <Card title="Comments" padded={false}>
          <Table rows={list.rows} loading={list.loading} empty={<EmptyState icon={Star} title="No feedback yet" />} columns={[{ key: 'created_at', header: 'When', render: (r) => fdatetime(r.created_at) }, { key: 'client_name', header: 'Client' }, { key: 'rating', header: 'Rating', render: (r) => <Badge tone={r.rating >= 4 ? 'green' : r.rating >= 3 ? 'orange' : 'red'}>{r.rating} / 5</Badge> }, { key: 'comment', header: 'Comment' }]} />
          <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
        </Card>
      </div>
    </>
  );
}
