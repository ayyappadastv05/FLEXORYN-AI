// Flexoryn Home, trainer side: sees assignments and summaries, assigns an exercise, the member completes it, the trainer is notified,
// and a member who switched sharing off stays private. Admins and technicians never reach any of it.
const { chromium, BASE, SHOTS, session, reporter } = require('./lib');

const call = (page, method, path, body) => page.evaluate(async ([m, p, b]) => {
  const t = JSON.parse(localStorage.getItem('fitnexa.tokens') || '{}');
  const r = await fetch(p, { method: m, headers: { Authorization: `Bearer ${t.access}`, 'Content-Type': 'application/json' }, body: b ? JSON.stringify(b) : undefined });
  let data = null; try { data = await r.json(); } catch { /* empty */ }
  return { status: r.status, data };
}, [method, path, body]);

(async () => {
  const r = reporter('home_trainer');
  const browser = await chromium.launch();
  const ravi = await session(browser, 'trainer', 'ravi.trainer@fitnexa.demo');
  const p = ravi.page;
  const list = await call(p, 'GET', '/api/clients/?page_size=50');
  const rows = list.data.results || list.data;
  const arjun = rows.find((c) => (c.email || '').startsWith('arjun'));
  r.check(Boolean(arjun), 'trainer finds their client');

  await p.goto(`${BASE}/trainer/clients/${arjun.id}`);
  await p.waitForSelector('text=Home workouts');
  await p.waitForSelector('text=Slow and controlled, keep your body in one line.');
  r.ok('the push-up assignment made earlier is listed');
  r.check(await p.locator('text=/workouts/').count() > 0 && await p.locator('text=Simulated').count() >= 4, 'sharing is on, so summaries of the 4 sessions are visible');
  await p.locator('main tbody tr:has-text("Forward Lunge")').first().click();
  await p.waitForSelector('[role=dialog] >> text=Feedback');
  r.check(await p.locator('[role=dialog] >> text=Adjust your body position').count() > 0, 'trainer sees the rule-based feedback for the leaning lunge session');
  await p.keyboard.press('Escape');
  await p.screenshot({ path: `${SHOTS}/home-trainer-card.png`, fullPage: true });

  // assign a lunge task (1 set of 3)
  ravi.problems.length = 0;
  await p.click('button:has-text("Assign exercise")');
  await p.waitForSelector('[role=dialog]');
  await p.selectOption('[role=dialog] select', { label: 'Legs · Forward Lunge' });
  const nums = p.locator('[role=dialog] input[type=number]');
  await nums.nth(0).fill('1'); await nums.nth(1).fill('3');
  await p.fill('[role=dialog] input[type=text]', 'Keep your chest tall.');
  await p.click('[role=dialog] button:has-text("Save")');
  await p.waitForSelector('text=Keep your chest tall.', { timeout: 8000 }).then(() => r.ok('assignment appears for the trainer')).catch(() => r.fail('assignment missing'));
  r.check((await call(p, 'POST', '/api/home-workout/assignments/', { client: arjun.id, exercise: 3 })).status === 409, 'assigning the same exercise twice is refused');
  r.check(ravi.problems.filter((x) => !/409/.test(x)).length === 0, 'no errors while assigning ' + ravi.problems.join('|'));

  // the member sees it, notification arrived, completes it
  const m = await session(browser, 'client', 'arjun@fitnexa.demo');
  await m.page.goto(`${BASE}/client/home-workout`);
  await m.page.waitForSelector('text=Keep your chest tall.');
  r.ok('member sees the new assignment');
  const notes = await call(m.page, 'GET', '/api/notifications/?page_size=50');
  r.check(JSON.stringify(notes.data).includes('New home workout from your trainer'), 'member was notified');
  await m.page.click('li:has-text("Forward Lunge") a:has-text("Start")');
  await m.page.waitForSelector('text=Try simulated demo'); await m.page.click('button:has-text("Try simulated demo")');
  await m.page.waitForSelector('text=Assigned by your trainer').catch(() => {});
  await m.page.waitForSelector('text=Simulated workout');
  r.check(await m.page.locator('text=Target from your trainer: 3 reps').count() > 0, 'target comes from the assignment');
  await m.page.click('button:has-text("Start")');
  await m.page.waitForSelector('text=Workout summary', { timeout: 60000 });
  await m.page.click('button:has-text("Save workout")'); await m.page.waitForURL('**/client/home-workout');
  await m.page.waitForTimeout(600);
  r.check(await m.page.locator('li:has-text("Keep your chest tall.")').count() === 0, 'finished assignment leaves the member to-do list');

  // trainer is told, and sees it done
  const tn = await call(p, 'GET', '/api/notifications/?page_size=50');
  r.check(JSON.stringify(tn.data).includes('finished a home workout'), 'trainer got a completion notification');
  await p.goto(`${BASE}/trainer/clients/${arjun.id}`); await p.waitForSelector('text=Keep your chest tall.');
  r.check(await p.locator('li:has-text("Keep your chest tall.") >> text=/Done/').count() > 0, 'assignment shows as Done for the trainer');

  // a member who does not share stays private
  const meena = await session(browser, 'trainer', 'meena.trainer@fitnexa.demo');
  const cl = (await call(meena.page, 'GET', '/api/clients/?page_size=50')).data;
  const divya = (cl.results || cl).find((c) => (c.email || '').startsWith('divya'));
  await meena.page.goto(`${BASE}/trainer/clients/${divya.id}`);
  await meena.page.waitForSelector('text=switched off sharing of home workout summaries', { timeout: 10000 }).then(() => r.ok('non-sharing member: trainer sees a privacy note, not sessions')).catch(() => r.fail('privacy note missing'));
  const card = meena.page.locator('section:has(> header h2:text-is("Home workouts"))');
  r.check(await card.count() === 1 && await card.locator('tbody tr').count() === 0 && await card.locator('text=Simulated').count() === 0 && await card.locator('text=/within reference/i').count() === 0, 'no session rows or totals leak into the Home workouts card for the non-sharing member');
  const api = await call(meena.page, 'GET', `/api/home-workout/trainer/client/?client=${divya.id}`);
  r.check(api.data.shared === false && api.data.sessions.length === 0 && api.data.stats === null, 'the API also returns no sessions and no stats for the non-sharing member');
  const leak = await call(meena.page, 'GET', `/api/home-workout/trainer/client/?client=${arjun.id}`);
  r.check(leak.status === 403, 'a trainer cannot read another trainer’s client (403)');

  // other roles
  for (const [role, email] of [['admin', 'admin@fitnexa.demo'], ['maintenance', 'suresh.tech@fitnexa.demo']]) {
    const o = await session(browser, role, email);
    const res = await call(o.page, 'GET', `/api/home-workout/trainer/client/?client=${arjun.id}`);
    const res2 = await call(o.page, 'GET', '/api/home-workout/overview/');
    r.check(res.status === 403 && res2.status === 403, `${role} gets 403 on every Home workout endpoint`);
  }
  await browser.close();
  r.done();
})().catch((e) => { console.error(e); process.exit(1); });
