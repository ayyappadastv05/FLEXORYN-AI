# Flexoryn AI: Security Audit

Audit date: 2 December 2026. Scope: the Django API, the PostgreSQL database set-up, the React web app, the Android wrapper and the files shipped in the zip packages.

This is a review of **this code base in a development sandbox**. It is not a penetration test of a live deployment, and it has not been checked by an outside security professional. Anything that could not be tested here is listed in section 6.

## 1. Result in one table

| # | Request | Result |
|---|---------|--------|
| 1 | Every API route checks authentication and authorization | **Pass.** All 270 operations reject an anonymous caller (401/403) except 13 that are public on purpose. Role and ownership checks were exercised for 5 roles. |
| 2 | Database permissions and row-level security | **Partly.** PostgreSQL has **no RLS policies**. Row access is enforced in the Django layer and is covered by tests. Least-privilege database roles are provided as a script but **were not run here**. |
| 3 | Secrets in frontend code or public files | **Pass.** No API key, token or database credential was found in the frontend source, build output, Android assets, scripts, docs, OpenAPI file or the zip packages. Nothing needs rotating on the evidence of the files. |

Eight problems were found and fixed (section 5). Everything else reviewed was already correct.

## 2. Authentication and authorization

**Method.** The OpenAPI schema lists every operation (270). Each was called as an anonymous user and then as admin, trainer, maintenance and client. Separately, 30 record collections were read, changed and deleted by users who do not own the record (1,968 cross-user checks), and 9 endpoints that take `?client=` were tried by 7 users against 3 members.

**Public on purpose** (all return only what the page needs):

| Route | Why public | Guard |
|-------|-----------|-------|
| `GET /api/health/` | uptime check | returns status only |
| `POST /api/auth/login/`, `refresh/`, `otp/*`, `demo-login/` | sign-in | rate limited; email one-time codes stored as HMAC hashes, 5 tries, 5 min life; login answers do not reveal whether an account exists; demo login exists only when `DEMO_MODE` is on |
| `POST /api/auth/register/` | old password sign-up | closed (403) unless `ALLOW_PASSWORD_REGISTER=true` |
| `GET /api/auth/config/` | tells the page which sign-in methods exist | lists demo accounts only in demo mode |
| `GET /api/scan/{token}/` | machine QR status page | shows equipment status only, no staff or member data |
| `GET /api/public/plans/` | pricing page | plan name, price, length, features |
| `POST /api/payments/webhook/` | payment gateway callback | HMAC signature required; unsigned requests get 400 |

**What each role may see** (confirmed by tests in `backend/tests/test_security.py`):

| Record | Owner | Assigned trainer | Other trainer | Other member | Admin | Maintenance |
|--------|:-----:|:----------------:|:-------------:|:------------:|:-----:|:-----------:|
| Progress photos (and image bytes) | yes | only if the member allowed sharing photos | no | no | **no** | no |
| Body measurements, recovery logs | yes | only if the member allowed sharing measurements | no | no | **no** | no |
| Meal logs, water logs | yes | no | no | no | **no** | no |
| Nutrition plans | yes | yes | no | no | **no** (fixed, see F3) | no |
| Home workout data | yes | via the member's sharing setting | no | no | **no** | **no** |
| Chat with trainer | yes | yes | no | no | no | no |
| Support tickets | yes | yes, when routed to them | no | no | yes | no |
| Payments | yes | no | no | no | yes | no |
| Memberships list, refunds, manual payments | no | no | no | no | admin only | no |
| Notifications | recipient only | no | no | no | no | no |

Other checks:

- Nobody can create a record inside another member's account by naming them (`client` field is ignored or refused) for meal logs, water, measurements, recovery and photos.
- A trainer with consent can look but not change or delete a member's records. Every trainer view of a photo is written to the audit log.
- A member cannot make themselves staff or admin through the profile endpoint, and cannot choose a role when registering.
- A deactivated account loses access on its next request. Forged or garbage tokens are rejected.
- No serializer uses `fields = '__all__'`. No raw SQL, `eval`, `pickle`, `csrf_exempt` or disabled TLS verification exists outside seed data and tests.
- `manage.py check --deploy` reports only the short test key and an HSTS preload suggestion. Production settings turn on secure cookies, SSL redirect, HSTS and `X-Frame-Options: DENY`.

## 3. Database permissions and row-level security

**What exists.** One PostgreSQL role (`fitnexa`) is used by the app. It is not a superuser and does not bypass RLS, but in the development database it owns all 76 tables and holds `CREATEDB` (needed by the test runner). `pg_policies` is empty and no table has RLS switched on.

**Why that is acceptable here, and where it is weaker.** Members sign in to Django, not to PostgreSQL. The database sees one account for everybody, so a row-level policy would have to be driven by a per-request setting (`SET app.user_id = ...`) that the Django code writes. That is possible but is a large change with its own risks. Today the protection is the scoped queryset on every view, and the tests below. A bug in one view could therefore expose rows; PostgreSQL would not stop it. That is the honest trade-off.

**Read / create / update / delete tests.** `test_security.py` creates each private record as its owner, then tries to read it, list it, change it and delete it as the assigned trainer, another trainer, another member, admin, maintenance and an anonymous caller, for: meal logs, water logs, measurements, recovery logs, progress photos (and image bytes), nutrition plans, chat, support tickets, payments and memberships, notifications and Home workout. It also proves the owner can still change (where editing exists) and delete their own record, and that a trainer's consent is limited to the assigned trainer.

**Least-privilege script.** `backend/deploy/db_hardening.sql` creates `flexoryn_owner` (runs migrations only) and `flexoryn_app` (the running server: read and write rows only, no schema changes, cannot edit or delete the audit log). Use it for production.

> **Not tested.** The sandbox does not have a PostgreSQL administrator login, so this script was written but **not executed**. Run it first on a scratch database and run the test suite against it before relying on it.

## 4. Secrets

**Checked:** frontend `src`, `public`, `index.html`, `dist`, Android project, `docs`, `e2e`, shell and batch scripts, `.env.example` files, the OpenAPI file and the contents of all four zip packages. Patterns searched: Google API keys, Razorpay keys, OpenAI-style keys, AWS keys, GitHub tokens, private-key blocks, SendGrid keys, database URLs with passwords and JSON web tokens, plus any literal assignment to `*SECRET*`, `*KEY*`, `*PASSWORD*` or `*TOKEN*`.

**Result:** no real credential found. Where secrets live:

| Secret | Where it is read | Reaches the browser? |
|--------|------------------|----------------------|
| `DJANGO_SECRET_KEY` | server environment | no |
| `DB_PASSWORD` | server environment | no |
| `GEMINI_API_KEY` | server only, sent as a header to Google, never logged | no |
| `RAZORPAY_KEY_SECRET`, webhook secret | server only | no (only the public key id is sent to checkout, which is how Razorpay works) |
| `EMAIL_HOST_PASSWORD` | server only | no |

The frontend reads one build variable, `VITE_API_BASE_URL`, which is a web address. The real `backend/.env` is excluded from the source zip and from git (`.gitignore`); the zips contain only `.env.example` files, whose key fields are empty.

**Leaked keys to rotate: none found in the files.** Two cautions that are not leaks:

1. The development values `fitnexa_dev_pw` (database) and `FitNexa@Demo2026` (demo accounts) are in the sandbox `.env` and the seed data. Never use them on a real server. Demo mode is off by default outside development.
2. If you ever pasted a real Gemini, Razorpay or email app password into a chat, email or screenshot while building this, treat it as exposed and rotate it. This audit can only see the files.

## 5. Problems found and fixed

| ID | Problem | Fix | Test |
|----|---------|-----|------|
| F1 | A progress photo whose file was missing returned a 500 error | returns 404 | `test_missing_photo_file_is_a_clean_404_not_a_server_error` |
| F2 | Updating trainer availability with a missing time returned a 500 error | validates against the stored times; 400 on a bad range | `test_partial_update_of_availability_does_not_crash` |
| F3 | Admin could read every member's nutrition plan, against the admin privacy rule | nutrition plans are now member and trainer only | `test_nutrition_plans_are_for_the_member_and_their_trainer_only` |
| F4 | `/api/schema/` and `/api/docs/` were public, listing every endpoint | off unless `API_DOCS_ENABLED=true` (default only in development) | `test_api_docs_are_off_unless_switched_on` |
| F5 | Some admin changes left no audit row: exercise alternatives (edit, delete), knowledge articles (delete), preventive schedules (edit, delete, generate due) | audit rows added | `test_admin_changes_to_alternatives_knowledge_and_schedules_are_logged` |
| F6 | Django's built-in `/django-admin/` site was always mounted | off unless `DJANGO_ADMIN_ENABLED=true`; admin-role users have no model permissions there anyway | `test_admin_role_users_see_no_data_in_the_django_admin` |
| F7 | Copying `.env.example` unchanged would put a publicly known signing key into production | the server refuses to start in production with a placeholder or a key shorter than 32 characters | `test_a_placeholder_secret_key_stops_a_production_start` |
| F8 | `frontend/.env.example` still listed an unused `VITE_SHOW_DEMO` switch | removed (demo mode is decided by the server) | `test_frontend_only_reads_public_build_variables` |

A static scan also listed other write actions with no `audit` call in their own view code (maintenance task actions, membership cancel and extend, support replies and others). Those call service functions that write the audit row; the admin ones that did not were the F5 set.

## 6. Known limits and things for you to decide

- **No PostgreSQL RLS** (section 3). Add it later only if you want a second layer.
- **`db_hardening.sql` was not executed** in the sandbox.
- **Sign-in tokens are kept in browser local storage** so a page refresh keeps you signed in. No place in the front end writes untrusted HTML (no `dangerouslySetInnerHTML`, `innerHTML` or `eval`), which is the main way that storage is attacked. Access tokens last 15 minutes and refresh tokens rotate and can be revoked. Moving to HTTP-only cookies would be stronger but is a larger change.
- **Real delivery services were not tested**: email, Gemini and Razorpay could not be reached from the sandbox, so their key handling was reviewed in code only.
- **Production checklist:** `DJANGO_DEBUG=false`, a generated `DJANGO_SECRET_KEY`, `DEMO_MODE=false`, `ALLOW_PASSWORD_REGISTER=false`, `PAYMENT_ALLOW_MOCK=false`, real `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`, `DB_SSLMODE=require`, the least-privilege database roles, and HTTPS only.
- Rate limits exist for sign-in, one-time codes and registration. No account lock-out beyond that and no two-factor step for admins.

## 7. How to re-run

```bash
cd backend
.venv/bin/python -m pytest tests/test_security.py -q
```
