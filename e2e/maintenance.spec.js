const { chromium, SHOTS, BASE, session, reporter, visit } = require('./lib');
(async () => {
  const r = reporter('maintenance');
  const browser = await chromium.launch();
  const s = await session(browser, 'maintenance', 'suresh.tech@fitnexa.demo');
  const p = s.page;
  for (const [path, text] of [['/maintenance', 'Maintenance dashboard'], ['/maintenance/equipment', 'Equipment'], ['/maintenance/faults', 'Fault queue'], ['/maintenance/tasks', 'Repair tasks'], ['/maintenance/parts', 'Spare parts'], ['/maintenance/preventive', 'Preventive maintenance'], ['/maintenance/risk', 'Risk board'], ['/maintenance/downtime', 'Downtime and repairs'], ['/maintenance/manuals', 'Equipment manuals'], ['/maintenance/history', 'Maintenance history'], ['/maintenance/notifications', 'Notifications'], ['/maintenance/assistant', 'Flexoryn Assistant'], ['/maintenance/profile', 'Profile and security']]) await visit(s, r, path, text);

  // equipment detail + QR
  await p.goto(`${BASE}/maintenance/equipment`); await p.waitForSelector('main table tbody tr');
  await p.click('main table tbody tr >> nth=0'); await p.waitForURL(/equipment\/\d+/);
  await p.waitForSelector('img[alt^="QR code"]', { timeout: 8000 }).then(() => r.ok('QR image loads (auth blob)')).catch(() => r.fail('QR image did not load'));
  await p.click('button:has-text("Risk")'); await p.waitForSelector('text=weighted rules, text=fixed, weighted rules', { timeout: 5000 }).catch(() => {});
  r.check(await p.locator('text=rules').count() > 0, 'risk tab explains the rules');
  await p.screenshot({ path: `${SHOTS}/maint-equipment-detail.png` });

  // fault review
  await p.goto(`${BASE}/maintenance/faults`); await p.waitForSelector('main table tbody tr, main :text("Nothing in this queue")');
  if (await p.locator('main table tbody tr').count()) {
    await p.click('main table tbody tr >> nth=0'); await p.waitForURL(/faults\/\d+/);
    await p.waitForSelector('text=AI suggestion', { timeout: 8000 }).then(() => r.ok('fault detail labels the AI suggestion')).catch(() => r.fail('fault detail labels the AI suggestion'));
    await p.click('button:has-text("Confirm suggestion")'); await p.click('[role=dialog] button:has-text("Confirm")');
    await p.waitForSelector('text=Reviewed', { timeout: 8000 }).then(() => r.ok('fault confirmed')).catch(() => r.fail('fault confirm failed'));
    await p.screenshot({ path: `${SHOTS}/maint-fault-detail.png` });
  } else r.ok('no pending faults to review (skipped)');

  // task: create, claim, start, complete
  await p.goto(`${BASE}/maintenance/tasks`); await p.click('button:has-text("New task")');
  await p.selectOption('[role=dialog] select >> nth=0', { index: 1 });
  await p.fill('[role=dialog] input >> nth=0', `E2E belt check ${Date.now()}`);
  await p.click('[role=dialog] button:has-text("Create task")');
  await p.waitForURL(/tasks\/\d+/, { timeout: 8000 }).then(() => r.ok('task created')).catch(() => r.fail('task not created'));
  await p.click('button:has-text("Claim task")'); await p.waitForSelector('button:has-text("Start work")');
  await p.click('button:has-text("Start work")'); await p.waitForSelector('button:has-text("Complete repair")');
  r.ok('claim and start work');
  await p.click('button:has-text("Complete repair")'); await p.fill('[role=dialog] textarea', 'Adjusted and lubricated.');
  await p.fill('[role=dialog] input[type=number]', '300'); await p.click('[role=dialog] button:has-text("Complete")');
  await p.waitForSelector('text=waiting for a safety check', { timeout: 8000 }).then(() => r.ok('repair finished and held for independent verification')).catch(() => r.fail('task completion failed'));
  r.check(await p.locator('button:has-text("Verify - safe to use")').count() === 0, 'the technician cannot verify their own repair');
  await p.screenshot({ path: `${SHOTS}/maint-task.png` });

  // manuals ask
  await p.goto(`${BASE}/maintenance/manuals`); await p.fill('input[aria-label=Question]', 'belt slipping treadmill'); await p.click('form button[type=submit]');
  await p.waitForSelector('text=Check the answer against the manual', { timeout: 10000 }).then(() => r.ok('manual question answered with citations')).catch(() => r.fail('manual ask failed'));

  // mobile
  const m = await session(browser, 'maintenance', 'lakshmi.tech@fitnexa.demo', { width: 390, height: 800 });
  await m.page.goto(`${BASE}/maintenance`); await m.page.waitForSelector('main :text("Maintenance dashboard")'); await m.page.waitForTimeout(800);
  const overflow = await m.page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 2);
  r.check(!overflow, 'no horizontal overflow at 390px'); await m.page.screenshot({ path: `${SHOTS}/maint-mobile.png` });
  r.check(m.problems.length === 0, `lakshmi session clean ${m.problems.join('|')}`);
  r.check(s.problems.length === 0, `no API/JS errors in the flow ${s.problems.join('|')}`);
  await browser.close(); r.done();
})().catch((e) => { console.error(e); process.exit(1); });
