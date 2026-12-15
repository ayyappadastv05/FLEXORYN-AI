import { Route, Routes } from 'react-router-dom';
import { LifeBuoy, MessageCircle, Bell, BookOpen, Bot, CalendarDays, ClipboardCheck, ClipboardList, LayoutDashboard, MessageSquareHeart, UserCircle, Users, Wrench } from 'lucide-react';
import AppShell from '../../layout/AppShell.jsx';
import { PortalProvider, sharedRoutes } from '../PortalContext.jsx';
import { PageHeader } from '../../components/ui.jsx';
import EquipmentBoard from '../../pages/shared/EquipmentBoard.jsx';
import Dashboard from './pages/Dashboard.jsx';
import Clients from './pages/Clients.jsx';
import ClientDetail from './pages/ClientDetail.jsx';
import Plans from './pages/Plans.jsx';
import PlanDetail from './pages/PlanDetail.jsx';
import Adaptations from './pages/Adaptations.jsx';
import AdaptationDetail from './pages/AdaptationDetail.jsx';
import Exercises from './pages/Exercises.jsx';
import Feedback from './pages/Feedback.jsx';
import Messages from './pages/Messages.jsx';
import Support from '../../pages/shared/Support.jsx';
import SupportDetail from '../../pages/shared/SupportDetail.jsx';
import Sessions from './pages/Sessions.jsx';

const nav = [
  { to: '/trainer', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/trainer/clients', label: 'My clients', icon: Users, group: 'Coaching' },
  { to: '/trainer/messages', label: 'Messages', icon: MessageCircle, group: 'Coaching', chat: true },
  { to: '/trainer/plans', label: 'Workout plans', icon: ClipboardList, group: 'Coaching' },
  { to: '/trainer/adaptations', label: 'Plan changes', icon: ClipboardCheck, group: 'Coaching' },
  { to: '/trainer/exercises', label: 'Exercise library', icon: BookOpen, group: 'Coaching' },
  { to: '/trainer/sessions', label: 'Sessions', icon: CalendarDays, group: 'Coaching' },
  { to: '/trainer/feedback', label: 'Client feedback', icon: MessageSquareHeart, group: 'Coaching' },
  { to: '/trainer/support', label: 'Support tickets', icon: LifeBuoy, group: 'Coaching' },
  { to: '/trainer/equipment', label: 'Machine status', icon: Wrench, group: 'Gym' },
  { to: '/trainer/notifications', label: 'Notifications', icon: Bell, group: 'Account' },
  { to: '/trainer/assistant', label: 'Assistant', icon: Bot, group: 'Account' },
  { to: '/trainer/profile', label: 'Profile', icon: UserCircle, group: 'Account' },
];

export default function TrainerPortal() {
  return (
    <PortalProvider base="/trainer">
      <AppShell nav={nav}>
        <Routes>
          <Route index element={<Dashboard />} />
          <Route path="clients" element={<Clients />} />
          <Route path="clients/:id" element={<ClientDetail />} />
          <Route path="plans" element={<Plans />} />
          <Route path="plans/:id" element={<PlanDetail />} />
          <Route path="adaptations" element={<Adaptations />} />
          <Route path="adaptations/:id" element={<AdaptationDetail />} />
          <Route path="exercises" element={<Exercises />} />
          <Route path="sessions" element={<Sessions />} />
          <Route path="feedback" element={<Feedback />} />
          <Route path="messages" element={<Messages />} />
          <Route path="support" element={<Support />} />
          <Route path="support/:id" element={<SupportDetail />} />
          <Route path="equipment" element={<EquipmentBoard subtitle="Machines that are down affect your clients' plans. Suggested substitutes appear under Plan changes." />} />
          {sharedRoutes()}
          <Route path="*" element={<PageHeader title="Page not found" subtitle="That page does not exist in this portal." />} />
        </Routes>
      </AppShell>
    </PortalProvider>
  );
}
