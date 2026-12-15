// Email-code sign-in and sign-up, demo sign-in, in a real browser. Run: NODE_PATH=$(npm root -g) node e2e/otp.spec.js
const { chromium, BASE, SHOTS, reporter } = require('./lib.js');
const r = reporter('otp');
const ROLES = [['client', 'arjun@fitnexa.demo'], ['trainer', 'ravi.trainer@fitnexa.demo'], ['maintenance', 'suresh.tech@fitnexa.demo'], ['admin', 'admin@fitnexa.demo']];

async function fresh(browser, opts = {}) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, ...opts });
  const page = await ctx.newPage(); const bad = [];
  page.on('pageerror', (e) => bad.push(`pageerror: ${e.message}`));
  page.on('response', (x) => { if (x.status() >= 500) bad.push(`${x.status()} ${x.url()}`); });
  return { ctx, page, bad };
}
async function readCode(page) { await page.waitForSelector('[data-testid=demo-code]', { timeout: 8000 }); return (await page.textContent('[data-testid=demo-code] b')).trim(); }
async function onPortal(page, role) { try { await page.waitForURL(`**/${role}`, { timeout: 12000 }); return true; } catch { return false; } }

(async () => {
  const browser = await chromium.launch();

  // ---- demo panel and one-tap demo login for every role
  for (const [role] of ROLES) {
    const { ctx, page, bad } = await fresh(browser);
    await page.goto(`${BASE}/login`);
    await page.waitForSelector('[data-testid=demo-panel]');
    if (role === 'client') {
      const rows = await page.locator('[data-demo]').count();
      r.check(rows === 4, `demo panel lists 4 accounts (got ${rows})`);
      await page.screenshot({ path: `${SHOTS}/otp-01-login.png` });
    }
    await page.click(`[data-demo=${role}]`);
    r.check(await onPortal(page, role), `demo login opens the ${role} portal`);
    await page.waitForSelector('main'); await page.waitForTimeout(800);
    r.check(bad.length === 0, `${role} portal rendered without errors${bad.length ? ': ' + bad.join(' | ') : ''}`);
    await ctx.close();
  }

  // ---- email code sign-in for every role, through the matching portal tab
  for (const [role, email] of ROLES) {
    const { ctx, page, bad } = await fresh(browser);
    await page.goto(`${BASE}/login?portal=${role}`);
    await page.fill('input[type=email]', email);
    await page.click('button[type=submit]');
    const code = await readCode(page);
    r.check(/^\d{6}$/.test(code), `${role}: email code of 6 digits shown in demo mode`);
    r.check((await page.textContent('[data-testid=otp-destination]')).includes('***'), `${role}: destination is masked`);
    r.check(await page.isVisible('[data-testid=not-live]'), `${role}: screen says no email was really sent while the server only prints codes`);
    r.check(await page.isVisible('[data-testid=otp-help]'), `${role}: help line about spam folder and registered contact`);
    if (role === 'client') await page.screenshot({ path: `${SHOTS}/otp-02-code.png` });
    await page.fill('input[autocomplete=one-time-code]', code);
    await page.click('button[type=submit]');
    r.check(await onPortal(page, role), `${role}: signs in with the email code`);
    r.check(bad.length === 0, `${role}: no server errors`);
    await ctx.close();
  }

  // ---- there is no phone code anywhere: no tab, no choice, no verification hint
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/login`);
    r.check(await page.locator('[data-method=phone]').count() === 0, 'the sign-in page has no Phone code tab');
    r.check(await page.locator('[data-method=email]').count() === 1 && await page.locator('[data-method=password]').count() === 1, 'Email code and Password tabs remain');
    r.check(await page.locator('input[type=tel]').count() === 0, 'the sign-in page asks for no mobile number');
    const body = (await page.textContent('body')).toLowerCase();
    r.check(!body.includes('phone code') && !body.includes('text message') && !body.includes('sms'), 'no wording about phone or text-message codes on sign-in');
    await page.goto(`${BASE}/register`);
    r.check(await page.locator('[data-verify]').count() === 0, 'registration has no "send my code to" choice');
    r.check(!(await page.textContent('body')).toLowerCase().includes('text message'), 'registration does not mention text messages');
    await ctx.close();
  }

  // ---- wrong code, then the right one; change goes back; wrong portal is explained
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/login`);
    await page.fill('input[type=email]', 'divya@fitnexa.demo');
    await page.click('button[type=submit]');
    const code = await readCode(page);
    await page.fill('input[autocomplete=one-time-code]', code === '000000' ? '111111' : '000000');
    await page.click('button[type=submit]');
    await page.waitForSelector('[role=alert]');
    r.check((await page.textContent('[role=alert]')).includes('not correct or has expired'), 'a wrong code shows a clear message');
    r.check(page.url().includes('/login'), 'a wrong code does not sign in');
    await page.fill('input[autocomplete=one-time-code]', code);
    await page.click('button[type=submit]');
    r.check(await onPortal(page, 'client'), 'the right code still works after one wrong try');
    await ctx.close();
  }
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/login?portal=admin`);
    await page.fill('input[type=email]', 'meena.trainer@fitnexa.demo');
    await page.click('button[type=submit]');
    const code = await readCode(page);
    await page.fill('input[autocomplete=one-time-code]', code);
    await page.click('button[type=submit]');
    await page.waitForSelector('[role=alert]');
    r.check((await page.textContent('[role=alert]')).includes('trainer account'), 'a trainer using the Admin tab is told which portal to open');
    await page.click('text=Change');
    r.check(await page.locator('input[type=email]').count() === 1, 'Change returns to the email box');
    await ctx.close();
  }

  // ---- password tab still works
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/login?portal=trainer`);
    await page.click('[data-method=password]');
    await page.fill('input[type=email]', 'meena.trainer@fitnexa.demo'); await page.fill('input[type=password]', 'FitNexa@Demo2026');
    await page.click('button[type=submit]');
    r.check(await onPortal(page, 'trainer'), 'password sign-in still works');
    await ctx.close();
  }

  // ---- register by email code (mobile number optional), then sign in again by email code
  const stamp = String(Date.now()).slice(-7);
  const email = `e2e.${stamp}@example.com`, phone = `9${stamp.padStart(9, '1')}`;
  {
    const { ctx, page, bad } = await fresh(browser);
    await page.goto(`${BASE}/register`);
    await page.fill('input[autocomplete=name]', 'E2E Member');
    await page.fill('input[type=email]', email); await page.fill('input[type=tel]', phone);
    await page.screenshot({ path: `${SHOTS}/otp-03-register.png` });
    await page.click('button[type=submit]');
    const code = await readCode(page);
    await page.screenshot({ path: `${SHOTS}/otp-04-register-code.png` });
    await page.fill('input[autocomplete=one-time-code]', code);
    await page.click('button[type=submit]');
    r.check(await onPortal(page, 'client'), 'registration with an email code creates the account and signs in');
    await page.goto(`${BASE}/client/profile`);
    await page.waitForSelector('text=Set a password (optional)');
    r.check(true, 'a code-only account is offered an optional password');
    r.check(await page.locator('input[value="' + '+91' + phone + '"]').count() === 1, 'phone is stored with +91');
    r.check(bad.length === 0, 'registration had no server errors');
    await ctx.close();
  }
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/login`);
    await page.fill('input[type=email]', email);
    await page.click('button[type=submit]');
    const code = await readCode(page);
    await page.fill('input[autocomplete=one-time-code]', code);
    await page.click('button[type=submit]');
    r.check(await onPortal(page, 'client'), 'the new member signs in again with an email code');
    await ctx.close();
  }
  // ---- register with only a name and an email (no mobile number)
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/register`);
    await page.fill('input[autocomplete=name]', 'E2E No Phone');
    await page.fill('input[type=email]', `p.${stamp}@example.com`);
    await page.click('button[type=submit]');
    const code = await readCode(page);
    r.check((await page.textContent('[data-testid=otp-destination]')).includes('***'), 'the code goes to the email address (masked)');
    await page.fill('input[autocomplete=one-time-code]', code);
    await page.click('button[type=submit]');
    r.check(await onPortal(page, 'client'), 'registration needs only a name and an email');
    await ctx.close();
  }
  {
    const { ctx, page } = await fresh(browser);
    await page.goto(`${BASE}/register`);
    await page.fill('input[autocomplete=name]', 'E2E Duplicate Person');
    await page.fill('input[type=email]', 'arjun@fitnexa.demo'); await page.fill('input[type=tel]', '90000 00006');
    await page.click('button[type=submit]');
    await page.waitForSelector('[role=alert]');
    const text = await page.locator('[role=alert]').allTextContents();
    r.check(text.join(' ').includes('already exists'), 'registering with an existing email is refused');
    r.check(page.url().includes('/register'), 'and stays on the form');
    await ctx.close();
  }

  // ---- phone width: no sideways scroll on the code screens
  {
    const { ctx, page } = await fresh(browser, { viewport: { width: 390, height: 800 }, deviceScaleFactor: 2 });
    for (const path of ['/login', '/register']) {
      await page.goto(`${BASE}${path}`); await page.waitForTimeout(600);
      const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      r.check(over <= 0, `${path} fits a phone screen (overflow ${over}px)`);
    }
    await page.goto(`${BASE}/login`); await page.fill('input[type=email]', 'arjun@fitnexa.demo'); await page.click('button[type=submit]'); await readCode(page);
    await page.screenshot({ path: `${SHOTS}/otp-05-phone.png` });
    await ctx.close();
  }
  await browser.close();
  r.done();
})();
