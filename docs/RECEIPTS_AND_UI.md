# Receipt email, nutrition page, font and home page (December 2026 update)

## Receipt by email after payment
When a payment is confirmed by the server (online checkout, webhook or front desk), the member's own email address gets:
- an email with the plan, dates, discount and total, and
- a **one-page A4 PDF receipt** attached (`Receipt-FNX-YYYYMM-NNNNNN.pdf`).

Rules:
- The email is sent only after the payment is saved. A mail problem never undoes a payment; it is written in the payment's event log (`receipt_email_failed`) and the member can ask again.
- Only the member (and the admin) can open, download or re-send a receipt. Trainers, technicians and other members get 403/404.
- "Email me a copy" is limited to 5 sends per payment per hour and only goes to the address on the member's account.
- Failed, unpaid and refunded payments send nothing.
- The PDF uses "Rs." so it prints correctly everywhere; the email and screen use the rupee sign.
- Real delivery needs your SMTP settings in `backend/messaging.env` (see `EMAIL_SMTP_SETUP.md`). Without them the email only appears in the server window.

Endpoints: `GET /api/payments/{id}/receipt/`, `GET /api/payments/{id}/receipt-pdf/`, `POST /api/payments/{id}/email-receipt/`.
Code: `backend/apps/memberships/receipts.py`. Tests: `backend/tests/test_receipts.py`, `e2e/receipt.spec.js`.

No tax number or GST breakdown is printed because none is configured. Add your gym's GSTIN/address to the receipt if your accountant needs it.

## Nutrition page order
1. **My plan from my trainer** (first), each planned meal with a "Log this meal" button that opens the log form already filled in, or a "Logged" tag.
2. **What I ate today** (the log, directly under the plan).
3. Today's totals, water, quick-add foods and the 7-day charts.

## Font
The whole app uses one open-source typeface, **Hanken Grotesk** (bundled, works offline). "Anthropic Sans" is Anthropic's own private font and cannot be installed, so Hanken Grotesk was chosen for the same clean look. Headings and labels are now plain sentence case instead of condensed capitals.

## Look and feel
- Home page and look: unchanged from the earlier version (dark and light themes with the green accent, the two athletes on the hero). Only the font changed.
- Whole app: buttons press, cards lift on hover, a lime focus ring everywhere, reduced-motion respected.
