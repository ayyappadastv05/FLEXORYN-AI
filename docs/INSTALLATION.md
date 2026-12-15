# Installation guide

Works on Windows, macOS and Linux. Allow about 20 minutes the first time.

## 0. Fastest way

With Python and Node installed, double-click `run.bat` (Windows) or run `./run.sh` (macOS/Linux). It sets up a SQLite demo database and starts both servers. The steps below are for a PostgreSQL setup.

## 1. What you need

| Tool | Version | Check |
|---|---|---|
| Python | 3.11 or newer | `python --version` |
| Node.js | 18 or newer (20 recommended) | `node --version` |
| PostgreSQL | 14 or newer | `psql --version` |
| Git | any | `git --version` |

## 2. Database

Create a UTF-8 database and user. In `psql` as the postgres user:

```sql
CREATE USER fitnexa WITH PASSWORD 'choose-a-password';
CREATE DATABASE fitnexa OWNER fitnexa ENCODING 'UTF8' TEMPLATE template0;
```

The database must be UTF-8: member names, rupee amounts and Indian-language text are stored as is. For a very quick try without PostgreSQL, set `USE_SQLITE=1` in `.env`. SQLite is for trying the app only.

## 3. API (Django)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Edit `.env`:

| Variable | Meaning | Development value |
|---|---|---|
| `DJANGO_DEBUG` | Debug mode | `1` |
| `DJANGO_SECRET_KEY` | Signing key. Generate with `python -c "import secrets;print(secrets.token_urlsafe(50))"` | any long random text |
| `DJANGO_ALLOWED_HOSTS` | Hostnames served | `localhost,127.0.0.1` |
| `CORS_ALLOWED_ORIGINS` | Web app origin | `http://localhost:5173` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | PostgreSQL connection | from step 2, host `127.0.0.1`, port `5432` |
| `GEMINI_API_KEY` | Google Gemini key | empty = rule-based fallbacks |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Razorpay **test** keys | empty = labelled mock gateway |
| `PRIVATE_MEDIA_ROOT` | Folder for progress photos. Never served as static files | `backend/private_media` |
| `AZURE_STORAGE_CONNECTION_STRING` | Blob storage for uploads | empty = local `media/` folder |

Then:

```bash
python manage.py migrate
python manage.py load_exercise_library   # exercise library with alternatives (seed_demo also loads it)
python manage.py seed_demo               # demo data; add --reset to wipe and reseed (development only)
python manage.py runserver               # http://127.0.0.1:8000
```

Open `http://127.0.0.1:8000/api/docs/` for the live API documentation.

To create your own first administrator instead of the demo data: `python manage.py createsuperuser`, then set the user's `role` to `admin` in the Django admin, or sign in with a seeded admin.

## 4. Web app (React)

```bash
cd frontend
npm install
cp .env.example .env
npm run dev                          # http://localhost:5173
```

In development leave `VITE_API_BASE_URL` empty: Vite proxies `/api` and `/media` to the Django server (`VITE_PROXY_TARGET`, default `http://127.0.0.1:8000`).

## 5. Try it

1. Open `http://localhost:5173`, choose a role card, and use a demo login.
2. As **client** `arjun@fitnexa.demo`: Membership, then buy a plan. With no Razorpay keys a labelled test checkout opens. The membership activates only after the server verifies the payment.
3. As **maintenance** `suresh.tech@fitnexa.demo`: Equipment, open a machine, mark it Under repair. Sign in as the **trainer** `ravi.trainer@fitnexa.demo`: Plan changes now lists suggested alternatives to approve.
4. As **admin** `admin@fitnexa.demo`: Gym overview, Payments, Repair approvals, Reports, Audit log.

## 6. Optional features

| Feature | How to turn on |
|---|---|
| Gemini chat and photo triage | Put a key from Google AI Studio in `GEMINI_API_KEY`. The setting **Allow Gemini AI calls** (Admin, Settings) can switch it off again. |
| Razorpay test payments | Create test keys in the Razorpay dashboard and set the three variables. The web app loads Razorpay Checkout only when the server returns a real key id. |
| Learned risk model | `python manage.py train_risk_model --dry-run` reports whether enough labelled history exists. It trains only above `--min-samples` and `--min-auc`. The transparent rule score stays the default. |
| Scheduled checks | Run daily: `python manage.py run_maintenance_checks` (risk refresh, preventive reminders) and `python manage.py expire_memberships`. |
| Push notifications (FCM) | Set `FCM_ENABLED=1` and the Firebase credentials. In-app notifications work without it. |

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `psycopg2 ... could not connect` | PostgreSQL is not running, or `DB_HOST`/`DB_PORT`/password in `.env` is wrong |
| `invalid byte sequence` or garbled text | The database was not created with UTF8; recreate it as in step 2 |
| Login says "network error" | Django is not running, or `CORS_ALLOWED_ORIGINS` does not include the web app origin |
| Sign in rejected for the right password | You picked the wrong portal card. Each account signs in only to its own role |
| Camera QR scan asks for permission and then fails | Browsers allow the camera only on HTTPS or localhost. Use the pasted-link box if the camera is blocked |
| Pictures or QR codes do not appear | `media/` must be writable; in production use Blob Storage |
| Assistant shows "Rule-based answer" | No Gemini key, AI switched off in Settings, or the Gemini API is unreachable from your network |
| Port already in use | Change the port: `runserver 8001` and set `VITE_PROXY_TARGET` |

## After copying a new version over an old one
If a page shows **"Something went wrong"** (for example the Maintenance dashboard or the admin "Things that need attention" panel) right after you replaced the project files, the database has not been updated for the new version yet.
1. Close both server windows.
2. Start the project with `run.bat` (Windows) or `run.sh` (Mac/Linux). It applies database updates for you. Starting with `python manage.py runserver` also does it now while `DJANGO_DEBUG=true`.
3. If you start the server some other way, run `python manage.py migrate` once.
The server now answers such a situation with a clear message ("The database has not been updated for this version yet...") instead of a general error.
