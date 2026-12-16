# Email (SMTP) set-up for sign-in and sign-up codes

Every sign-in and sign-up code can be sent by email, for all four roles (client, trainer, admin, maintenance). The server sends it through an SMTP account that you own. You do not need to change any code, only three lines in `backend/.env`.

## 1. Put your logins in `backend/messaging.env`

Copy `backend/messaging.env.example` to `backend/messaging.env` (same folder, next to `manage.py`) and fill it in:

```
EMAIL_HOST=smtp.gmail.com
EMAIL_HOST_USER=yourgym@gmail.com
EMAIL_HOST_PASSWORD=abcd efgh ijkl mnop
```

Restart the backend. `messaging.env` is read in addition to `.env` and wins over it, so you do not have to touch `.env`, and it is never included in the zip packages or Git. Port 587 with STARTTLS is the default and the From address becomes `Flexoryn AI <yourgym@gmail.com>`. When these three are filled in, the server sends real email, in development too. With none of them set, development prints the email in the server window instead.

Every time the backend starts through `run.bat` / `run.sh` it prints one line each for email and phone: `REAL` or `NOT SET UP`. You can also run `python manage.py messaging_status` any time.

## 2. Prove it works

```bash
cd backend
python manage.py test_email --connect-only            # connects and signs in, sends nothing
python manage.py test_email --to you@example.com      # sends a real test message
```

The command prints the host, port and security mode (never the password) and, if it fails, says what to fix: wrong user name or password, a From address the provider refuses, a blocked port, or the wrong TLS/SSL setting. Check the spam folder the first time.

Before going live also run `python manage.py check --deploy`. It stops with an error if email is not set up, because with no working email nobody could sign in.

## 3. Provider settings

Check your provider's own page for the latest limits and rules; they change.

| Provider | EMAIL_HOST | Port and security | EMAIL_HOST_USER | EMAIL_HOST_PASSWORD | Notes |
|----------|------------|-------------------|-----------------|---------------------|-------|
| **Gmail** (easiest for a small gym) | `smtp.gmail.com` | 587, `EMAIL_USE_TLS=true` (default) | your full Gmail address | an **app password** (Google account → Security → 2-Step Verification → App passwords). The normal password will not work. Spaces are ignored. | From must be that same address. Daily sending limit is low (hundreds), enough for sign-in codes at one gym. |
| **Brevo** | `smtp-relay.brevo.com` | 587, TLS | the SMTP login shown in Brevo (not always your email) | the SMTP key | Verify your sender address first, then set `DEFAULT_FROM_EMAIL` to it. |
| **Zoho Mail** | `smtp.zoho.in` (India) or `smtp.zoho.com` | 465 with `EMAIL_USE_SSL=true`, or 587 with TLS | your Zoho address | app-specific password if two-factor is on | Best when you have your own domain mailbox. |
| **Amazon SES** | `email-smtp.<region>.amazonaws.com` | 587, TLS | SMTP user from the SES console | SMTP password from the SES console | New accounts start in a sandbox that only sends to verified addresses; ask AWS for production access. |
| **Mailgun** | `smtp.mailgun.org` | 587, TLS | `postmaster@your-domain` | the SMTP password | Needs a verified domain. |
| **Microsoft 365 / Outlook** | `smtp.office365.com` | 587, TLS | your address | password | Many tenants have basic-auth SMTP switched off, so this often fails. Prefer another provider. |

Port 25 is blocked on most cloud hosts, including Azure virtual machines. Use 587 or 465.

## 4. All the settings

| Setting | Default | Meaning |
|---------|---------|---------|
| `EMAIL_HOST` | `localhost` | SMTP server |
| `EMAIL_PORT` | 587 (465 when SSL is on) | |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | empty | login; spaces in the password are removed |
| `EMAIL_USE_TLS` | `true` | STARTTLS, port 587 |
| `EMAIL_USE_SSL` | `false` | implicit TLS, port 465. Set only one of TLS and SSL. |
| `EMAIL_TIMEOUT` | 10 | seconds to wait for the server |
| `DEFAULT_FROM_EMAIL` | `Flexoryn AI <EMAIL_HOST_USER>` | must be an address your provider lets you send from |
| `EMAIL_REPLY_TO` | empty | optional reply address |
| `EMAIL_BACKEND` | chosen for you | override only for special cases |

## 5. What the member receives

A short email with the 6-digit code in large type, a plain-text version for old mail apps, "works once and expires in 5 minutes", and the line that nobody from the gym will ask for the code. The subject is `Your Flexoryn AI code: 123456`.

## 6. "It says sent but nothing arrives": the usual causes

1. **Development mode, no SMTP filled in.** The server only prints the code in the backend window. The sign-in screen now says "No email was really sent" in this case. Fix: section 1.
2. **The email is not registered.** A code is only sent to an email saved on an account. For safety the screen answers the same way for unknown addresses, so strangers cannot find out who is a member. Use the exact email used at sign-up.
3. **Spam folder or delay.** Look there and wait a minute before asking for a new code. A new code cancels the old one.
4. **The provider refused it.** Run `python manage.py test_email --to you@example.com`; it prints the reason.

## 7. If email stops working while the site is live

- The member sees "The email could not be sent. Try the other method or try again later." No code is stored for a failed send, and nothing about your server is shown.
- The server log has one line saying why (for example the provider rejected the login). The password is never logged.
- Run `python manage.py test_email --connect-only` on the server to see the same reason.
- Providers sometimes switch an app password off after a security alert. Make a new one and update `.env`.

## 8. Sending from your own domain

If you use your own domain (`no-reply@yourgym.in`), add the SPF and DKIM records your provider gives you at your domain host, and a DMARC record. Without them, codes are more likely to land in spam.

## 9. What was tested

The sign-in, sign-up, all four roles, STARTTLS, implicit SSL, wrong password, refused From address, untrusted certificate, unreachable server and the commands above are covered by `backend/tests/test_email_smtp.py`. They run against a real SMTP conversation with a small local mail server, not against a mock.

**Also tested in a real browser:** `e2e/otp_inbox.spec.js` registers and signs in with codes that arrive by email in a local test mailbox (31 checks: all four roles, wrong code, unknown address, new-member sign-up, address typed in capitals, duplicate sign-up).

**Not tested:** delivery to a real inbox through Gmail, Brevo, Zoho or any other provider. The sandbox cannot reach them, so send one real test message (`python manage.py test_email --to you@example.com`) before relying on it. The provider rows above come from general knowledge of those services; confirm them on the provider's page.

## 9. Free email on Render (Brevo) — the setup that works online

Render Free blocks the normal mail ports (25, 465, 587), so Gmail SMTP cannot send from there. Brevo is free (300 emails a day) and works on ports Render allows.

1. Create a free account at brevo.com. Under **Senders, domains & dedicated IPs → Senders**, add your own email address (the one you will send from) and click the link Brevo mails you. Until this is done Brevo refuses to send.
2. Open **SMTP & API → SMTP** and press **Generate a new SMTP key**. Copy the **SMTP login** (looks like `9abc12@smtp-brevo.com`) and the key.
3. In the Render dashboard, open the service → **Environment** and set:

| Variable | Value |
|---|---|
| `EMAIL_HOST` | `smtp-relay.brevo.com` (port 2525 and TLS are chosen for you) |
| `EMAIL_HOST_USER` | your Brevo SMTP login |
| `EMAIL_HOST_PASSWORD` | the SMTP key |
| `BREVO_SENDER_EMAIL` | the address you verified in step 1 |

   Prefer the web API (port 443)? Create an API key under **SMTP & API → API keys**, set `BREVO_API_KEY` (and `BREVO_SENDER_EMAIL`) instead. Both carry sign-in codes and receipts with the PDF.
4. Save. Render redeploys. Then sign up with a real address: the code arrives by email, and the receipt (with its PDF) is mailed after a payment.

**Demo servers.** If `DEMO_MODE=true` and the mail cannot be sent, the code is shown on screen instead, so sign-up and sign-in keep working. When the mail does work, only the email carries the code. Demo accounts (`@fitnexa.demo`) always show their code on screen. Turn `DEMO_MODE` off for a real gym.
