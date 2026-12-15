import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

const ToastContext = createContext({ success() {}, error() {}, info() {} });
export const useToast = () => useContext(ToastContext);

const STYLE = {
  success: ['border-ok-500/50 bg-ok-500/10', CheckCircle2, 'text-ok-400'],
  error: ['border-bad-500/50 bg-bad-500/10', AlertTriangle, 'text-bad-400'],
  info: ['border-brand-500/50 bg-brand-500/10', Info, 'text-lime-300'],
};

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const id = useRef(0);
  const dismiss = useCallback((n) => setItems((xs) => xs.filter((x) => x.id !== n)), []);
  const push = useCallback((kind, text) => {
    const n = ++id.current;
    setItems((xs) => [...xs.slice(-3), { id: n, kind, text }]);
    setTimeout(() => dismiss(n), kind === 'error' ? 7000 : 4000);
  }, [dismiss]);
  const api = useMemo(() => ({ success: (t) => push('success', t), error: (t) => push('error', t), info: (t) => push('info', t) }), [push]);
  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-4 z-[100] flex flex-col items-center gap-2 px-4 sm:items-end sm:pr-6" role="status" aria-live="polite">
        {items.map((t) => {
          const [box, Icon, tone] = STYLE[t.kind];
          return (
            <div key={t.id} className={`pointer-events-auto flex w-full max-w-sm animate-fadeIn items-start gap-3 rounded-xl border px-4 py-3 text-sm text-ink-100 shadow-card backdrop-blur ${box} bg-navy-800`}>
              <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${tone}`} />
              <span className="flex-1">{t.text}</span>
              <button onClick={() => dismiss(t.id)} aria-label="Dismiss" className="text-ink-400 hover:text-ink-100"><X className="h-4 w-4" /></button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
