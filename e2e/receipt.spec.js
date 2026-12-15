// Pay for a plan as a member, then see the one-page receipt: on screen, as a PDF download, and emailed to the member's own address.
// Needs the backend to send mail somewhere we can read: start e2e/fake_inbox.py on port 2525 and run the API with EMAIL_HOST=127.0.0.1 EMAIL_PORT=2525 (see otp_inbox.spec.js).
const fs = require('fs');
const { chromium, BASE, SHOTS, session, reporter } = require('./lib.js');
const INBOX = process.env.INBOX || '/tmp/inbox.jsonl';

(async () => {
  const r = reporter('receipt');
  const browser = await chromium.launch();
  const lines = () => (fs.existsSync(INBOX) ? fs.readFileSync(INBOX, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);
  const before = lines().length;
  const { page: p, ctx } = await session(browser, 'client', 'divya@fitnexa.demo');
  await p.goto(`${BASE}/client/membership`);
  await p.waitForSelector('button:has-text("Renew with this plan"), button:has-text("Choose plan")');
  await p.locator('button:has-text("Renew with this plan"), button:has-text("Choose plan")').first().click();
  await p.click('[role=dialog] button:has-text("Pay")');
  await p.waitForSelector('text=on its way to your email', { timeout: 12000 }).then(() => r.ok('payment confirmed and the page says the receipt is on its way')).catch(() => r.fail('no confirmation'));
  await p.waitForTimeout(1500);
  const mails = lines().slice(before);
  const m = mails.find((x) => /receipt/i.test(x.subject || ''));
  r.check(Boolean(m), 'a receipt email reached the mailbox');
  if (m) {
    r.check(m.to === 'divya@fitnexa.demo', 'it was addressed to the member\'s own email');
    r.check((m.attachments || []).some(([n, t, size]) => /^Receipt-FNX-.*\.pdf$/.test(n) && t === 'application/pdf' && size > 1500), 'the PDF receipt is attached');
  }
  // receipt on screen
  await p.locator('table tbody button:has-text("FNX-")').first().click();
  await p.waitForSelector('[data-testid=receipt-paper]', { timeout: 6000 }).then(() => r.ok('one-page receipt opens')).catch(() => r.fail('receipt did not open'));
  const text = await p.textContent('[data-testid=receipt-paper]');
  r.check(/Total paid/i.test(text) && /FNX-/.test(text) && /Billed to/i.test(text), 'receipt shows number, payer and total');
  await p.screenshot({ path: `${SHOTS}/receipt.png` });
  const [dl] = await Promise.all([p.waitForEvent('download', { timeout: 8000 }), p.click('button:has-text("Download PDF")')]).catch(() => [null]);
  r.check(Boolean(dl) && /Receipt-FNX-.*\.pdf/.test(dl.suggestedFilename()), 'Download PDF saves the receipt file');
  const n = lines().length;
  await p.click('button:has-text("Email me a copy")');
  await p.waitForSelector('text=Receipt sent to your email', { timeout: 8000 }).then(() => r.ok('"Email me a copy" confirms')).catch(() => r.fail('no resend confirmation'));
  await p.waitForTimeout(1200);
  r.check(lines().length > n, 'a second copy reached the mailbox');
  await ctx.close(); await browser.close();
  r.done();
})();
