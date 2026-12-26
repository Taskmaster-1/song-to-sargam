"""Checks on seeds and settings not used while building: held Sa drone, crowded warning, window overlap, sureness under accompaniment."""
import json, sys
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "eval")]
import melody as M, synth, score
def go(name, x, t):
    r = M.read(x, "harmonium"); e = [(a, b, p + r["cents"] / 100, c) for a, b, p, c in r["notes"]]; f = score.prf(t, e, .15)
    print(f"{name}: right {f[0]:.2f} found {f[1]:.2f}, crowded warning {r['crowded']}, marked sure {np.mean([n[3] >= .7 for n in e]):.2f}", flush=True)
for c, ss in (("harmonium + held Sa", (21, 22, 23)), ("harmonium", (21,)), ("harmonium + tanpura + tabla", (21,))):
    for s in ss: x, t, _ = synth.case(c, s); go(f"{c} seed {s}", x, t)
d = json.load(open(R / "eval/cache/neural.json"))
for k in ("real|solo voice (vocadito)|35", "assembled|accordion notes|1"):
    x = dict(__import__("predict").items())[k]()[0]; q = M.neural(x, .25); a, b = d[k]["raw"], q["raw"]
    g = d[k]["truth"]; sc = lambda n, c: score.prf(g, [(u, v, p + c / 100, z) for u, v, p, z in M.one_line(n)], .15)[2]
    print(k, "F at half overlap", round(sc(a, d[k]["cents"]), 3), "at shipped overlap", round(sc(b, q["cents"]), 3), flush=True)
# the drone rule must not change earlier single-tune results
for k, v in d.items():
    if v["truth"] and ("tabla" not in k): 
        f = score.prf(v["truth"], [(u, w, p + v["cents"] / 100, z) for u, w, p, z in M.one_line(v["raw"])], .15)[2]
        if "held" in k or f < .9: print("  ", k, round(f, 2))
