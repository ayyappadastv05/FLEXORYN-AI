# Deploying Flexoryn AI

Flexoryn AI ships as **one Docker image** that serves the website and the API from the same address, so there is no CORS set-up and no API address to type in. It needs a PostgreSQL database and an email account (Gmail works) for sign-in codes and receipts.

> I (the assistant) can build and test all of this, but I cannot log in to your hosting account. The steps below are the part you do once on the host you choose.

## What was verified before shipping
- 920 backend tests, 17 browser test suites and the engine parity check pass.
- `manage.py check --deploy` is clean with real settings (the two notes it prints are about HSTS preload, which is your choice).
- `npm audit` for the shipped web app and `pip-audit` for the backend report **0 known vulnerabilities**. Remaining `npm audit` notes are build-time tools only (Vite dev server, Capacitor CLI) and never reach users.
- A production run (debug off, gunicorn, empty PostgreSQL database, built web app) was tested in a real browser: migrate, create administrator, sign in, open the admin pages, no console errors, API 404s answer in JSON, page refreshes work on every address, pose-model files are served with the right types.
- **Not verified here:** building the Docker image itself (the test machine has no Docker engine), real Gmail delivery, real Razorpay payments. The Dockerfile only repeats steps that were run by hand (`npm ci`, `npm run build`, `pip install`, `startup.sh`).

## What you need first
1. A **Gmail app password**: Google Account > Security > 2-Step Verification > App passwords. Make a **new** one (any password you ever pasted into a chat should be replaced) and never commit it.
2. A long random secret: `python -c "import secrets;print(secrets.token_urlsafe(60))"`.
3. The public address you will use (for example `https://flexoryn-ai.onrender.com`).

## Route A: Render (easiest, free to try)
1. Put the project on GitHub (do **not** upload `backend/messaging.env` or any `.env`; `.gitignore` already skips them).
2. Render > **New > Blueprint** > pick the repository. It reads `render.yaml` and creates the database and the web service.
3. When asked, fill: `FRONTEND_BASE_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` (all three = your `https://...onrender.com` address), `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`.
4. Wait for the first build (about 5 to 10 minutes). Open the address and sign in as the administrator from the Admin tab using the Password method.
5. For a demonstration instead of a real gym: set `SEED_DEMO=true` and `DEMO_MODE=true`, redeploy. Sample accounts appear (only on an empty database).

Notes: the free web service sleeps when idle (first visit after a pause is slow); free databases expire, and uploaded photos on a free service are lost on redeploy. Choose a paid plan with a disk (mount it at `/data`) for a real gym.

## Route B: any server with Docker (a VPS, a lab PC, a cloud VM)
```
cp backend/.env.production.example backend/.env.production      # fill it in
echo "DB_PASSWORD=choose-a-long-password" > .env                 # used by the database container
docker compose up -d --build
```
Open `http://<server>:8000`. For a public site put it behind HTTPS (Caddy or Nginx with Let's Encrypt) and keep `SECURE_SSL_REDIRECT` on. To try it on your own computer without HTTPS add `SECURE_SSL_REDIRECT=false` to `.env.production`.

Updating later: `git pull && docker compose up -d --build`. Data lives in the `dbdata` and `uploads` volumes and survives updates. Back up with `docker compose exec db pg_dump -U flexoryn flexoryn > backup.sql`.

## Route C: Azure
`docs/DEPLOYMENT_AZURE.md` (App Service + Azure Database for PostgreSQL + Blob Storage) still applies. The same `startup.sh` is the start command.

## Settings reference
`backend/.env.production.example` lists every variable with comments. The important ones: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DATABASE_URL`, `FRONTEND_BASE_URL`, `ADMIN_EMAIL` / `ADMIN_PASSWORD`, `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD`. Optional: `GEMINI_API_KEY`, `RAZORPAY_*`, `ALLOW_ANDROID_APP`.

The server refuses to start in production with a placeholder or short secret key, or without real SMTP email (the start-up safety check fails), on purpose.

## After it is live
- **Create the administrator**: automatic when `ADMIN_EMAIL` and `ADMIN_PASSWORD` are set. By hand: `python manage.py create_admin --email you@gym.com` (add `--reset-password` to change it). Then add trainers, maintenance staff, plans and equipment from the Admin portal.
- **Daily jobs** (set up as scheduled jobs on your host, or `docker compose exec web python manage.py <name>`): `expire_memberships`, `run_maintenance_checks`, `send_attendance_nudges`, `send_wellness_reminders`, `support_housekeeping`.
- **Test email**: `python manage.py test_email you@gmail.com`.
- **Android app**: set `ALLOW_ANDROID_APP=true`, build the APK from `.github/workflows/android-apk.yml` with `VITE_API_BASE_URL` set to your address.
- **Real payments**: add the Razorpay keys and webhook secret; without them the mock checkout only works in demo mode.
- **Health check address**: `/api/health/`.

## Troubleshooting
| Symptom | Cause |
|---|---|
| Container stops at start with a settings error | A required variable is missing; the message names it |
| Blank page, red errors about CORS | `FRONTEND_BASE_URL` / `CORS_ALLOWED_ORIGINS` / `CSRF_TRUSTED_ORIGINS` do not exactly match the address, including `https://` |
| Sign-in code never arrives | Gmail app password wrong, or 2-step verification off; run `test_email` |
| "Bad Request (400)" | The address is not in `DJANGO_ALLOWED_HOSTS` |
| Redirect loop on localhost | Add `SECURE_SSL_REDIRECT=false` when testing without HTTPS |


## Website on Vercel, API on Render

The site and the API can also live apart: the React app on Vercel (`frontend/vercel.json` already sends every page to `index.html`), the Django API on Render.
- Vercel: project root `frontend`, environment variable `VITE_API_BASE_URL` = your Render address (no trailing slash).
- Render: `FRONTEND_BASE_URL`, `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` = your Vercel address.
- Email on Render Free: use Brevo, see `docs/EMAIL_SMTP_SETUP.md` section 9.
