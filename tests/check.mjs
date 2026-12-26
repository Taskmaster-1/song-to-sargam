// Silent headless check of the real page against the real reader. Needs the server running.
import { chromium } from 'playwright-core'; import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('..', import.meta.url));
const b = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined, args: ['--mute-audio', '--autoplay-policy=no-user-gesture-required'] }); let bad = 0; const errs = [];
const ok = (n, v, x = '') => { console.log(v ? 'ok  ' : 'FAIL', n, x); if (!v) bad++; };
const open = async (o) => { const c = await b.newContext(o), p = await c.newPage(); p.on('console', m => { if (['error', 'warning'].includes(m.type())) errs.push(m.text()); }); p.on('pageerror', e => errs.push(String(e))); await p.goto('http://127.0.0.1:5303/'); await p.waitForFunction(() => !document.querySelector('#play').disabled, null, { timeout: 120000 }); return p; };
const S = (p, f) => p.evaluate(f);
let p = await open({ viewport: { width: 1280, height: 860 } });
ok('sample is read on opening', await S(p, () => sargam.notes.length > 5), await p.textContent('#status'));
await p.click('#play'); await p.waitForTimeout(2500); const t1 = await S(p, () => sargam.t); await p.screenshot({ path: root + 'shots/desktop-voice.png' });
await p.waitForTimeout(1000); const t2 = await S(p, () => sargam.t); ok('plays at full speed', Math.abs(t2 - t1 - 1.05) < .35, (t2 - t1).toFixed(2));
await p.click('#speed button:nth-child(1)'); const a = await S(p, () => sargam.t); await p.waitForTimeout(2000); const c = await S(p, () => sargam.t); ok('very slow is about a third', (c - a) / 2 > .25 && (c - a) / 2 < .45, ((c - a) / 2).toFixed(2));
await p.click('#play'); const m = await p.locator('#map').boundingBox();
await p.mouse.move(m.x + m.width * .3, m.y + 20); await p.mouse.down(); await p.mouse.move(m.x + m.width * .38, m.y + 20, { steps: 6 }); await p.mouse.up();
const L = await S(p, () => sargam.loop); ok('dragging sets a repeat', !!L && L[1] > L[0], JSON.stringify(L)); await p.click('#speed button:nth-child(3)'); await p.click('#play');
let inside = true; for (let i = 0; i < 12; i++) { await p.waitForTimeout(300); const t = await S(p, () => sargam.t); inside &&= t >= L[0] - .15 && t <= L[1] + .15; } ok('playback stays inside the repeat', inside); await p.click('#play'); await p.click('#clear');
const before = await S(p, () => sargam.sa); await p.click('#saBtns button:nth-child(2)'); ok('Sa can be changed', await S(p, () => sargam.sa) !== before); await p.click('#saBtns button:nth-child(1)');
await p.click('#guide'); await p.click('#orig'); await p.click('#play'); await p.waitForTimeout(700); await p.click('#play'); ok('harmonium only', await S(p, () => sargam.guide && !sargam.orig)); await p.click('#guide'); await p.click('#orig');
// a real file through the picker, read by the harmonium reader
await p.setInputFiles('#file', root + 'samples/harmonium.wav'); await p.waitForSelector('#ask[open]'); await p.screenshot({ path: root + 'shots/choose.png' }); await p.click('[data-kind=harmonium]');
await p.waitForFunction(() => sargam.title === 'harmonium.wav' && !document.querySelector('#play').disabled, null, { timeout: 180000 });
const want = [0, 2, 4, 6, 7, 9, 7, 6, 4, 2, 4, 2, 0, -1, 2, 4, 6, 9, 11, 12, 11, 9, 7, 6, 4, 2, 0].map(v => 61 + v), got = await S(p, () => sargam.notes.map(n => n[2]));
ok('made-up tune is read key for key', JSON.stringify(want) === JSON.stringify(got), `${got.length}/${want.length} notes, Sa guess right: ${await S(p, () => sargam.sa === 1)}`);
await p.click('#wait'); await p.click('#play'); await p.waitForTimeout(1800); const h1 = await S(p, () => [sargam.t, sargam.waitingFor?.[2]]); await p.waitForTimeout(700); const h2 = await S(p, () => sargam.t); ok('waits for the player', h1[0] === h2 && h1[1] === 61);
await p.screenshot({ path: root + 'shots/desktop-wait.png' });
const letters = 'awsedftgyhujkolp;', bs = await S(p, () => sargam.base); await p.keyboard.press(letters[61 - bs + 1] ?? 'w'); await p.waitForTimeout(200); ok('wrong key does not move on', await S(p, () => sargam.t) === h2);
await p.keyboard.down(letters[61 - bs]); await p.waitForTimeout(900); await p.keyboard.up(letters[61 - bs]); ok('right key moves on', await S(p, () => sargam.t) > h2 + .2);
await p.setInputFiles('#file', { name: 'broken.mp3', mimeType: 'audio/mpeg', buffer: Buffer.from('not audio') }); await p.waitForTimeout(500); ok('a broken file is explained', (await p.textContent('#status')).includes('could not be opened'), await p.textContent('#status'));
// phone with touch
p = await open({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
ok('no sideways scroll on phone', await S(p, () => document.documentElement.scrollWidth <= innerWidth));
const k = await p.locator('#keys').boundingBox(); await S(p, () => { window.downs = 0; new MutationObserver(q => { if (q.some(r => r.target.classList.contains('down'))) window.downs++; }).observe(document.querySelector('#keys'), { subtree: true, attributes: true, attributeFilter: ['class'] }); });
await p.touchscreen.tap(k.x + k.width / 2, k.y + k.height * .85); await p.waitForTimeout(200); ok('touch presses a key', await S(p, () => window.downs > 0)); ok('nothing gets selected', await S(p, () => String(getSelection()) === ''));
await p.tap('#play'); await p.waitForTimeout(2600); await p.screenshot({ path: root + 'shots/phone.png' }); await S(p, () => scrollTo(0, 9999)); await p.screenshot({ path: '/dev/null', type: 'png' }).catch(() => {});
const small = await S(p, () => [...document.querySelectorAll('button')].filter(e => e.offsetParent && e.offsetHeight < 32).map(e => e.textContent)); ok('buttons are big enough', small.length === 0, small.join());
p = await open({ viewport: { width: 1000, height: 800 }, reducedMotion: 'reduce' }); ok('opens with reduced motion', true);
ok('console is clean', errs.filter(e => !/broken/.test(e)).length === 0, errs.join(' | ')); await b.close(); process.exit(bad ? 1 : 0);
