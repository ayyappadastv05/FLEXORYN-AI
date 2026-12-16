import { useEffect, useState } from 'react';
import { ArrowLeft, RefreshCw, ShieldCheck } from 'lucide-react';
import { Button, Field, Input, Note } from './ui.jsx';

/** The "enter your code" step shared by sign in and sign up. */
export default function OtpBox({ destination, length = 6, resendSeconds = 30, demoCode, live, error, busy, submitLabel = 'Verify and continue', onSubmit, onResend, onBack }) {
  const [code, setCode] = useState('');
  const [left, setLeft] = useState(resendSeconds);
  useEffect(() => { setLeft(resendSeconds); }, [resendSeconds, demoCode, destination]);
  useEffect(() => { if (left <= 0) return undefined; const t = setTimeout(() => setLeft((n) => n - 1), 1000); return () => clearTimeout(t); }, [left]);
  const ready = code.length === length;
  return (
    <form onSubmit={(e) => { e.preventDefault(); if (ready) onSubmit(code); }} className="space-y-4" noValidate>
      {live === false ? (
        <Note tone="orange" title="No email was sent">
          <span data-testid="not-live">An email could not be sent to <b data-testid="otp-destination">{destination}</b> right now (this server's email is not set up or not reachable).
          {demoCode ? ' Use the demo code below.' : ' The administrator can read the code in the backend window, or set up sending (docs/EMAIL_SMTP_SETUP.md).'}</span>
        </Note>
      ) : (
        <p className="text-sm text-ink-300">We sent a {length}-digit code to <b className="text-ink-100" data-testid="otp-destination">{destination}</b>. Enter it below.</p>
      )}
      {demoCode && <Note tone="orange" title="Demo mode"><span data-testid="demo-code">Your code is <b className="font-mono text-base tracking-widest">{demoCode}</b></span>. A live server sends it by email and never shows it here.</Note>}
      <Field label="One-time code">{(id) => (
        <Input id={id} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, length))} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]*"
               maxLength={length} autoFocus placeholder={'0'.repeat(length)} className="text-center font-mono text-2xl" aria-label="One-time code" />
      )}</Field>
      {error && <p className="rounded-xl border border-bad-500/40 bg-bad-500/10 px-3 py-2 text-sm text-bad-400" role="alert">{error}</p>}
      <Button type="submit" icon={ShieldCheck} loading={busy} disabled={!ready} className="w-full">{submitLabel}</Button>
      <p className="text-xs text-ink-500" data-testid="otp-help">No code? It can take a minute. Check the spam folder, and use the email saved on your account. A code is only sent to a registered email, so if this is your first visit, go back and Sign up first.</p>
      <div className="flex items-center justify-between text-sm">
        <button type="button" onClick={onBack} className="inline-flex items-center gap-1 text-ink-400 hover:text-ink-100"><ArrowLeft className="h-3.5 w-3.5" />Change</button>
        <button type="button" onClick={() => { setCode(''); onResend(); }} disabled={left > 0 || busy} className="inline-flex items-center gap-1 font-semibold text-lime-300 hover:text-ink-100 disabled:cursor-not-allowed disabled:text-ink-500">
          <RefreshCw className="h-3.5 w-3.5" />{left > 0 ? `Send again in ${left}s` : 'Send again'}
        </button>
      </div>
    </form>
  );
}
