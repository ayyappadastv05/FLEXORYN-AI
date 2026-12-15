import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Clock, Megaphone, Timer, Wrench } from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../auth/AuthContext.jsx';
import { useAction, useFetch } from '../../hooks/useApi.js';
import { Badge, Button, Card, ErrorBox, Input, KeyValue, Note, PageLoader, StatusBadge } from '../../components/ui.jsx';
import { Logo } from '../../layout/AppShell.jsx';
import { ReportModal } from './EquipmentBoard.jsx';
import { absUrl } from '../../api/client.js';
import { fdatetime } from '../../lib/format.js';

/** Public page behind every QR sticker. Anyone sees status; signed-in members can report and log usage; staff see more. */
export default function Scan() {
  const { token, code } = useParams();
  const byCode = Boolean(code);                                   // opened by typing the 5-digit number instead of scanning
  const apiBase = byCode ? `/api/scan-code/${code}/` : `/api/scan/${token}/`;
  const here = byCode ? `/machine/${code}` : `/scan/${token}`;
  const { user } = useAuth();
  const q = useFetch(apiBase, { enabled: Boolean(token || code) });
  const [run, busy] = useAction();
  const [minutes, setMinutes] = useState(30);
  const [report, setReport] = useState(false);
  const [logged, setLogged] = useState(false);
  const d = q.data;
  const next = `/login?next=${encodeURIComponent(here)}`;
  const staffBase = user?.role === 'admin' ? '/admin' : '/maintenance';

  return (
    <div className="mx-auto min-h-screen max-w-xl px-4 py-6">
      <div className="mb-6 flex items-center justify-between"><Logo />{user ? <Link to={`/${user.role}`} className="text-sm font-medium text-lime-300 hover:text-ink-100">My dashboard</Link> : <Link to="/login" className="text-sm font-medium text-lime-300 hover:text-ink-100">Sign in</Link>}</div>
      {q.loading && !d ? <PageLoader /> : q.error ? <ErrorBox error={q.error} /> : d && (
        <div className="space-y-4">
          <Card>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-400">{d.equipment_type}</p>
            <h1 className="h-display mt-1 text-2xl font-bold text-ink-100">{d.name}</h1>
            <p className="mt-1 text-sm text-ink-400">{d.location} - <span className="font-mono">{d.code}</span></p>
            {byCode && <p className="mt-2 text-xs text-ink-500" data-testid="opened-by-number">Opened with the 5-digit number {code}. Everything works the same as after a QR scan.</p>}
            <div className="mt-4 flex flex-wrap items-center gap-3"><StatusBadge status={d.status} label={d.status_label} /><span className="text-xs text-ink-500">Changed {fdatetime(d.status_changed_at)}</span></div>
            {d.photo && <img src={absUrl(d.photo)} alt={d.name} className="mt-4 max-h-56 w-full rounded-xl object-cover" />}
          </Card>
          <Card title="Safety and maintenance">
            <p className="text-sm text-ink-100">{d.safety_info}</p>
            <KeyValue cols={3} items={[['Maintenance', d.maintenance_status], ['Expected back', d.expected_back ? fdatetime(d.expected_back) : '-'], ['Last serviced', d.last_serviced ? fdatetime(d.last_serviced) : 'No record yet']]} />
            {d.open_reports > 0 && <p className="mt-3 text-xs text-ink-400">{d.open_reports} open {d.open_reports === 1 ? 'report' : 'reports'} on this machine. Staff are looking at it.</p>}
          </Card>
          {d.notice && <Note tone={d.availability === 'unavailable' ? 'red' : 'orange'} icon={AlertTriangle}>{d.notice}</Note>}
          {d.availability === 'available' && <Note tone="green" icon={CheckCircle2}>This machine is ready to use.</Note>}

          {d.login_required_for_actions && <Card><p className="text-sm text-ink-300">Members and trainers can report a problem or log their usage after signing in.</p><Button as={Link} to={next} className="mt-3">Sign in to continue</Button></Card>}
          {d.my_open_complaint && <Note tone="blue" icon={CheckCircle2}>You already reported this machine ({d.my_open_complaint}). Follow it under <Link className="underline" to="/client/reports">My reports</Link>.</Note>}
          {d.can_report && !d.my_open_complaint && <Button icon={Megaphone} variant="secondary" className="w-full" onClick={() => setReport(true)}>Report a problem with this machine</Button>}
          {d.can_log_usage && d.availability !== 'unavailable' && (
            <Card title="Log your usage" subtitle="Helps maintenance plan servicing by real use.">
              {logged ? <p className="flex items-center gap-2 text-sm text-ok-400"><CheckCircle2 className="h-4 w-4" />Logged. Thank you.</p> : (
                <div className="flex items-end gap-3">
                  <div className="flex-1"><label className="label" htmlFor="mins">Minutes used</label><Input id="mins" type="number" min={1} max={600} value={minutes} onChange={(e) => setMinutes(e.target.value)} /></div>
                  <Button icon={Timer} loading={busy} onClick={() => run(() => api.post(`${apiBase}usage/`, { minutes: Number(minutes) }), { success: 'Usage logged', onDone: () => setLogged(true) })}>Log</Button>
                </div>
              )}
            </Card>
          )}

          {d.can_change_status && (
            <Card title="Technician view" actions={d.risk && <Badge tone={{ low: 'green', medium: 'orange', high: 'red' }[d.risk.level] || 'gray'}>Risk {d.risk.level} ({d.risk.score})</Badge>}>
              <KeyValue items={[['Brand', d.brand], ['Model', d.model_number], ['Serial', d.serial_number], ['Backup number', d.backup_code ? `${d.backup_code.slice(0, 2)} ${d.backup_code.slice(2)}` : '-']]} />
              {d.open_tasks?.length > 0 && <div className="mt-4"><p className="label">Open tasks</p><ul className="space-y-1.5 text-sm">{d.open_tasks.map((t) => <li key={t.id}><Link className="text-lime-300 hover:underline" to={`${staffBase}/tasks/${t.id}`}><Wrench className="mr-1 inline h-3.5 w-3.5" />{t.title}</Link> <Badge>{t.status}</Badge></li>)}</ul></div>}
              {d.recent_history?.length > 0 && <div className="mt-4"><p className="label">Recent history</p><ul className="space-y-1.5 text-sm text-ink-300">{d.recent_history.map((h, i) => <li key={i}><Clock className="mr-1 inline h-3.5 w-3.5 text-ink-500" />{h.summary} <span className="text-xs text-ink-500">{fdatetime(h.at)}</span></li>)}</ul></div>}
              <Button as={Link} to={`${staffBase}/equipment/${d.id}`} className="mt-4" variant="secondary">Open full record</Button>
            </Card>
          )}
        </div>
      )}
      <ReportModal equipment={d ? { name: d.name } : null} token={token} machineCode={code} open={report} onClose={() => setReport(false)} onDone={() => setReport(false)} />
    </div>
  );
}
