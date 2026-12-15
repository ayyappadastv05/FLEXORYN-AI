import { useEffect, useState } from 'react';
import { Download, Share, X } from 'lucide-react';
import { Button } from './ui.jsx';

const KEY = 'flexoryn.installDismissed';
const get = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const set = () => { try { localStorage.setItem(KEY, '1'); } catch { /* private mode: it just shows again */ } };
import { isNative } from '../lib/native.js';
const standalone = () => isNative() || window.matchMedia?.('(display-mode: standalone)').matches || window.navigator.standalone === true;

/** A small "add to home screen" card. Chrome and Android give us an install event; iPhone only allows the Share menu, so we explain that instead. */
export default function InstallPrompt() {
  const [evt, setEvt] = useState(null);
  const [hidden, setHidden] = useState(() => get() === '1' || standalone());
  useEffect(() => {
    const on = (e) => { e.preventDefault(); setEvt(e); };
    window.addEventListener('beforeinstallprompt', on);
    const done = () => setHidden(true);
    window.addEventListener('appinstalled', done);
    return () => { window.removeEventListener('beforeinstallprompt', on); window.removeEventListener('appinstalled', done); };
  }, []);
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.MSStream;
  if (hidden || (!evt && !ios)) return null;
  const dismiss = () => { set(); setHidden(true); };
  return (
    <div className="mx-3 mb-3 rounded-2xl border border-brand-500/40 bg-brand-500/10 p-3 text-xs text-ink-200" role="region" aria-label="Install the app">
      <div className="flex items-start justify-between gap-2"><p className="font-semibold text-ink-100">Install Flexoryn</p><button type="button" onClick={dismiss} aria-label="Dismiss" className="rounded p-0.5 text-ink-400 hover:text-ink-100"><X className="h-4 w-4" /></button></div>
      {evt ? (
        <><p className="mt-1">Add it to your home screen for one-tap check-in.</p><Button size="sm" className="mt-2" icon={Download} onClick={async () => { evt.prompt(); await evt.userChoice.catch(() => null); setEvt(null); }}>Install</Button></>
      ) : <p className="mt-1 flex flex-wrap items-center gap-1">Tap <Share className="inline h-3.5 w-3.5" /> Share, then "Add to Home Screen".</p>}
    </div>
  );
}
