// Shared helpers for the browser specs. Run with: NODE_PATH=$(npm root -g) node e2e/<name>.spec.js
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.env.WEB || 'http://127.0.0.1:5173';
const SHOTS = process.env.SHOTS || '/tmp/claude-0/-home-claude/3172e75f-ab86-543e-9b9c-933f0902a765/scratchpad/shots';
fs.mkdirSync(SHOTS, { recursive: true });
const PASSWORD = 'FitNexa@Demo2026';

async function session(browser, role, email, { width = 1280, height = 800 } = {}) {
  const ctx = await browser.newContext({ viewport: { width, height } });
  const page = await ctx.newPage();
  const problems = [];
  page.on('pageerror', (e) => problems.push(`pageerror: ${e.message}`));
  page.on('console', (m) => { if (m.type() === 'error' && !/ERR_TUNNEL|Failed to load resource: net::/.test(m.text())) problems.push(`console: ${m.text()}`); });
  page.on('response', (r) => { if (r.status() >= 400 && r.url().includes('/api/')) problems.push(`${r.status()} ${r.request().method()} ${r.url().replace(/^https?:\/\/[^/]+/, '')}`); });
  await page.goto(`${BASE}/login?portal=${role}`);
  await page.click('[data-method=password]');
  await page.fill('input[type=email]', email); await page.fill('input[type=password]', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForURL(`**/${role}`, { timeout: 15000 });
  return { ctx, page, problems };
}
function reporter(name) {
  const fails = [];
  return {
    ok: (msg) => console.log(`  ok   ${msg}`),
    fail: (msg) => { fails.push(msg); console.log(`  FAIL ${msg}`); },
    check(cond, msg) { cond ? this.ok(msg) : this.fail(msg); },
    done() { console.log(fails.length ? `\n${name}: ${fails.length} FAILED` : `\n${name}: all passed`); process.exit(fails.length ? 1 : 0); },
  };
}
/** Visit a route and assert the page rendered content with no JS errors or failed API calls. */
async function visit(s, r, path, expectText) {
  s.problems.length = 0;
  await s.page.goto(`${BASE}${path}`);
  try { await s.page.waitForSelector(`main :text("${expectText}")`, { timeout: 8000 }); r.ok(`${path} shows "${expectText}"`); } catch { r.fail(`${path} did not show "${expectText}"`); }
  await s.page.waitForTimeout(400);
  r.check(s.problems.length === 0, `${path} has no errors${s.problems.length ? ': ' + s.problems.join(' | ') : ''}`);
}
module.exports = { chromium, BASE, SHOTS, session, reporter, visit };
