// Dark / light theme: the toggle works and is remembered, there is no flash, "Auto" follows the system, and every page of every portal is readable in BOTH themes.
const { chromium, SHOTS, BASE, session, reporter } = require('./lib');

const PAGES = {
  client: ['/client', '/client/workouts', '/client/home-workout', '/client/home-workout/squat', '/client/home-workout/squat/live?mode=demo', '/client/progress', '/client/trainer', '/client/chat', '/client/sessions', '/client/membership', '/client/equipment', '/client/reports', '/client/notifications', '/client/assistant', '/client/profile'],
  trainer: ['/trainer', '/trainer/clients', '/trainer/plans', '/trainer/adaptations', '/trainer/exercises', '/trainer/sessions', '/trainer/messages', '/trainer/feedback', '/trainer/equipment', '/trainer/notifications', '/trainer/assistant', '/trainer/profile'],
  maintenance: ['/maintenance', '/maintenance/equipment', '/maintenance/faults', '/maintenance/tasks', '/maintenance/parts', '/maintenance/preventive', '/maintenance/risk', '/maintenance/downtime', '/maintenance/manuals', '/maintenance/history', '/maintenance/profile'],
  admin: ['/admin', '/admin/workflow', '/admin/approvals', '/admin/members', '/admin/staff', '/admin/memberships', '/admin/payments', '/admin/plans', '/admin/equipment', '/admin/faults', '/admin/reports', '/admin/broadcast', '/admin/audit', '/admin/settings', '/admin/profile'],
};
const EMAIL = { client: 'arjun@fitnexa.demo', trainer: 'ravi.trainer@fitnexa.demo', maintenance: 'suresh.tech@fitnexa.demo', admin: 'admin@fitnexa.demo' };

/** Runs inside the page: every visible piece of text whose contrast against its real background is too low. */
const SCAN = () => {
  const parse = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p[3] === undefined ? 1 : p[3] }; };
  const over = (top, bot) => ({ r: top.r * top.a + bot.r * (1 - top.a), g: top.g * top.a + bot.g * (1 - top.a), b: top.b * top.a + bot.b * (1 - top.a), a: 1 });
  const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const root = parse(getComputedStyle(document.body).backgroundColor); const page = root && root.a > 0 ? root : { r: 255, g: 255, b: 255, a: 1 };
  const bad = new Map();
  for (const el of document.querySelectorAll('body *')) {
    const own = [...el.childNodes].filter((n) => n.nodeType === 3 && n.textContent.trim()).map((n) => n.textContent.trim()).join(' ');
    if (!own) continue;
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0 || r.width < 2 || r.height < 2) continue;
    if (el.closest('.lime-frame, svg, video, canvas, [data-skip-contrast]')) continue;   // forced-dark hero art and drawn charts
    const layers = []; let n = el, unknown = false;
    while (n && n.nodeType === 1) { const s = getComputedStyle(n); if (s.backgroundImage !== 'none' && !/^linear-gradient|^radial-gradient/.test(s.backgroundImage)) { unknown = true; break; } const bg = parse(s.backgroundColor); if (bg && bg.a > 0) { layers.push(bg); if (bg.a >= 1) break; } n = n.parentElement; }
    if (unknown) continue;
    let base = layers.length && layers[layers.length - 1].a >= 1 ? layers.pop() : page;
    while (layers.length) base = over(layers.pop(), base);
    const fg = parse(cs.color); if (!fg) continue;
    const text = over({ ...fg, a: fg.a * 1 }, base);
    const cr = ratio(text, base);
    const big = parseFloat(cs.fontSize) >= 24 || (parseFloat(cs.fontSize) >= 18.6 && +cs.fontWeight >= 700);
    if (cr < (big ? 3 : 4.5)) { const k = `${el.tagName}.${(el.className && el.className.baseVal === undefined ? el.className : '').toString().split(/\s+/).slice(0, 6).join('.')}`; if (!bad.has(k)) bad.set(k, { k, cr: +cr.toFixed(2), text: own.slice(0, 30) }); }
  }
  return [...bad.values()];
};

(async () => {
  const r = reporter('theme');
  const browser = await chromium.launch();

  // ---------- public pages: default, toggle, remember, no flash
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, colorScheme: 'light' });   // a light-mode computer must still start dark (the brand default)
  const page = await ctx.newPage(); const errs = [];
  page.on('pageerror', (e) => errs.push(e.message));
  await page.goto(`${BASE}/`);
  const th = () => page.evaluate(() => document.documentElement.getAttribute('data-theme'));
  r.check((await th()) === 'dark', 'first visit starts in the dark brand theme, even on a light-mode computer');
  const bodyBg = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const darkBg = await bodyBg();
  await page.click('[data-testid=theme-toggle]'); await page.waitForTimeout(450);
  r.check((await th()) === 'light', 'one tap switches to light');
  await page.waitForTimeout(350); const lightBg = await bodyBg();
  r.check(darkBg !== lightBg && /24[01], 24[0-9], 23[0-9]/.test(lightBg), `page background really changes (${darkBg} to ${lightBg})`);
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOTS}/theme-landing-light.png` });
  await page.reload();
  r.check((await th()) === 'light', 'the choice is remembered after reload');
  // no flash: the attribute is already set when the document first parses
  const early = await ctx.newPage();
  await early.addInitScript(() => { document.addEventListener('readystatechange', () => { if (!window.__first) window.__first = document.documentElement.getAttribute('data-theme'); }); });
  await early.goto(`${BASE}/`);
  r.check((await early.evaluate(() => window.__first)) === 'light', 'light is applied before the first paint (no dark flash)');
  await page.goto(`${BASE}/`);
  await page.screenshot({ path: `${SHOTS}/theme-login-light.png` });
  r.check((await page.evaluate(SCAN)).length === 0, 'sign-in page is readable in light');
  await page.click('[data-testid=theme-toggle]'); await page.waitForTimeout(450);
  r.check((await th()) === 'dark', 'toggle switches back to dark on the sign-in page');
  r.check((await page.evaluate(SCAN)).length === 0, 'sign-in page is readable in dark');
  await page.goto(`${BASE}/register`); await page.waitForSelector('[data-testid=theme-toggle]'); r.ok('register page has the toggle');
  // landing page readability in both themes
  for (const t of ['dark', 'light']) { await page.evaluate((x) => localStorage.setItem('flexoryn.theme', x), t); await page.goto(`${BASE}/`); await page.waitForTimeout(500); const bad = await page.evaluate(SCAN); r.check(bad.length === 0, `landing page readable in ${t}${bad.length ? ': ' + JSON.stringify(bad.slice(0, 5)) : ''}`); }
  r.check(errs.length === 0, `no JavaScript errors on the public pages ${errs.join('|')}`);

  // ---------- Auto follows the system
  await page.evaluate(() => localStorage.setItem('flexoryn.theme', 'auto'));
  await page.emulateMedia({ colorScheme: 'light' }); await page.goto(`${BASE}/`);
  r.check((await th()) === 'light', 'Auto follows a light system');
  await page.emulateMedia({ colorScheme: 'dark' }); await page.waitForTimeout(300);
  r.check((await th()) === 'dark', 'Auto follows the system live when it changes to dark');
  await ctx.close();

  // ---------- every portal, every page, both themes
  for (const role of Object.keys(PAGES)) {
    const s = await session(browser, role, EMAIL[role]);
    // profile page picker
    await s.page.goto(`${BASE}/${role}/profile`); await s.page.waitForSelector('[data-testid=theme-light]');
    await s.page.click('[data-testid=theme-light]'); await s.page.waitForTimeout(450);
    r.check((await s.page.evaluate(() => document.documentElement.getAttribute('data-theme'))) === 'light', `${role}: Appearance card switches to light`);
    r.check((await s.page.getAttribute('[data-testid=theme-light]', 'aria-checked')) === 'true', `${role}: the chosen option is marked`);
    for (const theme of ['light', 'dark']) {
      await s.page.evaluate((t) => { localStorage.setItem('flexoryn.theme', t); }, theme);
      s.problems.length = 0; const offenders = [];
      for (const path of PAGES[role]) {
        await s.page.goto(`${BASE}${path}`); await s.page.waitForSelector('main h1, main h2, main p', { timeout: 8000 }).catch(() => {});
        await s.page.waitForTimeout(450);
        const bad = await s.page.evaluate(SCAN);
        if (bad.length) offenders.push(`${path}: ${bad.slice(0, 4).map((b) => `${b.k} "${b.text}" ${b.cr}`).join(' ; ')}`);
        if (path === PAGES[role][0] || path.endsWith('/progress') || path.endsWith('/risk') || path.endsWith('/downtime')) await s.page.screenshot({ path: `${SHOTS}/theme-${role}-${path.split('/').pop() || 'home'}-${theme}.png` });
      }
      r.check(offenders.length === 0, `${role} readable in ${theme} on ${PAGES[role].length} pages${offenders.length ? '\n      ' + offenders.join('\n      ') : ''}`);
      r.check(s.problems.filter((p) => !/Failed to load resource|403 GET/.test(p)).length === 0, `${role} ${theme}: no JS errors / failed calls ${s.problems.join('|')}`);
    }
    await s.ctx.close();
  }
  await browser.close(); r.done();
})().catch((e) => { console.error(e); process.exit(1); });
