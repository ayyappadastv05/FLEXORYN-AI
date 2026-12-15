# Testing

Every test uses real records in a real PostgreSQL database and talks to the API the way the web app does. No numbers are hard-coded into screens or tests: dashboards are compared with the database after the data changes.

## Layers

| Layer | Tool | Count | What it proves |
|---|---|---|---|
| API and business rules | pytest, Django REST test client, PostgreSQL | 920 | Permissions (every route and every private record, read/create/update/delete), secrets checks, SMTP email over a real local mail server, payments, equipment workflow, risk scoring, adaptation, AI fallbacks, analytics, chat privacy, junk-input robustness, schema |
| Acceptance scenarios | `backend/tests/test_acceptance.py` | 14 (scenarios 1 to 10) | Complete stories end to end across roles |
| API contract | drf-spectacular | 3 | Schema builds with no warnings and covers every route |
| Browser | Playwright (Chromium) | 17 specs (including `e2e/home_parts.spec.js` for the body-part library, and `e2e/receipt.spec.js`, which pays and checks the emailed PDF receipt in a local test mailbox) + engine parity check, plus `e2e/qr_code.spec.js` (reads the printed QR label through a fake camera, and the 5-digit backup number fallback), plus `e2e/otp_inbox.spec.js` (email codes through a local test mailbox, started by hand, see its header) | Real clicks through the React app as each role, with no JavaScript errors and no unexpected 4xx or 5xx API calls |

## Run the tests

```bash
cd backend
pytest                          # all API tests (use a PostgreSQL test database)
pytest tests/test_payments.py   # one area
pytest -k acceptance            # the ten stories

# browser specs (start the API and web app first)
cd ..
NODE_PATH=$(npm root -g) node e2e/smoke.js            # each role signs in, every page opens
NODE_PATH=$(npm root -g) node e2e/client.spec.js
NODE_PATH=$(npm root -g) node e2e/trainer.spec.js
NODE_PATH=$(npm root -g) node e2e/maintenance.spec.js
NODE_PATH=$(npm root -g) node e2e/wellness.spec.js    # attendance, photos, nutrition, support, summary, downtime
NODE_PATH=$(npm root -g) node e2e/admin.spec.js
```

Install Playwright once with `npm i -g playwright && npx playwright install chromium`. Screenshots are written to the `SHOTS` folder. The admin spec removes the records it created (names starting with "E2E"); `e2e/cleanup_e2e.py` does the same by hand.

## The ten acceptance scenarios

| # | Scenario | Key assertions |
|---|---|---|
| 1 | Four roles sign in | Each account enters only its own portal; wrong portal is refused; roles cannot reach other roles' endpoints; trainers see only assigned clients; maintenance cannot touch payments |
| 2 | Verified payment activates membership | Server prices plan and coupon; a forged signature is refused; the browser's claim of success changes nothing; replaying a webhook is idempotent; a coupon over its limit is refused |
| 3 | QR identity | Each machine has a unique secret token; a scan shows name, code and status only (no cost, warranty, history or risk); an unknown token is a 404; a member can log usage from a scan |
| 4 | Complaint to repair | Complaint becomes a fault report; AI suggests a category; staff confirm or change; a task is assigned, started, completed with parts and cost; history is written; unsafe uploads are rejected |
| 5 | Broken machine adapts plans | Status Under repair creates proposals for affected plans only; alternatives respect restrictions and availability; the plan changes only when the trainer approves; the client sees only approved versions; rejection leaves the plan alone |
| 5b | Private data needs consent | Trainer sees measurements only when the client allows it; admin never does |
| 6 | Risk is rule-based and explained | Score lists its factors; thresholds come from settings; a High score alone never changes equipment status |
| 7 | Assistant is safe | Reports which engine answers and never exposes a key; medical, supplement-dose and self-harm messages get a safety reply (doctor, or crisis numbers); manuals are staff-only and answers cite the retrieved passage; chat history is private and deletable |
| 8 | Notifications | Each event reaches the right roles and nobody else |
| 9 | Dashboards follow the data | Every figure changes by exactly the amount the test changed in the database |
| 10 | Throttling, injection and secrets | Login is rate limited; hostile search and complaint text is handled as data; no secret appears in any response; passwords never returned; a client cannot create staff |

## Browser spec coverage

| Spec | Main flows |
|---|---|
| otp | Demo login for four roles; email code sign-in for four roles; no Phone code tab; wrong code; wrong portal; password tab; sign-up with and without a mobile number; duplicates refused; 390 px width |
| smoke | Four roles sign in and every page in every portal opens without errors |
| client | Plan purchase through the checkout and server verification, coupon check, workout log, consent toggle, QR report, assistant, no overflow at 390 px |
| trainer | Only assigned clients, consent-gated measurements, plan builder, AI draft marked as a draft, adaptation approval |
| maintenance | Fault review, task workflow, parts, preventive plans, risk board, QR image, manuals |
| admin | 23 pages load; dashboard equals the API; staff creation with temporary password and suspension; plan and offer create/retire; counter payment, receipt, refund; membership extension; repair approval; CSV download; settings change persisted and restored; announcement; audit entry; a member is refused on admin pages and on the settings API; no overflow at 390 px |

## Manual checks before a demonstration

1. Fresh database: `seed_demo --reset`, then sign in as each role from its own card.
2. Buy a plan as a client with and without a coupon; confirm the receipt in Admin, Payments.
3. Mark a machine Under repair and follow the plan change from technician to trainer to client.
4. Scan a machine QR code with a phone and send a report without signing in.
5. Open Admin, Audit log and confirm each action above appears.

## Known limits of testing

- Gemini and Razorpay need your keys and network access, so automated runs use the rule-based fallbacks and the labelled mock gateway. Run the manual checks with real test keys before presenting.
- The learned risk model trains only with enough labelled history; with demo data it correctly reports that there is not enough data.

## Tests added for Flexoryn AI

| File | Covers |
|---|---|
| `test_attendance.py` | Codes, gate QR expiry and direction, duplicate sessions, expired membership, manual correction, nudges, permissions |
| `test_qr_workflow.py` | Complaint ID and evidence rules, accept, inspect, ETA, verification by a different person, rework, evidence access, QR reissue, duplicates |
| `test_wellness.py` | Photo privacy (owner only, trainer only with consent, revoke, admin never), validation, metadata stripping, delete, plan scoping, totals, water limits, reminders |
| `test_support.py` | Routing, caps and duplicates, lifecycle and timeline, invalid transitions, internal notes hidden, assign rules, reopen window, housekeeping |
| `test_insights.py` | Sources and limitations shown, forbidden claims, too little data, Gemini output checked, trainer review, consent rules, admin blocked |
| `test_downtime.py` | Interval open and close, usable statuses ignored, retirement, one open period, MTTR and availability, repeat faults, roles |
| `test_notification_prefs.py` | Validation, muted and always-on categories, quiet hours without losing reminders, delivery log privacy |
| `test_public_plans.py` | Landing page plans from the database, inactive plans hidden |
