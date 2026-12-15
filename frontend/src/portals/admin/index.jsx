import { Route, Routes } from 'react-router-dom';
import { LifeBuoy, Bell, Bot, CalendarCheck, ClipboardCheck, CreditCard, GitPullRequest, IdCard, Megaphone, Receipt, ScrollText, Settings as Cog, Tags, UserCircle, UserCog, Users, FileSpreadsheet } from 'lucide-react';
import AppShell from '../../layout/AppShell.jsx';
import { PortalProvider, sharedRoutes } from '../PortalContext.jsx';
import { PageHeader } from '../../components/ui.jsx';
import { maintenanceNav, maintenanceHome } from '../maintenance/nav.js';
import { maintenanceRoutes } from '../maintenance/routes.jsx';
import Dashboard from './pages/Dashboard.jsx';
import Members from './pages/Members.jsx';
import Staff from './pages/Staff.jsx';
import Memberships from './pages/Memberships.jsx';
import Plans from './pages/Plans.jsx';
import Payments from './pages/Payments.jsx';
import Approvals from './pages/Approvals.jsx';
import Workflow from './pages/Workflow.jsx';
import Reports from './pages/Reports.jsx';
import Audit from './pages/Audit.jsx';
import Broadcast from './pages/Broadcast.jsx';
import Settings from './pages/Settings.jsx';
import Attendance from './pages/Attendance.jsx';
import Support from '../../pages/shared/Support.jsx';
import SupportDetail from '../../pages/shared/SupportDetail.jsx';

const BASE = '/admin';
const nav = [
  maintenanceHome(BASE),
  { to: '/admin/workflow', label: 'Workflow tracker', icon: GitPullRequest, group: 'Overview' },
  { to: '/admin/approvals', label: 'Repair approvals', icon: ClipboardCheck, group: 'Overview' },
  { to: '/admin/members', label: 'Members', icon: Users, group: 'People' },
  { to: '/admin/staff', label: 'Staff accounts', icon: UserCog, group: 'People' },
  { to: '/admin/attendance', label: 'Attendance', icon: CalendarCheck, group: 'People' },
  { to: '/admin/support', label: 'Support tickets', icon: LifeBuoy, group: 'People' },
  { to: '/admin/memberships', label: 'Memberships', icon: IdCard, group: 'Money' },
  { to: '/admin/payments', label: 'Payments', icon: Receipt, group: 'Money' },
  { to: '/admin/plans', label: 'Plans and offers', icon: Tags, group: 'Money' },
  ...maintenanceNav(BASE, { group: 'Equipment' }),
  { to: '/admin/reports', label: 'Reports', icon: FileSpreadsheet, group: 'Administration' },
  { to: '/admin/broadcast', label: 'Announcements', icon: Megaphone, group: 'Administration' },
  { to: '/admin/audit', label: 'Audit log', icon: ScrollText, group: 'Administration' },
  { to: '/admin/settings', label: 'Settings', icon: Cog, group: 'Administration' },
  { to: '/admin/notifications', label: 'Notifications', icon: Bell, group: 'Account' },
  { to: '/admin/assistant', label: 'Assistant', icon: Bot, group: 'Account' },
  { to: '/admin/profile', label: 'Profile', icon: UserCircle, group: 'Account' },
];

export default function AdminPortal() {
  return (
    <PortalProvider base={BASE}>
      <AppShell nav={nav}>
        <Routes>
          <Route index element={<Dashboard />} />
          <Route path="workflow" element={<Workflow />} />
          <Route path="approvals" element={<Approvals />} />
          <Route path="members" element={<Members />} />
          <Route path="staff" element={<Staff />} />
          <Route path="attendance" element={<Attendance />} />
          <Route path="support" element={<Support />} />
          <Route path="support/:id" element={<SupportDetail />} />
          <Route path="memberships" element={<Memberships />} />
          <Route path="payments" element={<Payments />} />
          <Route path="plans" element={<Plans />} />
          <Route path="reports" element={<Reports />} />
          <Route path="broadcast" element={<Broadcast />} />
          <Route path="audit" element={<Audit />} />
          <Route path="settings" element={<Settings />} />
          {sharedRoutes()}
          {maintenanceRoutes()}
          <Route path="*" element={<PageHeader title="Page not found" subtitle="That page does not exist in the admin portal." />} />
        </Routes>
      </AppShell>
    </PortalProvider>
  );
}
