"""Known-answer test sounds, made from scratch. Every function returns (audio at 16 kHz, notes [(start, end, midi)], sa pitch class)."""
import numpy as np
from scipy.signal import lfilter, butter
SR = 16000
RAGAS = {"Bilawal": [0, 2, 4, 5, 7, 9, 11], "Yaman": [0, 2, 4, 6, 7, 9, 11], "Bhairav": [0, 1, 4, 5, 7, 8, 11],
         "Kafi": [0, 2, 3, 5, 7, 9, 10], "Bhupali": [0, 2, 4, 7, 9], "Malkauns": [0, 3, 5, 8, 10]}

def melody(rng, sa, scale, seconds, dur=(0.25, 0.9), rests=True):
    deg = [o * 12 + s for o in (-1, 0, 1) for s in scale]; deg = [d for d in deg if -5 <= d <= 16]
    i, t, out = deg.index(0), 0.4, []
    while t < seconds - 1.6:
        d = rng.uniform(*dur)
        if rng.random() < .15: d *= 1.8
        out.append([t, t + d, sa + deg[i]]); t += d
        if rests and rng.random() < .15: t += rng.uniform(.25, .5)
        i = int(np.clip(i + rng.choice([-2, -1, -1, 0, 1, 1, 2]), 0, len(deg) - 1))
    out.append([t, min(t + 1.2, seconds - .1), sa]); return out

def _add(freq, amps):
    ph = 2 * np.pi * np.cumsum(freq) / SR; y = np.zeros(len(freq))
    for h, a in enumerate(amps, 1): y += a * np.sin(h * ph) * (freq * h < 7600)
    return y

def harmonium(notes, seconds, rng, cents=0.0):
    y = np.zeros(int(seconds * SR)); amps = np.array([1, .75, .6, .5, .38, .3, .22, .18, .13, .1, .07, .05]) * rng.uniform(.8, 1.2, 12)
    for a, b, p in notes:
        n = int((b - a + .06) * SR); t = np.arange(n) / SR; f = 440 * 2 ** ((p + cents / 100 - 69) / 12)
        env = np.minimum(1, t / .035) * np.minimum(1, (n / SR - t) / .06) * (1 + .06 * np.sin(2 * np.pi * .7 * t + rng.uniform(0, 6)))
        s = (_add(np.full(n, f), amps) + .6 * _add(np.full(n, f * 2 ** (4 / 1200)), amps) + .3 * _add(np.full(n, f / 2), amps)) * env
        i = int(a * SR); m = min(n, len(y) - i); y[i:i + m] += s[:m]
    return y / 6 + rng.normal(0, .002, len(y))

def voice(notes, seconds, rng, cents=0.0, slide=.04, vib=.15, ornament=None):
    n = int(seconds * SR); t = np.arange(n) / SR; f = np.full(n, np.nan); env = np.zeros(n)
    for k, (a, b, p) in enumerate(notes):
        i, j = int(a * SR), min(n, int(b * SR)); f[i:j] = p
        joined = k and a - notes[k - 1][1] < .02
        e = np.ones(j - i); 
        if not joined: e[:480] = np.linspace(0, 1, 480)
        else: e[:640] *= 1 - .25 * np.hanning(640)
        if k + 1 == len(notes) or notes[k + 1][0] - b > .02: e[-800:] *= np.linspace(1, 0, 800)
        env[i:j] = e
        tt = t[i:j] - a
        if ornament == "gamak" and b - a > .35 and rng.random() < .5: f[i:j] += .9 * np.sin(2 * np.pi * 5 * tt) * np.minimum(1, tt / .1)
        if ornament == "kan" and b - a > .3 and rng.random() < .6: f[i:i + 960] += rng.choice([1, 2])
        if joined and slide:
            q = notes[k - 1][2]; L = int(min(slide, .45 * (b - a)) * SR); u = np.linspace(0, 1, L)
            f[i:i + L] = q + (p - q) * (3 * u ** 2 - 2 * u ** 3)          # the slide begins at the written onset
    ok = ~np.isnan(f); f = np.interp(np.arange(n), np.nonzero(ok)[0], f[ok])
    f = np.convolve(np.pad(f, 160, "edge"), np.ones(321) / 321, "valid") + vib * np.sin(2 * np.pi * 5.5 * t) * env
    hz = 440 * 2 ** ((f + cents / 100 - 69) / 12); y = _add(hz, [h ** -1.0 for h in range(1, 30)])
    out = np.zeros(n)
    for F, B, g in ((700, 90, 1), (1150, 110, .6), (2700, 160, .3)):
        r = np.exp(-np.pi * B / SR); out += g * lfilter([1 - r], [1, -2 * r * np.cos(2 * np.pi * F / SR), r * r], y)
    return out / (np.abs(out).max() + 1e-9) * .5 * env + rng.normal(0, .0015, n)

def tanpura(sa, seconds, rng, cents=0.0):
    y = np.zeros(int(seconds * SR)); t0, k = 0.0, 0; base = 48 + sa % 12
    while t0 < seconds:
        p = [base - 5, base, base, base - 12][k % 4]; f = 440 * 2 ** ((p + cents / 100 - 69) / 12)
        n = min(int(3.5 * SR), len(y) - int(t0 * SR)); t = np.arange(n) / SR; s = np.zeros(n)
        for h in range(1, 28):
            if f * h < 7500: s += h ** -.7 * np.exp(-t * (.6 + .05 * h)) * (1 - .7 * np.exp(-t * 6 / h)) * np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6))
        y[int(t0 * SR):int(t0 * SR) + n] += s * np.minimum(1, t / .01); t0 += .95; k += 1
    return y / np.abs(y).max()

def tabla(sa, seconds, rng):
    y = np.zeros(int(seconds * SR)); step = .22; hi = 440 * 2 ** ((60 + sa % 12 - 69) / 12)
    for k in range(int(seconds / step) - 2):
        if rng.random() < .25: continue
        n = int(.35 * SR); t = np.arange(n) / SR
        if k % 4 == 0: s = np.sin(2 * np.pi * (75 * t + 12 * (1 - np.exp(-t * 18)))) * np.exp(-t * 9)
        else: s = sum(a * np.sin(2 * np.pi * hi * h * t) * np.exp(-t * d) for h, a, d in ((1, .5, 12), (2, .4, 18), (3, .3, 25)))
        s = s + rng.normal(0, .5, n) * np.exp(-t * 120); i = int(k * step * SR); y[i:i + n] += s
    return y / np.abs(y).max()

def mix(y, extra):
    r = lambda v: np.sqrt(np.mean(v ** 2)); y = y.copy()
    for e, db in extra: y += e * r(y) / r(e) * 10 ** (db / 20)
    return (y / np.abs(y).max() * .8).astype(np.float32)

CASES = ["harmonium", "harmonium, fast", "harmonium + held Sa", "harmonium + tanpura + tabla", "voice, short slides",
         "voice, long meend", "voice, kan and gamak", "voice, meend + tanpura + tabla"]

def case(kind, seed, seconds=14.0, notes_only=False):
    rng = np.random.default_rng(1000 * CASES.index(kind) + seed if kind in CASES else 90000 + seed)
    raga = list(RAGAS)[int(rng.integers(len(RAGAS)))]; hv = kind.startswith("harmonium")
    sa = int(rng.integers(55, 66)) if hv else int(rng.integers(50, 62)); cents = float(rng.uniform(-35, 35))
    N = melody(rng, sa, RAGAS[raga], seconds, (.12, .28) if "fast" in kind else (.3, .95))
    if notes_only: return N, sa, cents, rng
    y = harmonium(N, seconds, rng, cents) if hv else voice(N, seconds, rng, cents, slide=.3 if "meend" in kind else .06,
        ornament=None if "kan" not in kind else ("gamak" if seed % 2 else "kan"))
    ex = []
    if "held" in kind: ex.append((harmonium([[0, seconds - .1, sa - 12]], seconds, rng, cents), -5))
    if "tanpura" in kind: ex.append((tanpura(sa, seconds, rng, cents), -8))
    if "tabla" in kind: ex.append((tabla(sa, seconds, rng), -6))
    return mix(y, ex), [(a, b, p + cents / 100) for a, b, p in N], sa % 12
