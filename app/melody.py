"""Recording -> single melody line -> sargam. No interface code here.

Two independent readers of the same audio:
  neural : Dettato transcriber + repairer (onset network, works on any pitched sound)
  track  : pYIN pitch curve cut into notes (classic single-voice pitch tracking)
"""
from __future__ import annotations
import os, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("DETTATO_WEIGHTS", str(ROOT / "third_party" / "weights"))   # local safetensors only, never the network
sys.path.insert(0, str(ROOT / "third_party" / "dettato-src" / "src"))
SR = 16000
FMIN, FMAX = 75.0, 1000.0


def load(path, start=0.0, seconds=None):
    import soundfile as sf, soxr
    with sf.SoundFile(path) as f:
        f.seek(int(start * f.samplerate))
        x = f.read(-1 if seconds is None else int(seconds * f.samplerate), dtype="float32", always_2d=True).mean(1)
        rate = f.samplerate
    x = soxr.resample(x, rate, SR, quality="HQ").astype(np.float32) if rate != SR else x
    peak = np.abs(x).max() if len(x) else 0
    return x / peak * 0.8 if peak > 1e-4 else x


# ------------------------------------------------------------------ reader 1: Dettato
_MODELS = None


def models():
    global _MODELS
    if _MODELS is None:
        import torch
        torch.set_num_threads(2)
        from dettato.transcriber import Transcriber
        from dettato.evidence import EvidenceRepairer
        _MODELS = Transcriber.from_pretrained("cpu"), EvidenceRepairer.from_pretrained("cpu")
    return _MODELS


def neural(x, hop_frac=0.25):
    """-> dict(raw=notes, repaired=notes, cents=tuning offset). A note is (start, end, midi, confidence)."""
    from dettato.grouper import retune
    t, rep = models()
    delta, _, shift, r = retune.ratio(x)
    y = retune.resample(x, r) if shift else x
    maps, bufs = t.run(y, hop_frac=hop_frac, batch=1, taps=("hidden",))
    fixed, raw, _ = rep.from_run(t, maps, bufs.pop("hidden"))
    off = delta if shift else 0.0
    a = [(o * r, e * r, float(p), float(c)) for o, e, p, c in zip(raw["onset"], raw["offset"], raw["pitch"], raw["conf"])]
    b = [(o * r, e * r, float(p), float(c)) for o, e, p, c in zip(fixed["onset"], fixed["offset"], fixed["pitch"], fixed["score"])]
    return dict(raw=a, repaired=b, cents=off)


def one_line(notes, min_dur=0.06):
    """Reduce overlapping notes to one voice: when two overlap by more than half of the shorter, the surer one stays."""
    keep = []
    # a note held under three or more other notes is a drone, not the tune
    notes = [n for n in notes if n[1] - n[0] < 2 or sum(n[0] - .05 <= k[0] and k[1] <= n[1] + .05 and k is not n for k in notes) < 3]
    for n in sorted(notes, key=lambda n: -n[3] * min(1.0, 0.3 + (n[1] - n[0]))):
        if n[1] - n[0] < min_dur:
            continue
        if all(min(n[1], k[1]) - max(n[0], k[0]) <= 0.5 * min(n[1] - n[0], k[1] - k[0]) for k in keep):
            keep.append(n)
    keep.sort()
    return [(a, min(b, keep[i + 1][0]) if i + 1 < len(keep) else b, p, c) for i, (a, b, p, c) in enumerate(keep)]


# ------------------------------------------------------------------ reader 2: pYIN + note cutting
def pitch_curve(x):
    import librosa
    f0, _, vp = librosa.pyin(x, fmin=FMIN, fmax=FMAX, sr=SR, frame_length=1024, hop_length=160, resolution=0.2)
    midi = np.where(np.isnan(f0), np.nan, 69 + 12 * np.log2(np.maximum(np.nan_to_num(f0, nan=1.0), 1e-6) / 440))
    return midi, vp, 0.01


def grid_offset(midi, w=None):
    """How far the performance sits from A440 keys, in cents (-50..50)."""
    m = midi[~np.isnan(midi)]
    if not len(m): return 0.0
    return float(np.angle(np.exp(2j * np.pi * m).mean()) * 100 / (2 * np.pi))


def cut_naive(midi, hop, x, min_dur=0.1):
    """The plain baseline: round every frame to the nearest key, median filter, join equal frames."""
    from scipy.ndimage import median_filter
    cents = grid_offset(midi)
    q = np.where(np.isnan(midi), -1, np.round(np.nan_to_num(midi) - cents / 100))
    q = median_filter(q, 9)
    out, i = [], 0
    while i < len(q):
        j = i
        while j < len(q) and q[j] == q[i]: j += 1
        if q[i] >= 0 and (j - i) * hop >= min_dur: out.append((i * hop, j * hop, float(q[i]), 1.0))
        i = j
    return out, cents


def cut_viterbi(midi, vp, hop, x, stay=None, sigma=0.35, switch=9.0, slope_cost=0.35, min_dur=0.09):
    """Notes from a pitch curve: a key is held until the curve has clearly settled elsewhere, so slides and vibrato do not
    become runs of false notes. Repeated notes are split where the loudness dips and returns."""
    cents = grid_offset(midi)
    m = midi - cents / 100
    ok = ~np.isnan(m)
    if ok.sum() < 5: return [], cents
    lo, hi = int(np.floor(np.nanmin(m))) - 1, int(np.ceil(np.nanmax(m))) + 1
    keys = np.arange(lo, hi + 1); K = len(keys); T = len(m)
    mm = np.nan_to_num(m, nan=0.0)
    k = 4
    slope = np.zeros(T); slope[k:-k] = np.abs(mm[2 * k:] - mm[:-2 * k]) / (2 * k * hop)       # semitones per second
    slope[~ok] = 0
    trust = 1.0 / (1.0 + slope_cost * np.minimum(slope, 40))                                    # moving pitch says little about the key
    d = np.minimum(np.abs(mm[:, None] - keys[None]), 2.5)
    cost = np.concatenate([(d / sigma) ** 2 * 0.5 * trust[:, None], np.full((T, 1), 1.6)], 1)   # last state = silence
    cost[~ok, :K] = 2.5; cost[~ok, K] = 0.0
    D = cost[0].copy(); B = np.zeros((T, K + 1), np.int32)
    for t in range(1, T):
        b = int(np.argmin(D)); jump = D[b] + switch
        sw = jump < D; B[t] = np.where(sw, b, np.arange(K + 1)); D = np.where(sw, jump, D) + cost[t]
    s = np.zeros(T, int); s[-1] = int(np.argmin(D))
    for t in range(T - 1, 0, -1): s[t - 1] = B[t, s[t]]
    n = int(SR * hop)
    e = np.array([np.sqrt(np.mean(x[max(0, i * n - n):i * n + n] ** 2) + 1e-10) for i in range(T)])
    db = 20 * np.log10(np.convolve(e, np.ones(3) / 3, "same"))
    out, i = [], 0
    while i < T:
        j = i
        while j < T and s[j] == s[i]: j += 1
        if s[i] < K:
            cuts = [i]; a = i
            for t in range(i + 8, j - 8):                        # re-struck note: a dip of 6 dB on both sides within 120 ms
                if db[t] == db[max(i, t - 6):t + 7].min() and db[max(a, t - 12):t].max() - db[t] > 6 and db[t:min(j, t + 13)].max() - db[t] > 6 and t - cuts[-1] > 9:
                    cuts.append(t); a = t
            cuts.append(j)
            for a, b in zip(cuts, cuts[1:]):
                seg = m[a:b]; good = ~np.isnan(seg)
                if (b - a) * hop < min_dur or good.sum() < 5: continue
                near = np.abs(seg[good] - keys[s[i]]) < 0.4
                out.append((a * hop, b * hop, float(keys[s[i]]), float(near.mean() * good.mean())))
        i = j
    return out, cents


# ------------------------------------------------------------------ Sa
def drone_chroma(x):
    """Long-term pitch-class energy in 10-cent bins, from spectral peaks 100-1000 Hz: shows a tanpura if there is one."""
    n, h = 4096, 1600
    if len(x) < n: return np.zeros(120)
    w = np.hanning(n); H = np.zeros(120)
    for i in range(0, len(x) - n, h):
        S = np.abs(np.fft.rfft(x[i:i + n] * w, 2 * n)); f = np.arange(len(S)) * SR / (2 * n)
        a, b = int(100 * 2 * n / SR), int(1000 * 2 * n / SR)
        s = S[a:b]; pk = np.nonzero((s[1:-1] > s[:-2]) & (s[1:-1] >= s[2:]) & (s[1:-1] > 0.03 * s.max() + 1e-9))[0] + 1
        c = (120 * np.log2(f[a + pk] / 440) + 90) % 120                    # bin 0 = pitch class C
        np.add.at(H, np.round(c).astype(int) % 120, np.sqrt(s[pk]) / np.sqrt(s.max() + 1e-9))
    return H / (H.sum() + 1e-9)


def find_sa(notes, x):
    """-> [(pitch class 0..11, score 0..1)] best first. Uses drone energy, held time, resting notes and the Sa-Pa / Sa-Ma pair."""
    H = drone_chroma(x)
    dr = np.array([sum(H[(p * 10 + k) % 120] for k in range(-4, 5)) for p in range(12)])
    held, rest = np.zeros(12), np.zeros(12)
    for i, (a, b, p, c) in enumerate(notes):
        pc = int(round(p)) % 12; held[pc] += min(b - a, 2.0)
        gap = notes[i + 1][0] - b if i + 1 < len(notes) else 9
        if gap > 0.25: rest[pc] += min(b - a, 2.0)
    n = lambda v: v / (v.sum() + 1e-9)
    base = 0.45 * n(dr) + 0.25 * n(held) + 0.3 * n(rest)
    score = np.array([base[p] + 0.45 * base[(p + 7) % 12] + 0.15 * base[(p + 5) % 12] for p in range(12)])
    o = np.argsort(-score); e = np.exp((score - score.max()) * 25); e /= e.sum()
    return [(int(p), float(e[p])) for p in o]


SARGAM = ["S", "r", "R", "g", "G", "m", "M", "P", "d", "D", "n", "N"]      # lower case = komal, M = tivra Ma


def name(midi, sa_pc): return SARGAM[(int(round(midi)) - sa_pc) % 12]


def evidence(notes, m, vp, hop):
    """Per note: how closely the curve sits on the key, how steady it is, how voiced, how long, and how far from its neighbours."""
    F = []
    for i, (a, b, p, c) in enumerate(notes):
        s = slice(int(round(a / hop)), max(int(round(a / hop)) + 1, int(round(b / hop)))); seg = m[s]; g = seg[~np.isnan(seg)]
        if not len(g): g = np.array([p + 1.0])
        j = [abs(notes[k][2] - p) for k in (i - 1, i + 1) if 0 <= k < len(notes)]
        F.append([abs(np.median(g) - p), min(g.std(), 2.0), float(np.mean(np.abs(g - p) < .3)), float(np.mean(vp[s])), np.log(max(b - a, .05)), min(max(j, default=0), 12), float(min(j, default=5) == 1)])
    return np.array(F, float).reshape(-1, 7)


# fitted by eval/confidence.py on the even-numbered voice clips, checked on the odd ones
_W = np.array([-0.9519, 1.1041, 0.9942, 1.8356, 1.6339, -0.074, -0.5184, 2.8334])


def read(x, kind):
    """The whole job. kind: 'voice' (pitch tracking) or 'harmonium' (Dettato). -> notes with an honest 0..1 sureness, tuning, Sa guesses."""
    crowded = False
    if kind == "harmonium":
        r = neural(x, hop_frac=.5); notes, cents = one_line(r["raw"]), r["cents"]
        crowded = len(notes) > 0 and len(r["raw"]) > 1.5 * len(notes)          # much more is sounding than one tune
    else:
        midi, vp, hop = pitch_curve(x); notes, cents = cut_viterbi(midi, vp, hop, x)
        if notes:
            z = evidence(notes, midi - cents / 100, vp, hop); p = 1 / (1 + np.exp(-(np.sum(z * _W[:-1], 1) + _W[-1])))
            notes = [(a, b, q, float(s)) for (a, b, q, _), s in zip(notes, p)]
    return dict(notes=[[round(max(0.0, float(a)), 3), round(float(b), 3), int(round(q)), round(float(c), 2)] for a, b, q, c in notes], cents=round(float(cents), 1),
                sa=[p for p, _ in find_sa(notes, x)[:3]] if notes else [], seconds=round(len(x) / SR, 2), crowded=crowded)
