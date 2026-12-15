import { useState } from 'react';
import { Download, FileSpreadsheet } from 'lucide-react';
import { downloadFile } from '../../../api/client.js';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Button, Card, Field, Input, Note, PageHeader } from '../../../components/ui.jsx';
import { titleCase, toISODate } from '../../../lib/format.js';

const ABOUT = {
  users: 'Every account with role and status', payments: 'Payments with gateway, discount and receipt numbers', memberships: 'Memberships with dates and status',
  equipment: 'All machines with status and location', usage: 'Machine usage logged by members', complaints: 'Complaints and their review status',
  'maintenance-tasks': 'Repair tasks with costs and technicians', risk: 'Equipment risk scores with the rule factors behind each',
};

export default function Reports() {
  const q = useFetch('/api/reports/');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState(toISODate());
  const [run, busy] = useAction();
  const [busyName, setBusyName] = useState('');
  const get = (name) => { setBusyName(name); run(() => downloadFile(`/api/reports/${name}/`, `flexoryn-${name}-${toISODate()}.csv`, { ...(from && { from }), ...(to && { to }) }), { success: 'Report downloaded', onDone: () => setBusyName(''), onError: () => setBusyName('') }); };
  return (
    <>
      <PageHeader title="Reports" subtitle="Download CSV files that open in Excel or Google Sheets. Figures come straight from the database." />
      <Note tone="blue" icon={FileSpreadsheet} title="Date range">Leave the start date empty for everything up to the end date.</Note>
      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:max-w-xl">
        <Field label="From"><Input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} /></Field>
        <Field label="To"><Input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} /></Field>
      </div>
      <div className="mt-6">
        <Async q={q}>{(list) => (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {list.map((r) => (
              <Card key={r.name} title={titleCase(r.name.replace(/-/g, ' '))} subtitle={ABOUT[r.name]}>
                <Button icon={Download} variant="secondary" loading={busy && busyName === r.name} onClick={() => get(r.name)} data-report={r.name}>Download CSV</Button>
              </Card>))}
          </div>
        )}</Async>
      </div>
    </>
  );
}
