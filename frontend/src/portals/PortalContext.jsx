import { createContext, useContext } from 'react';
import { Route } from 'react-router-dom';
import Notifications from '../pages/shared/Notifications.jsx';
import Assistant from '../pages/shared/Assistant.jsx';
import Profile from '../pages/shared/Profile.jsx';

const Ctx = createContext({ base: '', role: '' });
/** base is the URL prefix of the portal the page is shown in ('/maintenance' or '/admin'), so shared pages build correct links. */
export const PortalProvider = ({ base, children }) => <Ctx.Provider value={{ base, role: base.replace('/', '') }}>{children}</Ctx.Provider>;
export const usePortal = () => useContext(Ctx);

/** Routes every portal has: notifications, assistant, profile. */
export const sharedRoutes = () => (
  <>
    <Route path="notifications" element={<Notifications />} />
    <Route path="assistant" element={<Assistant />} />
    <Route path="profile" element={<Profile />} />
  </>
);
