"""Does the note's own evidence say when it is wrong? Fit on even voice clips, check on odd ones. Also the chance level for Saraga phrases."""
import json, sys
from pathlib import Path
import numpy as np, mir_eval
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "eval")]
import melody as M, score
T = json.load(open(R / "eval/cache/track.json")); X, Y, S = [], [], []
for k, d in T.items():
    if not k.startswith("real"): continue
    i = int(k.split("|")[2]); x = M.load(str(R / f"data/vocadito/Audio/vocadito_{i}.wav")); midi = np.array([np.nan if v is None else v for v in d["midi"]])
    n, c = M.cut_viterbi(midi, None, .01, x); F = M.evidence(n, midi - c / 100, np.array(d["vp"]), .01)
    r, e = np.array(d["truth"]), np.array(n)
    m = mir_eval.transcription.match_notes(r[:, :2], score.hz(r[:, 2]), e[:, :2], score.hz(e[:, 2] + c / 100), onset_tolerance=.15, pitch_tolerance=50, offset_ratio=None)
    ok = np.zeros(len(n)); ok[[b for _, b in m]] = 1; X.append(F); Y.append(ok); S.append(np.full(len(n), i % 2))
X, Y, S = np.concatenate(X), np.concatenate(Y), np.concatenate(S); mu, sd = X[S == 0].mean(0), X[S == 0].std(0) + 1e-9
Z = np.c_[(X - mu) / sd, np.ones(len(X))]; w = np.zeros(Z.shape[1]); A, b = Z[S == 0], Y[S == 0]
for _ in range(3000): p = 1 / (1 + np.exp(-A @ w)); w += .05 * (A.T @ (b - p) / len(b) - 1e-3 * w)
raw = np.r_[w[:-1] / sd, w[-1] - (w[:-1] * mu / sd).sum()]; print("weights", np.round(raw, 4).tolist())
p = 1 / (1 + np.exp(-Z @ w))
for nme, s in (("tuning clips", 0), ("test clips", 1)):
    q, y = p[S == s], Y[S == s]; print(nme, len(q), "notes; right overall", round(y.mean(), 3))
    for lo, hi in ((0, .6), (.6, .75), (.75, .85), (.85, 1.01)):
        z = (q >= lo) & (q < hi); print(f"   score {lo}-{min(hi,1)}: {z.sum()} notes, {y[z].mean() if z.any() else 0:.2f} right")
pr = json.load(open(R / "data/saraga/meta.json")); rng = np.random.default_rng(0); hit = ch = tot = 0; Q = []
for k, d in T.items():
    if not k.startswith("saraga"): continue
    me = pr[int(k.split("|")[2])]; pc = 69 + 12 * np.log2(me["sa_hz"] / 440); midi = np.array([np.nan if v is None else v for v in d["midi"]]); x = M.load(str(R / "data/saraga" / me["file"]), 0, 60)
    n, c = M.cut_viterbi(midi, None, .01, x)
    for a, L, t in me["phrases"]: Q.append((t, [M.SARGAM[int(round(q[2] + c / 100 - pc)) % 12] for q in n if q[1] > a and q[0] < a + L]))
tot = sum(len(t) for t, _ in Q); hit = sum(score.lcs(t, q) for t, q in Q)
ch = np.mean([sum(score.lcs([M.SARGAM[(M.SARGAM.index(z) + sh) % 12] for z in t], q) for t, q in Q) for sh in range(1, 12)])
print(f"Saraga: {hit}/{tot} labelled svaras found in order; with Sa deliberately wrong (mean of 11 shifts) {ch:.0f}/{tot}")
