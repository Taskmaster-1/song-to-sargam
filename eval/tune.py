"""Pick the note model's four numbers on the even-numbered voice clips plus fresh synthetic seeds (never the test ones)."""
import itertools, json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "eval")]
import melody as M, synth, score
T = json.load(open(R / "eval/cache/track.json")); D = []
for k, d in T.items():
    if k.startswith("real") and int(k.split("|")[2]) % 2 == 0:
        x = M.load(str(R / f"data/vocadito/Audio/vocadito_{k.split('|')[2]}.wav")); D.append(("real", np.array([np.nan if v is None else v for v in d["midi"]]), x, d["truth"]))
for c in ("voice, long meend", "voice, kan and gamak", "harmonium, fast"):
    for s in (11, 12):
        x, t, _ = synth.case(c, s); D.append((c, M.pitch_curve(x)[0], x, t))
out = []
for sg, sw, sl, md in itertools.product((.25, .35, .5), (4, 6, 9, 13), (.05, .15, .35), (.06, .09)):
    a = [(g, score.prf(t, [(p, q, r + c / 100) for p, q, r, _ in n], .1)[2]) for g, m, x, t in D for n, c in [M.cut_viterbi(m, None, .01, x, sigma=sg, switch=sw, slope_cost=sl, min_dur=md)]]
    re, sy = np.mean([f for g, f in a if g == "real"]), np.mean([f for g, f in a if g != "real"]); out.append((.7 * re + .3 * sy, re, sy, sg, sw, sl, md))
for o in sorted(out, reverse=True)[:8]: print([round(float(v), 3) for v in o])
print("now", [[round(float(v), 3) for v in o] for o in out if o[3:] == (.35, 9, .35, .09)])
