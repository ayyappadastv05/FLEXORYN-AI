// Signs in as each demo role through the real UI and checks the portal loads. Usage: node smoke.js [outDir]
const { chromium } = require('playwright');
const out = process.argv[2] || '/tmp/shots';
require('fs').mkdirSync(out, { recursive: true });
const USERS = { client: 'arjun@fitnexa.demo', trainer: 'ravi.trainer@fitnexa.demo', maintenance: 'suresh.tech@fitnexa.demo', admin: 'admin@fitnexa.demo' };
(async () => {
  const browser = await chromium.launch();
  const bad = [];
  const page0 = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await page0.goto('http://127.0.0.1:5173/'); await page0.waitForSelector('text=Train smart');
  await page0.screenshot({ path: `${out}/landing.png`, fullPage: true });
  for (const [role, email] of Object.entries(USERS)) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => bad.push(`${role} pageerror ${e.message}`));
    page.on('console', (m) => m.type() === 'error' && bad.push(`${role} console ${m.text()}`));
    page.on('response', (r) => r.status() >= 400 && r.url().includes('/api/') && bad.push(`${role} ${r.status()} ${r.url()}`));
    await page.goto(`http://127.0.0.1:5173/login?portal=${role}`);
    await page.click('[data-method=password]');
    await page.fill('input[type=email]', email); await page.fill('input[type=password]', 'FitNexa@Demo2026');
    await page.click('button[type=submit]');
    await page.waitForURL(`**/${role}`, { timeout: 10000 });
    await page.waitForTimeout(800);
    await page.screenshot({ path: `${out}/${role}.png` });
    console.log(role, 'ok', page.url());
    await ctx.close();
  }
  console.log(bad.length ? 'PROBLEMS:\n' + bad.join('\n') : 'no console/API errors');
  await browser.close();
})();
