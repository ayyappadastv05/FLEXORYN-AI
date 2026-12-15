import { Route, Routes } from 'react-router-dom';
import { Bell, Bot, UserCircle } from 'lucide-react';
import AppShell from '../../layout/AppShell.jsx';
import { PortalProvider, sharedRoutes } from '../PortalContext.jsx';
import { PageHeader } from '../../components/ui.jsx';
import Dashboard from './pages/Dashboard.jsx';
import { maintenanceHome, maintenanceNav } from './nav.js';
import { maintenanceRoutes } from './routes.jsx';

const nav = [
  maintenanceHome('/maintenance'),
  ...maintenanceNav('/maintenance', { group: 'Work' }),
  { to: '/maintenance/notifications', label: 'Notifications', icon: Bell, group: 'Account' },
  { to: '/maintenance/assistant', label: 'Assistant', icon: Bot, group: 'Account' },
  { to: '/maintenance/profile', label: 'Profile', icon: UserCircle, group: 'Account' },
];

export default function MaintenancePortal() {
  return (
    <PortalProvider base="/maintenance">
      <AppShell nav={nav}>
        <Routes>
          <Route index element={<Dashboard />} />
          {maintenanceRoutes()}
          {sharedRoutes()}
          <Route path="*" element={<PageHeader title="Page not found" subtitle="That page does not exist in this portal." />} />
        </Routes>
      </AppShell>
    </PortalProvider>
  );
}
