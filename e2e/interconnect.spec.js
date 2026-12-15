// Photo pop-ups stay on screen on a short laptop display; photo -> trainer delivery; neon-lime charts; 6-9 exercises per day.
const path = require('path');
const { chromium, SHOTS, BASE, session, reporter } = require('./lib');

(async () => {
  const r = reporter('interconnect');
  const browser = await chromium.launch();
  const png = path.join(__dirname, 'fixtures', 'photo.png');

  // ---- client on a short 1366x700 screen
  const c = await session(browser, 'client', 'arjun@fitnexa.demo', { width: 1366, height: 700 });
  const p = c.page;
  await p.goto(`${BASE}/client/photos`); await p.waitForSelector('main :text("Who can see these")'); await p.waitForTimeout(600);
  const inView = async () => p.evaluate(() => { const d = document.querySelector('[role=dialog]'); const panel = d.children[1].getBoundingClientRect(); return { top: panel.top, bottom: panel.bottom, vh: innerHeight, parent: d.parentElement === document.body }; });

  await p.click('main button:has-text("Add photo") >> nth=0'); await p.waitForSelector('[role=dialog]'); await p.waitForTimeout(400);
  let m = await inView();
  r.check(m.parent && m.top >= 0 && m.bottom <= m.vh, `add-photo window sits fully on screen (top ${Math.round(m.top)}, bottom ${Math.round(m.bottom)} of ${m.vh})`);
  const before = await p.locator('figure img').count();
  await p.setInputFiles('[role=dialog] input[type=file]', png);
  await p.click('[role=dialog] button:has-text("Upload")');
  await p.waitForFunction((n) => document.querySelectorAll('figure img').length > n, before, { timeout: 10000 }).then(() => r.ok('photo uploaded and shown')).catch(() => r.fail('photo upload did not complete'));

  await p.click('figure button[aria-label^="Open"] >> nth=0'); await p.waitForSelector('[role=dialog] img'); await p.waitForTimeout(500);
  m = await inView();
  r.check(m.top >= 0 && m.bottom <= m.vh, `photo viewer sits fully on screen (top ${Math.round(m.top)}, bottom ${Math.round(m.bottom)} of ${m.vh})`);
  r.check(await p.evaluate(() => getComputedStyle(document.body).overflow) === 'hidden', 'page behind the window is locked while it is open');
  await p.screenshot({ path: `${SHOTS}/ic-photo-viewer.png` });
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  r.check(await p.evaluate(() => getComputedStyle(document.body).overflow) !== 'hidden', 'page scrolls again after closing');
  await p.mouse.wheel(0, 600); await p.waitForTimeout(200);
  r.check(await p.evaluate(() => window.scrollY) > 0, 'photo page scrolls');

  // share with trainer, then add another photo
  await p.evaluate(() => window.scrollTo(0, 0));
  const sw = p.locator('main [role=switch]').first();
  if ((await sw.getAttribute('aria-checked')) !== 'true') await sw.click();
  await p.waitForSelector('main [role=switch][aria-checked=true]', { timeout: 6000 }).then(() => r.ok('sharing switched on')).catch(() => r.fail('sharing toggle failed'));
  await p.waitForTimeout(800);
  await p.click('main button:has-text("Add photo") >> nth=0'); await p.setInputFiles('[role=dialog] input[type=file]', png); await p.click('[role=dialog] button:has-text("Upload")');
  await p.waitForTimeout(1500);

  // ---- client dashboard charts are lime
  await p.goto(`${BASE}/client`); await p.waitForSelector('.recharts-bar-rectangle path, .recharts-bar-rectangle', { timeout: 10000 });
  const fills = await p.evaluate(() => [...document.querySelectorAll('.recharts-bar-rectangle path')].map((e) => e.getAttribute('fill')).filter(Boolean));
  r.check(fills.length > 0 && fills.every((f) => f.toLowerCase() === '#c3f400' || f === 'rgb(195, 244, 0)'), `dashboard bars are neon lime (${[...new Set(fills)].join(',')})`);
  await p.screenshot({ path: `${SHOTS}/ic-client-dash.png`, fullPage: false });

  // ---- workouts: 6-9 exercises per day
  await p.goto(`${BASE}/client/workouts`); await p.waitForSelector('main :text("Log it")', { timeout: 10000 });
  const tabs = await p.locator('main button:has-text("Day ")').count();
  const counts = [];
  for (let i = 0; i < tabs; i++) { await p.locator('main button:has-text("Day ")').nth(i).click(); await p.waitForTimeout(150); counts.push(await p.locator('main button:has-text("Log it")').count()); }
  r.check(tabs > 0 && counts.every((n) => n >= 6 && n <= 9), `every training day has 6-9 exercises (${counts.join(', ')})`);
  await p.screenshot({ path: `${SHOTS}/ic-workouts.png`, fullPage: true });
  r.check(c.problems.length === 0, `client flows clean ${c.problems.join('|')}`);

  // ---- trainer receives it
  const t = await session(browser, 'trainer', 'ravi.trainer@fitnexa.demo', { width: 1366, height: 700 });
  const tp = t.page;
  await tp.click('header button[aria-label*="otification"]');
  await tp.waitForSelector('text=New progress photo from Arjun Nair', { timeout: 8000 }).then(() => r.ok('trainer is notified of the new photo')).catch(() => r.fail('trainer was not notified'));
  await tp.click('text=New progress photo from Arjun Nair >> nth=0');
  await tp.waitForURL(/\/trainer\/clients\/\d+/, { timeout: 8000 }).then(() => r.ok('notification opens the client page')).catch(() => r.fail('notification link did not open the client page'));
  await tp.waitForSelector('main :text("Shared by the client")', { timeout: 8000 }).then(() => r.ok('trainer sees the shared photos card')).catch(() => r.fail('trainer cannot see the photos card'));
  await tp.waitForSelector('figure img', { timeout: 8000 }).then(() => r.ok('trainer sees the photos')).catch(() => r.fail('no photo images for trainer'));
  await tp.locator('figure button[aria-label^="Open"]').first().click(); await tp.waitForSelector('[role=dialog] img');
  await tp.waitForTimeout(400);
  const tm = await tp.evaluate(() => { const d = document.querySelector('[role=dialog]'); const q = d.children[1].getBoundingClientRect(); return [q.top, q.bottom, innerHeight]; });
  r.check(tm[0] >= 0 && tm[1] <= tm[2], 'trainer photo viewer sits fully on screen');
  await tp.screenshot({ path: `${SHOTS}/ic-trainer-photo.png` });
  r.check(t.problems.length === 0, `trainer flow clean ${t.problems.join('|')}`);

  await browser.close();
  r.done();
})();
