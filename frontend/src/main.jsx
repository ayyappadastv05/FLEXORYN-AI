import React, { useEffect, useState } from 'react';
import { isNative } from './lib/native.js';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App.jsx';
import { AuthProvider } from './auth/AuthContext.jsx';
import { ThemeProvider } from './theme/ThemeContext.jsx';
import { ToastProvider } from './components/Toast.jsx';
import '@fontsource-variable/hanken-grotesk';
import './index.css';

function BrandSplash({ children }) {
  const [visible, setVisible] = useState(true);
  useEffect(() => {
    const timer = window.setTimeout(() => setVisible(false), isNative() ? 1500 : 850);
    return () => window.clearTimeout(timer);
  }, []);
  return <>
    {children}
    {visible && <div className="fixed inset-0 z-[99999] flex flex-col items-center justify-center bg-[#050505] text-center" aria-label="Flexoryn AI loading">
      <div className="relative mb-7 flex h-48 w-48 items-center justify-center">
        <div className="absolute inset-0 rounded-full border border-[#C6FF00]/35 shadow-[0_0_55px_rgba(198,255,0,.16)]" />
        <img src="/brand-mark.svg" alt="" className="relative h-44 w-44 object-contain drop-shadow-[0_0_22px_rgba(198,255,0,.32)]" />
      </div>
      <div className="text-4xl font-black italic tracking-tight text-white">FLEXORYN <span className="text-[#C6FF00]">AI</span></div>
      <div className="mt-3 text-[10px] font-bold tracking-[.35em] text-[#C6FF00]">TRAIN • TRACK • TRANSFORM</div>
      <div className="mt-12 h-1 w-36 overflow-hidden rounded-full bg-white/10"><div className="h-full w-1/2 animate-pulse rounded-full bg-[#C6FF00]" /></div>
    </div>}
  </>;
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <BrandSplash><App /></BrandSplash>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </BrowserRouter>
  </React.StrictMode>
);

if ('serviceWorker' in navigator && import.meta.env.PROD && !isNative()) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => {}); });
}
if (isNative()) import('./nativeInit.js').then((m) => m.default());
