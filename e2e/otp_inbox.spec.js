// Register and sign in with codes that arrive BY EMAIL (a local SMTP mailbox), in a real browser, with demo mode off.
// Needs: e2e/fake_inbox.py running, and the backend started with DEMO_MODE=false and EMAIL_* pointing at it (see fake_inbox.py).
//   INBOX=/tmp/inbox.jsonl NODE_PATH=$(npm root -g) node e2e/otp_inbox.spec.js
const { chromium, BASE, SHOTS, reporter } = require('./lib.js');
const fs = require('fs');
const r = reporter('otp-inbox');
const INBOX = process.env.INBOX || '/tmp/inbox.jsonl';
const mails = () => fs.readFileSync(INBOX, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
async function codeFor(to, since, wait = 8000) {
  const end = Date.now() + wait;
  while (Date.now() < end) { const m = mails().filter((x) => x.to === to && x.at * 1000 >= since).pop(); if (m) return m; await new Promise((s) => setTimeout(s, 250)); }
  return null;
}
async function fresh(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const page = await ctx.newPage(); const bad = [];
  page.on('pageerror', (e) => bad.push(`pageerror: ${e.message}`));
  page.on('response', (x) => { if (x.status() >= 500) bad.push(`${x.status()} ${x.url()}`); });
  return { ctx, page, bad };
}
const onPortal = async (page, role) => { try { await page.waitForURL(`**/${role}`, { timeout: 12000 }); return true; } catch { return false; } };

(async () => {
  const browser = await chromium.launch();
  const stamp = Date.now();

  // ---- sign in with an emailed code, every role
  for (const [role, email] of [['client', 'arjun@fitnexa.demo'], ['trainer', 'ravi.trainer@fitnexa.demo'], ['maintenance', 'suresh.tech@fitnexa.demo'], ['admin', 'admin@fitnexa.demo']]) {
    const { ctx, page, bad } = await fresh(browser);
    await page.goto(`${BASE}/login?portal=${role}`);
    r.check(!(await page.isVisible('[data-testid=demo-panel]')), `${role}: no demo panel when demo mode is off`);
    const t0 = Date.now(); await page.fill('input[type=email]', email); await page.click('button[type=submit]');
    await page.waitForSelector('input[autocomplete=one-time-code]');
    r.check(!(await page.isVisible('[data-testid=demo-code]')) && !(await page.isVisible('[data-testid=not-live]')), `${role}: screen shows no demo code and no "not sent" warning`);
    const mail = await codeFor(email, t0);
    r.check(!!mail && /^\d{6}$/.test(mail.code) && /^Your Flexoryn AI code/.test(mail.subject), `${role}: an email with a 6-digit code reached the mailbox`);
    if (role === 'client') await page.screenshot({ path: `${SHOTS}/otpmail-01-code-screen.png` });
    await page.fill('input[autocomplete=one-time-code]', '000000'); await page.click('button[type=submit]');
    await page.waitForTimeout(700);
    r.check(!/\/(client|trainer|admin|maintenance)$/.test(page.url()), `${role}: a wrong code does not sign in`);
    await page.fill('input[autocomplete=one-time-code]', mail.code); await page.click('button[type=submit]');
    r.check(await onPortal(page, role), `${role}: the emailed code signs in`);
    r.check(bad.length === 0, `${role}: no server errors`);
    await ctx.close();
  }

  // ---- a stranger's address: the screen answers the same, nothing is mailed
  { const { ctx, page } = await fresh(browser); const t0 = Date.now();
    await page.goto(`${BASE}/login`); await page.fill('input[type=email]', `nobody${stamp}@example.com`); await page.click('button[type=submit]');
    await page.waitForSelector('input[autocomplete=one-time-code]');
    r.check((await codeFor(`nobody${stamp}@example.com`, t0, 2500)) === null, 'unknown address: same screen, no email is sent');
    await ctx.close(); }

  // ---- sign up with an emailed code, then sign in again with a new emailed code
  const email = `new${stamp}@example.com`; const phone = `9${String(stamp).slice(-9)}`;
  { const { ctx, page, bad } = await fresh(browser); const t0 = Date.now();
    await page.goto(`${BASE}/register`);
    await page.fill('input[autocomplete=name]', 'Inbox Member'); await page.fill('input[type=email]', email); await page.fill('input[type=tel]', phone);
    await page.click('button:has-text("Send code")');
    await page.waitForSelector('input[autocomplete=one-time-code]');
    const mail = await codeFor(email, t0);
    r.check(!!mail, 'sign-up: the verification email reached the mailbox');
    await page.screenshot({ path: `${SHOTS}/otpmail-02-register-code.png` });
    await page.fill('input[autocomplete=one-time-code]', mail.code); await page.click('button:has-text("Verify and create account")');
    r.check(await onPortal(page, 'client'), 'sign-up: the emailed code creates the account and signs in');
    r.check(bad.length === 0, 'sign-up: no server errors');
    await ctx.close(); }
  { const { ctx, page } = await fresh(browser); const t0 = Date.now();
    await page.goto(`${BASE}/login`); await page.fill('input[type=email]', email.toUpperCase()); await page.click('button[type=submit]');
    await page.waitForSelector('input[autocomplete=one-time-code]');
    const mail = await codeFor(email, t0);
    r.check(!!mail, 'new member: a sign-in code is emailed (address typed in capitals)');
    await page.fill('input[autocomplete=one-time-code]', mail.code); await page.click('button[type=submit]');
    const back = await onPortal(page, 'client'); r.check(back, `new member: signs in again with a fresh emailed code (at ${page.url().replace(BASE, '')} ${back ? '' : await page.locator('body').innerText().then((t) => t.slice(0, 160).replace(/\n/g, ' | '))})`);
    await ctx.close(); }

  // ---- the same address cannot sign up twice
  { const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/register`);
    await page.fill('input[autocomplete=name]', 'Dup Member'); await page.fill('input[type=email]', email); await page.fill('input[type=tel]', `8${String(stamp).slice(-9)}`);
    await page.click('button:has-text("Send code")'); await page.waitForTimeout(1200);
    r.check(!(await page.isVisible('input[autocomplete=one-time-code]')), 'duplicate sign-up: stops before sending a code');
    await ctx.close(); }

  await browser.close(); r.done();
})();
