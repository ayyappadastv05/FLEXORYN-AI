// QR scanning with a REAL (fake-device) camera, and the 5-digit backup number under the QR when scanning does not work.
// The camera is Chromium's fake video device fed with the printed sample label qr_samples/BB-01.png, so the real scanner code reads a real image.
// Needs the demo data (seed_demo): the sample labels hold the demo machines' fixed QR tokens. Needs ffmpeg for the camera part (skipped without it).
const { chromium, SHOTS, BASE, session, reporter } = require('./lib');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

(async () => {
  const r = reporter('qr_code');
  const api = async (p, token) => (await fetch(`${BASE.replace(':5173', ':8000')}${p}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })).json();
  const API = BASE.replace(':5173', ':8000');

  // ---- what the printed sample says, read from the API of the seeded database
  const BB = await api('/api/scan-code/' + '00000'.replace(/0/g, '1') + '/').catch(() => ({}));   // a number nobody has: must be a clean 404 message, not a crash
  r.check(/5 digits/.test(JSON.stringify(BB)), 'a number that does not exist gives a clear message from the API');

  // staff session, to learn the real number of BB-01 and test the staff side
  const browserFor = (args = []) => chromium.launch({ args });
  const plain = await browserFor();
  const staff = await session(plain, 'maintenance', 'suresh.tech@fitnexa.demo');
  const sp = staff.page;
  await sp.goto(`${BASE}/maintenance/equipment`); await sp.waitForSelector('main table tbody tr');
  r.check(await sp.locator('th:has-text("Backup no.")').count() === 1, 'staff machine list has a Backup no. column');
  await sp.fill('main input[type=search], main input[placeholder^="Search"]', 'BB-01'); await sp.waitForTimeout(900);
  const rowText = await sp.locator('main table tbody tr').first().innerText();
  const num = (rowText.match(/\b(\d{2}) (\d{3})\b/) || []).slice(1).join('');
  r.check(/^\d{5}$/.test(num), `BB-01 shows its 5-digit number in the list (${num})`);

  // search by the number finds that one machine
  await sp.fill('main input[type=search], main input[placeholder^="Search"]', num); await sp.waitForTimeout(900);
  const rows = await sp.locator('main table tbody tr').count();
  r.check(rows === 1 && /BB-01/.test(await sp.locator('main table tbody tr').first().innerText()), 'searching the number finds exactly that machine');

  // machine page shows the number under the QR + the sticker download
  await sp.click('main table tbody tr >> nth=0'); await sp.waitForURL(/equipment\/\d+/);
  await sp.waitForSelector('[data-testid=backup-code]', { timeout: 8000 });
  const shown = (await sp.locator('[data-testid=backup-code] p').nth(1).innerText()).replace(/\s/g, '');
  r.check(shown === num, 'machine page prints the same number under the QR');
  await sp.waitForSelector('a:has-text("Download sticker PNG")', { timeout: 8000 }).then(() => r.ok('sticker download offers the QR with the number')).catch(() => r.fail('sticker download offers the QR with the number'));
  await sp.screenshot({ path: `${SHOTS}/qr-staff-machine.png` });

  // staff "scan or enter number" button on the equipment list -> technician view
  await sp.goto(`${BASE}/maintenance/equipment`); await sp.click('[data-testid=find-machine]');
  await sp.click('button:has-text("Enter code instead")'); await sp.fill('[data-testid=manual-code]', `${num.slice(0, 2)} ${num.slice(2)}`);
  await sp.click('[role=dialog] button:has-text("Go")'); await sp.waitForURL(`**/machine/${num}`, { timeout: 8000 });
  await sp.waitForSelector('text=Technician view', { timeout: 8000 }).then(() => r.ok('staff open the technician view by typing the number (with a space)')).catch(() => r.fail('staff view by number'));
  r.check(await sp.locator('text=Backup number').count() > 0, 'technician view lists the backup number');
  r.check(staff.problems.length === 0, `staff side has no errors${staff.problems.length ? ': ' + staff.problems.join(' | ') : ''}`);
  await staff.ctx.close();

  // ---- REAL camera scan: Chromium fake camera showing the printed label
  let ffmpegOk = true;
  const y4m = path.join(os.tmpdir(), 'flexoryn_cam_BB01.y4m');
  try { execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-loop', '1', '-i', path.join(__dirname, '..', 'qr_samples', 'BB-01.png'), '-vf', 'scale=-2:480,pad=640:480:(ow-iw)/2:0:white,format=yuv420p', '-t', '2', '-r', '30', y4m]); } catch { ffmpegOk = false; }
  if (ffmpegOk) {
    const camBrowser = await browserFor(['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', `--use-file-for-fake-video-capture=${y4m}`]);
    const m = await session(camBrowser, 'client', 'arjun@fitnexa.demo');
    await m.ctx.grantPermissions(['camera'], { origin: BASE });
    const p = m.page;
    await p.goto(`${BASE}/client/equipment`); await p.waitForSelector('button:has-text("Scan machine QR")');
    await p.click('button:has-text("Scan machine QR")'); await p.click('[role=dialog] button:has-text("Scan the QR sticker")');
    await p.waitForURL(/\/scan\/[0-9a-f]{32}$/, { timeout: 20000 }).then(() => r.ok('the camera read the printed QR label and opened the machine')).catch(() => r.fail('camera did not read the printed QR label'));
    await p.waitForSelector('h1:has-text("Barbell and Plates")', { timeout: 8000 }).then(() => r.ok('scan page shows the right machine (Barbell and Plates)')).catch(() => r.fail('wrong machine after scan'));
    await p.screenshot({ path: `${SHOTS}/qr-camera-scan.png` });
    r.check(m.problems.length === 0, `camera scan flow has no errors${m.problems.length ? ': ' + m.problems.join(' | ') : ''}`);
    await m.ctx.close(); await camBrowser.close();
  } else r.ok('ffmpeg not installed: real-camera part skipped');

  // ---- camera shows something that is NOT a QR: after 10 s the page offers the number instead
  const blankBrowser = await browserFor(['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream']);
  const b = await session(blankBrowser, 'client', 'arjun@fitnexa.demo');
  await b.ctx.grantPermissions(['camera'], { origin: BASE });
  await b.page.goto(`${BASE}/client/equipment`); await b.page.click('button:has-text("Scan machine QR")'); await b.page.click('[role=dialog] button:has-text("Scan the QR sticker")');
  await b.page.waitForSelector('text=Not scanning? Type the 5-digit number', { timeout: 20000 }).then(() => r.ok('when nothing scans for 10 seconds the page says to type the 5-digit number')).catch(() => r.fail('no hint after a failed scan'));
  r.check(await b.page.locator('[data-testid=manual-code]').isVisible(), 'the number box is opened automatically');
  await b.page.screenshot({ path: `${SHOTS}/qr-not-scanning.png` });
  await b.ctx.close(); await blankBrowser.close();

  // ---- member without any camera: type the number, see the machine, report a problem
  const m2 = await session(plain, 'client', 'arjun@fitnexa.demo');
  const q = m2.page;
  await q.goto(`${BASE}/client/equipment`); await q.click('button:has-text("Scan machine QR")'); await q.click('[role=dialog] button:has-text("Enter code instead")');
  await q.fill('[data-testid=manual-code]', '1234'); await q.click('[role=dialog] button:has-text("Go")');
  await q.waitForSelector('text=not a machine QR code or a 5-digit', { timeout: 5000 }).then(() => r.ok('four digits are refused with a clear message')).catch(() => r.fail('four digits not refused'));
  await q.fill('[data-testid=manual-code]', '10000'); await q.click('[role=dialog] button:has-text("Go")');
  await q.waitForURL('**/machine/10000'); m2.problems.length = 0;
  await q.waitForSelector('text=No machine has this number', { timeout: 8000 }).then(() => r.ok('a number nobody has says so, in plain words')).catch(() => r.fail('unknown number message missing'));
  await q.goto(`${BASE}/client/equipment`); await q.click('button:has-text("Scan machine QR")'); await q.click('[role=dialog] button:has-text("Enter code instead")');
  await q.fill('[data-testid=manual-code]', `${num.slice(0, 2)}-${num.slice(2)}`); await q.click('[role=dialog] button:has-text("Go")');
  await q.waitForURL(`**/machine/${num}`);
  await q.waitForSelector('h1:has-text("Barbell and Plates")', { timeout: 8000 }).then(() => r.ok('typing the number opens the same machine page as the QR')).catch(() => r.fail('machine page by number'));
  r.check(await q.locator('[data-testid=opened-by-number]').count() === 1, 'the page says it was opened with the number');
  r.check(await q.locator('text=Technician view').count() === 0, 'a member sees no staff details when using the number');
  await q.screenshot({ path: `${SHOTS}/qr-by-number.png` });

  await q.click('button:has-text("Report a problem with this machine")');
  await q.fill('[role=dialog] textarea', 'The bar sleeve is loose and wobbles when loaded. Found it using the backup number.');
  await q.click('[role=dialog] button:has-text("Send report")');
  await q.waitForSelector('text=the maintenance team has been told', { timeout: 8000 }).then(() => r.ok('complaint sent using only the number')).catch(async () => { r.fail('complaint by number failed: ' + (await q.locator('[role=dialog]').innerText().catch(() => 'no dialog')).replace(/\s+/g, ' ').slice(0, 300)); await q.screenshot({ path: `${SHOTS}/qr-complaint-fail.png` }); });
  await q.goto(`${BASE}/client/reports`); await q.waitForSelector('main :text("Barbell and Plates")', { timeout: 8000 }).then(() => r.ok('the report is in My reports against Barbell and Plates')).catch(() => r.fail('report not listed'));
  await q.goto(`${BASE}/machine/${num}`); await q.waitForSelector('text=You already reported this machine', { timeout: 8000 }).then(() => r.ok('the page now shows the member their open report')).catch(() => r.fail('open report not shown'));
  r.check(m2.problems.filter((x) => !/scan-code\/10000|status of 404/.test(x)).length === 0, `member number flow has no unexpected errors: ${m2.problems.join(' | ')}`);

  // the same complaint reaches the maintenance team as one reported at the machine
  const t = await session(plain, 'maintenance', 'suresh.tech@fitnexa.demo');
  await t.page.goto(`${BASE}/maintenance/faults`); await t.page.waitForSelector('main table tbody tr, main :text("Nothing in this queue")');
  await t.page.goto(`${BASE}/maintenance/equipment`); await t.page.fill('main input[placeholder^="Search"]', 'BB-01'); await t.page.waitForTimeout(900);
  await t.page.click('main table tbody tr >> nth=0'); await t.page.waitForURL(/equipment\/\d+/);
  await t.page.waitForSelector('text=Complaint received', { timeout: 8000 }).then(() => r.ok('maintenance sees the machine as "Complaint received"')).catch(() => r.fail('machine status did not change'));
  await m2.ctx.close(); await t.ctx.close();

  // ---- phone width: the number box must not overflow
  const ph = await session(plain, 'client', 'arjun@fitnexa.demo', { width: 390, height: 800 });
  await ph.page.goto(`${BASE}/machine/${num}`); await ph.page.waitForSelector('h1');
  const overflow = await ph.page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
  r.check(!overflow, 'machine page by number fits a phone screen');
  await ph.ctx.close();
  await plain.close();
  r.done();
})().catch((e) => { console.error(e); process.exit(1); });
