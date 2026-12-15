import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { CheckCircle2, LogOut, XCircle } from 'lucide-react';
import { api, errMsg } from '../../api/client.js';
import { useAuth } from '../../auth/AuthContext.jsx';
import { Button, Card, PageLoader } from '../../components/ui.jsx';
import { Logo } from '../../layout/AppShell.jsx';
import { fdatetime } from '../../lib/format.js';

/** Where the entrance QR leads. Members are asked to sign in first, then the scan is submitted once. */
export default function CheckIn() {
  const { user, loading } = useAuth();
  const [sp] = useSearchParams();
  const loc = useLocation();
  const token = sp.get('t');
  const [res, setRes] = useState(null);
  const [err, setErr] = useState('');
  const sent = useRef(false);
  useEffect(() => {
    if (!user || user.role !== 'client' || !token || sent.current) return;
    sent.current = true;
    api.post('/api/attendance/scan/', { token }).then((r) => setRes(r.data)).catch((e) => setErr(errMsg(e)));
  }, [user, token]);

  if (loading) return <PageLoader />;
  if (!user) return <Navigate to={`/login?portal=client&next=${encodeURIComponent(`/checkin${loc.search}`)}`} replace />;
  const out = res?.action === 'checked_out';
  return (
    <div className="mx-auto min-h-screen max-w-md px-4 py-8">
      <Logo className="mb-8" />
      <Card>
        {!token ? <Result icon={XCircle} tone="bad" title="No QR code found" text="Scan the entrance QR code with your camera, or use the scanner on the Attendance page." />
          : user.role !== 'client' ? <Result icon={XCircle} tone="bad" title="Members only" text="The entrance QR is for member check-in. Reception can check people in by member code." />
          : err ? <Result icon={XCircle} tone="bad" title="Could not check in" text={err} />
          : res ? <Result icon={out ? LogOut : CheckCircle2} tone="ok" title={out ? 'Checked out' : res.action === 'already_inside' ? 'You are already inside' : 'You are checked in'} text={fdatetime(out ? res.event.checked_out_at : res.event.checked_in_at)} />
          : <PageLoader text="Checking you in..." />}
        <Button as={Link} to={user.role === 'client' ? '/client/attendance' : `/${user.role}`} variant="secondary" className="mt-6 w-full">{user.role === 'client' ? 'Open my attendance' : 'Go to my dashboard'}</Button>
      </Card>
    </div>
  );
}

function Result({ icon: Icon, tone, title, text }) {
  return <div className="text-center"><Icon className={`mx-auto h-12 w-12 ${tone === 'ok' ? 'text-lime-400' : 'text-bad-400'}`} /><h1 className="h-display mt-3 text-3xl text-ink-100">{title}</h1><p className="mt-2 text-sm text-ink-300">{text}</p></div>;
}
