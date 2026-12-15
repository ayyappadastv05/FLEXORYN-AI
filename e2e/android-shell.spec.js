// The Android app is the same web app inside a WebView. Simulate that environment (Capacitor's Android bridge present, API on another address)
// to check the first-run "server address" flow, sign-in against the API cross-origin, and that the website itself is unaffected.
const { chromium, SHOTS, BASE: WEB, reporter } = require('./lib');
const BASE = WEB.replace('127.0.0.1', 'localhost');   // an origin the API allows, like the app's own https://localhost

(async () => {
  const r = reporter('android-shell');
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 390, height: 800 }, isMobile: true, hasTouch: true });
  await ctx.addInitScript(() => { window.androidBridge = { postMessage() {} }; });   // what Capacitor's Android WebView provides
  const p = await ctx.newPage();
  const problems = []; p.on('pageerror', (e) => problems.push(String(e)));
  await p.goto(`${BASE}/`); await p.waitForTimeout(1200);
  r.check(/\/login/.test(p.url()), 'the app opens on the sign-in screen (no marketing landing page)');
  await p.waitForSelector('text=Connect to your server');
  r.ok('first run asks for the server address');
  await p.screenshot({ path: `${SHOTS}/android-first-run.png` });

  await p.fill('input[aria-label="Server address"]', 'not a url'); await p.click('button:has-text("Save and connect")');
  await p.waitForSelector('[role=alert]:has-text("Start with http")').then(() => r.ok('a malformed address is rejected with a clear message')).catch(() => r.fail('no validation message'));
  await p.fill('input[aria-label="Server address"]', 'http://127.0.0.1:9'); await p.click('button:has-text("Save and connect")');
  await p.waitForSelector('[role=alert]:has-text("Could not reach")', { timeout: 15000 }).then(() => r.ok('an unreachable server is reported and NOT saved')).catch(() => r.fail('unreachable server not reported'));
  r.check(await p.evaluate(() => localStorage.getItem('flexoryn.apiBase')) === null, 'nothing saved after a failed check');

  await p.fill('input[aria-label="Server address"]', 'http://127.0.0.1:8000/'); await p.click('button:has-text("Save and connect")');
  await p.waitForSelector('text=Server:', { timeout: 15000 }).then(() => r.ok('a reachable server is accepted (CORS allows the app origin)')).catch(() => r.fail('server not accepted'));
  r.check(await p.evaluate(() => localStorage.getItem('flexoryn.apiBase')) === 'http://127.0.0.1:8000', 'address saved without the trailing slash');

  await p.click('[data-method=password]'); await p.fill('input[type=email]', 'arjun@fitnexa.demo'); await p.fill('input[type=password]', 'FitNexa@Demo2026'); await p.click('button[type=submit]');
  await p.waitForURL(/\/client/, { timeout: 15000 }).then(() => r.ok('signed in through the remote API')).catch(() => r.fail('sign-in failed'));
  await p.waitForSelector('text=Plan adherence', { timeout: 15000 }).then(() => r.ok('dashboard data loads from the remote API')).catch(() => r.fail('dashboard did not load'));
  await p.goto(`${BASE}/client/chat`); await p.waitForSelector('textarea[aria-label^="Message"]', { timeout: 12000 }).then(() => r.ok('chat works inside the app shell')).catch(() => r.fail('chat did not load'));
  r.check(await p.locator('text=Install').count() === 0, 'no "install this app" banner inside the app');
  r.check(!(await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)), 'no sideways scroll at phone width');
  await p.screenshot({ path: `${SHOTS}/android-chat.png` });
  r.check(problems.length === 0, `no page errors ${problems.join('|')}`);

  // the normal website is unchanged
  const web = await browser.newContext({ viewport: { width: 1280, height: 800 } }); const w = await web.newPage();
  await w.goto(`${BASE}/`); await w.waitForTimeout(800);
  r.check(!/\/login/.test(w.url()) && (await w.locator('text=Server address').count()) === 0, 'the website still opens on the landing page with no server box');
  await browser.close();
  r.done();
})();
