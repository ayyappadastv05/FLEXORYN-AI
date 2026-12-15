const { chromium, SHOTS, BASE, session, reporter, visit } = require('./lib');
(async () => {
  const r = reporter('client');
  const browser = await chromium.launch();
  const s = await session(browser, 'client', 'divya@fitnexa.demo');
  const p = s.page;
  for (const [path, text] of [['/client', 'Hello'], ['/client/workouts', 'My workouts'], ['/client/progress', 'My progress'], ['/client/trainer', 'My trainer'], ['/client/sessions', 'Sessions'], ['/client/membership', 'Membership'], ['/client/equipment', 'Equipment status'], ['/client/reports', 'My problem reports'], ['/client/notifications', 'Notifications'], ['/client/assistant', 'Flexoryn Assistant'], ['/client/profile', 'Profile and security']]) await visit(s, r, path, text);
  await p.goto(`${BASE}/client`); await p.waitForSelector('main :text("Plan adherence")'); await p.waitForTimeout(600); await p.screenshot({ path: `${SHOTS}/client-dashboard.png`, fullPage: true });

  // role guard
  await p.goto(`${BASE}/admin`); await p.waitForURL('**/client', { timeout: 8000 }).then(() => r.ok('client cannot open /admin')).catch(() => r.fail('client reached /admin'));
  await p.goto(`${BASE}/maintenance/tasks`); await p.waitForURL('**/client', { timeout: 8000 }).then(() => r.ok('client cannot open /maintenance')).catch(() => r.fail('client reached /maintenance'));

  // log a workout
  await p.goto(`${BASE}/client/workouts`); await p.waitForSelector('button:has-text("Log it")');
  await p.click('button:has-text("Log it") >> nth=0');
  await p.click('[role=dialog] button:has-text("Save log")');
  await p.waitForSelector('text=Workout logged', { timeout: 8000 }).then(() => r.ok('workout logged')).catch(() => r.fail('workout log failed'));
  await p.screenshot({ path: `${SHOTS}/client-workouts.png` });
  // alternatives for unavailable machines (if any)
  if (await p.locator('button:has-text("Alternatives")').count()) { await p.click('button:has-text("Alternatives") >> nth=0'); await p.waitForSelector('text=Your trainer decides', { timeout: 6000 }).then(() => r.ok('alternatives shown as suggestions')).catch(() => r.fail('alternatives failed')); await p.keyboard.press('Escape'); }

  // recovery + measurements
  await p.goto(`${BASE}/client/progress`); await p.click('button:has-text("Log recovery")');
  await p.fill('[role=dialog] input[type=number] >> nth=0', '7'); await p.fill('[role=dialog] input[type=number] >> nth=1', '2'); await p.fill('[role=dialog] input[type=number] >> nth=2', '2');
  await p.click('[role=dialog] button:has-text("Save")'); await p.waitForSelector('text=Recovery logged', { timeout: 8000 }).then(() => r.ok('recovery logged')).catch(() => r.fail('recovery failed'));
  await p.waitForSelector('text=General guidance', { timeout: 6000 }).then(() => r.ok('recovery guidance shown')).catch(() => r.fail('no guidance'));
  await p.click('button:has-text("Add measurements")'); await p.fill('[role=dialog] input[type=number] >> nth=0', '61.5'); await p.click('[role=dialog] button:has-text("Save")');
  await p.waitForSelector('text=Measurements saved', { timeout: 8000 }).then(() => r.ok('measurement saved')).catch(() => r.fail('measurement failed'));

  // book a session (tomorrow 7am)
  await p.goto(`${BASE}/client/sessions`); await p.click('button:has-text("Book a session")');
  // the trainer only works some hours/days, so a random slot can be (correctly) refused: try a few until one is accepted
  const pad = (n) => String(n).padStart(2, '0'); let booked = false;
  for (let tries = 0; tries < 12 && !booked; tries++) {
    const d = new Date(Date.now() + (10 + Math.floor(Math.random() * 80)) * 86400000); const dt = (h) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(h)}:00`;
    const h = 6 + Math.floor(Math.random() * 10); await p.fill('[role=dialog] input[type=datetime-local] >> nth=0', dt(h)); await p.fill('[role=dialog] input[type=datetime-local] >> nth=1', dt(h + 1));
    await p.click('[role=dialog] button:has-text("Book")');
    booked = await p.waitForSelector('text=Session booked', { timeout: 4000 }).then(() => true).catch(() => false);
  }
  booked ? r.ok('session booked') : r.fail('booking failed');

  // pay through the server-verified flow (mock gateway in dev)
  await p.goto(`${BASE}/client/membership`); await p.waitForSelector('button:has-text("Renew with this plan"), button:has-text("Choose plan")');
  const before = await p.locator('main :text("Current membership")').count();
  await p.locator('button:has-text("Renew with this plan"), button:has-text("Choose plan")').first().click();
  await p.fill('[role=dialog] input', 'WELCOME10'); await p.click('[role=dialog] button:has-text("Apply")');
  // either a server quote or a server refusal ("already used") must show - never a client-side guess
  await p.locator('[role=dialog] :text("You pay"), [role=dialog] [role=alert]').first().waitFor({ timeout: 6000 }).then(() => r.ok('coupon result comes from the server (quote or refusal)')).catch(() => r.fail('no coupon result'));
  await p.screenshot({ path: `${SHOTS}/client-buy.png` });
  await p.click('[role=dialog] button:has-text("Pay")'); await p.waitForSelector('text=Payment confirmed', { timeout: 12000 }).then(() => r.ok('payment verified by server and membership updated')).catch(() => r.fail('payment flow failed'));
  await p.waitForSelector('table tbody tr:has-text("paid")', { timeout: 6000 }).then(() => r.ok('payment history lists the paid payment')).catch(() => r.fail('history missing'));
  await p.screenshot({ path: `${SHOTS}/client-membership.png`, fullPage: true });

  // report a problem from the machine board
  await p.goto(`${BASE}/client/equipment`); await p.waitForSelector('button:has-text("Report a problem")'); await p.locator('button:has-text("Report a problem")').nth(Math.floor(Math.random() * 15)).click();
  await p.fill('[role=dialog] textarea', 'The handle feels loose and wobbles when I pull.'); await p.click('[role=dialog] button:has-text("Send report")');
  await p.waitForSelector('text=maintenance team has been told', { timeout: 8000 }).then(() => r.ok('problem reported')).catch(() => r.fail('report failed'));
  await p.goto(`${BASE}/client/reports`); await p.waitForSelector('main table tbody tr'); r.ok('report listed under My reports');

  // assistant (rules fallback in sandbox)
  await p.goto(`${BASE}/client/assistant`); await p.fill('textarea[aria-label=Message]', 'How long should I rest between sets?'); await p.click('form button[type=submit]');
  await p.locator('main :text("Rule-based answer"), main :text("Gemini AI"), main :text("Safety reply")').first().waitFor({ timeout: 15000 }).then(() => r.ok('assistant answered and labelled its engine')).catch(() => r.fail('assistant failed'));
  await p.screenshot({ path: `${SHOTS}/client-assistant.png` });

  // mobile
  const m = await session(browser, 'client', 'arjun@fitnexa.demo', { width: 390, height: 800 });
  for (const path of ['/client', '/client/workouts', '/client/membership', '/client/progress']) { await m.page.goto(`${BASE}${path}`); await m.page.waitForTimeout(900); const o = await m.page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2); r.check(!o, `no horizontal overflow at 390px on ${path}`); }
  await m.page.goto(`${BASE}/client`); await m.page.waitForTimeout(800); await m.page.screenshot({ path: `${SHOTS}/client-mobile.png` });
  const unexpected = s.problems.filter((x) => !/payments\/quote|POST \/api\/sessions\/|Failed to load resource/.test(x)); // the coupon refusal is an expected 400
  r.check(unexpected.length === 0, `no unexpected API/JS errors in the flow: ${unexpected.join(' | ')}`);
  await browser.close(); r.done();
})().catch((e) => { console.error(e); process.exit(1); });
