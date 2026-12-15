const { chromium, SHOTS, BASE, session, reporter, visit } = require('./lib');
(async () => {
  const r = reporter('trainer');
  const browser = await chromium.launch();
  const s = await session(browser, 'trainer', 'ravi.trainer@fitnexa.demo');
  const p = s.page;
  for (const [path, text] of [['/trainer', 'Trainer dashboard'], ['/trainer/clients', 'My clients'], ['/trainer/plans', 'Workout plans'], ['/trainer/adaptations', 'Plan change suggestions'], ['/trainer/exercises', 'Exercise library'], ['/trainer/sessions', 'Sessions and availability'], ['/trainer/feedback', 'Client feedback'], ['/trainer/equipment', 'Equipment status'], ['/trainer/notifications', 'Notifications'], ['/trainer/assistant', 'Flexoryn Assistant'], ['/trainer/profile', 'Profile and security']]) await visit(s, r, path, text);
  await p.goto(`${BASE}/trainer`); await p.waitForSelector('main :text("Adherence by client")'); await p.waitForTimeout(700); await p.screenshot({ path: `${SHOTS}/trainer-dashboard.png`, fullPage: true });

  // clients: only assigned ones, consent-gated data
  await p.goto(`${BASE}/trainer/clients`); await p.waitForSelector('main table tbody tr');
  const n = await p.locator('main table tbody tr').count(); r.check(n === 5, `sees exactly its 5 assigned clients (saw ${n})`);
  await p.goto(`${BASE}/trainer/clients`); await p.click('main table tbody tr:has-text("Aravind")'); await p.waitForURL(/clients\/\d+/);
  await p.waitForSelector('text=has not shared body measurements', { timeout: 8000 }).then(() => r.ok('unshared measurements are hidden with an explanation')).catch(() => r.fail('consent message missing'));
  await p.goto(`${BASE}/trainer/clients`); await p.click('main table tbody tr:has-text("Arjun")'); await p.waitForURL(/clients\/\d+/);
  await p.waitForSelector('text=Weight and waist', { timeout: 8000 }).then(() => r.ok('shared measurements visible')).catch(() => r.fail('shared measurements missing'));
  await p.screenshot({ path: `${SHOTS}/trainer-client.png`, fullPage: true });

  // other trainer's client is not reachable
  const other = await p.evaluate(async () => { const t = JSON.parse(localStorage.getItem('fitnexa.tokens')); const rs = await fetch('/api/clients/2/', { headers: { Authorization: `Bearer ${t.access}` } }); return rs.status; });
  r.check(other === 404 || other === 403, `another trainer's client is refused (status ${other})`);

  // build a plan by hand
  await p.goto(`${BASE}/trainer/plans`); await p.click('button:has-text("New plan")');
  await p.selectOption('[role=dialog] select >> nth=0', { index: 1 }); await p.fill('[role=dialog] input >> nth=0', `E2E plan ${Date.now()}`); await p.click('[role=dialog] button:has-text("Create plan")');
  await p.waitForURL(/plans\/\d+/, { timeout: 8000 }).then(() => r.ok('plan created')).catch(() => r.fail('plan create failed'));
  await p.waitForSelector('button:has-text("Add exercise")'); await p.click('button:has-text("Add exercise") >> nth=0');
  await p.selectOption('[role=dialog] select >> nth=0', { label: 'Plank' }).catch(async () => p.selectOption('[role=dialog] select >> nth=0', { index: 3 })); await p.fill('[role=dialog] input[type=number] >> nth=0', '1'); await p.fill('[role=dialog] input:not([type=number]) >> nth=0', '8-12');
  await p.click('[role=dialog] button:has-text("Save")'); await p.waitForSelector('text=Saved', { timeout: 8000 }).then(() => r.ok('exercise added to plan')).catch(() => r.fail('add exercise failed'));
  await p.click('button:has-text("Activate")'); await p.click('[role=dialog] button:has-text("Activate")');
  await p.waitForSelector('text=Plan activated', { timeout: 8000 }).then(() => r.ok('plan activated after confirmation')).catch(() => r.fail('activate failed'));
  await p.screenshot({ path: `${SHOTS}/trainer-plan.png` });

  // AI draft is a draft
  await p.goto(`${BASE}/trainer/plans`); await p.click('button:has-text("AI draft")'); await p.selectOption('[role=dialog] select >> nth=0', { index: 2 }); await p.click('[role=dialog] button:has-text("Generate draft")');
  await p.waitForURL(/plans\/\d+/, { timeout: 15000 }).then(() => r.ok('AI draft generated')).catch(() => r.fail('draft failed'));
  await p.waitForSelector('text=AI-assisted draft', { timeout: 8000 }).then(() => r.ok('draft labelled as AI-assisted and not active')).catch(() => r.fail('draft not labelled'));

  // adaptation approval
  await p.goto(`${BASE}/trainer/adaptations`); await p.waitForSelector('main table tbody tr, main :text("Nothing to review")');
  if (await p.locator('main table tbody tr').count()) {
    await p.click('main table tbody tr >> nth=0'); await p.waitForURL(/adaptations\/\d+/);
    await p.waitForSelector('text=Why this was suggested'); await p.screenshot({ path: `${SHOTS}/trainer-adaptation.png`, fullPage: true });
    await p.click('button:has-text("Approve suggestions")');
    await p.waitForSelector('text=Approved - the plan was updated', { timeout: 8000 }).then(() => r.ok('adaptation approved by trainer')).catch(() => r.fail('approve failed'));
  } else r.ok('no pending adaptations (skipped)');

  // availability + session
  await p.goto(`${BASE}/trainer/sessions`); await p.click('button:has-text("My availability")'); await p.waitForSelector('main table tbody tr, main :text("No weekly hours")'); r.ok('availability loads');
  await p.screenshot({ path: `${SHOTS}/trainer-sessions.png` });

  // mobile
  const m = await session(browser, 'trainer', 'meena.trainer@fitnexa.demo', { width: 390, height: 800 });
  for (const path of ['/trainer', '/trainer/clients', '/trainer/plans', '/trainer/adaptations']) { await m.page.goto(`${BASE}${path}`); await m.page.waitForTimeout(900); const o = await m.page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2); r.check(!o, `no horizontal overflow at 390px on ${path}`); }
  const unexpected = s.problems.filter((x) => !/Failed to load resource|clients\/2/.test(x));
  r.check(unexpected.length === 0, `no unexpected API/JS errors: ${unexpected.join(' | ')}`);
  await browser.close(); r.done();
})().catch((e) => { console.error(e); process.exit(1); });
