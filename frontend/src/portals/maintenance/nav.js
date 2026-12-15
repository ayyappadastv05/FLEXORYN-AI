import { AlertTriangle, BookOpen, CalendarClock, Gauge, Dumbbell, History, LayoutDashboard, Package, ShieldAlert, Wrench } from 'lucide-react';

/** Equipment/maintenance sidebar entries. The maintenance portal uses all of them; the admin portal can spread
 *  `maintenanceNav('/admin')` (or filter it) into its own nav. `group` labels the sidebar section. */
export const maintenanceNav = (base, { group = 'Maintenance' } = {}) => [
  { to: `${base}/equipment`, label: 'Equipment', icon: Dumbbell, group },
  { to: `${base}/faults`, label: 'Fault queue', icon: AlertTriangle, group },
  { to: `${base}/tasks`, label: 'Repair tasks', icon: Wrench, group },
  { to: `${base}/parts`, label: 'Spare parts', icon: Package, group },
  { to: `${base}/preventive`, label: 'Preventive plans', icon: CalendarClock, group },
  { to: `${base}/downtime`, label: 'Downtime', icon: Gauge, group },
  { to: `${base}/risk`, label: 'Risk board', icon: ShieldAlert, group },
  { to: `${base}/manuals`, label: 'Manuals', icon: BookOpen, group },
  { to: `${base}/history`, label: 'History', icon: History, group },
];

/** Dashboard entry for the maintenance portal itself. */
export const maintenanceHome = (base) => ({ to: base, label: 'Dashboard', icon: LayoutDashboard, end: true });
