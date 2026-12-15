import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { isNative } from '../lib/native.js';

/** Dark / Light / Auto theme. The choice is remembered on this device; dark is the default. */
export const THEME_KEY = 'flexoryn.theme';
const MODES = ['dark', 'light', 'auto'];
const COLORS = { dark: '#050505', light: '#f1f3eb' };

const read = () => { try { const m = localStorage.getItem(THEME_KEY); return MODES.includes(m) ? m : 'dark'; } catch { return 'dark'; } };
const systemLight = () => typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches;
const resolve = (mode) => (mode === 'auto' ? (systemLight() ? 'light' : 'dark') : mode);

const ThemeContext = createContext({ mode: 'dark', theme: 'dark', setMode() {}, toggle() {} });
export const useTheme = () => useContext(ThemeContext);

async function paintNativeBars(theme) {
  if (!isNative()) return;
  try {
    const { StatusBar, Style } = await import('@capacitor/status-bar');
    await StatusBar.setStyle({ style: theme === 'dark' ? Style.Dark : Style.Light });
    await StatusBar.setBackgroundColor({ color: COLORS[theme] });
  } catch { /* the phone does not support it: harmless */ }
}

export function ThemeProvider({ children }) {
  const [mode, setModeState] = useState(read);
  const [theme, setTheme] = useState(() => resolve(read()));

  // follow the phone/computer setting live while the mode is "auto"
  useEffect(() => {
    if (mode !== 'auto' || !window.matchMedia) { setTheme(resolve(mode)); return undefined; }
    const mq = window.matchMedia('(prefers-color-scheme: light)');
    const on = () => setTheme(mq.matches ? 'light' : 'dark');
    on(); mq.addEventListener?.('change', on);
    return () => mq.removeEventListener?.('change', on);
  }, [mode]);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', COLORS[theme]);
    paintNativeBars(theme);
  }, [theme]);

  // keep several open tabs in step
  useEffect(() => {
    const on = (e) => { if (e.key === THEME_KEY) setModeState(read()); };
    window.addEventListener('storage', on);
    return () => window.removeEventListener('storage', on);
  }, []);

  const setMode = useCallback((m) => {
    if (!MODES.includes(m)) return;
    try { localStorage.setItem(THEME_KEY, m); } catch { /* private window: works for this visit only */ }
    setModeState(m);
  }, []);
  const toggle = useCallback(() => setMode(theme === 'dark' ? 'light' : 'dark'), [theme, setMode]);
  const value = useMemo(() => ({ mode, theme, setMode, toggle }), [mode, theme, setMode, toggle]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}
