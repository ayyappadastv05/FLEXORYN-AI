# Report material: Flexoryn AI

Ready-to-adapt text for the project report, presentation and viva. Edit names, dates and guide details to match your college format.

**Title:** Flexoryn AI: AI-Powered Smart Fitness Management and Intelligent Equipment Maintenance System
**Student:** Ayyappadas TV, B.Sc. Computer Technology, Sri Ramakrishna College of Arts and Science, Coimbatore

## 1. Abstract

Gyms run membership, training and equipment upkeep as separate chores, so a broken machine quietly ruins members' workout plans and repairs wait for someone to notice. Flexoryn AI is a web application that connects these. Four role-based portals (client, trainer, maintenance technician, administrator) share one PostgreSQL database behind a Django REST API with JWT authentication. Members pay for memberships through Razorpay with server-side signature verification. Every machine carries a secret QR code that lets anyone report a fault in seconds. Complaints become fault reports that Gemini or keyword rules classify as a suggestion for staff to confirm. A transparent rule-based score ranks machines by maintenance risk and lists the reasons. When a machine goes out of service, the system finds the affected workout plans and proposes alternatives that respect each member's goal, level, restrictions and equipment availability, and the trainer approves, modifies or rejects each change. The application follows one principle throughout: AI suggests, people decide. Flexoryn AI adds attendance by a separate entrance QR with member and trainer codes, a QR-based equipment workflow in which a repair is verified by someone other than the technician, a private progress-photo timeline that a trainer can open only with the member's consent, nutrition and hydration planning with clearly labelled estimates, a support-ticket centre, rule-based progress summaries that state their sources and limits, measured downtime and repair-time reports, notification settings, and an installable web app. It includes audit logging, role-based access, consent-gated personal data, 343 automated API tests, ten acceptance scenarios and browser tests for every portal, and is ready to deploy on Microsoft Azure.

**Keywords:** gym management, equipment maintenance, rule-based risk scoring, attendance, workout adaptation, QR code, Django REST Framework, React, PostgreSQL, Gemini, retrieval, role-based access.

## 2. Problem statement

1. Equipment faults are found late, reported informally and not tracked to completion.
2. When a machine is unavailable, trainers must manually find and rewrite every affected plan.
3. Membership, payment and offer handling is manual or split across tools, which leads to errors and disputes.
4. Managers lack one view of revenue, usage, repairs and approvals.
5. Existing AI features often act without human review, or claim more than they can know (for example diagnosing a machine from a photo).

## 3. Objectives

1. Provide secure, role-based portals for clients, trainers, maintenance staff and administrators.
2. Handle plans, offers, payments and memberships with server-verified payments.
3. Give every machine a QR identity and a complete fault-to-repair record.
4. Suggest, explain and rank maintenance risk without changing equipment status automatically.
5. Adapt workout plans when equipment is unavailable, with trainer approval.
6. Offer an assistant and AI triage that say which engine answered and stay inside safe limits.
7. Give administrators live analytics, reports, approvals and an audit trail.
8. Record attendance with a signed, short-lived entrance QR that is separate from the equipment QR.
9. Keep sensitive personal data (progress photos, measurements) private by default and share it with a trainer only with the member's consent.
10. Support everyday member help through tickets with routing, priority, due dates and feedback.
11. Measure equipment downtime, availability and mean time to repair from recorded status changes.
12. Deliver the system with tests, documentation and a cloud deployment guide.

## 4. Scope and limitations

- Single-gym deployment. Multi-branch support is future work.
- Payments run in Razorpay test mode for the project; going live needs a business account and review.
- Gemini and Razorpay require keys and internet. Without them the system uses rule-based answers and a labelled mock gateway.
- The AI never diagnoses internal mechanical or electrical faults from a photo and never gives medical advice. It refers such questions to a professional.
- The learned risk model is optional and trains only with enough labelled history; the default score is rule-based and explainable.
- Web application only; no native mobile apps. The layout is responsive and works on phones, including QR scanning through the phone camera app.

## 5. Modules

| Module | Main features |
|---|---|
| Authentication and roles | Email login, portal check, JWT with rotating refresh, password rules, forced password change for temporary passwords |
| Membership and payments | Plans, coupons, server-side pricing, Razorpay orders, signature and webhook verification, receipts, refunds, counter payments, expiry reminders |
| Equipment | Inventory, status model with history, usage, inspections, secret QR tokens, public scan page, spare parts |
| Complaints and faults | QR or in-app reporting with photo, upload checks, AI-assisted triage, staff confirmation, duplicate protection |
| Maintenance | Repair tasks, parts, costs, approval above a limit, preventive schedules, history |
| Maintenance risk score | Rule-based score from usage, age, complaints, faults and inspections, with listed factors and thresholds from settings |
| Workout management | Exercise library with alternatives, plans and revisions, progress, recovery, measurements with consent, AI plan draft |
| Workout adaptation | Affected plans found when equipment is unavailable, alternatives ranked, trainer decision, client notified |
| Assistant and retrieval | Role-aware chat, safety replies, manual search (BM25) with citations |
| Attendance | Member and trainer codes, signed entrance QR with direction, check-in and check-out, manual correction, no-show nudges |
| QR equipment workflow | Complaint ID and evidence, accept, inspect, ETA, independent verification, rework, audit trail, QR reissue |
| Progress photos | Private storage, consent-based trainer access, metadata removed, deletion, side-by-side compare |
| Nutrition and hydration | Trainer meal structure, meal and water logs, estimates labelled, adherence summaries, supplement reminders only |
| Support centre | Categories, routing, priority and due date, status timeline, internal notes, feedback |
| AI progress summary | Rule-based findings, optional Gemini wording, sources and limitations shown, trainer review |
| Downtime reports | Downtime periods, availability, mean time to repair, repeat complaints |
| Notifications | In-app alerts per role, announcements, muting, quiet hours, delivery log |
| Installable app | Manifest, service worker (no API caching), offline page, camera QR scan with fallback |
| Administration | Dashboards, reports (CSV), settings, permission matrix, audit log |

## 6. Methodology

- **Process:** incremental development in ten phases (setup, authentication, dashboards, payments, equipment, AI, risk, adaptation, testing, deployment). Each phase ended with passing tests.
- **Design:** requirements drawn from the project brief; ER and workflow diagrams (`docs/diagrams`); API contract written as OpenAPI and used by the front end.
- **Architecture:** three tiers: React single-page application, Django REST API with service modules for business rules, PostgreSQL. External services (Gemini, Razorpay, Blob Storage) are reached only from the server.
- **Testing:** pytest against PostgreSQL, ten acceptance scenarios, Playwright browser specs per portal, OpenAPI schema check.
- **Deployment:** Azure App Service, Static Web Apps, PostgreSQL Flexible Server, Blob Storage.

## 7. The four innovations

1. **Transparent maintenance risk score.** Score (0 to 100) = sum of capped rule points for machine age, recent usage, complaints, confirmed faults, repeat issues, overdue inspection, pending repair tasks, flagged status and missing service records. The screen lists each factor with its points and maximum. Thresholds are administrator settings. The score raises an alert and an inspection task; it never alters status.
2. **Workout adaptation with approval.** Trigger statuses are configurable. For each affected plan the engine searches curated alternatives first, then exercises with the same muscle group, filtered by goal, level, restrictions and available equipment, and stores them as a proposal. The plan changes only when the trainer approves or modifies it, and each change keeps a revision.
3. **AI-assisted fault classification.** Gemini (text and optional photo) or keyword rules propose a category and priority. The response states the engine. Staff confirm, change or reject. The prompt and the interface treat a photo as evidence for a person.
4. **QR equipment identity.** Each machine has a random 32+ character token encoded in a URL. The public page shows only name, code and status and accepts a report or usage log. The administrator can regenerate a token if a sticker is damaged or leaked.

## 8. Security and privacy

JWT with short access tokens; role and ownership checks on every endpoint; PBKDF2 hashed passwords; upload checks (type, size, image decoding); throttling on login, registration, payments, AI and public routes; HMAC verification of payment signatures; secrets only in environment variables; HTTPS, HSTS and secure cookies in production; audit log of logins, payments, approvals, status and settings changes; body measurements, recovery notes and progress photos visible to a trainer only with the member's consent and never to administrators; photos kept in private storage and served only through an authenticated route; image metadata removed on upload; a signed two-minute entrance QR token.

## 9. Results

| Measure | Result |
|---|---|
| Automated API tests | 343 passing on PostgreSQL |
| Acceptance scenarios | 10 of 10 passing, including the role boundaries, payment verification and adaptation flow |
| Browser specs | 6 of 6 passing: 4 portals, a smoke test of every page and the new wellness, support and downtime flows |
| API surface | 245 operations documented in OpenAPI, no schema warnings |
| Screens | Dedicated pages for every role across four portals, responsive down to 390 px width, no horizontal overflow in the checked pages |
| Database | 25 required tables plus supporting tables, UTF-8, foreign keys and indexes |

*Add screenshots here from `e2e` runs (dashboards, payment, adaptation approval, QR scan, risk board, audit log) and your own timings from a deployed copy.*

## 10. Future scope

Multi-branch support; push notifications (FCM) with a device-token registry; wearable and smart-equipment sensor feeds for usage and vibration; a learned risk model once a year of labelled history exists; automated spare-part ordering; a dietitian review step for nutrition plans; multilingual interface (Tamil, Malayalam, Hindi); a private blob container for progress photos.

## 11. Conclusion

Flexoryn AI shows that a gym can run members, trainers and equipment as one connected system without handing decisions to an algorithm. Every automated step is explained, reviewed by the right person and logged.

## 12. Likely viva questions

| Question | Short answer |
|---|---|
| Why Django REST and React? | Django gives secure defaults, an ORM with migrations and a strong permission model; React gives interactive dashboards. A REST contract lets both be tested separately. |
| Why PostgreSQL? | Relational integrity, constraints, indexes, JSON fields for factors and events, and Azure managed hosting. |
| How do you stop a user from faking a payment? | The browser only starts an order. The server prices it, then activates the membership after verifying Razorpay's HMAC signature or webhook. Tests send forged and replayed signatures. |
| Is the AI really predicting failures? | The default is a transparent rule score, not a claim of prediction. A learned model is optional and refuses to train without enough labelled data. |
| What stops the AI from being wrong in a harmful way? | It only suggests. Staff confirm faults, trainers approve plan changes, health questions go to a professional, and the engine used is shown. |
| How is privacy handled? | Consent flag for measurements and recovery notes; admins are blocked at the API; the audit log records access to sensitive actions. |
| What if Gemini or Razorpay is down? | The assistant and triage fall back to rule-based logic. Payments fail safely without activating anything. |
| How does a machine failure reach the trainer? | Status change triggers the adaptation engine; the trainer receives a proposal and a notification; the client is told after the decision. |
| How is QR secure? | Random token, public view limited to safe fields, rate limited, regenerable. |
| How did you test it? | 343 API tests, 10 acceptance scenarios, browser specs for each role, schema validation. |
| How is it deployed? | Azure App Service (gunicorn), Static Web Apps, PostgreSQL Flexible Server, Blob Storage, environment-based configuration. |
| How are progress photos kept private? | Stored outside the public media folder, served through an authenticated route with no-store caching, metadata removed, visible to a trainer only while the member's consent flag is on, never to administrators, and each trainer view is audit-logged. |
| Why is the entrance QR separate from the machine QR? | They do different jobs. The entrance token is signed, expires in two minutes and records a direction; the machine token is long-lived and only identifies a machine. One cannot be used for the other. |
| Does the system give diet or supplement advice? | No. Calories are labelled estimates, a trainer writes the plan, and supplements are reminders that say to follow the product label. |
| How is downtime measured? | From recorded status changes: a period opens when a machine becomes unusable and closes when it is usable again. Mean time to repair is the average length of closed periods. It is measured, not predicted. |
| What would you improve? | Multi-branch support, push notifications, a learned risk model with real history, and sensor data. |

## 13. Suggested report chapters

1. Introduction 2. Literature and existing systems 3. Requirements 4. System design (use `docs/ARCHITECTURE.md` and `docs/diagrams`) 5. Implementation (modules, API) 6. Testing (`docs/TESTING.md`) 7. Deployment (`docs/DEPLOYMENT_AZURE.md`) 8. Results and screenshots 9. Conclusion and future scope 10. References (Django, DRF, React, PostgreSQL, Razorpay, Gemini, Azure documentation).
