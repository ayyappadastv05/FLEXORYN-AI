import { Link } from 'react-router-dom';
import { AlertTriangle, Info, Lightbulb, OctagonAlert } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useFetch } from '../../hooks/useApi.js';
import { resolveLink } from '../../lib/links.js';
import { Card, EmptyState, ErrorBox, PageLoader, cx } from '../../components/ui.jsx';

const SEV = { critical: [OctagonAlert, 'text-bad-400 bg-bad-500/15'], warning: [AlertTriangle, 'text-warn-400 bg-warn-500/15'], info: [Info, 'text-lime-300 bg-brand-500/15'] };

/** Rule-based observations for the signed-in role. Always labelled as rules, never as AI prediction. */
export default function Insights({ title = 'Things that need attention' }) {
  const { role } = useAuth();
  const q = useFetch('/api/analytics/insights/');
  return (
    <Card title={title} subtitle="Rule-based observations from your records - not AI predictions.">
      {q.loading && !q.data ? <PageLoader /> : q.error ? <ErrorBox error={q.error} onRetry={q.reload} />
        : !q.data?.insights?.length ? <EmptyState icon={Lightbulb} title="All clear" text="Nothing needs attention right now." />
          : (
            <ul className="space-y-3">
              {q.data.insights.map((i, k) => {
                const [Icon, tone] = SEV[i.severity] || SEV.info;
                const to = resolveLink(i.link, role);
                const inner = (
                  <div className="flex gap-3 rounded-xl border border-navy-600/60 p-3 transition hover:border-brand-500/60">
                    <span className={cx('mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg', tone)}><Icon className="h-4 w-4" /></span>
                    <div className="min-w-0"><p className="text-sm font-semibold text-ink-100">{i.title}</p>{i.detail && <p className="mt-0.5 text-xs text-ink-400">{i.detail}</p>}</div>
                  </div>
                );
                return <li key={k}>{to ? <Link to={to}>{inner}</Link> : inner}</li>;
              })}
            </ul>
          )}
    </Card>
  );
}
