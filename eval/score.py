"""Score cached notes. Usage: score.py [dev]   (dev = only the even-numbered voice clips used for tuning)"""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np, mir_eval
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "eval")]
import melody as M, predict
DEV = "dev" in sys.argv; hz = lambda p: 440 * 2 ** ((np.asarray(p, float) - 69) / 12)

def prf(ref, est, tol):
    if not len(ref) or not len(est): return (0., 0., 0.)
    r, e = np.array([n[:3] for n in ref], float), np.array([[max(0, n[0]), n[1], n[2]] for n in est], float)
    return mir_eval.transcription.precision_recall_f1_overlap(r[:, :2], hz(r[:, 2]), e[:, :2], hz(e[:, 2]), onset_tolerance=tol, pitch_tolerance=50, offset_ratio=None)[:3]

def readings(key, tr, ne, x):
    out = {}
    if tr:
        midi = np.array([np.nan if v is None else v for v in tr["midi"]]); vp = np.array(tr["vp"])
        n, c = M.cut_naive(midi, .01, x); out["pYIN, plain"] = [(a, b, p + c / 100, q) for a, b, p, q in n]
        n, c = M.cut_viterbi(midi, vp, .01, x); out["pYIN + note model"] = [(a, b, p + c / 100, q) for a, b, p, q in n]
    if ne:
        for k in ("raw", "repaired"): out[f"Dettato {k}, one line"] = [(a, b, p + ne["cents"] / 100, q) for a, b, p, q in M.one_line(ne[k])]
        out["Dettato raw, all notes"] = [(a, b, p + ne["cents"] / 100, q) for a, b, p, q in ne["raw"]]
    return out

def lcs(a, b):
    D = np.zeros((len(a) + 1, len(b) + 1), int)
    for i, p in enumerate(a):
        for j, q in enumerate(b): D[i + 1, j + 1] = D[i, j] + 1 if p == q else max(D[i, j + 1], D[i + 1, j])
    return int(D[-1, -1])

if __name__ == "__main__":
    load = lambda n: json.load(open(p)) if (p := R / f"eval/cache/{n}.json").exists() else {}
    T, N = load("track"), load("neural"); mk = dict(predict.items()); res = defaultdict(lambda: defaultdict(list)); sa = defaultdict(list); ph = defaultdict(list)
    meta = json.load(open(R / "data/saraga/meta.json"))
    for key, d in T.items():
        g, k, s = key.split("|"); x = mk[key]()[0]
        if g == "real" and (int(s) % 2 == 0) != DEV: continue
        if DEV and g != "real": continue
        rd = readings(key, d, N.get(key), x)
        if d["truth"]:
            for m, est in rd.items():
                res[(g, k)][m].append((*prf(d["truth"], est, .05), *prf(d["truth"], est, .15)))
                if g == "real" and key in N: res[(g, k + ", clips the model also ran")][m].append((*prf(d["truth"], est, .05), *prf(d["truth"], est, .15)))
        if g == "real":
            a2 = [(float(a), float(a) + float(dd), 69 + 12 * np.log2(float(h) / 440)) for a, h, dd in csv.reader(open(R / f"data/vocadito/Annotations/Notes/vocadito_{s}_notesA2.csv"))]
            res[(g, k)]["second human listener"].append((*prf(d["truth"], a2, .05), *prf(d["truth"], a2, .15)))
        if d["sa"] is not None:
            for m in ("pYIN + note model", "Dettato raw, one line"):
                if m in rd: o = [p for p, _ in M.find_sa(rd[m], x)]; sa[(g, m)].append((o[0] == d["sa"], d["sa"] in o[:3]))
        if g == "saraga":
            me = meta[int(s)]; pc = 69 + 12 * np.log2(me["sa_hz"] / 440)
            for m in ("pYIN + note model", "Dettato raw, one line"):
                if m not in rd: continue
                o = [p for p, _ in M.find_sa(rd[m], x)]; ds = [min(abs((p - pc + 6) % 12 - 6) for p in o[:q]) for q in (1, 3)]; sa[(g, m)].append((ds[0] <= .6, ds[1] <= .6))
                for a, L, txt in me["phrases"]:
                    if a + L > d["seconds"] or (key in N and a + L > N[key]["seconds"] and "Dettato" in m): continue
                    q = [M.SARGAM[int(round(n[2] - pc)) % 12] for n in rd[m] if n[1] > a and n[0] < a + L]; q = [c for i, c in enumerate(q) if i == 0 or c != q[i - 1]]
                    l = lcs(txt, q); ph[m].append((l, len(txt), len(q), key in N and a + L <= N[key]["seconds"]))
    print(f"{'':58s}{'n':>3} | 50 ms: P   R   F | 150 ms: P   R   F")
    for gk, ms in res.items():
        print("/".join(gk))
        for m, v in ms.items(): a = np.mean(v, 0) * 100; print(f"   {m:55s}{len(v):3d} |     {a[0]:4.0f}{a[1]:4.0f}{a[2]:4.0f} |      {a[3]:4.0f}{a[4]:4.0f}{a[5]:4.0f}")
    print("\nSa: first guess right / in first three")
    for (g, m), v in sa.items(): print(f"   {g:10s}{m:25s} {sum(a for a, _ in v)}/{len(v)}   {sum(b for _, b in v)}/{len(v)}")
    print("\nSaraga phrases, Sa given: labelled svaras found in order / written svaras that are in the label")
    for m, v in ph.items():
        for lab, w in (("all", v), ("same phrases as model", [q for q in v if q[3]])):
            if w: print(f"   {m:25s}{lab:24s} phrases {len(w):3d}  found {sum(q[0] for q in w)}/{sum(q[1] for q in w)}   written {sum(q[2] for q in w)}")
