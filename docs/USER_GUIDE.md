# User guide

Sign in from the landing page by choosing your role card. An account signs in only to its own role.

**Sign in with a code.** Choose **Email code**, type your email, press **Send code**, then type the 6-digit code (it lasts 5 minutes and works once). **Password** is a second way in if you have set one.
**Create an account (clients).** Enter your name and email (a mobile number is optional), press **Send code**, and type the code sent to your email. No password is needed; you can add one later under Profile.
**Demo mode** (development only): the sign-in page shows **Demo login** buttons for the four roles and prints the code on screen. See `docs/OTP_LOGIN.md`.

## Client (member)
- **Dashboard**: membership state, plan adherence, streak, weight trend, next session, machines available now.
- **Membership**: pick a plan, check a coupon (the server shows the final price), pay. Your membership starts only after the server confirms the payment. To cancel or refund, ask the front desk.
- **Workouts**: your active plan by day. Log sets and reps. If a machine is out of use you see the trainer-approved replacement; suggestions the trainer has not approved are never shown as your plan.
- **Progress**: log weight, waist, sleep, soreness and fatigue. Under Profile choose whether your trainer may see body measurements and recovery notes.
- **Trainer and Sessions**: see your trainer, book a free slot, rate sessions.
- **Machine status and QR**: scan the sticker on a machine to see its status and report a problem with a note and photo.
- **Assistant**: ask about your plan, membership, gym hours or machines. Answers say whether Gemini or the rule-based engine wrote them. It refers medical questions to a professional.

- **Check-in**: scan the QR code at the gym entrance with the app's camera (or paste the link). Check out the same way. Your member code is on this page.
- **Progress photos**: add a photo every few weeks, compare two side by side, delete any time. They are private; switch on sharing only if you want your trainer to see them.
- **Nutrition**: see the plan your trainer wrote, log meals and water, and check your week. Numbers are estimates and supplements are reminders only.
- **Progress summary**: create a plain-language summary of the last 2 to 12 weeks. It shows the records it used and what it cannot tell you.
- **Support**: raise a ticket for billing, your trainer, the app and more, and follow replies. Broken machine? Scan the QR on it instead.
- **Notifications, Settings tab**: mute categories, set quiet hours, see the delivery log.

### Home workout (Flexoryn Home)
Open **Home workout** in the menu. Pick Squat, Push-up or Lunge, read the guide, then **Start with camera** (accept the short privacy notice the first time) or **Try simulated demo** to see how it works without a camera. Put the phone side-on so your whole body is in view. After the countdown the screen counts your reps and gives one line of feedback. Finish, read the summary and **Save** or **Discard**. Videos are never saved. In the Privacy card you choose whether your trainer can see your summaries. Stop if you feel pain.

## Trainer
- **Client page**: attendance, shared measurements, **progress photos** (only if the client shared them), a **nutrition plan** editor with adherence, and **progress summaries** to review with a note.
- **Support tickets**: those routed to you (trainer-support category). Resolve with a note.
- **My clients**: only clients assigned to you. Measurements show only if the client shared them.
- **Workout plans**: build a plan by hand or generate an **AI draft** with 6 to 9 exercises per training day, which stays a draft until you edit and activate it.
- **Plan changes**: when a machine goes down, review each suggested alternative and approve, modify or reject. Clients are told the outcome.
- **Exercise library, Sessions, Client feedback, Machine status.**

## Maintenance technician
- **Downtime**: availability, mean time to repair, machines down now and machines with repeat complaints.
- **Equipment**: inventory with status; open a machine for usage, inspections, history, risk factors and its QR code (print or regenerate).
- **Fault queue**: complaints with the AI suggestion (category, priority, engine). Confirm, change or reject. A photo is evidence, not a diagnosis.
- **Repair tasks**: assign, start, hold, add parts, complete with notes and cost. A repair above the approval limit waits for the admin and the machine stays out of use.
- **Spare parts, Preventive plans, Risk board, Manuals** (search returns passages from the uploaded manuals), **History**.

## Admin
- **Gym overview**: members, memberships, revenue, complaints, repairs, approvals, charts and rule-based observations.
- **Workflow tracker**: fault to repair to adapted plan, with stuck items.
- **Repair approvals**: approve or reject high-cost repairs with a note.
- **Members and Staff accounts**: assign trainers; create trainers, technicians and admins (a temporary password is shown once); suspend instead of deleting.
- **Memberships, Payments, Plans and offers**: extend or cancel, counter payments, refunds with a reason, receipts, plan and coupon management.
- **Attendance**: show the entrance QR on a screen, see who is in, correct a session by hand.
- **Support tickets**: assign an owner, set priority, add internal notes, resolve, and see response times and ratings.
- **Reports** (CSV), **Announcements**, **Audit log**, **Settings** (limits, thresholds, AI switch) and the permission matrix.
- Admins never see members' body measurements, recovery notes, progress photos, meal logs or progress summaries.

## Messages (member and trainer)
- **Member:** open **Messages** (or **My trainer > Message**) and type to your trainer. Enter sends; Shift+Enter starts a new line. Two ticks mean your trainer has read it. You get a notification when your trainer replies.
- **Trainer:** open **Messages** to see every client, with unread counts, or press **Message** on a client's page. The menu badge shows how many unread messages you have.
- Chat is private between the two of you. Admins and technicians cannot read it. It is text only, so use Support for anything the gym must act on and a doctor for medical concerns.
- **Trainer, client progress:** a client's page shows a **Workout progress** card with their daily activity, most-logged exercises and latest log entries.

## Dark and light theme
- Tap the **sun/moon button** at the top of any screen (also on the sign-in page and the home page) to switch between dark and light. It is remembered on that device.
- For more control open **Profile > Appearance** and choose **Dark**, **Light** or **Auto** (follows your phone or computer, including when it switches at night).
- Light is easier to read in bright sunlight and in print-style reports; dark is easier on the eyes in a dim gym.

## Machine QR codes
- Every machine has its own QR code. Admin or technician: **Equipment**, open a machine, and use the **QR label** card to download or print it. Press **Regenerate** only if a label is lost or copied; the old label then stops working.
- To print every label at once: `python manage.py export_qr_labels --out qr_labels --base-url http://<your-computer-address>:5173` creates `ALL_MACHINE_QR_LABELS.pdf` (9 labels per A4 page) and one PNG per machine.
- The demo machines have fixed QR codes, so the sample labels in `qr_samples/` keep working after reseeding the demo data.
- **5-digit backup number**: every machine also has a number such as `48 213`, printed under its QR on the label and shown under the QR on the machine's page. If the camera cannot read the QR (scratched sticker, glare, no camera, camera blocked), press **Scan machine QR**, choose **Enter code instead**, type the 5 digits (spaces or a dash are fine) and press **Go**. You get exactly the same machine page: status, safety advice, **Report a problem**, and usage logging. After 10 seconds without a successful scan the app reminds you of this. Members still need to be signed in to report. Staff can type the number in **Equipment > Scan machine QR or enter number**, or put it in the search box.
- The number is created automatically (existing machines received one when the update was installed), is unique, never changes, and is not changed by **Regenerate** (only the QR is replaced). It is not secret, but lookups by number are rate-limited so it cannot be guessed in bulk.
- **Download sticker PNG** on a machine's page gives the QR with the machine name and the number underneath, ready to print.
- The gym entrance QR changes every minute for safety, so it is shown on screen from **Admin > Attendance** and cannot be printed.

## Home workouts (trainer)
On a client's page, the **Home workouts** card lists what you assigned and, if the client shares, their home workout summaries with the rule-based feedback. **Assign exercise** sets sets, reps, a due date and a note. The client is notified and you are told when they finish. If the client turned sharing off you see only your assignments.

