import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, tokens } from '../api/client.js';

const AuthContext = createContext(null);
export const ROLES = ['client', 'trainer', 'maintenance', 'admin'];
export const ROLE_LABEL = { client: 'Member', trainer: 'Trainer', maintenance: 'Maintenance', admin: 'Admin' };
export const homeFor = (role) => `/${role}`;

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(tokens.get()));

  useEffect(() => {
    if (!tokens.get()) { setLoading(false); return; }
    api.get('/api/me/').then((r) => setUser(r.data)).catch(() => tokens.clear()).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    const out = () => setUser(null);
    window.addEventListener('fitnexa:logout', out);
    return () => window.removeEventListener('fitnexa:logout', out);
  }, []);

  const start = (data) => { tokens.set({ access: data.access, refresh: data.refresh }); setUser(data.user); return data.user; };
  const login = useCallback(async (email, password, portal) => start((await api.post('/api/auth/login/', { email, password, ...(portal ? { portal } : {}) })).data), []);
  const registerPassword = useCallback(async (body) => start((await api.post('/api/auth/register/', body)).data), []);
  // Code sign-in and sign-up (by email). Nothing is signed in until the server accepts the code.
  const otpRequest = useCallback(async (identifier) => (await api.post('/api/auth/otp/request/', { identifier })).data, []);
  const otpVerify = useCallback(async (identifier, code, portal) => start((await api.post('/api/auth/otp/verify/', { identifier, code, ...(portal ? { portal } : {}) })).data), []);
  const registerRequest = useCallback(async (body) => (await api.post('/api/auth/otp/register/request/', body)).data, []);
  const registerVerify = useCallback(async (body) => start((await api.post('/api/auth/otp/register/', body)).data), []);
  const googleLogin = useCallback(async (credential) => start((await api.post('/api/auth/google/', { credential })).data), []);
  const demoLogin = useCallback(async (role) => start((await api.post('/api/auth/demo-login/', { role })).data), []);
  const logout = useCallback(async () => {
    const t = tokens.get();
    try { if (t?.refresh) await api.post('/api/auth/logout/', { refresh: t.refresh }); } catch { /* already invalid */ }
    tokens.clear(); setUser(null);
  }, []);
  const refreshUser = useCallback(async () => { const r = await api.get('/api/me/'); setUser(r.data); return r.data; }, []);

  const value = useMemo(() => ({ user, loading, login, registerPassword, otpRequest, otpVerify, registerRequest, registerVerify, googleLogin, demoLogin, logout, refreshUser, role: user?.role }), [user, loading, login, registerPassword, otpRequest, otpVerify, registerRequest, registerVerify, googleLogin, demoLogin, logout, refreshUser]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
