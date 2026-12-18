// Flexoryn Home body-part library: the tabs, the guide for an "opening" exercise, red/green lines with degree numbers, a timed hold, a saved
// workout with the "what to improve" section, and the equipment filter. Uses the simulated figure (no camera).
const { chromium, BASE, SHOTS, session, reporter } = require('./lib');

(async () => {
  const r = reporter('home_parts');
  const browser = await chromium.launch();
  const s = await session(browser, 'client', 'arjun@fitnexa.demo');
  const p = s.page;
  await p.goto(`${BASE}/client/home-workout`);
  await p.waitForSelector('text=Choose an exercise');

  // ---- the compact library has exactly 12 purpose-specific exercises
  const counts = { legs: 2, glutes: 1, chest: 1, back: 2, shoulders: 2, arms: 2, core: 2 };
  let total = 0;
  for (const [k, expected] of Object.entries(counts)) {
    await p.click(`[data-testid=part-${k}]`);
    const n = await p.locator('[data-testid=exercise-list] a').count();
    total += n;
    r.check(n === expected, `${k}: expected ${expected}, saw ${n}`);
  }
  r.check(total === 12, `12 distinct exercises in all (${total})`);
  await p.click('[data-testid=part-legs]');
  await p.screenshot({ path: `${SHOTS}/home-parts.png`, fullPage: true });
  await p.click('text=No equipment only');
  const bw = await p.locator('[data-testid=exercise-list] a').count();
  r.check(bw > 0 && bw < 11, `equipment filter narrows the list (${bw})`);
  await p.click('text=No equipment only');

  // ---- guide for an exercise where the joint opens up, with its red-line rules
  await p.click('[data-testid=part-shoulders]');
  await p.click('a:has-text("Lateral Raise")');
  await p.waitForSelector('text=What the camera checks');
  r.check(await p.locator('text=/opens above 80/').count() > 0, 'the counting rule says the angle opens above 80 degrees');
  r.check(await p.locator('text=/line turns red/').count() >= 2, 'each form check says when its line turns red');
  r.check(await p.locator('text=Dumbbells').count() > 0, 'equipment is shown');

  // ---- red and green lines and degree numbers, drawn by the real drawing code
  const px = await p.evaluate(async () => {
    const { drawSkeleton, readouts } = await import('/src/lib/pose/draw.js');
    const { synthLandmarks } = await import('/src/lib/pose/demo.js');
    const { makeCounter } = await import('/src/lib/pose/engine.js');
    const cfgSquat = { show: ['knee', 'lean'] };
    const c = document.createElement('canvas'); c.width = 640; c.height = 480;
    const lm = synthLandmarks('knee', 100);
    const count = (want) => { const d = c.getContext('2d').getImageData(0, 0, 640, 480).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (want(d[i], d[i + 1], d[i + 2]) && d[i + 3] > 200) n++; return n; };
    const red = (r, g, b) => r > 200 && g < 100 && b < 100, green = (r, g, b) => g > 150 && r < 100 && b < 140;
    drawSkeleton(c, lm, { bad: new Set(), show: readouts(cfgSquat, lm) });
    const ok = { red: count(red), green: count(green) };
    drawSkeleton(c, lm, { bad: new Set(['lean']), show: readouts(cfgSquat, lm, new Set(['lean'])) });
    const bad = { red: count(red), green: count(green) };
    const squatCounter = makeCounter({ joint: 'knee', combine: 'mean', direction: 'down', top: 160, count_below: 120, good_below: 105, min_rep_ms: 1200,
      checks: [{ id: 'lean_gt', metric: 'lean', op: 'gt', limit: 55 }] });
    squatCounter.update(0, synthLandmarks('knee', 170, { lean: 75 }));
    const idleRed = [...squatCounter.badMetrics()];
    const holdCounter = makeCounter({ mode: 'hold', hold: { metric: 'body_line', min: 165, max: 180 }, hold_ms: 20000,
      checks: [{ id: 'body_line_lt', metric: 'body_line', op: 'lt', limit: 165 }] });
    holdCounter.update(0, synthLandmarks('elbow', 100, { lineDev: 40 }));
    const holdRed = [...holdCounter.badMetrics()];
    return { ok, bad, idleRed, holdRed, values: readouts(cfgSquat, lm).map((x) => Math.round(x.value)) };
  });
  r.check(px.ok.red === 0 && px.ok.green > 500, `good form is drawn green only (red ${px.ok.red}, green ${px.ok.green})`);
  r.check(px.bad.red > 300 && px.bad.green > 100, `a broken rule turns its lines red while the rest stay green (red ${px.bad.red}, green ${px.bad.green})`);
  r.check(px.idleRed.includes('lean'), 'a faulty starting position turns red before the first rep');
  r.check(px.holdRed.includes('body_line'), 'a faulty plank position stays red before a valid hold starts');
  r.check(px.values[0] === 100 && px.values[1] === 10, `the degree numbers match the figure (knee ${px.values[0]}, lean ${px.values[1]})`);

  // ---- a complete simulated workout of a standing arm exercise, saved, with the improve section
  s.problems.length = 0;
  await p.goto(`${BASE}/client/home-workout/bicep-curl/live?mode=demo`);
  await p.click('button:has-text("Start")');
  await p.waitForSelector('[data-testid=angle-chips] li:nth-child(2)', { timeout: 15000 });
  r.check(await p.locator('[data-testid=angle-chips] li').count() >= 2, 'degree numbers are listed beside the camera (elbow, shoulder, torso)');
  await p.waitForSelector('text=Workout summary', { timeout: 70000 });
  r.check(await p.locator('[data-testid=improve]').count() === 1 && await p.locator('text=What to improve next time').count() > 0, 'summary has the "what to improve" section');
  r.check(await p.locator('text=Next goal').count() > 0, 'summary suggests a next goal');
  await p.screenshot({ path: `${SHOTS}/home-improve.png`, fullPage: true });
  await p.click('button:has-text("Save workout")');
  await p.waitForURL('**/client/home-workout', { timeout: 10000 });
  await p.waitForSelector('tbody tr');
  // the list first shows the cached rows, then refreshes: wait for the new row instead of reading it once
  await p.waitForSelector('tbody tr:first-child >> text=Bicep Curl', { timeout: 10000 }).then(() => r.ok('the new workout is in the history')).catch(() => r.fail('the new workout is in the history'));
  await p.click('tbody tr >> nth=0');
  await p.waitForSelector('[role=dialog] >> text=What to improve next time');
  r.ok('a saved workout shows the improve section again');
  await p.keyboard.press('Escape');

  // ---- a timed hold
  await p.goto(`${BASE}/client/home-workout/plank/live?mode=demo`);
  await p.selectOption('#tgt', '1');
  await p.click('button:has-text("Start")');
  await p.waitForSelector('[data-testid=hold-time]');
  await p.waitForSelector('text=Workout summary', { timeout: 40000 });
  r.check(await p.locator('text=Holds').count() > 0, 'a hold is counted as a hold');
  r.check(await p.locator('tbody tr').count() === 1, 'one hold in the table');
  await p.click('button:has-text("Discard")');
  await p.click('[role=dialog] button:has-text("Discard")').catch(() => {});

  r.check(s.problems.length === 0, `no console or API errors (${s.problems.slice(0, 2).join(' | ')})`);
  await browser.close();
  r.done();
})();
