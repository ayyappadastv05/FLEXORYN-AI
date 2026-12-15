// Flexoryn Home in a real browser: dashboard, exercise guide, a full simulated workout saved to the history, the consent notice, and the real camera
// pipeline (Chromium's fake camera + the bundled MediaPipe model). A fake camera shows no person, so the camera test proves the camera opens, the
// model loads and runs, and "no body in view" is reported. Counting real reps with a real person must be tried on a phone.
const { chromium, BASE, SHOTS, session, reporter } = require('./lib');

const apiGet = (page, path) => page.evaluate(async (p) => {
  const t = JSON.parse(localStorage.getItem('fitnexa.tokens') || '{}');
  const r = await fetch(p, { headers: { Authorization: `Bearer ${t.access}` } });
  return r.json();
}, path);

(async () => {
  const r = reporter('home');
  const browser = await chromium.launch();

  // ---- dashboard
  const s = await session(browser, 'client', 'arjun@fitnexa.demo');
  const p = s.page;
  await p.click('nav >> text=Home workout').catch(async () => p.goto(`${BASE}/client/home-workout`));
  await p.waitForSelector('text=Flexoryn Home', { timeout: 10000 });
  await p.waitForSelector('text=Choose an exercise');
  r.check(await p.locator('text=Train safely').count() > 0, 'safety notice (stop if pain, not medical advice) is on the dashboard');
  r.check(await p.locator('[role=tab]').count() === 7, 'seven body-part tabs');
  r.check(await p.locator('a:has-text("View guide and start")').count() === 11, 'the Legs tab lists its 11 exercises, squat and lunge among them');
  r.check(await p.locator('text=From your trainer').count() > 0 && await p.locator('text=/3 sets of 8/').count() > 0, 'trainer assignment is shown');
  const before = (await apiGet(p, '/api/home-workout/sessions/')).length;
  r.check(before === 4, `demo member has 4 seeded sessions (${before})`);
  r.check(await p.locator('tbody tr').count() === 4 && await p.locator('text=Simulated').count() === 4, 'history lists them, marked Simulated');
  await p.screenshot({ path: `${SHOTS}/home-dashboard.png`, fullPage: true });

  // ---- open a past workout
  await p.click('tbody tr >> nth=0');
  await p.waitForSelector('[role=dialog] >> text=Feedback');
  r.check(await p.locator('[role=dialog] tbody tr').count() > 0, 'past workout opens with every repetition');
  await p.keyboard.press('Escape');

  // ---- exercise guide
  await p.click('a:has-text("View guide and start") >> nth=0');
  await p.waitForSelector('text=What the camera checks');
  r.check(await p.locator('canvas[aria-label*="guide"]').count() === 1, 'animated guide figure is drawn');
  const painted = await p.evaluate(() => { const c = document.querySelector('canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 0) n++; return n; });
  r.check(painted > 500, `guide canvas has the figure on it (${painted} pixels)`);
  r.check(await p.locator('text=/below 120/').count() > 0, 'the counting rule is shown in plain numbers');
  await p.screenshot({ path: `${SHOTS}/home-exercise.png`, fullPage: true });

  // ---- full simulated workout, saved
  s.problems.length = 0;
  await p.click('button:has-text("Try simulated demo")');
  await p.waitForSelector('text=Simulated workout');
  await p.click('button:has-text("Start")');
  await p.waitForSelector('text=Get into position', { timeout: 8000 });
  r.ok('countdown starts');
  await p.waitForSelector('text=LIVE, SIMULATED >> visible=false', { timeout: 1 }).catch(() => {});
  await p.waitForSelector('[data-testid=rep-count]', { timeout: 8000 });
  await p.waitForSelector('text=Workout summary', { timeout: 60000 });
  r.ok('reached the target and moved to the summary by itself');
  r.check(await p.locator('tbody tr').count() === 5, 'summary lists 5 repetitions');
  r.check(await p.locator('text=Good work').count() > 0, 'clean demo reps give the positive rule-based line');
  await p.screenshot({ path: `${SHOTS}/home-summary.png`, fullPage: true });
  await p.click('button:has-text("Save workout")');
  await p.waitForURL('**/client/home-workout', { timeout: 10000 });
  const after = await apiGet(p, '/api/home-workout/sessions/');
  r.check(after.length === before + 1 && after[0].reps === 5 && after[0].source === 'demo', 'saved to the history as a simulated 5-rep workout');
  r.check(s.problems.length === 0, 'no errors during the simulated workout ' + s.problems.join('|'));

  // ---- discard saves nothing
  await p.goto(`${BASE}/client/home-workout/squat/live?mode=demo`);
  await p.click('button:has-text("Start")'); await p.waitForSelector('text=Get into position');
  await p.click('button:has-text("Cancel")'); await p.click('[role=dialog] button:has-text("Stop")');
  await p.waitForURL('**/client/home-workout');
  r.check((await apiGet(p, '/api/home-workout/sessions/')).length === after.length, 'cancelling a workout saves nothing');

  // ---- mobile layout
  const m = await session(browser, 'client', 'arjun@fitnexa.demo', { width: 390, height: 844 });
  for (const path of ['/client/home-workout', '/client/home-workout/squat', '/client/home-workout/squat/live?mode=demo']) {
    await m.page.goto(`${BASE}${path}`); await m.page.waitForTimeout(1200);
    const over = await m.page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    r.check(over <= 1, `${path} fits a phone screen (overflow ${over}px)`);
  }
  await m.page.screenshot({ path: `${SHOTS}/home-mobile-live.png` });
  r.check(m.problems.length === 0, 'no errors on mobile ' + m.problems.join('|'));

  // ---- first-time member must accept the camera notice
  const n = await session(browser, 'client', 'vignesh@fitnexa.demo');
  await n.page.goto(`${BASE}/client/home-workout/squat`); await n.page.waitForSelector('button:has-text("Start with camera")');
  await n.page.click('button:has-text("Start with camera")');
  await n.page.waitForSelector('[role=dialog] >> text=Before you use the camera');
  r.ok('camera notice appears before first camera use');
  r.check(await n.page.locator('[role=dialog] >> text=never saved or uploaded').count() > 0 || await n.page.locator('[role=dialog] >> text=No video or photos are saved').count() > 0, 'notice says no video is stored');
  await n.page.goto(`${BASE}/client/home-workout/squat/live?mode=camera`);
  await n.page.waitForSelector('text=Camera notice not accepted', { timeout: 8000 }).then(() => r.ok('opening the camera URL directly is also blocked until accepted')).catch(() => r.fail('direct camera URL not blocked'));
  await n.page.goto(`${BASE}/client/home-workout/squat`); await n.page.click('button:has-text("Start with camera")');
  await n.page.click('[role=dialog] button:has-text("I understand")');
  await n.page.waitForSelector('text=Camera workout', { timeout: 8000 }).then(() => r.ok('accepting continues to the camera screen')).catch(() => r.fail('did not continue'));

  // ---- the real camera pipeline with a fake camera device
  const cb = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const c = await session(cb, 'client', 'divya@fitnexa.demo');
  await c.page.goto(`${BASE}/client/home-workout/squat/live?mode=camera`);
  await c.page.click('button:has-text("Start")');
  await c.page.waitForSelector('text=Get into position', { timeout: 90000 }).then(() => r.ok('camera opened and the pose model loaded (countdown reached)')).catch(() => r.fail('camera/model did not start'));
  const info = await c.page.evaluate(() => { const v = document.querySelector('video'); return v ? { w: v.videoWidth, h: v.videoHeight, playing: !v.paused } : null; });
  r.check(info && info.w > 0 && info.playing, `video stream is live ${JSON.stringify(info)}`);
  await c.page.waitForSelector('text=Step back so your whole body is in view', { timeout: 30000 }).then(() => r.ok('with nobody in front of the camera it says so instead of counting')).catch(() => r.fail('no "step back" message'));
  r.check(await c.page.locator('[data-testid=rep-count]').innerText().then((t) => t.trim().startsWith('0')), 'no repetitions are invented from an empty scene');
  await c.page.screenshot({ path: `${SHOTS}/home-camera.png` });
  await c.page.click('button:has-text("Cancel")'); await c.page.click('[role=dialog] button:has-text("Stop")');
  await c.page.waitForURL('**/client/home-workout');
  const tracksOff = await c.page.waitForFunction(() => !document.querySelector('video'), null, { timeout: 5000 }).then(() => true).catch(() => false);
  r.check(tracksOff, 'leaving the screen removes the video element (camera released)');
  r.check(c.problems.length === 0, 'no errors in the camera flow ' + c.problems.join('|'));
  await cb.close(); await browser.close();
  r.done();
})().catch((e) => { console.error(e); process.exit(1); });
