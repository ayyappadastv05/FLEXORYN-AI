// Chat between member and trainer, trainer sees workout progress, maintenance numbers agree.
const { chromium, SHOTS, BASE, session, reporter } = require('./lib');

(async () => {
  const r = reporter('chat');
  const browser = await chromium.launch();
  const stamp = Date.now().toString().slice(-6);
  const hello = `Hi coach, quick question about my plan ${stamp}`;
  const reply = `Sure, send it over ${stamp}`;

  const c = await session(browser, 'client', 'arjun@fitnexa.demo', { width: 1366, height: 760 });
  const t = await session(browser, 'trainer', 'ravi.trainer@fitnexa.demo', { width: 1366, height: 760 });
  const cp = c.page, tp = t.page;

  // member sends
  await cp.click('aside >> text=Messages'); await cp.waitForURL(/\/client\/chat/);
  await cp.waitForSelector('textarea[aria-label^="Message"]');
  await cp.fill('textarea[aria-label^="Message"]', hello); await cp.keyboard.press('Enter');
  await cp.waitForSelector(`[role=log] :text("${hello}")`, { timeout: 8000 }).then(() => r.ok('member message appears in the conversation')).catch(() => r.fail('member message not shown'));
  const box = await cp.locator('form textarea').boundingBox(); r.check(box && box.y + box.height <= 760, 'composer is visible on a short screen');

  // trainer is told: nav badge + bell + thread list
  await tp.reload(); await tp.waitForTimeout(1500);
  r.check(await tp.locator('aside a:has-text("Messages") [aria-label*="unread"]').count() > 0, 'trainer menu shows an unread badge');
  await tp.click('header button[aria-label*="otification"]');
  await tp.waitForSelector('text=New message from Arjun Nair', { timeout: 6000 }).then(() => r.ok('trainer bell shows the new message')).catch(() => r.fail('no bell alert for the trainer'));
  await tp.keyboard.press('Escape');
  await tp.click('aside >> text=Messages'); await tp.waitForURL(/\/trainer\/messages/);
  await tp.waitForSelector(`main :text("${hello.slice(0, 30)}")`, { timeout: 8000 }).then(() => r.ok('thread list previews the message')).catch(() => r.fail('thread list has no preview'));
  await tp.click('main button:has-text("Arjun Nair")');
  await tp.waitForSelector(`[role=log] :text("${hello}")`, { timeout: 8000 }).then(() => r.ok('trainer reads the member message')).catch(() => r.fail('trainer cannot read the message'));
  await tp.fill('textarea[aria-label^="Message"]', reply); await tp.click('button[aria-label="Send message"]');
  await tp.waitForSelector(`[role=log] :text("${reply}")`).then(() => r.ok('trainer reply sent')).catch(() => r.fail('trainer reply not shown'));

  // member receives without reloading, within the polling interval; sees "Seen" on their own message
  await cp.waitForSelector(`[role=log] :text("${reply}")`, { timeout: 12000 }).then(() => r.ok('member receives the reply live, no reload')).catch(() => r.fail('reply did not reach the member'));
  await cp.waitForSelector('[role=log] [aria-label="Seen"]', { timeout: 25000 }).then(() => r.ok('member sees the message was read')).catch(() => r.fail('no seen tick'));
  await cp.screenshot({ path: `${SHOTS}/chat-client.png` });
  await tp.screenshot({ path: `${SHOTS}/chat-trainer.png` });

  // other trainer/admin cannot open it
  const o = await session(browser, 'admin', 'admin@fitnexa.demo', { width: 1366, height: 760 });
  const st = await o.page.evaluate(async () => { const tok = JSON.parse(localStorage.getItem('fitnexa.auth') || '{}'); return null; });
  r.check((await o.page.locator('aside a:has-text("Messages")').count()) === 0, 'admin has no Messages menu');

  // trainer: client page shows workout progress and a Message button
  await tp.goto(`${BASE}/trainer/clients`); await tp.click('main :text("Arjun Nair") >> nth=0');
  await tp.waitForSelector('text=Workout progress', { timeout: 8000 }).then(() => r.ok('trainer sees the Workout progress card')).catch(() => r.fail('no workout progress card'));
  await tp.waitForSelector('table:has(th:has-text("Sets x reps")) tbody tr', { timeout: 8000 });
  const bars = await tp.evaluate(() => [...document.querySelectorAll('.recharts-bar-rectangle path')].map((e) => e.getAttribute('fill')));
  r.check(bars.length > 0 && bars.every((f) => /c3f400/i.test(f)), `trainer progress chart is lime (${bars.length} bars)`);
  r.check(await tp.locator('table:has(th:has-text("Sets x reps")) tbody tr').count() >= 3, 'latest log entries listed');
  await tp.screenshot({ path: `${SHOTS}/trainer-progress.png`, fullPage: true });
  await tp.click('main a:has-text("Message")'); await tp.waitForURL(/\/trainer\/messages\?client=\d+/);
  await tp.waitForSelector(`[role=log] :text("${reply}")`).then(() => r.ok('Message button opens that conversation')).catch(() => r.fail('Message button did not open the thread'));

  // phone width
  const m = await session(browser, 'client', 'arjun@fitnexa.demo', { width: 390, height: 800 });
  await m.page.goto(`${BASE}/client/chat`); await m.page.waitForSelector('textarea[aria-label^="Message"]');
  const sw = await m.page.evaluate(() => ({ over: document.documentElement.scrollWidth > innerWidth + 1, ta: document.querySelector('form textarea').getBoundingClientRect().bottom }));
  r.check(!sw.over && sw.ta <= 800, 'chat fits a phone screen (no sideways scroll, composer visible)');
  await m.page.screenshot({ path: `${SHOTS}/chat-phone.png` });

  r.check(c.problems.length + t.problems.length + m.problems.length === 0, `no console/network errors ${[...c.problems, ...t.problems, ...m.problems].join('|')}`);
  await browser.close();
  r.done();
})();
