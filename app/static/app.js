const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const WEST = ['C', 'C♯', 'D', 'D♯', 'E', 'F', 'F♯', 'G', 'G♯', 'A', 'A♯', 'B'], BLACK = new Set([1, 3, 6, 8, 10]);
// index = semitones above Sa. mark: k = komal (line under), t = tivra (line over)
const NAMES = [['सा', 'sa'], ['रे', 're', 'k'], ['रे', 're'], ['ग', 'ga', 'k'], ['ग', 'ga'], ['म', 'ma'], ['म', 'ma', 't'], ['प', 'pa'], ['ध', 'dha', 'k'], ['ध', 'dha'], ['नि', 'ni', 'k'], ['नि', 'ni']];
const FULL = d => (NAMES[d][2] === 'k' ? 'komal ' : NAMES[d][2] === 't' ? 'tivra ' : '') + NAMES[d][1];
const LETTERS = 'awsedftgyhujkolp;', SURE = 0.7; let AHEAD = 3;
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const st = { notes: [], sa: 0, guesses: [], saSet: false, cents: 0, len: 0, t: 0, playing: false, speed: 1, loop: null, wait: false, orig: true, guide: false, lo: 53, hi: 77, base: 60, waitingFor: null, job: 0 };
const deg = p => ((p - st.sa) % 12 + 12) % 12;
const audio = new Audio(); audio.preservesPitch = true;
let ctx = null, url = null;

/* ---------- sound ---------- */
const ac = () => { ctx ||= new AudioContext(); if (ctx.state === 'suspended') ctx.resume(); return ctx; };
let reed = null;
function voice(p, vol = .16) {
  const c = ac(), g = c.createGain(), f = 440 * 2 ** ((p + st.cents / 100 - 69) / 12);
  reed ||= c.createPeriodicWave(new Float32Array(13), new Float32Array([0, 1, .75, .6, .5, .38, .3, .22, .18, .13, .1, .07, .05]));
  const os = [0, 4].map(d => { const o = c.createOscillator(); o.setPeriodicWave(reed); o.frequency.value = f; o.detune.value = d; o.connect(g); o.start(); return o; });
  g.gain.setValueAtTime(0, c.currentTime); g.gain.linearRampToValueAtTime(vol, c.currentTime + .03); g.connect(c.destination);
  return () => { const t = c.currentTime; g.gain.cancelScheduledValues(t); g.gain.setTargetAtTime(0, t, .03); os.forEach(o => o.stop(t + .25)); };
}

/* ---------- keyboard ---------- */
const keysEl = $('#keys'); let geo = new Map();
function range() {
  const ps = st.notes.map(n => n[2]); let lo = ps.length ? Math.min(...ps) : 60, hi = ps.length ? Math.max(...ps) : 72;
  // the letter keys start on the Sa nearest the middle of the tune, so most of it is under the hand
  const mid = ps.length ? ps.slice().sort((a, b) => a - b)[ps.length >> 1] : 64; st.base = mid - ((mid - st.sa) % 12 + 12) % 12;
  lo -= 1; hi += 1; const phone = innerWidth < 700, want = phone ? 13 : 24;
  if (phone && hi - lo > 17) { // too wide for a thumb: show the part of the keyboard the coming notes need
    const near = st.notes.filter(n => n[1] > st.t - .3 && n[0] < st.t + AHEAD).map(n => n[2]).sort((a, b) => a - b);
    const m = near.length ? (near[near.length - 1] - near[0] < 17 ? (near[0] + near[near.length - 1]) / 2 : near[near.length >> 1]) : mid;
    lo = Math.round(m - 8); hi = lo + 17;
  }
  while (hi - lo < want) { if ((hi - lo) % 2) lo--; else hi++; }
  while (BLACK.has((lo % 12 + 12) % 12)) lo--; while (BLACK.has(hi % 12)) hi++;
  st.lo = lo; st.hi = hi;
}
function drawKeys() {
  range(); keysEl.textContent = ''; geo = new Map();
  const whites = []; for (let p = st.lo; p <= st.hi; p++) if (!BLACK.has(p % 12)) whites.push(p);
  const w = 100 / whites.length;
  for (let p = st.lo; p <= st.hi; p++) {
    const b = BLACK.has(p % 12), i = whites.filter(q => q < p).length, d = deg(p), [dv, la, mk] = NAMES[d];
    const x = b ? i * w - w * .31 : i * w, ww = b ? w * .62 : w, el = document.createElement('div');
    el.className = `k ${b ? 'b' : 'w'}${d === 0 ? ' sa' : ''}`; el.style.left = x + '%'; el.style.width = ww + '%'; el.dataset.p = p;
    const s = document.createElement('span'), m = document.createElement('small');
    // combining marks: U+0952 below for komal, U+0951 above for tivra
    s.textContent = dv + (mk === 'k' ? '\u0952' : mk === 't' ? '\u0951' : ''); s.lang = 'hi';
    if (mk === 'k') { const u = document.createElement('u'); u.textContent = la; m.append(u); } else m.textContent = la + (mk === 't' ? '′' : '');
    el.append(s, m); keysEl.append(el); geo.set(p, { x: x / 100, w: ww / 100, b, el });
  }
}
// on a phone the keyboard slides along only when a coming note would fall outside it
const outside = () => innerWidth < 700 && !held.size && st.notes.some(n => n[1] > st.t && n[0] < st.t + 1.1 && !geo.has(n[2]));
const held = new Map();
function press(p, id) {
  if (!geo.has(p) || held.has(id)) return;
  held.set(id, { p, stop: voice(p) }); geo.get(p).el.classList.add('down');
  const due = st.waitingFor ?? st.notes.find(n => n[0] - .25 <= st.t && n[1] >= st.t && n[2] === p);
  if (due && due[2] === p) { geo.get(p).el.classList.add('good'); if (st.waitingFor) { st.waitingFor.done = true; st.waitingFor = null; clockAt = performance.now(); } }
}
function release(id) { const h = held.get(id); if (!h) return; h.stop(); held.delete(id); const e = geo.get(h.p)?.el; if (e && ![...held.values()].some(q => q.p === h.p)) e.classList.remove('down', 'good'); }
function keyAt(e) {
  const r = keysEl.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height; let hit = null;
  if (x < 0 || x > 1 || y < 0 || y > 1) return null;
  for (const [p, g] of geo) if (x >= g.x && x < g.x + g.w && (g.b ? y < .6 : hit === null || !geo.get(hit).b)) { if (g.b) return p; hit = p; }
  return hit;
}
keysEl.addEventListener('pointerdown', e => { e.preventDefault(); keysEl.focus({ preventScroll: true }); try { keysEl.setPointerCapture(e.pointerId); } catch {} const p = keyAt(e); if (p !== null) press(p, 'm' + e.pointerId); });
keysEl.addEventListener('pointermove', e => { const id = 'm' + e.pointerId; if (!held.has(id)) return; const p = keyAt(e); if (p !== held.get(id).p) { release(id); if (p !== null) press(p, id); } });
for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) keysEl.addEventListener(t, e => release('m' + e.pointerId));
addEventListener('blur', () => [...held.keys()].forEach(release));
addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey || $('#ask').open || e.target.matches('select,input')) return;
  const i = LETTERS.indexOf(e.key.toLowerCase());
  if (i >= 0) { if (!e.repeat) press(st.base + i, 'k' + e.code); e.preventDefault(); return; }
  if (e.code === 'Space' && !e.target.matches('button')) { e.preventDefault(); toggle(); }
  else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { e.preventDefault(); seek(st.t + (e.key === 'ArrowLeft' ? -2 : 2)); }
});
addEventListener('keyup', e => release('k' + e.code));

/* ---------- time ---------- */
let clockAt = 0, guideOn = null, guideNote = null;
const useAudio = () => !st.wait;                      // while waiting for the player the recording is silent and time is ours
function seek(t) { st.t = Math.max(0, Math.min(st.len, t)); st.waitingFor = null; st.notes.forEach(n => { n.done = n[0] < st.t - .01; }); audio.currentTime = st.t; clockAt = performance.now(); if (!st.playing) paint(); }
function hush() { guideOn?.(); guideOn = null; guideNote = null; }
async function toggle(on = !st.playing) {
  if (!st.notes.length) return;
  if (on && st.t >= st.len - .05) seek(st.loop?.[0] ?? 0);
  st.playing = on; $('#play').textContent = on ? 'Pause' : 'Play'; clockAt = performance.now();
  if (on) { ac(); if (st.loop && (st.t < st.loop[0] || st.t >= st.loop[1])) seek(st.loop[0]); sync(); requestAnimationFrame(tick); } else { audio.pause(); hush(); paint(); }
}
function sync() { audio.playbackRate = st.speed; audio.muted = !st.orig; if (st.playing && useAudio()) { if (Math.abs(audio.currentTime - st.t) > .1) audio.currentTime = st.t; audio.play().catch(() => {}); } else audio.pause(); }
function tick(now) {
  if (!st.playing) return;
  const dt = Math.min(.1, (now - clockAt) / 1000); clockAt = now;
  if (st.wait) {
    const n = st.notes.find(q => !q.done && q[0] >= (st.loop?.[0] ?? 0) - .01);
    if (n && st.t + dt * st.speed >= n[0]) { st.t = n[0]; st.waitingFor = n; } else { st.waitingFor = null; st.t += Math.max(0, dt) * st.speed; }
  } else st.t = audio.paused || audio.seeking ? st.t : audio.currentTime;
  const end = st.loop ? st.loop[1] : st.len;
  if (st.t >= end - .02 || (audio.ended && !st.wait)) { if (st.loop) { seek(st.loop[0]); sync(); } else { st.t = st.len; toggle(false); return; } }
  if (st.guide && !st.wait) { const n = st.notes.find(q => q[0] <= st.t && q[1] > st.t) || null; if (n !== guideNote) { hush(); guideNote = n; if (n) guideOn = voice(n[2], .13); } } else if (guideOn) hush();
  paint(); requestAnimationFrame(tick);
}

/* ---------- drawing ---------- */
const lane = $('#lane'), map = $('#map');
function fit(c) { const r = c.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2), w = Math.round(r.width * d), h = Math.round(r.height * d); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } const g = c.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, r.width, r.height); return [g, r.width, r.height]; }
function label(g, d, x, y, size, two) {
  const [dv, la, mk] = NAMES[d]; g.textAlign = 'center'; g.textBaseline = 'alphabetic';
  g.font = `600 ${size}px "Kohinoor Devanagari","Nirmala UI",sans-serif`; const w = g.measureText(dv).width; g.fillText(dv, x, y);
  g.lineWidth = Math.max(1.5, size / 11); g.strokeStyle = g.fillStyle; g.beginPath();
  if (mk === 'k') { g.moveTo(x - w / 2, y + size * .28); g.lineTo(x + w / 2, y + size * .28); } else if (mk === 't') { g.moveTo(x, y - size * 1.3); g.lineTo(x, y - size * .95); } g.stroke();
  if (two) { g.font = `500 ${size * .62}px "Avenir Next",Avenir,sans-serif`; g.fillText(la, x, y + size * 1.05); }
}
let nowKey = '';
function paint() {
  if (outside()) drawKeys();
  const [g, W, H] = fit(lane), kr = keysEl.getBoundingClientRect(), lr = lane.getBoundingClientRect(), ox = kr.left - lr.left, kw = kr.width, pps = Math.max(90, H / 3.2); AHEAD = H / pps;
  for (const [p, k] of geo) { // quiet guide lines; Sa is the one you can always find
    if (deg(p) === 0) { g.fillStyle = '#e8a33a14'; g.fillRect(ox + k.x * kw, 0, k.w * kw, H); }
    else if (!k.b) { g.fillStyle = '#ffffff0b'; g.fillRect(ox + k.x * kw, 0, 1, H); }
  }
  const active = st.waitingFor ?? st.notes.find(n => n[0] <= st.t + .02 && n[1] > st.t);
  // with reduced motion the picture steps from note to note instead of sliding
  const T = calm.matches ? (st.notes.findLast(n => n[0] <= st.t + .02)?.[0] ?? st.t) : st.t;
  for (const n of st.notes) {
    const y1 = H - (n[0] - T) * pps, y0 = H - (n[1] - T) * pps; if (y1 < 0 || y0 > H) continue;
    const k = geo.get(n[2]); if (!k) continue;
    const d = deg(n[2]), pad = k.b ? 0 : k.w * kw * .12, x = ox + k.x * kw + pad, w = k.w * kw - pad * 2, h = Math.max(6, y1 - y0 - 3), sure = n[3] >= SURE, col = d === 0 ? '#e8a33a' : k.b ? '#a9c4b4' : '#f3ead6';
    g.beginPath(); g.roundRect(x, y0, w, h, 5);
    if (sure) { g.globalAlpha = n === active ? 1 : .9; g.fillStyle = col; g.fill(); g.fillStyle = '#1d1a15'; }
    else { g.fillStyle = col + '24'; g.fill(); g.setLineDash([5, 4]); g.lineWidth = 1.5; g.strokeStyle = col; g.stroke(); g.setLineDash([]); g.fillStyle = col; }
    const s = Math.min(24, w * .62, 24), two = h > s * 2.9;
    if (h > s * 1.7) label(g, d, x + w / 2, y1 - (two ? s * 1.45 : s * .55), s, two);
    else { const z = Math.min(s, 17); g.fillStyle = col; label(g, d, x + w + z * .95 > W ? x - z * .95 : x + w + z * .95, (y0 + y1) / 2 + z * .3, z, false); } // short notes carry their name beside them
    g.globalAlpha = 1;
  }
  g.fillStyle = '#d2a449'; g.fillRect(0, H - 2, W, 2);
  for (const [p, k] of geo) k.el.classList.toggle('due', active?.[2] === p);
  const nk = active ? active[2] + ':' + (active[3] >= SURE) : ''; // the note now, in words
  if (nk !== nowKey) { nowKey = nk; const el = $('#now'); el.textContent = ''; if (active) { const b = document.createElement('b'), d = deg(active[2]); b.textContent = FULL(d); el.append(b, active[3] >= SURE ? `press ${WEST[active[2] % 12]}` : 'not sure, check by ear'); } }
  strip();
}
function strip() {
  const [g, W, H] = fit(map); if (!st.len) return; const X = t => t / st.len * W, ps = st.notes.map(n => n[2]), lo = Math.min(...ps), hi = Math.max(...ps, lo + 7);
  if (st.loop) { g.fillStyle = '#d2a44930'; g.fillRect(X(st.loop[0]), 0, X(st.loop[1]) - X(st.loop[0]), H); g.fillStyle = '#d2a449'; g.fillRect(X(st.loop[0]), 0, 2, H); g.fillRect(X(st.loop[1]) - 2, 0, 2, H); }
  for (const n of st.notes) { g.globalAlpha = n[3] >= SURE ? 1 : .4; g.fillStyle = deg(n[2]) === 0 ? '#e8a33a' : '#d8dccb'; g.fillRect(X(n[0]), H - 9 - (n[2] - lo) / (hi - lo) * (H - 18), Math.max(2, X(n[1] - n[0]) - 1), 4); }
  g.globalAlpha = 1; g.fillStyle = '#fff'; g.fillRect(X(st.t) - 1, 0, 2, H);
  map.setAttribute('aria-valuemax', st.len.toFixed(0)); map.setAttribute('aria-valuenow', st.t.toFixed(0)); map.setAttribute('aria-valuetext', `${st.t.toFixed(0)} of ${st.len.toFixed(0)} seconds`);
}
let drag = null;
const mt = e => { const r = map.getBoundingClientRect(); return Math.max(0, Math.min(st.len, (e.clientX - r.left) / r.width * st.len)); };
map.addEventListener('pointerdown', e => { if (!st.len) return; e.preventDefault(); map.focus({ preventScroll: true }); map.setPointerCapture(e.pointerId); drag = { x: e.clientX, t: mt(e), on: false }; });
map.addEventListener('pointermove', e => { if (!drag) return; if (Math.abs(e.clientX - drag.x) > 8) drag.on = true; if (drag.on) { const t = mt(e); setLoop(Math.min(t, drag.t), Math.max(t, drag.t), false); } });
map.addEventListener('pointerup', e => { if (!drag) return; if (drag.on) { setLoop(...st.loop, true); } else { const t = mt(e); if (st.loop && (t < st.loop[0] || t > st.loop[1])) setLoop(); seek(t); } drag = null; sync(); });
map.addEventListener('pointercancel', () => { drag = null; });
function setLoop(a, b, jump) { st.loop = a === undefined ? null : [a, Math.min(st.len, Math.max(b, a + .6))]; $('#clear').hidden = !st.loop; if (jump) seek(st.loop[0]); if (!st.playing) paint(); }

/* ---------- reading a recording ---------- */
const say = (t, bad) => { const s = $('#status'); s.textContent = t; s.classList.toggle('bad', !!bad); };
function wav(x, rate) { const b = new DataView(new ArrayBuffer(44 + x.length * 2)), s = (o, t) => [...t].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0))); s(0, 'RIFF'); b.setUint32(4, 36 + x.length * 2, true); s(8, 'WAVEfmt '); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true); b.setUint32(24, rate, true); b.setUint32(28, rate * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); s(36, 'data'); b.setUint32(40, x.length * 2, true); for (let i = 0; i < x.length; i++) b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x[i])) * 32767, true); return new Blob([b], { type: 'audio/wav' }); }
async function decode(buf) { const c = new OfflineAudioContext(1, 1, 44100), a = await c.decodeAudioData(buf), n = a.numberOfChannels, x = new Float32Array(a.length); for (let k = 0; k < n; k++) { const d = a.getChannelData(k); for (let i = 0; i < d.length; i++) x[i] += d[i] / n; } return { x, rate: a.sampleRate, len: a.duration }; }
async function read(a, start, kind, title) {
  const job = ++st.job; await toggle(false); $('#play').disabled = true; $('#sa').hidden = true;
  const x = a.x.subarray(Math.floor(start * a.rate), Math.floor((start + 60) * a.rate)), blob = wav(x, a.rate), secs = x.length / a.rate;
  say(kind === 'voice' ? `Listening to ${title}…` : `Listening to ${title}… this takes about as long as the recording.`);
  let r; try { const q = await fetch('/read/' + kind, { method: 'POST', body: blob }); r = await q.json(); if (!q.ok) throw Error(r.error); } catch (e) { if (job === st.job) { say(e.message === 'Failed to fetch' ? 'The reader has stopped. Start it again and reload this page.' : e.message, true); $('#play').disabled = !st.notes.length; $('#sa').hidden = !st.notes.length; } return; }
  if (job !== st.job) return;
  if (!r.notes.length) { say(`No clear tune was found in ${title}. Try a part with one voice or one harmonium.`, true); $('#play').disabled = !st.notes.length; $('#sa').hidden = !st.notes.length; return; }
  if (url) URL.revokeObjectURL(url); url = URL.createObjectURL(blob); audio.src = url;
  Object.assign(st, { notes: r.notes, cents: r.cents, guesses: r.sa, len: secs, t: 0, loop: null, saSet: false, title, crowded: r.crowded }); $('#clear').hidden = true;
  setSa(r.sa[0], false); seek(Math.max(0, r.notes[0][0] - 1.2)); $('#play').disabled = false; $('#sa').hidden = false; tell(); paint();
}
function tell() { const u = st.notes.filter(n => n[3] < SURE).length; say(`${st.title}: ${st.notes.length} notes${u ? `, ${u} to check by ear (dashed)` : ''}.${st.crowded ? ' Something else is playing behind the tune, so expect wrong notes.' : ''}${st.saSet ? '' : ` Sa looks like ${WEST[st.sa]}. Change it if that is wrong.`}`); }
function setSa(p, by = true) {
  st.sa = p; if (by) st.saSet = true; const box = $('#saBtns'); box.textContent = '';
  for (const g of st.guesses) { const b = document.createElement('button'); b.textContent = WEST[g]; b.setAttribute('aria-pressed', g === p); b.onclick = () => { setSa(g); $$('#saBtns button')[st.guesses.indexOf(g)].focus(); }; box.append(b); }
  const m = $('#saMore'); m.textContent = ''; m.add(new Option('Other', '')); WEST.forEach((w, i) => { if (!st.guesses.includes(i)) m.add(new Option(w, i)); }); m.value = st.guesses.includes(p) ? '' : p; m.classList.toggle('on', m.value !== '');
  nowKey = ''; drawKeys(); if (by) tell(); paint();
}
$('#saMore').onchange = e => { if (e.target.value !== '') setSa(+e.target.value); };
$('#saHear').onclick = () => { const s = voice(st.base); setTimeout(s, 1400); };

const SAMPLES = { voice: ['voice', 'Sample of a person singing'], harmonium: ['harmonium', 'Sample harmonium tune'] };
async function sample(k) { try { say('Loading a sample…'); const a = await decode(await (await fetch(`/samples/${k}.wav`)).arrayBuffer()); await read(a, 0, ...SAMPLES[k]); } catch { say('The sample could not be loaded.', true); } }
$$('[data-sample]').forEach(b => b.onclick = () => sample(b.dataset.sample));
let picked = null; const ask = $('#ask'), clockT = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
$('#choose').onclick = () => $('#file').click();
$('#file').onchange = async e => {
  const f = e.target.files[0]; e.target.value = ''; if (!f) return;
  if (f.size > 150e6) return say('That file is too large. Use one under 150 MB.', true);
  say(`Opening ${f.name}…`); try { picked = await decode(await f.arrayBuffer()); } catch { return say(`${f.name} could not be opened as audio.`, true); }
  picked.name = f.name; $('#askF').textContent = f.name; $('#partL').hidden = picked.len <= 61; $('#part').max = Math.max(0, Math.floor(picked.len - 20)); $('#part').value = 0; $('#partO').textContent = '0:00'; ask.showModal();
};
$('#part').oninput = e => { $('#partO').textContent = clockT(+e.target.value); };
$$('[data-kind]').forEach(b => b.onclick = () => { ask.close('ok'); read(picked, picked.len <= 61 ? 0 : +$('#part').value, b.dataset.kind, picked.name); picked = null; });
$('#cancel').onclick = () => ask.close(); ask.addEventListener('close', () => { if (picked) { picked = null; st.notes.length ? tell() : say('Choose a recording to begin.'); } });

/* ---------- controls ---------- */
$('#play').onclick = () => toggle();
$$('#speed button').forEach(b => b.onclick = () => { st.speed = +b.dataset.v; $$('#speed button').forEach(q => q.setAttribute('aria-pressed', q === b)); sync(); });
$('#from').onclick = () => setLoop(st.t, st.loop && st.loop[1] > st.t + .6 ? st.loop[1] : st.len);
$('#to').onclick = () => setLoop(st.loop && st.loop[0] < st.t - .3 ? st.loop[0] : 0, st.t);
$('#clear').onclick = () => { setLoop(); $('#from').focus(); };
const flip = (id, k) => { $(id).onclick = e => { st[k] = !st[k]; e.currentTarget.setAttribute('aria-pressed', st[k]); if (k === 'wait') { seek(st.t); hush(); } sync(); paint(); }; };
flip('#wait', 'wait'); flip('#orig', 'orig'); flip('#guide', 'guide');
new ResizeObserver(() => { drawKeys(); paint(); }).observe($('#stage'));
calm.addEventListener?.('change', paint);
window.sargam = st; // read-only peek for the automated check
drawKeys(); sample('voice');
