const { chromium, SHOTS, BASE, session, reporter, visit } = require('./lib');
(async () => {
  const r = reporter('admin');
  const browser = await chromium.launch();
  const s = await session(browser, 'admin', 'admin@fitnexa.demo');
  const p = s.page;
  const stamp = Date.now();
  const pages = [['/admin', 'Gym overview'], ['/admin/workflow', 'Workflow tracker'], ['/admin/approvals', 'Repair approvals'], ['/admin/members', 'Members'], ['/admin/staff', 'Staff accounts'], ['/admin/memberships', 'Memberships'], ['/admin/payments', 'Payments'], ['/admin/plans', 'Plans and offers'], ['/admin/equipment', 'Equipment'], ['/admin/faults', 'Fault queue'], ['/admin/tasks', 'Repair tasks'], ['/admin/parts', 'Spare parts'], ['/admin/preventive', 'Preventive maintenance'], ['/admin/risk', 'Risk board'], ['/admin/manuals', 'Equipment manuals'], ['/admin/history', 'Maintenance history'], ['/admin/reports', 'Reports'], ['/admin/broadcast', 'Announcements'], ['/admin/audit', 'Audit log'], ['/admin/settings', 'Settings'], ['/admin/notifications', 'Notifications'], ['/admin/assistant', 'Flexoryn Assistant'], ['/admin/profile', 'Profile and security']];
  for (const [path, text] of pages) await visit(s, r, path, text);

  // dashboard numbers match the API
  await p.goto(`${BASE}/admin`); await p.waitForSelector('main :text("Revenue this month")'); await p.waitForTimeout(800);
  const api = await p.evaluate(async () => { const t = JSON.parse(localStorage.getItem('fitnexa.tokens')); return (await fetch('/api/analytics/admin/', { headers: { Authorization: `Bearer ${t.access}` } })).json(); });
  const body = await p.locator('main').innerText();
  r.check(body.includes(String(api.members_total)) && body.includes(String(api.memberships_active)), 'dashboard shows member and membership counts from the API');
  await p.screenshot({ path: `${SHOTS}/admin-dashboard.png`, fullPage: true });

  // staff: create a trainer with a generated temporary password, then suspend
  await p.goto(`${BASE}/admin/staff`); await p.click('button:has-text("Add staff member")');
  await p.fill('[role=dialog] input >> nth=0', `E2E Trainer ${stamp}`); await p.fill('[role=dialog] input[type=email]', `e2e.${stamp}@fitnexa.demo`);
  await p.click('[role=dialog] button:has-text("Create account")');
  await p.waitForSelector('[data-testid=temp-password]', { timeout: 8000 }).then(async () => { const pw = (await p.locator('[data-testid=temp-password]').innerText()).split('\n')[0].trim(); r.check(pw.length >= 8, 'new account shows a generated temporary password once'); }).catch(() => r.fail('temporary password not shown'));
  await p.click('[role=dialog] button:has-text("Done")');
  await p.fill('input[placeholder="Search name or email"]', `e2e.${stamp}`); await p.waitForSelector(`main tr:has-text("E2E Trainer ${stamp}")`, { timeout: 8000 });
  await p.click(`main tr:has-text("E2E Trainer ${stamp}") button:has-text("Edit")`);
  await p.locator('[role=dialog] label:has-text("Account active")').click(); await p.click('[role=dialog] button:has-text("Save changes")');
  await p.waitForSelector(`main tr:has-text("E2E Trainer ${stamp}"):has-text("Suspended")`, { timeout: 8000 }).then(() => r.ok('staff account suspended')).catch(() => r.fail('suspend failed'));

  // plan create + retire
  await p.goto(`${BASE}/admin/plans`); await p.click('button:has-text("New plan")');
  await p.fill('[role=dialog] input >> nth=0', `E2E plan ${stamp}`); await p.fill('[role=dialog] input[type=number] >> nth=0', '45'); await p.fill('[role=dialog] input[type=number] >> nth=1', '999');
  await p.click('[role=dialog] button:has-text("Create")');
  await p.waitForSelector(`main tr:has-text("E2E plan ${stamp}"):has-text("On sale")`, { timeout: 8000 }).then(() => r.ok('plan created and on sale')).catch(() => r.fail('plan create failed'));
  await p.click(`main tr:has-text("E2E plan ${stamp}") button:has-text("Edit")`); await p.locator('[role=dialog] label:has-text("On sale")').click(); await p.click('[role=dialog] button:has-text("Save changes")');
  await p.waitForSelector(`main tr:has-text("E2E plan ${stamp}"):has-text("Retired")`, { timeout: 8000 }).then(() => r.ok('plan retired')).catch(() => r.fail('plan retire failed'));

  // offer create
  await p.click('button[role=tab]:has-text("Offers")'); await p.click('button:has-text("New offer")');
  const code = `E2E${String(stamp).slice(-6)}`;
  await p.fill('[role=dialog] input >> nth=0', code.toLowerCase()); await p.fill('[role=dialog] input >> nth=1', 'E2E offer');
  await p.selectOption('[role=dialog] select >> nth=0', 'percent'); await p.fill('[role=dialog] input[type=number] >> nth=0', '10');
  const today = new Date().toISOString().slice(0, 10); const next = new Date(Date.now() + 30 * 864e5).toISOString().slice(0, 10);
  await p.fill('[role=dialog] input[type=date] >> nth=0', today); await p.fill('[role=dialog] input[type=date] >> nth=1', next);
  await p.click('[role=dialog] button:has-text("Create")');
  await p.waitForSelector(`main tr:has-text("${code}"):has-text("Live")`, { timeout: 8000 }).then(() => r.ok('offer created in upper case and live')).catch(() => r.fail('offer create failed'));

  // counter payment -> membership, payment detail, receipt
  await p.goto(`${BASE}/admin/payments`); await p.click('button:has-text("Record counter payment")');
  await p.waitForFunction(() => document.querySelectorAll('[role=dialog] select')[0]?.options.length > 3);
  await p.selectOption('[role=dialog] select >> nth=0', { index: 5 }); await p.selectOption('[role=dialog] select >> nth=1', { index: 1 }); await p.selectOption('[role=dialog] select >> nth=2', 'cash');
  const newest = () => p.evaluate(async () => { const t = JSON.parse(localStorage.getItem('fitnexa.tokens')); const d = await (await fetch('/api/payments/?gateway=manual&page_size=100', { headers: { Authorization: `Bearer ${t.access}` } })).json(); return d.results.sort((a, b) => b.id - a.id)[0] || { id: 0 }; });
  const payBefore = (await newest()).id;   // an earlier run may have left a "Counter" row, so wait for a NEW payment, not for the word
  await p.click('[role=dialog] button:has-text("Record payment")');
  let mine = await newest();
  for (let i = 0; i < 30 && mine.id <= payBefore; i++) { await p.waitForTimeout(250); mine = await newest(); }
  mine.id > payBefore ? r.ok('counter payment recorded') : r.fail('counter payment missing');
  await p.waitForSelector('main tr:has-text("Counter")', { timeout: 8000 });
  await p.click(`main tbody tr:has-text("${mine.receipt_no}")`); await p.waitForSelector('[role=dialog] :text("Event trail")');
  await p.click('[role=dialog] button:has-text("View receipt")'); await p.waitForSelector('[data-testid=receipt]', { timeout: 8000 }).then(() => r.ok('receipt shown from server data')).catch(() => r.fail('receipt missing'));
  await p.screenshot({ path: `${SHOTS}/admin-payment.png` });
  // refund it (test payment we just made)
  await p.click('[role=dialog] button:has-text("Refund")'); await p.fill('[role=dialog] textarea', 'E2E test refund'); await p.click('[role=dialog] button:has-text("Confirm refund")');
  await p.waitForSelector('text=Payment refunded', { timeout: 8000 }).then(() => r.ok('refund confirmed by server')).catch(() => r.fail('refund failed'));
  await p.keyboard.press('Escape');

  // memberships: extend
  await p.goto(`${BASE}/admin/memberships`); await p.waitForSelector('main tbody tr');
  const row = p.locator('main tbody tr:has-text("active")').first(); const before = await row.innerText();
  await row.locator('button:has-text("Extend")').click(); await p.fill('[role=dialog] input[type=number]', '3'); await p.click('[role=dialog] button:has-text("Extend")');
  await p.waitForTimeout(900); const after = await p.locator('main tbody tr:has-text("active")').first().innerText();
  r.check(before !== after, 'extending a membership changes its end date');

  // approvals
  await p.goto(`${BASE}/admin/approvals`); await p.waitForSelector('main :text("Limit:"), main :text("Nothing waiting")');
  if (await p.locator('button:has-text("Approve")').count()) {
    await p.click('button:has-text("Approve") >> nth=0'); await p.click('[role=dialog] button:has-text("Approve")');
    await p.waitForSelector('text=Repair approved', { timeout: 8000 }).then(() => r.ok('high-cost repair approved')).catch(() => r.fail('approve failed'));
  } else r.ok('no repair waiting (already decided)');

  // reports download
  await p.goto(`${BASE}/admin/reports`); await p.waitForSelector('button[data-report=payments]');
  const [dl] = await Promise.all([p.waitForEvent('download', { timeout: 10000 }), p.click('button[data-report=payments]')]);
  r.check(/payments/.test(dl.suggestedFilename()), `CSV downloaded (${dl.suggestedFilename()})`);
  const csv = require('fs').readFileSync(await dl.path(), 'utf8'); r.check(csv.split('\n').length > 2, 'CSV has data rows');

  // settings: change and restore
  await p.goto(`${BASE}/admin/settings`); await p.waitForSelector('[data-setting=chat_daily_limit] input');
  const inp = p.locator('[data-setting=chat_daily_limit] input'); const orig = await inp.inputValue();
  await inp.fill(String(Number(orig) + 1)); await p.click('[data-setting=chat_daily_limit] button:has-text("Save")'); await p.waitForSelector('text=Setting saved');
  await p.reload(); await p.waitForSelector('[data-setting=chat_daily_limit] input');
  r.check(await p.locator('[data-setting=chat_daily_limit] input').inputValue() === String(Number(orig) + 1), 'setting persisted after reload');
  await p.locator('[data-setting=chat_daily_limit] input').fill(orig); await p.click('[data-setting=chat_daily_limit] button:has-text("Save")'); await p.waitForSelector('text=Setting saved'); r.ok('setting restored');
  await p.screenshot({ path: `${SHOTS}/admin-settings.png`, fullPage: true });

  // announcement reaches a member
  await p.goto(`${BASE}/admin/broadcast`); await p.fill('main input >> nth=0', `E2E note ${stamp}`); await p.fill('main textarea', 'Gym closes early on Friday.');
  await p.selectOption('main select', 'client'); await p.click('button:has-text("Send announcement")'); await p.waitForSelector('text=/Sent to \\d+/', { timeout: 8000 }).then(() => r.ok('announcement sent')).catch(() => r.fail('announcement failed'));
  await p.waitForSelector(`main :text("E2E note ${stamp}")`, { timeout: 8000 }).then(() => r.ok('announcement listed in recent')).catch(() => r.fail('not listed'));

  // audit log records what we did
  await p.goto(`${BASE}/admin/audit`); await p.fill('input[placeholder^="Search"]', 'setting.changed'); await p.waitForSelector('main tr:has-text("setting.changed")', { timeout: 8000 }).then(() => r.ok('audit log shows the setting change')).catch(() => r.fail('audit entry missing'));

  // role isolation: a member cannot reach admin
  const m = await session(browser, 'client', 'arjun@fitnexa.demo'); await m.page.goto(`${BASE}/admin`); await m.page.waitForTimeout(800);
  r.check(!m.page.url().endsWith('/admin'), 'a member is redirected away from /admin');
  const st = await m.page.evaluate(async () => { const t = JSON.parse(localStorage.getItem('fitnexa.tokens')); return (await fetch('/api/admin/settings/', { headers: { Authorization: `Bearer ${t.access}` } })).status; });
  r.check(st === 403, `API refuses a member on admin settings (${st})`); await m.ctx.close();

  // mobile
  const mob = await session(browser, 'admin', 'admin@fitnexa.demo', { width: 390, height: 800 });
  for (const path of ['/admin', '/admin/payments', '/admin/settings', '/admin/approvals', '/admin/staff']) {
    await mob.page.goto(`${BASE}${path}`); await mob.page.waitForSelector('main h1'); await mob.page.waitForTimeout(700);
    const over = await mob.page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth); r.check(over <= 1, `${path} has no horizontal overflow at 390px (${over})`);
  }
  await mob.page.goto(`${BASE}/admin`); await mob.page.waitForTimeout(800); await mob.page.screenshot({ path: `${SHOTS}/admin-mobile.png` });
  r.check(mob.problems.filter((x) => !/^40[0-9]/.test(x)).length === 0, `mobile run has no errors ${mob.problems.join('|')}`);
  await browser.close();
  try { const { execSync } = require('child_process'); const root = require('path').resolve(__dirname, '..'); const py = require('fs').existsSync(`${root}/backend/.venv/bin/python`) ? `${root}/backend/.venv/bin/python` : 'python3';
    r.ok(execSync(`cd ${root}/backend && ${py} manage.py shell < ${root}/e2e/cleanup_e2e.py`, { shell: '/bin/bash' }).toString().trim()); } catch (e) { console.log('  (cleanup skipped)'); }
  r.done();
})().catch((e) => { console.error(e); process.exit(1); });
