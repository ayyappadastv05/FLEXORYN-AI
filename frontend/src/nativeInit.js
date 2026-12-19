// Runs only inside the Android app: dark status bar and the hardware Back button.
import { App } from '@capacitor/app';

export default async function nativeInit() {
  // the status bar colour is set by theme/ThemeContext.jsx so it follows the chosen theme
  // Back goes to the previous screen; on the first screen of a portal it leaves the app instead of signing the person out
  try { await App.addListener('backButton', ({ canGoBack }) => { if (canGoBack && window.history.length > 1) window.history.back(); else App.exitApp(); }); } catch { /* plugin unavailable: the system Back button keeps its default */ }
}
