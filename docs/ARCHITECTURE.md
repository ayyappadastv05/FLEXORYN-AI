# Flexoryn AI: Architecture, Schema and Development Plan

Flexoryn AI – Smarter Fitness. Intelligent Maintenance. Better Performance.

This document is the starting point of the project. It describes the architecture, the database schema, the folder structure, the key workflows, the security model and the development plan.

## 1. System architecture

```mermaid
flowchart LR
    subgraph Browser
      UI["React + Tailwind SPA<br/>React Router, Axios, Recharts"]
    end
    subgraph Azure["Microsoft Azure"]
      API["Django REST Framework<br/>App Service (gunicorn)"]
      DB[("Azure Database<br/>for PostgreSQL")]
      BLOB[("Azure Blob Storage<br/>photos, manuals")]
    end
    GEM["Gemini API<br/>chat + image-assisted triage"]
    RZP["Razorpay<br/>orders, checkout, webhook"]
    FCM["Firebase Cloud Messaging<br/>(optional push)"]

    UI -- "HTTPS + JWT" --> API
    API --> DB
    API --> BLOB
    API -- "server side only" --> GEM
    API -- "orders, signature check" --> RZP
    RZP -- "signed webhook" --> API
    API -. optional .-> FCM
```

Key rules:

- The browser never talks to Gemini, Razorpay's secret API or the database. All keys live in environment variables on the server.
- Every request is authenticated with a JWT and authorised by role and by record ownership on the server.
- A membership is activated only by the server after it verifies a Razorpay signature (checkout response or webhook), never because the browser reports success.
- AI output is always a suggestion. Staff or trainers confirm it before it changes equipment, plans or priorities.

### Layers

| Layer | Technology | Responsibility |
|---|---|---|
| Presentation | React, Tailwind CSS, React Router, Recharts, Lucide | Four role dashboards, landing page, QR scanning |
| Transport | REST over HTTPS, Axios, JWT access and refresh tokens | Typed JSON API under `/api/` |
| Application | Django apps with services modules | Business rules: payments, workflow, risk, adaptation |
| Intelligence | Gemini over REST, OpenCV and Pillow, scikit-learn (gated), BM25 retrieval | Chatbot, fault triage, risk scoring, manual search |
| Data | PostgreSQL through the Django ORM | Relational data with foreign keys, indexes, constraints |
| Storage | Azure Blob Storage (local disk in development) | Uploaded images and manuals |

## 2. The central workflow

```mermaid
flowchart TD
    A["Machine develops an issue"] --> B{"How is it found?"}
    B -- "Client or trainer scans QR and reports" --> C["Complaint + FaultReport created"]
    B -- "Risk scoring flags High risk" --> D["Maintenance alert + inspection task"]
    C --> E["AI suggests category and priority<br/>(Gemini, rule-based fallback)"]
    E --> F["Maintenance staff inspect<br/>and confirm, modify or reject the AI suggestion"]
    D --> F
    F --> G["Staff set equipment status<br/>(status history is recorded)"]
    G --> H{"Unavailable class?"}
    H -- "No" --> Z["Normal repair flow"]
    H -- "Yes" --> I["Find active workout plans that need<br/>this equipment type, with no other unit available"]
    I --> J["Build alternatives: curated relations first,<br/>then muscle group, goal, level, restrictions, availability"]
    J --> K["AdaptationProposal for each affected plan<br/>Trainer notified"]
    K --> L{"Trainer decision"}
    L -- "Approve or modify" --> M["Plan revised, revision saved, client notified"]
    L -- "Reject" --> N["Plan unchanged, client told the machine is unavailable"]
    G --> O["Repair task, parts, history, admin approval"]
    O --> P["Equipment returns to service<br/>Trainers and clients notified"]
```

## 3. Equipment status model

| Status | Counts as | Triggers workout adaptation |
|---|---|---|
| Operational | Available | No |
| Repaired | Available | No |
| Maintenance Required | Limited (usable, flagged) | No |
| Under Inspection | Unavailable | No (usually short) |
| Under Repair | Unavailable | Yes |
| Unavailable | Unavailable | Yes |
| Retired | Unavailable | Yes |

The trigger statuses are configurable in system settings. Only maintenance staff and admins can change status. Every change is written to `EquipmentStatusHistory`.

## 4. Database schema

All 25 required tables are present. Extra tables are marked with a star in the table list below and exist to support features the brief asks for (status history, plan revisions, trainer approval, spare parts, scheduling, retrieval).

```mermaid
erDiagram
    User ||--o| ClientProfile : has
    User ||--o| TrainerProfile : has
    User ||--o| MaintenanceStaff : has
    TrainerProfile ||--o{ ClientProfile : "assigned to"
    TrainerProfile ||--o{ TrainerAvailability : sets
    TrainerProfile ||--o{ TrainerSession : runs
    ClientProfile ||--o{ ClientFeedback : gives

    MembershipPlan ||--o{ Membership : "chosen in"
    ClientProfile ||--o{ Membership : holds
    Offer ||--o{ Payment : "discounts"
    Membership ||--o| Payment : "activated by"
    ClientProfile ||--o{ Payment : makes

    Equipment ||--o{ EquipmentUsage : logs
    Equipment ||--o{ EquipmentInspection : "inspected in"
    Equipment ||--o{ EquipmentStatusHistory : "status changes"
    Equipment ||--o{ Complaint : "reported on"
    Equipment ||--o{ MaintenanceRiskAssessment : scored
    Equipment ||--o{ PreventiveSchedule : "scheduled by"

    Complaint ||--o| FaultReport : "becomes"
    Equipment ||--o{ FaultReport : has
    FaultReport ||--o{ MaintenanceTask : "leads to"
    MaintenanceTask ||--o{ MaintenanceHistory : records
    MaintenanceTask ||--o{ SparePartUsage : uses
    SparePart ||--o{ SparePartUsage : "used in"
    MaintenanceStaff ||--o{ MaintenanceTask : "assigned"

    Exercise ||--o{ ExerciseAlternative : "has alternatives"
    Exercise ||--o{ WorkoutExercise : "used in"
    ClientProfile ||--o{ WorkoutPlan : follows
    TrainerProfile ||--o{ WorkoutPlan : writes
    WorkoutPlan ||--o{ WorkoutExercise : contains
    WorkoutPlan ||--o{ WorkoutPlanRevision : "revised as"
    WorkoutExercise ||--o{ WorkoutProgress : tracked
    ClientProfile ||--o{ RecoveryRecord : reports
    ClientProfile ||--o{ BodyMeasurement : logs
    Equipment ||--o{ AdaptationProposal : "triggers"
    WorkoutPlan ||--o{ AdaptationProposal : "affected"
    AdaptationProposal ||--o{ AdaptationItem : "per exercise"

    User ||--o{ Notification : receives
    User ||--o{ ChatHistory : chats
    User ||--o{ AuditLog : "acts in"
    ManualDocument ||--o{ ManualChunk : "split into"

    User { int id PK
      string email UK
      string role
      string password_hash
      bool is_active }
    ClientProfile { int id PK
      string goal
      string experience_level
      string restriction_tags
      bool share_progress }
    MembershipPlan { int id PK
      string name
      int duration_days
      decimal price }
    Payment { int id PK
      string gateway_order_id UK
      string gateway_payment_id
      string status
      decimal amount }
    Equipment { int id PK
      string code UK
      string qr_token UK
      string equipment_type
      string status
      date installed_on }
    FaultReport { int id PK
      string ai_category
      string ai_priority
      string confirmed_category
      string confirmation_status }
    MaintenanceRiskAssessment { int id PK
      int score
      string level
      json factors }
    WorkoutPlan { int id PK
      string status
      int version }
    AdaptationProposal { int id PK
      string status
      int decided_by }
```

### Tables

| # | Table | Purpose |
|---|---|---|
| 1 | Users | Email login, role (client, trainer, maintenance, admin), hashed password |
| 2 | ClientProfiles | Goal, experience, restrictions set by trainer, assigned trainer, sharing consent |
| 3 | TrainerProfiles | Specialisation, experience, certifications |
| 4 | MaintenanceStaff | Employee id, skills |
| 5 | MembershipPlans | Monthly, yearly and custom plans |
| 6 | Memberships | A client's paid period, with start and end |
| 7 | Offers | New Year, Onam, Diwali and other coupons with validity |
| 8 | Payments | Gateway order, signed verification, status, events |
| 9 | Equipment | Inventory, unique code, secure QR token, status |
| 10 | EquipmentUsage | Sessions and minutes of use per machine |
| 11 | EquipmentInspections | Result and notes from each inspection |
| 12 | Complaints | Client or trainer reports against a machine |
| 13 | FaultReports | AI suggestion plus staff-confirmed fault |
| 14 | MaintenanceTasks | Assigned repair or preventive work, schedule, cost |
| 15 | MaintenanceHistory | Timeline of work done on each machine |
| 16 | MaintenanceRiskAssessments | Explainable risk score history |
| 17 | WorkoutPlans | Plans per client with a version number |
| 18 | Exercises | Library with equipment dependency, muscle group, tags |
| 19 | WorkoutExercises | Exercises in a plan by day and order |
| 20 | ExerciseAlternatives | Curated alternative relations with rationale |
| 21 | WorkoutProgress | Logged sets, reps, weight and completion |
| 22 | RecoveryRecords | Sleep, soreness, fatigue and general guidance |
| 23 | Notifications | In-app notifications for every role |
| 24 | ChatHistory | Assistant conversations per user |
| 25 | AuditLogs | Who did what and when |
| * | EquipmentStatusHistory | Every status change with reason and actor |
| * | WorkoutPlanRevisions | Snapshot of the plan at each revision |
| * | AdaptationProposals, AdaptationItems | Affected exercises, candidates, trainer decision |
| * | SpareParts, SparePartUsage | Stock and parts used per task |
| * | PreventiveSchedules | Recurring inspection and service intervals |
| * | BodyMeasurements | Weight and waist logs |
| * | TrainerAvailability, TrainerSessions | Scheduling |
| * | ClientFeedback | Ratings and comments for trainers |
| * | ManualDocuments, ManualChunks | Equipment manuals for retrieval (RAG) |
| * | KnowledgeArticles | Nutrition, supplement and recovery information |
| * | SystemSettings | Admin-managed settings |

### Tables added for Flexoryn AI

| Table | Purpose |
|---|---|
| `attendance_events` | Check-in and check-out sessions; a partial unique constraint allows one open session per member |
| `progress_photos` | Private photos with type, date and note; file kept in private storage |
| `nutrition_plans`, `meal_schedule_items`, `supplement_reminders` | Trainer-written plan, its meals, and reminders |
| `meal_logs`, `hydration_logs` | Member logs with estimate flag and daily water entries |
| `support_tickets`, `support_messages`, `support_events` | Tickets, messages (with staff-only notes) and the status timeline |
| `progress_insights` | AI progress summaries with provider, sources, limitations and trainer review |
| `equipment_downtime_intervals` | One row per period a machine was unusable; one open period per machine |
| `notification_preferences`, `notification_deliveries` | Muted categories, quiet hours and the delivery log |

New columns: `users.member_code`, `users.trainer_code`, `client_profiles.share_photos`.

## 5. Backend structure

```
backend/
  manage.py, requirements.txt, .env.example, pytest.ini
  fitnexa/                settings.py, urls.py, wsgi.py
  apps/
    core/                 permissions, pagination, validators, throttles
    accounts/             User, profiles, auth views, user management
    memberships/          plans, offers, payments, Razorpay service
    equipment/            inventory, QR, usage, inspections, status history
    maintenance/          complaints, fault reports, tasks, parts, risk scoring
    workouts/             exercises, plans, progress, recovery, adaptation engine, scheduling
    notifications/        notification service and API
    ai/                   Gemini client, chatbot, fault classification, manual retrieval
    audit/                audit log, system settings
    analytics/            dashboard endpoints per role
  tests/                  acceptance, permission, payment, risk, adaptation tests
```

Each app follows the same layout: `models.py`, `serializers.py`, `views.py`, `services.py` (business rules), `urls.py`, `admin.py`. Views stay thin. Rules that matter (payment verification, status changes, adaptation) live in `services.py` so tests can call them directly.

## 6. Frontend structure

```
frontend/
  package.json, vite.config.js, tailwind.config.js
  public/staticwebapp.config.json   SPA fallback for Azure Static Web Apps
  src/
    api/                  axios client with JWT refresh, error helpers, authenticated downloads
    auth/                 AuthContext (user, role, logout)
    components/           ui kit (Button, Card, Table, Modal, Tabs, forms), Crud, charts (Recharts), Toast
    hooks/                useFetch, useList, useAction
    lib/                  formatting, status colours, notification link routing
    layout/               AppShell (sidebar, top bar), NotificationBell
    pages/
      public/             Landing, Login, Register
      shared/             Notifications, Assistant, Profile, QR card, Equipment board, public QR scan, Insights
    portals/
      client/ trainer/ maintenance/ admin/    one folder per role: index.jsx (nav + routes) and pages/
```

The maintenance pages are shared: the maintenance portal and the admin portal both mount `maintenanceRoutes()`, and admin-only actions (approve costly repairs, retire a machine, delete) appear only for the admin role. The server enforces the same rules.

## 7. Security model

| Requirement | How it is met |
|---|---|
| Authentication | JWT access (15 min) and refresh (rotating, blacklisted on logout) |
| Roles | Role on the user, checked by permission classes on every endpoint |
| Portal check | Login requires the portal; an account whose role differs is refused |
| Ownership | Clients see only their records; trainers only assigned clients; maintenance cannot read or change payments and memberships |
| Passwords | Django PBKDF2-SHA256 hashing with validators; no plain text anywhere |
| Input validation | DRF serializers and model validators on every write |
| Uploads | Extension, size (5 MB) and real image decoding checks; random filenames |
| Rate limiting | Throttles on login, registration, payments and AI endpoints |
| Payments | Server-side HMAC verification of checkout and webhook signatures; idempotent activation |
| QR codes | Encode an unguessable token URL; the public view shows name, code and status only |
| Secrets | Environment variables only, `.env.example` documented, `.env` ignored |
| Audit | Login, payment, status, approval, role and settings changes are logged |
| Backups | Azure PostgreSQL automated backups; documented in the deployment guide |

## 8. AI integrations and honest limits

| Feature | What runs | Fallback | Limit |
|---|---|---|---|
| Chatbot | Gemini with a structured prompt, context from the signed-in user's own data | Scripted answers from live data | Health and injury questions are referred to a professional |
| Fault triage | Gemini with the text and optional photo | Keyword rules | Never claims to see internal electrical or mechanical faults from a photo |
| Manual search | BM25 over stored manual chunks, summary from retrieved text only | Passages shown directly | Says so when nothing matches |
| Risk scoring | Transparent rule-based score with listed factors | n/a | scikit-learn model is trained only when enough labelled history exists |
| Workout alternatives | Database rules over exercise relations, goals, level and restrictions | n/a | Trainer approval required before any plan changes |

Gemini and Razorpay need your keys. Without them the app runs in clearly labelled development modes (rule-based AI, mock payment gateway). The mock gateway is refused when `DEBUG` is off.

## 9. Development plan

| Phase | Scope | Done when |
|---|---|---|
| 1 | Setup: repo, Django, PostgreSQL, env config | Server starts against PostgreSQL |
| 2 | Auth: register, login, JWT, four roles, permissions | Role tests pass |
| 3 | Four dashboards | Every role signs in and sees its own pages |
| 4 | Memberships, payments, offers, plans, notifications | Verified test payment activates a membership |
| 5 | Equipment, QR, complaints, faults, tasks, history | Complaint becomes a tracked repair |
| 6 | AI: chatbot, image-assisted triage, recommendations | AI suggests, staff confirm |
| 7 | Risk intelligence (rule-based) | Risk scores with explainable factors |
| 8 | Workout adaptation | Unavailable machine produces trainer proposals |
| 9 | Testing | Acceptance tests 1 to 10 pass on real records |
| 10 | Deployment | Guide for Azure App Service, PostgreSQL and Blob Storage |
