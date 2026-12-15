import { Monitor, Moon, Sun } from 'lucide-react';
import { useTheme } from './ThemeContext.jsx';

/** One tap switches between dark and light. */
export default function ThemeToggle({ className = '' }) {
  const { theme, toggle } = useTheme();
  const next = theme === 'dark' ? 'light' : 'dark';
  return (
    <button type="button" onClick={toggle} data-testid="theme-toggle" aria-label={`Switch to ${next} theme`} title={`Switch to ${next} theme`}
      className={`inline-flex h-10 w-10 items-center justify-center rounded-full border border-navy-500/70 text-ink-200 transition hover:border-brand-500 hover:text-lime-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-400/70 ${className}`}>
      {theme === 'dark' ? <Sun className="h-[18px] w-[18px]" aria-hidden="true" /> : <Moon className="h-[18px] w-[18px]" aria-hidden="true" />}
    </button>
  );
}

/** Dark / Light / Auto choice for the profile page. */
export function ThemePicker() {
  const { mode, setMode } = useTheme();
  const opts = [['dark', 'Dark', Moon], ['light', 'Light', Sun], ['auto', 'Auto', Monitor]];
  return (
    <div role="radiogroup" aria-label="Theme" className="grid grid-cols-3 gap-2 sm:max-w-md">
      {opts.map(([k, label, Icon]) => (
        <button key={k} type="button" role="radio" aria-checked={mode === k} data-testid={`theme-${k}`} onClick={() => setMode(k)}
          className={`flex flex-col items-center gap-1.5 rounded-2xl border px-3 py-3 text-sm font-semibold transition ${mode === k ? 'border-brand-500 bg-brand-500/20 text-ink-100 ring-1 ring-brand-500/40' : 'border-navy-500 text-ink-300 hover:border-brand-500/60'}`}>
          <Icon className="h-5 w-5" aria-hidden="true" />{label}
        </button>
      ))}
    </div>
  );
}
