import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { homeFor, useAuth } from './auth/AuthContext.jsx';
import { PageLoader } from './components/ui.jsx';
import Landing from './pages/public/Landing.jsx';
import { isNative } from './lib/native.js';
import Login from './pages/public/Login.jsx';
import Register from './pages/public/Register.jsx';
import Scan from './pages/shared/Scan.jsx';
import CheckIn from './pages/shared/CheckIn.jsx';

const portals = { client: lazy(() => import('./portals/client/index.jsx')), trainer: lazy(() => import('./portals/trainer/index.jsx')), maintenance: lazy(() => import('./portals/maintenance/index.jsx')), admin: lazy(() => import('./portals/admin/index.jsx')) };

/** Only the matching role gets in. Anyone else goes to sign in (no session) or to their own portal. */
function Guard({ role, children }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <PageLoader text="Checking your session..." />;
  if (!user) return <Navigate to={`/login?portal=${role}&next=${encodeURIComponent(loc.pathname)}`} replace />;
  if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  return children;
}

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/" element={isNative() ? <Navigate to="/login" replace /> : <Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/scan/:token" element={<Scan />} />
        <Route path="/machine/:code" element={<Scan />} />
        <Route path="/checkin" element={<CheckIn />} />
        {Object.entries(portals).map(([role, Portal]) => <Route key={role} path={`/${role}/*`} element={<Guard role={role}><Portal /></Guard>} />)}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
