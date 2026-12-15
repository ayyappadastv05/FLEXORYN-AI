# Flexoryn AI: enhancement notes

This document describes what was added to the original system for the *Flexoryn AI Project Enhancement Blueprint* and the *QR-Based Equipment Workflow*. It says what each feature does, who can see what, the endpoints, and what it deliberately does **not** do.

## 1. Summary of changes

| Area | What was added | Main code |
|---|---|---|
| Name and look | Renamed to Flexoryn AI. Black and neon-lime theme, new landing page (public plans from the database), Before/After section removed | `frontend/src`, `apps/memberships` (`/api/public/plans/`) |
| Attendance | Member and trainer codes, entrance QR (separate from machine QR), check-in and check-out, manual correction, no-show nudges, summaries | `apps/attendance`, `apps/accounts` |
| Equipment QR workflow | Full status lifecycle, accept, inspect, ETA, verification by someone other than the technician, rework, evidence, audit trail, QR reissue | `apps/maintenance`, `apps/equipment` |
| Progress photos | Private timeline, consent-based trainer access, metadata stripped, delete | `apps/wellness` |
| Nutrition and water | Trainer meal structure, member meal and water logs, adherence, supplement reminders only | `apps/wellness` |
| Support centre | General tickets, routing, priority, due date, timeline, feedback | `apps/support` |
| AI progress summary | Rule-based with optional Gemini wording, sources and limits shown, trainer review | `apps/ai/insights.py` |
| Downtime reports | Downtime periods, availability, mean time to repair, repeat complaints | `apps/equipment/downtime.py` |
| Notification settings | Mute categories, quiet hours, delivery log | `apps/notifications` |
| Installable app | Web app manifest, service worker, offline page, install prompt, camera QR scan with paste fallback | `frontend/public`, `frontend/src/components` |

## 2. Who can see what

| Data | Member (owner) | Assigned trainer | Other trainers | Maintenance | Admin |
|---|---|---|---|---|---|
| Progress photos | Yes | Only while the member has switched sharing on. Each view is audit-logged | No | No | **Never** |
| Body measurements and recovery notes | Yes | Only if shared | No | No | **Never** |
| Meal and water logs | Yes | Yes (assigned clients) | No | No | No |
| Nutrition plan | Yes (read) | Writes it for assigned clients | No | No | No |
| AI progress summary | Yes | Yes, but not one built from measurements or recovery notes the member has not shared | No | No | **No** |
| Support ticket | Own tickets | Tickets routed to them | No | No | All tickets |
| Internal ticket notes | Never | Yes (own tickets) | No | No | Yes |
| Attendance history | Own | Assigned clients | No | No | Yes (summaries and events) |
| Downtime and availability | No | No | No | Yes | Yes |
| Notification preferences and delivery log | Own only | Own only | Own only | Own only | Own only |

## 3. Features in detail

### Attendance
- Every member gets a code (`FLX-M0001` style) and every trainer a code (`FLX-T001`). Codes are issued on save and backfilled by a migration.
- The gym entrance shows a **gate QR** (admin page). It is a signed token that expires after two minutes and carries its direction (in or out). It is not the machine QR and cannot be used to open a machine page.
- A member scans it with the phone camera inside the app (or pastes the link). An active membership is required. Only one open session per member is possible (database constraint), so a second scan cannot create a duplicate.
- Admin can add or close a session by hand with a reason (audit-logged). A daily command nudges members who have not visited for a set time.

### Equipment QR workflow
Statuses: Available, Complaint Received, Maintenance Required, Under Inspection, Under Repair, Awaiting Parts, Verification Pending, Unavailable, Retired. A complaint carries a category, evidence (photo, optional video) and a complaint ID. Staff accept, inspect, set an ETA and complete. A **different authorised person** verifies; a failed verification sends the task back for rework. Equipment is not shown as safe until verified. Evidence is visible only to the reporter and staff.

### Progress photos
- Stored outside the public media folder; the API serves them only through an authenticated route with `Cache-Control: private, no-store`.
- JPG, PNG or WebP up to 5 MB, re-encoded so location and device data are removed.
- A member can delete a photo; the row and the file are both removed. Only upload is rate limited, so a large gallery always opens.
- **Not done:** no body-fat estimate, no body scoring, no AI reading of photos.

### Nutrition and hydration
- A trainer writes a plan (meal structure, a rough calorie guide, a water goal) for an assigned client. The member logs meals and water. Calories and nutrients are labelled **estimates**.
- Adherence = logged planned meals divided by planned meals. Water: 50 to 2000 ml per entry, at most 10 L a day.
- Supplements appear as **reminders** (name, time, "follow the label"). The system recommends no product and no dose.
- A daily command reminds members with a plan who have logged nothing.

### Support centre
- Categories: membership or billing, trainer support, app or login, facility, classes, feedback, other. Machine faults are **not** tickets; they use the QR workflow.
- Routing: trainer-support tickets go to the assigned trainer, all others to the admins. Admin can assign an owner, change priority (which resets the due date) and add internal notes.
- Timeline: Open, Assigned, In progress, Waiting for member, Resolved, Closed. A resolution needs a note. A member reply reopens a waiting or recently resolved ticket. The member can rate a resolved ticket once.
- Limits: five open tickets per member, no duplicate open subject. A daily command closes tickets resolved for a week and reminds owners about overdue ones.

### AI progress summary
- Inputs: attendance, logged exercises, meals and water, and (only when allowed) measurements and recovery notes. **Never** photos.
- The rules always produce the findings. If Gemini is configured it may reword the summary using only the finished findings; text containing medical, supplement, body-fat or prediction claims is rejected and the rule text is used.
- Every summary lists its provider, the records used, and its limitations, and waits for trainer review. Fewer than three records gives a refusal, not an invented summary.

### Downtime reports
- A downtime period opens when a machine becomes unusable and closes when it is usable again or retired. Measures: availability, mean time to repair, longest repair, machines down now, machines with several complaints in 90 days.
- These are **measured from recorded status changes**. They are not predictions, and the page says so.

### Notification settings
- Categories can be muted except payment, membership, risk and system. Quiet hours hold back reminders (which are sent on a later run) but never alerts about an event.
- The delivery log shows why a message was or was not delivered. Push messages are a stub: this version stores no device tokens, and the log records "Push not available".

### Installable app
Manifest, icons, service worker, offline page and an install card (Android/Chrome prompt; an Add to Home Screen hint on iPhone). The service worker never stores API responses or media. Camera QR scanning uses the browser camera permission and falls back to pasting the link. Camera access needs HTTPS (or localhost).

## 4. New endpoints

| Area | Endpoints |
|---|---|
| Attendance | `GET /api/attendance/me/`, `GET /api/attendance/me/pass-qr/`, `POST /api/attendance/scan/`, `POST /api/attendance/check-out/`, `GET /api/attendance/gate/`, `GET /api/attendance/gate/qr/{in\|out}/`, `POST /api/attendance/manual/`, `GET /api/attendance/summary/`, `GET /api/attendance/events/`, `GET /api/attendance/clients/{id}/` |
| Photos | `GET/POST /api/progress-photos/`, `PATCH/DELETE /api/progress-photos/{id}/`, `GET /api/progress-photos/{id}/image/`, `GET /api/progress-photos/timeline/` |
| Nutrition | `GET /api/nutrition/me/`, `GET /api/nutrition/clients/{id}/`, `GET /api/nutrition/foods/?q=`, `/api/nutrition/plans/`, `/api/nutrition/meal-logs/`, `/api/nutrition/hydration/` |
| Support | `GET/POST /api/support/tickets/`, `GET /api/support/tickets/{id}/`, `POST .../reply/`, `.../status/`, `.../assign/`, `.../close/`, `.../feedback/`, `GET /api/support/stats/`, `GET /api/support/meta/` |
| AI summary | `GET/POST /api/ai/insights/`, `GET /api/ai/insights/{id}/`, `POST /api/ai/insights/{id}/review/` |
| Downtime | `GET /api/analytics/downtime/?days=` |
| Notifications | `GET/PUT /api/notifications/preferences/`, `GET /api/notifications/delivery-log/` |
| Public | `GET /api/public/plans/` |

The full list with schemas is in `docs/openapi.yml` and at `/api/docs/`.

## 5. Scheduled commands

Run these from the host scheduler (Azure WebJob, cron or Task Scheduler):

| Command | When |
|---|---|
| `python manage.py send_attendance_nudges` | Daily, morning |
| `python manage.py send_wellness_reminders` | Daily, evening |
| `python manage.py support_housekeeping` | Daily |
| `python manage.py expire_memberships` | Daily (existing) |
| `python manage.py run_maintenance_checks` | Daily (existing) |

## 6. What the system does not claim

- It does not predict failures with machine learning by default. The risk score is a transparent rule-based score; the learned model is optional and gated.
- It gives no medical, diet or supplement prescriptions and does not diagnose anything.
- It does not estimate body fat or judge a body from photos.
- It has no IoT sensors. Downtime is recorded from staff and member actions.
- Push notifications and live payments are not active in this build (see `docs/INSTALLATION.md`).

## 7. Update of 25 November: workouts, charts, photo windows and delivery checks

- **6 to 9 exercises per training day.** The draft builder now fills each day with 6 to 9 different exercises (fewer training days a week means a fuller day: 1-2 days = 9, 3 days = 8, 4-5 days = 7, 6 days = 6). It round-robins through the day's muscle groups so one muscle does not take the whole day, never repeats a movement within a day, puts heavy compound lifts first, core next and cardio last, and keeps the first three heavy lifts at the full goal scheme while accessory work gets one set fewer. Restrictions, level and machines out of use are still respected; if a day's own muscles run out it borrows from supporting groups. The exercise library grew by 19 movements so days do not repeat. It is still a draft that the trainer reviews. To see it on an existing database run `python manage.py load_exercise_library`, then generate a new draft from **Trainer > Plans**. A fresh demo (`python manage.py seed_demo --reset`) already uses it.
- **Charts are neon lime.** The first chart colour is now the brand lime `#c3f400` (it was blue). The other series colours were re-checked for colour-blind separation on the dark card surface.
- **Pop-up windows stay on screen.** Windows (add photo, view photo, compare, confirmations, forms) are now drawn straight into the page body and sized to the visible screen, with their own scrolling. Before, a page-fade animation made them size to the whole tall page, so on a laptop they opened half below the screen and could not be reached or scrolled. This fixed the "cannot upload" and "cannot scroll" problem on the Progress photos page.
- **Trainer is told about photos.** When a member switches photo sharing on, or adds a photo while sharing is on, the assigned trainer gets a notification that opens the client page. Only the fact is sent, never the picture. Turning sharing off is silent and access ends at once. Body-measurement sharing notifies the same way.
- **Delivery between roles is tested.** `tests/test_interconnection.py` and `e2e/interconnect.spec.js` check each path: member to trainer (ticket, reply, session booking, photos), member to maintenance and admin (machine complaint) and back (review, resolution), and admin broadcast to every role. They also check that other trainers and admins never receive or see a member's photos.

## 8. Update of 26 November: chat, trainer progress view, maintenance fixes, Android app

- **Chat between member and trainer.** New `apps/chat` (`/api/chat/threads/`, `/messages/`, `/read/`, `/unread/`). Text only, 1000 characters, only the member and their assigned trainer can read a thread (admins, technicians and other trainers get 403). If a member is given a new trainer, the new trainer starts with an empty thread. One unread alert per conversation shows the latest message, clears when read, and can be muted in notification settings. Members see "Seen" ticks. Sending is limited to 30 per minute; reading is not limited. The screens poll every 4 seconds while the tab is open. Members use **Messages** in their menu or **My trainer > Message**; trainers use **Messages** or **Message** on a client page. The menu shows an unread badge.
- **Trainer sees the client's workout progress.** The client page now has a **Workout progress** card: exercises logged per day (lime chart), most-logged exercises, total lifted and the latest log entries with sets, reps, weight, effort and completion. This is training data, so it needs no extra consent. Body measurements and photos still need the member's sharing switch.
- **Maintenance fixes.** The dashboard downtime tile and the Downtime page now use one calculation, so they always agree (a test enforces it). The old "Average repair time" tile is renamed **Hands-on repair time** because it measures the repair task, while the Downtime page's MTTR measures how long the machine was out of use. The "Out of use right now" table no longer clips its last columns, machine codes no longer wrap, filter bars lay out cleanly, and the status colour legend text is correct.
- **Android app.** See `docs/ANDROID_APP.md`.

### Full review and robustness pass (26 November)
Every GET route (about 13,000 requests across the four roles) and every write route (about 2,500) was hit with junk values such as `?client=abc`, huge numbers, null bytes and wrong types. Bugs found and fixed:
- A non-numeric `client` value crashed about 8 endpoints with a server error (chat, nutrition plans, meals, hydration, workout progress, AI insights, exercise alternatives). A shared helper (`apps/core/params.py`) now returns a clean 400.
- A trainer opening the member-only "today's recovery" page crashed it; it now returns 403.
- A very large `days` value crashed the admin attendance summary; it is now limited to 1 to 365.
- The CSV export file name still used the old project name.
Result: 0 server errors on the same requests, 416 backend tests passing, 8 of 8 browser workflows passing. Regression tests are in `backend/tests/test_robustness.py` and `test_chat.py`.

## 9. Dark and light theme (26 November)
- **One-tap switch.** A sun/moon button sits in the top bar of every portal, on the landing page and on the sign-in and register pages. The **Profile** page has an **Appearance** card with **Dark, Light, Auto**. Auto follows the phone or computer setting and changes live when it changes.
- **Remembered, no flash.** The choice is stored on the device (`flexoryn.theme`) and applied before the first paint, so the page never flashes the wrong colours. Dark stays the default, so the brand look is unchanged. Several open tabs stay in step.
- **How it works.** Surfaces, text, lime text and status colours are CSS variables (`frontend/src/index.css`), so every existing class works in both themes. Bright lime is unreadable as text on white, so text uses a deeper olive in the light theme while buttons keep the brand lime. Charts, tooltips and legends switch to a light-theme palette with the same hue order. The landing hero stays dark in both themes by design. In the Android app the status bar and `theme-color` follow the theme.
- **Readability fix in dark too.** The automated contrast check also found muted grey labels that were slightly too faint in the dark theme; they are now lighter.
- **Verified.** `e2e/theme.spec.js` checks the toggle, memory across reload, no flash, Auto, and the colour contrast of every visible piece of text on every page of all four portals in both themes (about 100 pages): 0 failures.
- Files: `src/theme/ThemeContext.jsx`, `src/theme/ThemeToggle.jsx`, `tailwind.config.js`, `src/index.css`, `src/components/charts.jsx`.

## 10. New home page with gym athletes (26 November)
New hero: headline "Train hard. Trust every machine.", a live-status badge, two buttons, three quick facts and, on the right, a man and a woman training with floating cards (machine scanned, trainer approved plan, streak). The "Ready to move?" section now shows the pair too. The page works on phones (text first, athletes below) in both themes. The figures are original vector drawings; a real photo cut-out can replace them (see `docs/HOME_PAGE_IMAGES.md`).

## 11. Sample machine QR labels (27 November)
Added `manage.py export_qr_labels` (print-ready PDF sheet plus one PNG per machine), made the demo machines' QR tokens fixed so printed samples survive a reseed, and changed the QR ink to black. Ready-made samples for all 29 demo machines are in `qr_samples/`. Tested: the QR read back from a label matches the machine's scan address (`tests/test_qr_labels.py`).

## 12. Minimal home page (27 November)
Removed the four-fact strip and the hero fact row, merged About into the home section (the menu is now Home, Programs, Trainers, Pricing), shortened the wording and removed most machine-handling text. Headline: "Train smart. Get stronger." A real photo can be added with `frontend/public/hero-photo.jpg` (see `docs/HOME_PAGE_IMAGES.md`).

## 13. Full re-test (27 November)
417 backend tests, 10 of 10 browser workflows (including the new `e2e/newmember.spec.js`: a new member signs up, sees "No trainer assigned yet", the admin assigns a trainer, the member then sees the trainer and the chat box, and the sample machine QR codes open the right machine), and about 15,500 junk-input requests across every route. One real configuration problem was found and fixed: the development server kept a database connection open per request thread for 60 seconds and could use up every database slot under heavy load (a 500 error); persistent connections are now used only when not in debug mode (the production server).

## 14. Flexoryn Home: AI home workout and posture monitoring (1 December)
A new member-side module, built from the Flexoryn Home report: squat, push-up and forward lunge followed by the phone camera. MediaPipe Pose runs on the device (model bundled inside the app), simple joint-angle rules count repetitions and flag basic posture issues, and the member saves or discards a summary. Trainers can assign exercises and, if the member shares, see summaries. Admins and technicians see nothing. Full description, rules table, privacy matrix, honest limits and report mapping: `docs/HOME_WORKOUT.md`.

Fixes found while building it: the shared error handler crashed (500) when a bad item sat inside a list in a request; the dev proxy rule for `/media` also swallowed `/mediapipe/...`; the light theme's small green badges were just under the contrast limit; a seed test assumed payments exist in the current month, which is false on the 1st.



## 15. Code-based sign in and sign up (1 December)

Sign in and sign up now use a 6-digit one-time code sent to an email address, with the password kept as a second way in. (A later change removed mobile-number codes; the phone number is an optional contact detail.) Demo mode adds one-tap demo login for all four roles and shows the code on screen; it is on only in development. Full rules, endpoints, delivery set-up and limits are in `docs/OTP_LOGIN.md`.


## December 2026 update
See `docs/RECEIPTS_AND_UI.md`: receipt email with one-page PDF, trainer plan first on the Nutrition page, new typeface (the look is otherwise unchanged).

## 5-digit backup number under every machine QR (added 15 Dec 2026)
- **Why:** the QR scan is the entry point of the maintenance workflow. When it cannot be read, the workflow must not stop.
- **What was added (nothing removed):** `Equipment.backup_code` (random, unique, 10000-99999, migration `equipment/0004_backup_code` gives every existing machine one), public lookup `GET /api/scan-code/<number>/` (same page as a QR scan, own rate limit `THROTTLE_SCAN_CODE`, default 40/min), `POST /api/scan-code/<number>/usage/`, `machine_code` accepted when filing a complaint, search by number, the number on the printed label (`export_qr_labels`, labels are now 540 x 880) and under the QR on the machine page, a "Download sticker PNG" with the number, a scan dialog that accepts the number (and prompts for it after 10 s without a scan), a `/machine/<number>` page, and a staff "Scan machine QR or enter number" button and Backup no. column.
- **Unchanged:** every QR token and the QR images themselves (the sample labels in `qr_samples/` still scan to the same machines; the demo numbers are fixed, so they also survive a reseed).
- **Fixed on the way:** the staff machine list had no fixed order, so pages could repeat or skip machines; it is now ordered by type and code.
- **Tests:** `backend/tests/test_backup_code.py` (29), `e2e/qr_code.spec.js` (camera scan of the printed label with a fake camera, number fallback, complaint by number, staff side, phone width).
