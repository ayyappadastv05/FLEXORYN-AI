import { Route, Routes } from 'react-router-dom';
import { Apple, Home, LifeBuoy, MessageCircle, Sparkles, Bell, Bot, Camera, CalendarCheck, CalendarDays, CreditCard, Dumbbell, LayoutDashboard, Megaphone, TrendingUp, UserCircle, UserRound, Wrench } from 'lucide-react';
import AppShell from '../../layout/AppShell.jsx';
import { PortalProvider, sharedRoutes } from '../PortalContext.jsx';
import { PageHeader } from '../../components/ui.jsx';
import EquipmentBoard from '../../pages/shared/EquipmentBoard.jsx';
import Dashboard from './pages/Dashboard.jsx';
import Membership from './pages/Membership.jsx';
import Workouts from './pages/Workouts.jsx';
import TrainerPage from './pages/Trainer.jsx';
import Sessions from './pages/Sessions.jsx';
import Progress from './pages/Progress.jsx';
import Reports from './pages/Reports.jsx';
import Attendance from './pages/Attendance.jsx';
import Photos from './pages/Photos.jsx';
import Nutrition from './pages/Nutrition.jsx';
import ProgressSummary from './pages/ProgressSummary.jsx';
import Chat from './pages/Chat.jsx';
import HomeWorkout from './pages/HomeWorkout.jsx';
import HomeExercise from './pages/HomeExercise.jsx';
import HomeLive from './pages/HomeLive.jsx';
import Support from '../../pages/shared/Support.jsx';
import SupportDetail from '../../pages/shared/SupportDetail.jsx';

const nav = [
  { to: '/client', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/client/workouts', label: 'Workouts', icon: Dumbbell, group: 'Training' },
  { to: '/client/home-workout', label: 'Home workout', icon: Home, group: 'Training' },
  { to: '/client/progress', label: 'Progress', icon: TrendingUp, group: 'Training' },
  { to: '/client/photos', label: 'Progress photos', icon: Camera, group: 'Training' },
  { to: '/client/nutrition', label: 'Nutrition', icon: Apple, group: 'Training' },
  { to: '/client/insights', label: 'Progress summary', icon: Sparkles, group: 'Training' },
  { to: '/client/trainer', label: 'My trainer', icon: UserRound, group: 'Training' },
  { to: '/client/chat', label: 'Messages', icon: MessageCircle, group: 'Training', chat: true },
  { to: '/client/sessions', label: 'Sessions', icon: CalendarDays, group: 'Training' },
  { to: '/client/attendance', label: 'Attendance', icon: CalendarCheck, group: 'Gym' },
  { to: '/client/membership', label: 'Membership', icon: CreditCard, group: 'Gym' },
  { to: '/client/equipment', label: 'Machine status', icon: Wrench, group: 'Gym' },
  { to: '/client/reports', label: 'My reports', icon: Megaphone, group: 'Gym' },
  { to: '/client/support', label: 'Support', icon: LifeBuoy, group: 'Gym' },
  { to: '/client/notifications', label: 'Notifications', icon: Bell, group: 'Account' },
  { to: '/client/assistant', label: 'Assistant', icon: Bot, group: 'Account' },
  { to: '/client/profile', label: 'Profile', icon: UserCircle, group: 'Account' },
];

export default function ClientPortal() {
  return (
    <PortalProvider base="/client">
      <AppShell nav={nav}>
        <Routes>
          <Route index element={<Dashboard />} />
          <Route path="workouts" element={<Workouts />} />
          <Route path="home-workout" element={<HomeWorkout />} />
          <Route path="home-workout/:slug" element={<HomeExercise />} />
          <Route path="home-workout/:slug/live" element={<HomeLive />} />
          <Route path="progress" element={<Progress />} />
          <Route path="photos" element={<Photos />} />
          <Route path="nutrition" element={<Nutrition />} />
          <Route path="insights" element={<ProgressSummary />} />
          <Route path="support" element={<Support />} />
          <Route path="support/:id" element={<SupportDetail />} />
          <Route path="chat" element={<Chat />} />
          <Route path="trainer" element={<TrainerPage />} />
          <Route path="sessions" element={<Sessions />} />
          <Route path="attendance" element={<Attendance />} />
          <Route path="membership" element={<Membership />} />
          <Route path="equipment" element={<EquipmentBoard canReport />} />
          <Route path="reports" element={<Reports />} />
          {sharedRoutes()}
          <Route path="*" element={<PageHeader title="Page not found" subtitle="That page does not exist in this portal." />} />
        </Routes>
      </AppShell>
    </PortalProvider>
  );
}
