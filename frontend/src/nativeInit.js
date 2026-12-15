// Runs only inside the Android app: dark status bar, splash screen hand-off, and the hardware Back button.
import { App } from '@capacitor/app';
import { SplashScreen } from '@capacitor/splash-screen';

export default async function nativeInit() {
  // the splash must always be dismissed, even if a plugin below fails
  try { await SplashScreen.hide(); } catch { /* already hidden */ }
  // the status bar colour is set by theme/ThemeContext.jsx so it follows the chosen theme
  // Back goes to the previous screen; on the first screen of a portal it leaves the app instead of signing the person out
  try { await App.addListener('backButton', ({ canGoBack }) => { if (canGoBack && window.history.length > 1) window.history.back(); else App.exitApp(); }); } catch { /* plugin unavailable: the system Back button keeps its default */ }
}
