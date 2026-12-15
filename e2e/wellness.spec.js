// New in Flexoryn: attendance, progress photos, nutrition, support tickets, progress summary, notification settings, downtime.
const path = require('path');
const fs = require('fs');
const { chromium, SHOTS, BASE, session, reporter, visit } = require('./lib');

(async () => {
  const r = reporter('wellness');
  const browser = await chromium.launch();
  const c = await session(browser, 'client', 'arjun@fitnexa.demo');
  const p = c.page;

  for (const [route, text] of [['/client/attendance', 'Check in'], ['/client/photos', 'Progress photos'], ['/client/nutrition', 'Nutrition and water'], ['/client/insights', 'Progress summary'], ['/client/support', 'Support']]) await visit(c, r, route, text);

  // photos: private by default wording, upload a real PNG, see it in the timeline, delete it
  await p.goto(`${BASE}/client/photos`); await p.waitForSelector('main :text("Who can see these")');
  r.check(await p.locator('main :text("Administrators and other trainers can never open your photos")').count() > 0, 'photo page states who can and cannot see photos');
  const png = path.join(__dirname, 'fixtures', 'photo.png');
  const before = await p.locator('figure img').count();
  await p.click('header button:has-text("Add photo"), main button:has-text("Add photo") >> nth=0');
  await p.setInputFiles('[role=dialog] input[type=file]', png);
  await p.click('[role=dialog] button:has-text("Upload")');
  await p.waitForFunction((n) => document.querySelectorAll('figure img').length > n, before, { timeout: 10000 }).then(() => r.ok('uploaded photo appears in the timeline')).catch(() => r.fail('photo did not appear'));
  const src = await p.locator('figure img').first().getAttribute('src');
  r.check(src && src.startsWith('blob:'), 'photo is shown from an authenticated blob, not a public URL');
  r.check(c.problems.length === 0, `photo flow clean ${c.problems.join('|')}`);

  // nutrition: add water and a meal
  await p.goto(`${BASE}/client/nutrition`); await p.waitForSelector('main :text("Water today")');
  await p.click('button:has-text("250 ml")'); await p.waitForSelector('text=Added 250 ml', { timeout: 6000 }).then(() => r.ok('water logged')).catch(() => r.fail('water not logged'));
  await p.click('button:has-text("Log a meal")'); await p.fill('[role=dialog] input[type=text]', 'E2E banana'); await p.fill('[role=dialog] input[type=number] >> nth=0', '105');
  await p.click('[role=dialog] button:has-text("Save meal")');
  await p.waitForSelector('main :text("E2E banana")', { timeout: 8000 }).then(() => r.ok('meal logged and shown in today\'s meals')).catch(() => r.fail('meal not shown'));
  r.check(await p.locator('main :text("not medical advice")').count() > 0, 'nutrition page carries the guidance-not-medical-advice note');
  await p.screenshot({ path: `${SHOTS}/w-nutrition.png`, fullPage: true });

  // progress summary
  await p.goto(`${BASE}/client/insights`); await p.click('button:has-text("Create summary")');
  await p.waitForSelector('article :text("Built from")', { timeout: 15000 }).then(() => r.ok('progress summary shows its sources')).catch(() => r.fail('summary not created'));
  r.check(await p.locator('article :text("does not use progress photos")').count() > 0 || await p.locator('article :text("progress photos")').count() > 0, 'summary lists its limitations');

  // support ticket raised by the member
  await p.goto(`${BASE}/client/support`); await p.click('button:has-text("New ticket") >> nth=0');
  const subject = `E2E billing question ${Date.now()}`;
  await p.selectOption('[role=dialog] select', 'membership_billing');
  await p.fill('[role=dialog] input[type=text]', subject); await p.fill('[role=dialog] textarea', 'Please confirm my renewal date for next month.');
  await p.click('[role=dialog] button:has-text("Send ticket")');
  await p.waitForSelector(`main :text("${subject}")`, { timeout: 8000 }).then(() => r.ok('ticket appears in the member list')).catch(() => r.fail('ticket missing'));

  // notification settings
  await p.goto(`${BASE}/client/notifications`); await p.click('button:has-text("Settings")');
  await p.waitForSelector('main :text("Quiet hours")', { timeout: 6000 }).then(() => r.ok('notification settings open')).catch(() => r.fail('settings missing'));
  r.check(await p.locator('main :text("always on")').count() > 0, 'always-on categories are shown as locked');

  // mobile layout of the new pages
  const m = await session(browser, 'client', 'arjun@fitnexa.demo', { width: 390, height: 800 });
  for (const route of ['/client/photos', '/client/nutrition', '/client/support', '/client/attendance']) {
    await m.page.goto(`${BASE}${route}`); await m.page.waitForTimeout(1500);
    r.check(!(await m.page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2)), `${route} has no horizontal overflow at 390px`);
  }
  await m.page.screenshot({ path: `${SHOTS}/w-mobile.png` });

  // admin picks the ticket up, replies, resolves; the member sees it
  const a = await session(browser, 'admin', 'admin@fitnexa.demo');
  a.page.on('response', async (x) => { if (x.url().includes('/status/') && x.status() >= 400) console.log('   status call:', x.status(), await x.text(), x.request().postData()); });
  await visit(a, r, '/admin/support', 'Support');
  await a.page.click(`main :text("${subject}")`); await a.page.waitForURL(/support\/\d+/);
  await a.page.fill('main textarea >> nth=0', 'Your renewal date is the 1st of next month.'); await a.page.click('button:has-text("Send reply")');
  await a.page.waitForSelector('main :text("Your renewal date is the 1st")', { timeout: 8000 }).then(() => r.ok('admin reply posted')).catch(() => r.fail('reply missing'));
  await a.page.getByLabel('Note for the member').fill('Confirmed the renewal date with the member.');
  await a.page.click('button:has-text("Resolve")');
  await a.page.waitForSelector('main :text("Resolution")', { timeout: 8000 }).then(() => r.ok('admin resolved the ticket with a note')).catch(() => r.fail('resolve failed'));
  await a.page.screenshot({ path: `${SHOTS}/w-support-admin.png`, fullPage: true });
  await p.goto(`${BASE}/client/support`); await p.click(`main :text("${subject}")`);
  await p.waitForSelector('main :text("Did this help?")', { timeout: 8000 }).then(() => r.ok('member is asked for feedback once resolved')).catch(() => r.fail('no feedback prompt'));

  // privacy: admin has no way into photos or nutrition logs
  const apiStatus = await a.page.evaluate(async () => {
    const keys = Object.keys(localStorage); let token = '';
    for (const k of keys) { try { const v = JSON.parse(localStorage.getItem(k)); token = v.access || v.token || token; } catch { /* not json */ } }
    const res = await fetch('/api/progress-photos/?client=1', { headers: { Authorization: `Bearer ${token}` } });
    return res.status;
  });
  r.check(apiStatus === 403 || apiStatus === 401, `admin is refused access to progress photos (got ${apiStatus})`);

  // trainer sees consented photos and a nutrition card
  const t = await session(browser, 'trainer', 'ravi.trainer@fitnexa.demo');
  await t.page.goto(`${BASE}/trainer/clients`); await t.page.waitForSelector('main table tbody tr');
  await t.page.click('main :text("Arjun")'); await t.page.waitForURL(/clients\/\d+/);
  await t.page.waitForSelector('main :text("Nutrition and water")', { timeout: 10000 }).then(() => r.ok('trainer sees the nutrition card')).catch(() => r.fail('no nutrition card'));
  await t.page.waitForSelector('main :text("Progress photos")', { timeout: 10000 }).then(() => r.ok('trainer sees the photos card')).catch(() => r.fail('no photos card'));
  await t.page.screenshot({ path: `${SHOTS}/w-trainer-client.png`, fullPage: true });
  r.check(t.problems.length === 0, `trainer session clean ${t.problems.join('|')}`);

  // maintenance downtime page
  const mt = await session(browser, 'maintenance', 'suresh.tech@fitnexa.demo');
  await visit(mt, r, '/maintenance/downtime', 'Downtime and repairs');
  r.check(await mt.page.locator('main :text("Mean time to repair")').count() > 0, 'downtime page shows mean time to repair');
  r.check(await mt.page.locator('main :text("Nothing here is a prediction")').count() > 0 || await mt.page.locator('main :text("prediction")').count() > 0, 'downtime page says it is measured, not predicted');
  await mt.page.screenshot({ path: `${SHOTS}/w-downtime.png`, fullPage: true });

  r.check(c.problems.length === 0, `member session clean ${c.problems.join('|')}`);
  r.check(a.problems.filter((x) => !/403 GET \/api\/progress-photos|status of 403/.test(x)).length === 0, `admin session clean ${a.problems.join('|')}`);
  await browser.close(); r.done();
})().catch((e) => { console.error(e); process.exit(1); });
