// A brand-new member: sign up, see "no trainer yet", get a trainer from the admin, see them; and the sample machine QR codes resolve.
const { chromium, BASE, SHOTS, session, reporter } = require('./lib');
const crypto = require('crypto');

(async () => {
  const r = reporter('newmember');
  const browser = await chromium.launch();
  const stamp = Date.now(); const email = `newbie${stamp}@fitnexa.demo`;

  // sign up
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } }); const p = await ctx.newPage(); const errs = [];
  p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(`${BASE}/register`);
  await p.fill('input[autocomplete=name]', 'New Member'); await p.fill('input[type=email]', email); await p.fill('input[type=tel]', `9${String(stamp).slice(-9)}`);
  await p.click('button:has-text("Send code")');
  await p.waitForSelector('[data-testid=demo-code] b'); const code = (await p.textContent('[data-testid=demo-code] b')).trim();
  await p.fill('input[autocomplete=one-time-code]', code); await p.click('button:has-text("Verify and create account")');
  await p.waitForURL(/\/client/, { timeout: 15000 }).catch(() => {});
  r.check(/\/client/.test(p.url()), 'new member can sign up and lands on the dashboard');
  await p.goto(`${BASE}/client/trainer`); await p.waitForSelector('text=No trainer assigned yet', { timeout: 8000 }).then(() => r.ok('shows "No trainer assigned yet"')).catch(() => r.fail('no-trainer message missing'));
  await p.goto(`${BASE}/client/chat`); await p.waitForTimeout(800);
  r.check(await p.locator('text=/trainer/i').count() > 0 && !(await p.locator('textarea').count()), 'chat page explains there is no trainer yet instead of showing a broken box');

  // admin assigns a trainer
  const a = await session(browser, 'admin', 'admin@fitnexa.demo');
  await a.page.goto(`${BASE}/admin/members`); await a.page.waitForSelector('main tbody tr');
  await a.page.fill('main input[type=search], main input[placeholder*="earch"]', 'New Member').catch(() => {});
  await a.page.waitForTimeout(900);
  await a.page.click('main tbody tr:has-text("New Member")');
  await a.page.waitForSelector('#trainer-pick');
  await a.page.selectOption('#trainer-pick', { index: 1 });
  await a.page.click('[role=dialog] button:has-text("Save")');
  await a.page.waitForSelector('text=Trainer assigned', { timeout: 8000 }).then(() => r.ok('admin assigns a trainer')).catch(() => r.fail('assign failed'));

  // the member now sees the trainer and can message
  await p.goto(`${BASE}/client/trainer`); await p.waitForTimeout(900);
  r.check(await p.locator('text=No trainer assigned yet').count() === 0, 'member now sees their trainer');
  await p.goto(`${BASE}/client/chat`); await p.waitForSelector('textarea', { timeout: 8000 }).then(() => r.ok('chat box appears once a trainer is assigned')).catch(() => r.fail('no chat box'));
  r.check(errs.length === 0, 'no JavaScript errors ' + errs.join('|'));

  // sample QR codes: tokens are fixed for demo machines, so the printed labels resolve
  const tok = (c) => crypto.createHash('sha256').update(`flexoryn-demo-qr-${c}`).digest('hex').slice(0, 32);
  let good = 0, total = 0;
  for (const code of ['TM-02', 'BB-01', 'BK-01', 'CP-01', 'DB-01', 'CB-02']) {
    total++; const res = await p.request.get(`${BASE.replace(':5173', ':8000')}/api/scan/${tok(code)}/`); const j = await res.json().catch(() => ({}));
    if (res.ok() && j.code === code) good++;
  }
  r.check(good === total, `sample QR tokens resolve to the right machine (${good}/${total})`);
  await p.goto(`${BASE}/scan/${tok('TM-02')}`); await p.waitForSelector('text=Treadmill 2', { timeout: 8000 }).then(() => r.ok('scan page opens from a sample QR')).catch(() => r.fail('scan page did not open'));
  await p.screenshot({ path: `${SHOTS}/newmember-scan.png` });
  await browser.close(); r.done();
})().catch((e) => { console.error(e); process.exit(1); });
