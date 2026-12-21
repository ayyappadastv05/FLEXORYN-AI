import { useEffect, useState } from 'react';
import { api } from '../api/client.js';

const FALLBACK = { demo_mode: false, email_live: false, password_login: true, google_client_id: '555646210630-t8igh3au71hdqpmosrrkhge039ttdhjl.apps.googleusercontent.com', otp: { length: 6, ttl_seconds: 300, resend_seconds: 30 }, demo_accounts: [] };

/** What the sign-in screens may offer (demo mode, whether email codes are really sent). Asked once per page load. */
export default function useAuthConfig() {
  const [config, setConfig] = useState(null);
  useEffect(() => {
    let alive = true;
    api.get('/api/auth/config/').then((r) => alive && setConfig({ ...FALLBACK, ...r.data, google_client_id: r.data?.google_client_id || FALLBACK.google_client_id })).catch(() => alive && setConfig(FALLBACK));
    return () => { alive = false; };
  }, []);
  return config;
}
