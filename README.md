# Flexoryn AI

**AI-Powered Smart Gym Management System**: *Smarter Fitness. Intelligent Maintenance. Better Performance.*

Flexoryn AI joins two things gyms usually run separately: managing members, trainers and payments, and keeping equipment working. When a machine fails, the system finds the workout plans that depend on it, proposes safe alternatives, and lets the trainer approve them. Nothing is changed by the AI alone.

Built as a final-year project by **Ayyappadas TV**, B.Sc. Computer Technology, Sri Ramakrishna College of Arts and Science, Coimbatore.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/ayyappadastv05/FLEXORYN-AI)

**Try it on your computer:** install Python 3.11+ and Node 18+, then double-click `run.bat` (Windows) or run `bash run.sh` (Mac/Linux). It opens http://localhost:5173. Demo password for every account: `FitNexa@Demo2026` (for example `admin`, `trainer`, `tech` and `client` demo accounts listed in `START_HERE`/`docs/USER_GUIDE.md`).
**Put it online:** see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) (one Docker image, Render blueprint included).

Highlights: QR-based machine maintenance with a 5-digit backup number, AI-assisted (never AI-decided) plan changes, camera-based Home Workout with 71 exercises, email-code sign-in, emailed PDF receipts.

## What is inside

| Part | Technology |
|---|---|
| Web app | React 18, Tailwind CSS, React Router, Axios, Recharts, Lucide icons (Vite) |
| API | Django 5 and Django REST Framework, JWT (simplejwt), OpenAPI docs (drf-spectacular) |
| Database | PostgreSQL (Azure Database for PostgreSQL in production) |
| AI | Gemini API (chat, image-assisted fault triage), BM25 retrieval over equipment manuals, OpenCV image checks, scikit-learn (optional, gated) |
| Payments | Razorpay (test mode) with server-side signature verification; a labelled mock gateway when no keys are set |
| Hosting | Azure App Service (API), Azure Static Web Apps (web app), Azure Blob Storage (uploads) |

## Four role portals

| Role | Sees |
|---|---|
| **Client** | Membership and payments, check-in by entrance QR, workout plan, progress and recovery, private progress photos, nutrition and water, progress summary, trainer sessions, machine status and QR reporting, support tickets, assistant |
| **Trainer** | Assigned clients (attendance, shared photos and measurements), plan builder (with AI draft), nutrition plans, progress summaries to review, plan-change suggestions to approve or reject, exercise library, sessions, feedback, support tickets routed to them |
| **Maintenance** | Equipment inventory and QR, fault queue with AI-assisted triage, repair tasks, spare parts, preventive plans, risk board, downtime and repair times, manuals |
| **Admin** | Business overview, members and staff, memberships, payments and refunds, plans and offers, repair approvals, workflow tracker, attendance and entrance QR, support tickets, reports, audit log, announcements, settings |

## Added for Flexoryn AI

Attendance with member and trainer codes, a QR-based equipment workflow with independent verification, private progress photos, nutrition and hydration planning, a support centre, AI progress summaries (rule-based, with optional Gemini wording), downtime and repair-time reports, notification settings, and an installable web app. See `docs/FLEXORYN_ENHANCEMENTS.md`.

## Four innovations

1. **Transparent maintenance risk score.** A rule-based score from usage, age, complaints, faults and inspection history. Every score lists the factors behind it and never changes a machine's status on its own.
2. **Workout adaptation with trainer approval.** A machine goes out of service, the system proposes alternatives (curated relations, then muscle group, goal, level, restrictions), the trainer approves, modifies or rejects.
3. **AI-assisted fault classification.** Gemini or keyword rules suggest a category and priority from the description and optional photo. Staff confirm, change or reject. A photo is evidence for a human and is never treated as a diagnosis of internal faults.
4. **QR equipment identity.** Each machine has a secret QR token. A scan shows the name, code and status only, and lets a member report a problem without signing in to the full app.

## Run it (easiest way)

Install Python 3.11+ and Node 18+, unzip the project, then:

- **Windows:** double-click `run.bat`
- **macOS / Linux:** `./run.sh`

The first run installs everything, creates a demo database (SQLite, no PostgreSQL needed) and opens `http://localhost:5173`. Later runs start in seconds. Sign in with a role card, then **Demo login** (one tap) or a code sent to the email address; every demo account's password is `FitNexa@Demo2026`.

## Quick start (development, PostgreSQL)

```bash
# 1. API
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # set DB_* for PostgreSQL (or USE_SQLITE=1 for a quick try)
python manage.py migrate
python manage.py seed_demo      # demo gym with 10 members, 2 trainers, 2 technicians, 30 machines
python manage.py runserver

# 2. Web app (new terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173, proxies /api to :8000
```

Email codes through your own SMTP account (Gmail, Brevo, Zoho and others): `docs/EMAIL_SMTP_SETUP.md`.

Security review (authentication on every route, who can read/write which record, secrets): `docs/SECURITY_AUDIT.md`.

Demo password for every seeded account: `FitNexa@Demo2026`. For example `admin@fitnexa.demo`, `ravi.trainer@fitnexa.demo`, `suresh.tech@fitnexa.demo`, `arjun@fitnexa.demo`. Sign-in and sign-up use a one-time code sent to your email (see `docs/OTP_LOGIN.md`). While `DEMO_MODE` is on (default only with `DJANGO_DEBUG=true`) the sign-in page has a one-tap **Demo login** for each role and shows the code on screen.

Without Gemini or Razorpay keys the app still works end to end: the assistant answers from live data and says "Rule-based answer", and payments use the clearly labelled test gateway. See `docs/INSTALLATION.md` for details.

## Documentation

| Document | Contents |
|---|---|
| `docs/INSTALLATION.md` | Step-by-step local setup on Windows, macOS and Linux, environment variables, troubleshooting |
| `docs/DEPLOYMENT.md` | **Start here to go live:** one Docker image (Render, any Docker server), settings, first administrator, daily jobs, troubleshooting |
| `docs/DEPLOYMENT_AZURE.md` | Azure PostgreSQL, App Service, Static Web Apps, Blob Storage, Razorpay webhook, backups |
| `docs/ARCHITECTURE.md` | Architecture, workflow diagrams, ER diagram, 25+ tables, security model, AI limits |
| `docs/FLEXORYN_ENHANCEMENTS.md` | What was added in Flexoryn AI, who can see what, new endpoints, scheduled commands, what is not claimed |
| `docs/API.md` and `docs/openapi.yml` | API conventions and all 270 operations; live Swagger at `/api/docs/` |
| `docs/TESTING.md` | Test strategy, the ten acceptance scenarios, how to run backend and browser tests |
| `docs/USER_GUIDE.md` | What each role does, task by task |
| `docs/REPORT_MATERIAL.md` | Abstract, objectives, modules, methodology, results, limitations, future scope, viva questions |
| `docs/diagrams/` | Architecture, workflow and ER diagrams as images |

## Flexoryn Home (home workout with camera)
Members pick a body part (legs, glutes, chest, back, shoulders, arms, core) and one of 71 exercises; the phone camera counts reps, shows each joint angle in degrees, turns lines red when form is off, and ends with a "what to improve" summary. No video is stored. See `docs/HOME_WORKOUT.md`.

## Tests

```bash
cd backend && pytest                                   # 655 tests against PostgreSQL
NODE_PATH=$(npm root -g) node e2e/admin.spec.js        # browser specs: admin, client, trainer, maintenance, wellness, chat, theme, home, home_trainer ...
node e2e/home_engine.mjs                               # browser rule engine must equal the Python engine
```

## Safety rules the product follows

- AI only suggests. Trainers, technicians and admins decide.
- API keys live in environment variables on the server and never reach the browser.
- A payment is trusted only after the server verifies the gateway signature.
- Body measurements, recovery notes and progress photos reach a trainer only when the member allows it. Admins never see them.
- Nutrition figures are estimates and supplements are reminders only. The system gives no medical advice and does not judge a body from a photo.
- Repairs above the approval limit keep the machine out of service until an admin approves.
- Every sensitive action is written to the audit log.

## Android app
A native Android app (Capacitor) is included in `frontend/android`. See `docs/ANDROID_APP.md` for how to get the APK (cloud build or Android Studio) and connect it to the server (`run_for_phone.bat`).

## Dark and light theme
Every screen has a one-tap sun/moon switch, and **Profile > Appearance** offers Dark, Light or Auto. The choice is remembered and applied before the page paints. See section 9 of `docs/FLEXORYN_ENHANCEMENTS.md`.

## Home page images
The home page shows a man and a woman training. They are drawn as vector art; to use real photos see `docs/HOME_PAGE_IMAGES.md`.

