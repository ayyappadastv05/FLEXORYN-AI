/** True inside the Android app, false in a normal browser. Capacitor puts `window.Capacitor` (and, on Android, `window.androidBridge`) in the page before any script runs. */
export const isNative = () => typeof window !== 'undefined' && (Boolean(window.Capacitor?.isNativePlatform?.()) || Boolean(window.androidBridge));
