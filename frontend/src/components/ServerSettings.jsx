import { useState } from 'react';
import axios from 'axios';
import { Server } from 'lucide-react';
import { apiBase } from '../api/client.js';
import { isNative } from '../lib/native.js';
import { Button, Input, Note } from './ui.jsx';

const clean = (v) => v.trim().replace(/\/+$/, '');

/** Android app only: the phone has no "same address as the page", so the person types where their Flexoryn AI server is once.
 *  The address is checked before it is saved so a typo cannot lock anyone out. */
export default function ServerSettings() {
  const [open, setOpen] = useState(!apiBase.get());
  const [value, setValue] = useState(apiBase.get());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  if (!isNative()) return null;

  const save = async (e) => {
    e.preventDefault();
    const url = clean(value);
    if (!/^https?:\/\/[^\s/]+/i.test(url)) { setErr('Start with http:// or https://, for example http://192.168.1.10:8000'); return; }
    setBusy(true); setErr('');
    try {
      const r = await axios.get(`${url}/api/health/`, { timeout: 8000 });
      if (r.status !== 200) throw new Error('bad');
      apiBase.set(url);
      window.location.reload();
    } catch {
      setErr('Could not reach a Flexoryn AI server at that address. Check the address, that the server is running, and that your phone is on the same Wi-Fi.');
    } finally { setBusy(false); }
  };

  return (
    <div className="mt-5">
      {!open ? (
        <p className="flex items-center justify-center gap-2 text-xs text-ink-400"><Server className="h-3.5 w-3.5" />Server: <span className="font-mono text-ink-300">{apiBase.get()}</span>
          <button className="text-lime-300 hover:underline" onClick={() => setOpen(true)}>Change</button></p>
      ) : (
        <Note tone="blue" title={apiBase.get() ? 'Server address' : 'Connect to your server'}>
          <form onSubmit={save} className="mt-2 space-y-2">
            <p className="text-xs text-ink-300">Enter the address of your Flexoryn AI server. On the same Wi-Fi as the computer running it, use that computer's address, for example http://192.168.1.10:8000.</p>
            <Input value={value} onChange={(e) => setValue(e.target.value)} placeholder="http://192.168.1.10:8000" inputMode="url" autoCapitalize="none" autoCorrect="off" aria-label="Server address" />
            {err && <p className="text-xs text-bad-400" role="alert">{err}</p>}
            <div className="flex gap-2"><Button type="submit" size="sm" loading={busy}>Save and connect</Button>{apiBase.get() && <Button size="sm" variant="secondary" onClick={() => setOpen(false)}>Cancel</Button>}</div>
          </form>
        </Note>
      )}
    </div>
  );
}
