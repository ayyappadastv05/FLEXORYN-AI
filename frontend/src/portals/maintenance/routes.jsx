import { Route } from 'react-router-dom';
import EquipmentList from './pages/EquipmentList.jsx';
import EquipmentDetail from './pages/EquipmentDetail.jsx';
import Faults from './pages/Faults.jsx';
import FaultDetail from './pages/FaultDetail.jsx';
import Tasks from './pages/Tasks.jsx';
import TaskDetail from './pages/TaskDetail.jsx';
import Parts from './pages/Parts.jsx';
import Preventive from './pages/Preventive.jsx';
import Risk from './pages/Risk.jsx';
import Manuals from './pages/Manuals.jsx';
import History from './pages/History.jsx';
import Downtime from './pages/Downtime.jsx';

/** Routes shared by the Maintenance portal (/maintenance/*) and the Admin portal (/admin/*).
 *  Pages build links with usePortal().base and gate admin-only actions with useAuth().role === 'admin'. */
export const maintenanceRoutes = () => (
  <>
    <Route path="equipment" element={<EquipmentList />} />
    <Route path="equipment/:id" element={<EquipmentDetail />} />
    <Route path="faults" element={<Faults />} />
    <Route path="faults/:id" element={<FaultDetail />} />
    <Route path="tasks" element={<Tasks />} />
    <Route path="tasks/:id" element={<TaskDetail />} />
    <Route path="parts" element={<Parts />} />
    <Route path="preventive" element={<Preventive />} />
    <Route path="downtime" element={<Downtime />} />
    <Route path="risk" element={<Risk />} />
    <Route path="manuals" element={<Manuals />} />
    <Route path="history" element={<History />} />
  </>
);
