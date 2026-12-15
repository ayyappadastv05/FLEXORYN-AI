# Flexoryn AI for Android

The Android app is the same Flexoryn AI web app packaged as a real Android app (package `com.flexoryn.ai`) with **Capacitor**. It has its own icon and splash screen, a dark status bar, and the phone's Back button. It uses the camera for the machine QR and gym entrance QR scanners and for progress photos. All four portals (member, trainer, technician, admin) work in it.

## Why this approach
- One code base for web and Android, so every feature (chat, QR workflow, photos, nutrition, support) works the same on both and nothing can drift apart.
- The project's web app was already phone-friendly (installable PWA, camera scanner). Capacitor adds the native wrapper, permissions and an APK.
- The app needs the Flexoryn AI server (Django API) running somewhere the phone can reach. It does not contain the database.

## What is in the project
| Path | What it is |
|---|---|
| `frontend/android/` | The complete Android Studio project (Gradle, manifest, icons, splash) |
| `frontend/capacitor.config.json` | App id, name, colours, allowed traffic |
| `frontend/src/components/ServerSettings.jsx` | First-run screen where the server address is entered and checked |
| `frontend/src/nativeInit.js` | Status bar, splash and Back-button handling, loaded only inside the app |
| `.github/workflows/android-apk.yml` | Builds the APK in the cloud, no Android Studio needed |
| `run_for_phone.bat` / `run_for_phone.sh` | Starts the API so a phone on the same Wi-Fi can reach it |

Permissions requested: Internet and Camera only. The camera is asked for only when you tap Start (scanner) or choose a photo.

## Option A: get the APK without installing anything (recommended)
1. Create a GitHub repository and upload this whole project.
2. Open the **Actions** tab, choose **Build Android APK**, click **Run workflow**.
3. When it finishes (about 5 to 8 minutes), open the run and download **flexoryn-ai-debug-apk**. Unzip it to get `app-debug.apk`.
4. Copy `app-debug.apk` to the phone and open it. Allow "install unknown apps" when Android asks.

## Option B: build it yourself with Android Studio
1. Install Android Studio (it brings the Android SDK and JDK 17).
2. In a terminal: `cd frontend`, `npm install`, `npm run android:sync`.
3. `npm run android:open` opens the project in Android Studio. Wait for Gradle to finish.
4. Plug in a phone with USB debugging on (or start an emulator) and press **Run**. For an APK file: **Build > Build Bundle(s) / APK(s) > Build APK(s)**.

After any change to the web code run `npm run android:sync` again.

## Connecting the app to your server
The app asks for the server address the first time it opens.
- **Demo on your own computer:** keep the phone and the computer on the same Wi-Fi. On the computer run `run_for_phone.bat` (Windows) or `./run_for_phone.sh`. It prints an address such as `http://192.168.1.10:8000`. Type that into the app and press **Save and connect**. If Windows asks about the firewall, choose Allow.
- **Deployed (Azure):** type the HTTPS address of your deployed API, for example `https://your-api.azurewebsites.net`. Use HTTPS for anything real.

The address is checked before it is saved, so a typo cannot lock you out. You can change it later from the sign-in screen (**Server > Change**). Sign in with the same accounts as the website.

## Notes and limits (be honest in the viva)
- The APK here is a **debug build** for demonstration. A Play Store release needs a signing key and a release build.
- Phone alerts when the app is closed (push notifications) are not included. In-app notifications and the unread chat badge work while the app is open.
- The Android project was generated and checked, and the app's first-run, sign-in and chat flow were tested in a browser that imitates the Android WebView. The APK itself was **not compiled or run on a phone or emulator in the development environment**, because it cannot download the Android SDK. Test it once on a real phone before demonstrating.
- Cleartext (`http://`) is allowed so a local demo server works. For production use HTTPS only and set `ALLOW_ANDROID_APP` as needed.
- Progress photos and other private data are still only served through signed-in API calls. The app stores the sign-in token in the app's private storage and backups are switched off.
