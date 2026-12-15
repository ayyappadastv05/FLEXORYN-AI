import { useCallback, useEffect, useRef, useState } from 'react';
import { Camera, CameraOff, Keyboard, X } from 'lucide-react';
import { Button, Input, Note } from './ui.jsx';

/** Pulls the token out of whatever a QR holds: a full link, a path, or the bare token. */
export function tokenFrom(text, marker) {
  const t = String(text || '').trim();
  if (!t) return '';
  try {
    const u = new URL(t, window.location.origin);
    if (marker === 'checkin') return u.searchParams.get('t') || '';
    const i = u.pathname.indexOf('/scan/');
    if (i >= 0) return u.pathname.slice(i + 6).split('/')[0];
  } catch { /* not a URL, fall through */ }
  return t;
}

/** The page a scanned or typed machine entry leads to: '48213' / '48 213' (the number under the QR) -> /machine/48213, a link or token -> /scan/<token>. '' if neither. */
export function machineTargetFrom(text) {
  const t = String(text || '').trim();
  const digits = t.replace(/[\s.-]/g, '');
  if (/^[\d\s.-]+$/.test(t)) return /^[1-9]\d{4}$/.test(digits) ? `/machine/${digits}` : '';   // only digits typed: it must be exactly a 5-digit number
  const token = tokenFrom(t);
  return token ? `/scan/${token}` : '';
}

/**
 * Camera QR scanner with clear fallbacks. It asks for the camera only when the person taps Start, never stores frames, and always offers
 * typing or pasting the code instead. Uses the browser's BarcodeDetector where it exists and the small jsQR decoder elsewhere.
 */
export default function QRScanner({ onResult, label = 'Scan the QR code', manualPlaceholder = 'Paste the link under the QR code', slowHint = '' }) {
  const video = useRef(null);
  const stream = useRef(null);
  const raf = useRef(0);
  const [state, setState] = useState('idle');   // idle | starting | scanning | denied | nocamera | insecure
  const [manual, setManual] = useState('');
  const [showManual, setShowManual] = useState(false);
  const [slow, setSlow] = useState(false);          // the camera has been on for a while and read nothing

  const stop = useCallback(() => {
    cancelAnimationFrame(raf.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }, []);
  useEffect(() => stop, [stop]);
  useEffect(() => {
    if (state !== 'scanning' || !slowHint) { setSlow(false); return undefined; }
    const t = setTimeout(() => { setSlow(true); setShowManual(true); }, 10000);
    return () => clearTimeout(t);
  }, [state, slowHint]);

  const start = async () => {
    if (!window.isSecureContext && !['localhost', '127.0.0.1'].includes(window.location.hostname)) { setState('insecure'); setShowManual(true); return; }
    if (!navigator.mediaDevices?.getUserMedia) { setState('nocamera'); setShowManual(true); return; }
    setState('starting');
    try {
      const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false });
      stream.current = s;
      const v = video.current; v.srcObject = s; await v.play();
      setState('scanning');
      const detector = 'BarcodeDetector' in window ? new window.BarcodeDetector({ formats: ['qr_code'] }) : null;
      const jsqr = detector ? null : (await import('jsqr')).default;
      const canvas = document.createElement('canvas'); const ctx = canvas.getContext('2d', { willReadFrequently: true });
      const tick = async () => {
        if (!stream.current) return;
        if (v.readyState >= 2) {
          let text = '';
          try {
            if (detector) { const r = await detector.detect(v); text = r[0]?.rawValue || ''; }
            else { canvas.width = v.videoWidth; canvas.height = v.videoHeight; ctx.drawImage(v, 0, 0); const d = ctx.getImageData(0, 0, canvas.width, canvas.height); text = jsqr(d.data, d.width, d.height)?.data || ''; }
          } catch { /* a bad frame is not fatal */ }
          if (text) { stop(); setState('idle'); onResult(text); return; }
        }
        raf.current = requestAnimationFrame(tick);
      };
      raf.current = requestAnimationFrame(tick);
    } catch (e) {
      stop();
      setState(e?.name === 'NotAllowedError' || e?.name === 'SecurityError' ? 'denied' : 'nocamera');
      setShowManual(true);
    }
  };

  const msg = {
    denied: 'Camera access was blocked. Allow the camera for this site in your browser settings, or type the code below.',
    nocamera: 'No usable camera was found on this device. Type or paste the code below, or scan with your phone camera app.',
    insecure: 'The camera only works on a secure (https) page. Type or paste the code below, or scan with your phone camera app.',
  }[state];

  return (
    <div className="space-y-3">
      {state === 'scanning' || state === 'starting' ? (
        <div className="relative overflow-hidden rounded-3xl border border-brand-500/60 bg-black">
          <video ref={video} playsInline muted className="aspect-square w-full object-cover" aria-label="Camera preview" />
          <div className="pointer-events-none absolute inset-8 rounded-2xl border-2 border-brand-400/80" />
          <button type="button" onClick={() => { stop(); setState('idle'); }} className="absolute right-3 top-3 rounded-full bg-black/70 p-2 text-white" aria-label="Stop camera"><X className="h-4 w-4" /></button>
          <p className="absolute inset-x-0 bottom-3 text-center text-xs font-semibold text-ink-100">{state === 'starting' ? 'Starting camera...' : 'Point the camera at the QR code'}</p>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button icon={Camera} onClick={start}>{label}</Button>
          <Button variant="secondary" icon={Keyboard} onClick={() => setShowManual((s) => !s)}>Enter code instead</Button>
        </div>
      )}
      {msg && <Note tone="orange" icon={CameraOff}>{msg}</Note>}
      {slow && state === 'scanning' && <Note tone="blue" icon={Keyboard}>{slowHint}</Note>}
      {showManual && (state !== 'scanning' || slow) && (
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (manual.trim()) onResult(manual.trim()); }}>
          <Input value={manual} onChange={(e) => setManual(e.target.value)} placeholder={manualPlaceholder} aria-label="QR code text or 5-digit number" data-testid="manual-code" autoComplete="off" />
          <Button type="submit" variant="secondary">Go</Button>
        </form>
      )}
    </div>
  );
}
