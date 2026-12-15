# Flexoryn AI: API reference

The full machine-readable contract is `docs/openapi.yml` (OpenAPI 3). When the server runs it is also served live:

- Swagger UI: `/api/docs/`
- Raw schema: `/api/schema/`

## Conventions

- Base path `/api/`. JSON in and out. File uploads use `multipart/form-data`.
- Authentication: `POST /api/auth/login/` with `{email, password, portal}` returns `{user, access, refresh}`. Send `Authorization: Bearer <access>`. The access token lives 15 minutes; `POST /api/auth/refresh/` rotates the refresh token. Logout blacklists it.
- Errors share one shape: `{"detail": "What went wrong", "errors": {"field": ["message"]}}` with a fitting status (400 validation, 401 not signed in, 403 role or ownership, 404 missing, 429 throttled).
- Lists are paginated `{count, next, previous, results}` (query `page`, `page_size` up to 100). A few small lists (plans, offers, equipment types, settings, reports) return plain arrays.
- Filtering and search use query parameters such as `?status=active&search=arjun`.
- Roles: `client`, `trainer`, `maintenance`, `admin`. The server decides what each role may do; `GET /api/admin/permission-matrix/` prints the matrix.
- AI endpoints always return the engine used (`gemini` or `rules`) and are suggestions only. Fault photos are evidence for staff, never a diagnosis.
- Payments: the browser never marks a payment as paid. `POST /api/payments/quote/` prices a plan and coupon on the server, `create-order` opens an order, and `verify` (or the signed webhook) activates the membership after the signature is checked.

## Endpoints (245 operations)

The endpoints added for Flexoryn AI (attendance, progress photos, nutrition, support, AI progress summary, downtime, notification settings) are listed in `docs/FLEXORYN_ENHANCEMENTS.md`, section 4, and in `docs/openapi.yml`.

### Workout adaptations

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/adaptations/` |  |
| GET | `/api/adaptations/{id}/` |  |
| POST | `/api/adaptations/{id}/decide/` |  |

### Administration

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/admin/audit-logs/` |  |
| POST | `/api/admin/notifications/broadcast/` | Send an announcement to a role (admin) |
| GET | `/api/admin/notifications/broadcasts/` | Announcements already sent (from the audit log) |
| GET | `/api/admin/permission-matrix/` | Role permission matrix |
| GET | `/api/admin/settings/` | List system settings |
| GET | `/api/admin/settings/{key}/` | Read or change one setting |
| PATCH | `/api/admin/settings/{key}/` | Read or change one setting |

### AI assistant and triage

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/ai/chat/` | Ask the assistant |
| GET | `/api/ai/chat/history/` | My chat history (GET) / clear it (DELETE) |
| DELETE | `/api/ai/chat/history/` | My chat history (GET) / clear it (DELETE) |
| GET | `/api/ai/status/` | Which engine is answering, and how many questions remain today |

### Analytics and insights

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/analytics/admin/` | Admin dashboard data |
| GET | `/api/analytics/client/` | Client dashboard data |
| GET | `/api/analytics/insights/` | Plain-language findings |
| GET | `/api/analytics/maintenance/` | Maintenance dashboard data |
| GET | `/api/analytics/trainer/` | Trainer dashboard data |
| GET | `/api/analytics/workflow/` | Workflow monitor |

### Authentication

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/change-password/` | Change password |
| POST | `/api/auth/login/` | Sign in |
| POST | `/api/auth/logout/` | Sign out (blacklists the refresh token) |
| POST | `/api/auth/refresh/` |  |
| POST | `/api/auth/register/` | Create a client account |

### Members

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/clients/` |  |
| GET | `/api/clients/{id}/` |  |
| PATCH | `/api/clients/{id}/` |  |
| POST | `/api/clients/{id}/assign-trainer/` |  |

### Complaints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/complaints/` |  |
| POST | `/api/complaints/` |  |
| GET | `/api/complaints/{id}/` |  |

### Equipment and QR

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/equipment/` |  |
| POST | `/api/equipment/` |  |
| GET | `/api/equipment/{id}/` |  |
| PATCH | `/api/equipment/{id}/` |  |
| GET | `/api/equipment/{id}/inspections/` |  |
| POST | `/api/equipment/{id}/inspections/` |  |
| GET | `/api/equipment/{id}/qr/` |  |
| POST | `/api/equipment/{id}/regenerate-qr/` |  |
| GET | `/api/equipment/{id}/risk/` |  |
| POST | `/api/equipment/{id}/set-status/` |  |
| GET | `/api/equipment/{id}/status-history/` |  |
| GET | `/api/equipment/{id}/timeline/` |  |
| GET | `/api/equipment/{id}/usage/` |  |
| POST | `/api/equipment/{id}/usage/` |  |
| GET | `/api/equipment/summary/` |  |
| GET | `/api/equipment/types/` |  |

### Exercise alternatives

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/exercise-alternatives/` |  |
| POST | `/api/exercise-alternatives/` |  |
| GET | `/api/exercise-alternatives/{id}/` |  |
| PATCH | `/api/exercise-alternatives/{id}/` |  |
| DELETE | `/api/exercise-alternatives/{id}/` |  |

### Exercise library

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/exercises/` |  |
| POST | `/api/exercises/` |  |
| GET | `/api/exercises/{id}/` |  |
| PATCH | `/api/exercises/{id}/` |  |
| DELETE | `/api/exercises/{id}/` |  |
| GET | `/api/exercises/{id}/alternatives/` |  |

### Fault reports

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/faults/` |  |
| GET | `/api/faults/{id}/` |  |
| POST | `/api/faults/{id}/review/` |  |

### Client feedback

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/feedback/` |  |
| POST | `/api/feedback/` |  |
| GET | `/api/feedback/summary/` |  |

### Health check

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health/` | Health check |

### Knowledge articles

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/knowledge/` |  |
| POST | `/api/knowledge/` |  |
| GET | `/api/knowledge/{id}/` |  |
| PATCH | `/api/knowledge/{id}/` |  |
| DELETE | `/api/knowledge/{id}/` |  |

### Maintenance history

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/maintenance-history/` |  |

### Manuals (retrieval)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/manuals/` |  |
| POST | `/api/manuals/` |  |
| GET | `/api/manuals/{id}/` |  |
| DELETE | `/api/manuals/{id}/` |  |
| POST | `/api/manuals/ask/` |  |
| GET | `/api/manuals/search/` |  |

### Me

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/me/` | My profile |
| PATCH | `/api/me/` | My profile |
| GET | `/api/me/membership/` | My membership state and history |

### Body measurements

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/measurements/` |  |
| POST | `/api/measurements/` |  |
| GET | `/api/measurements/{id}/` |  |
| DELETE | `/api/measurements/{id}/` |  |
| GET | `/api/measurements/trend/` |  |

### Memberships

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/memberships/` |  |
| GET | `/api/memberships/{id}/` |  |
| POST | `/api/memberships/{id}/cancel/` |  |
| POST | `/api/memberships/{id}/extend/` |  |

### Notifications

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/notifications/` |  |
| POST | `/api/notifications/{id}/read/` | Mark one notification read |
| POST | `/api/notifications/read-all/` | Mark all my notifications read |
| GET | `/api/notifications/unread-count/` | Unread notification count |

### Offers and coupons

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/offers/` |  |
| POST | `/api/offers/` |  |
| GET | `/api/offers/{id}/` |  |
| PATCH | `/api/offers/{id}/` |  |
| DELETE | `/api/offers/{id}/` |  |
| GET | `/api/offers/active/` | Offers a client can use today |

### Payments

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/payments/` |  |
| GET | `/api/payments/{id}/` |  |
| GET | `/api/payments/{id}/receipt/` |  |
| POST | `/api/payments/{id}/refund/` |  |
| POST | `/api/payments/create-order/` | Create a payment order |
| POST | `/api/payments/manual/` |  |
| POST | `/api/payments/mock-checkout/` | Development-only mock checkout |
| POST | `/api/payments/quote/` | Price a plan with an optional offer code |
| POST | `/api/payments/report-failure/` | Report that checkout failed or was cancelled |
| POST | `/api/payments/verify/` | Verify a payment signature |
| POST | `/api/payments/webhook/` | Razorpay webhook |

### Membership plans

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/plans/` |  |
| POST | `/api/plans/` |  |
| GET | `/api/plans/{id}/` |  |
| PATCH | `/api/plans/{id}/` |  |
| DELETE | `/api/plans/{id}/` |  |

### Preventive maintenance

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/preventive-schedules/` |  |
| POST | `/api/preventive-schedules/` |  |
| GET | `/api/preventive-schedules/{id}/` |  |
| PATCH | `/api/preventive-schedules/{id}/` |  |
| DELETE | `/api/preventive-schedules/{id}/` |  |
| POST | `/api/preventive-schedules/generate-due/` |  |

### Recovery records

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/recovery/` |  |
| POST | `/api/recovery/` |  |
| GET | `/api/recovery/{id}/` |  |
| DELETE | `/api/recovery/{id}/` |  |
| GET | `/api/recovery/today/` |  |

### CSV reports

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/reports/` | CSV reports my role may export |
| GET | `/api/reports/{name}/` | Download a CSV report |

### Maintenance risk score

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/risk/` |  |
| POST | `/api/risk/refresh/` |  |

### Public QR scan

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/scan/{token}/` | What a QR scan shows |
| POST | `/api/scan/{token}/usage/` | Log minutes used on a scanned machine |
| GET | `/api/scan-code/{number}/` | The same page, opened by the 5-digit number printed under the QR (spaces and dashes allowed). Rate limited. |
| POST | `/api/scan-code/{number}/usage/` | Log minutes used, by number |

### Trainer sessions

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/sessions/` |  |
| POST | `/api/sessions/` |  |
| GET | `/api/sessions/{id}/` |  |
| POST | `/api/sessions/{id}/cancel/` |  |
| POST | `/api/sessions/{id}/complete/` |  |

### Spare parts

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/spare-parts/` |  |
| POST | `/api/spare-parts/` |  |
| GET | `/api/spare-parts/{id}/` |  |
| PATCH | `/api/spare-parts/{id}/` |  |
| DELETE | `/api/spare-parts/{id}/` |  |

### Repair tasks

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/tasks/` |  |
| POST | `/api/tasks/` |  |
| GET | `/api/tasks/{id}/` |  |
| PATCH | `/api/tasks/{id}/` |  |
| POST | `/api/tasks/{id}/assign/` |  |
| POST | `/api/tasks/{id}/cancel/` |  |
| POST | `/api/tasks/{id}/claim/` |  |
| POST | `/api/tasks/{id}/complete/` |  |
| POST | `/api/tasks/{id}/decide/` |  |
| GET | `/api/tasks/{id}/history/` |  |
| POST | `/api/tasks/{id}/hold/` |  |
| POST | `/api/tasks/{id}/start/` |  |
| POST | `/api/tasks/{id}/use-part/` |  |

### Trainer availability

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/trainer-availability/` |  |
| POST | `/api/trainer-availability/` |  |
| GET | `/api/trainer-availability/{id}/` |  |
| PATCH | `/api/trainer-availability/{id}/` |  |
| DELETE | `/api/trainer-availability/{id}/` |  |

### Trainers

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/trainers/` |  |

### Users (admin)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/users/` |  |
| POST | `/api/users/` |  |
| GET | `/api/users/{id}/` |  |
| PUT | `/api/users/{id}/` |  |
| PATCH | `/api/users/{id}/` |  |

### Workout plans

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/workout-plans/` |  |
| POST | `/api/workout-plans/` |  |
| GET | `/api/workout-plans/{id}/` |  |
| PATCH | `/api/workout-plans/{id}/` |  |
| DELETE | `/api/workout-plans/{id}/` |  |
| POST | `/api/workout-plans/{id}/activate/` |  |
| POST | `/api/workout-plans/{id}/archive/` |  |
| POST | `/api/workout-plans/{id}/items/` |  |
| PATCH | `/api/workout-plans/{id}/items/{item_id}/` |  |
| DELETE | `/api/workout-plans/{id}/items/{item_id}/` |  |
| POST | `/api/workout-plans/{id}/restore-original/` |  |
| GET | `/api/workout-plans/{id}/revisions/` |  |
| POST | `/api/workout-plans/generate-draft/` |  |

### Workout progress

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/workout-progress/` |  |
| POST | `/api/workout-progress/` |  |
| GET | `/api/workout-progress/{id}/` |  |
| DELETE | `/api/workout-progress/{id}/` |  |
| GET | `/api/workout-progress/summary/` |  |

