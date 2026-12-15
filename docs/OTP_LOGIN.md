# Sign in and sign up with an email code

Members sign up and everyone signs in with a **6-digit code sent to their email address**. A password still works as a second way in. There is **no mobile-number or text-message (SMS) sign-in**: it was removed on purpose. Demo mode adds one-tap demo sign-in for all four roles.

## What the person sees

| Screen | Steps |
|---|---|
| Sign in | Pick the portal (Client, Trainer, Maintenance, Admin) > choose **Email code** or **Password** > type the email > **Send code** > type the code > signed in |
| Create account | Full name, email, goal, experience (mobile number is optional) > **Send code** > type the code > account created and signed in |
| Profile | The phone box is just a contact number. A code-only account can optionally set a password |

Trainer, maintenance and admin accounts are still created by an admin (Staff accounts). They sign in with the email the admin entered.

## Rules (all enforced on the server)

| Rule | Value |
|---|---|
| Code | 6 digits, random, one use |
| Lifetime | 5 minutes (`OTP_TTL_SECONDS`) |
| Wrong tries | 5, then the code is dead and a new one must be requested |
| Resend | 30 seconds apart (`OTP_RESEND_SECONDS`); a finished sign-in clears the wait |
| Cap | 6 codes per hour per email |
| A new code | cancels the older one |
| Rate limit | 30 requests a minute per address on the code endpoints (`THROTTLE_OTP`) |
| Storage | Only a keyed hash (HMAC-SHA256 with the server secret) is stored, never the code |
| Existence | "Send code" answers the same whether or not the account exists, so it cannot be used to list members |
| Suspended | No code is sent and sign-in is refused |
| Portal | A code for a trainer used on the Admin tab is accepted as proof of identity but refused with a message naming the right portal |
| Phone numbers | Optional contact detail only. Stored as `+91XXXXXXXXXX` when Indian, one account per number. Never used to sign in or verify anything |
| Sign-up | Nothing is created until the code is right. The role is always Client |
| Old password sign-up | `POST /api/auth/register/` is closed (403) unless `ALLOW_PASSWORD_REGISTER=true`, because it skips verification |

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/auth/config/` | Public on/off facts: demo mode, whether email is really delivered |
| `POST /api/auth/otp/request/` | Send a sign-in code (`identifier` = email) |
| `POST /api/auth/otp/verify/` | Check the code, return tokens (`portal` optional) |
| `POST /api/auth/otp/register/request/` | Check sign-up details, send a code to the email |
| `POST /api/auth/otp/register/` | Check the code, create the client, return tokens |
| `POST /api/auth/demo-login/` | Demo mode only (404 otherwise): sign in as the demo account of a role |

## Sending the code

Keys are read from the environment only (`backend/messaging.env`, see `backend/messaging.env.example`). Nothing secret is in the code or in any response.

| | Development | Real use |
|---|---|---|
| Email | Printed in the server log until `EMAIL_HOST`, `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD` are filled in; then real SMTP | Fill those three (and `DEFAULT_FROM_EMAIL` if it differs). Full guide: `docs/EMAIL_SMTP_SETUP.md`. Check with `manage.py test_email --to you@example.com`. |

If a message cannot be sent, the person sees a clear error and no code is left behind.

## Demo mode

`DEMO_MODE` is on only while `DJANGO_DEBUG=true` (local development) unless you set it. In demo mode:

- the sign-in page lists the four demo accounts with a **Demo login** button each: one tap, no code, no password;
- the code is shown on screen after "Send code", so the whole flow can be tried without an inbox;
- `GET /api/auth/config/` lists the demo accounts.

Demo accounts (`python manage.py seed_demo`): Client `arjun@fitnexa.demo`, Trainer `ravi.trainer@fitnexa.demo`, Maintenance `suresh.tech@fitnexa.demo`, Admin `admin@fitnexa.demo`. The password for all is `FitNexa@Demo2026`.

**Turn demo mode off for a real gym:** leave `DEMO_MODE` unset with `DJANGO_DEBUG=false` (the default) and delete or re-password the demo accounts. With it off, `demo-login` answers 404 and the code is never returned in a response.

## Honest limits

- Email was tested over a real SMTP conversation (STARTTLS, SSL, login) against a small local mail server, see `docs/EMAIL_SMTP_SETUP.md`. Real Gmail was not reachable from the build environment, so send one test code through it before going live.
- A code is only as safe as the inbox that receives it. Someone who controls the email account controls the sign-in.
- Accounts made by code have no password until the member sets one in Profile. Without a password they can only sign in by code.

## Tests

`backend/tests/test_otp.py` (codes, expiry, tries, cooldown, enumeration, portals, suspended accounts, sign-up, delivery failure, demo mode on and off, junk input), `backend/tests/test_no_phone_signin.py` (proves nothing for phone codes is left in the server or the web app) and `e2e/otp.spec.js` (browser: demo login for four roles, email codes for four roles, no Phone tab, wrong code, wrong portal, password tab, sign-up with and without a mobile number, duplicates, 390 px width).

## Why a code may not arrive

- **Development, nothing configured:** the screen says "No email was really sent" and the code is only in the backend window (or in the demo box).
- **Unregistered email:** a code is only sent to an email saved on an account. The answer looks the same for strangers on purpose.
- **Email typed in capitals:** works, it is compared without regard to letter case.
- **Provider refused it:** the member sees "could not be sent, try again"; the server log says why.
- **Check at any time:** `python manage.py messaging_status` (no network) and `python manage.py test_email --to you@example.com`.
