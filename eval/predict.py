"""Run both readers over the fixed test list and cache their notes. Usage: predict.py track|neural"""
import glob, json, os, sys, time, csv
from pathlib import Path
import numpy as np
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "eval")]
import melody as M, synth, soundfile as sf, soxr
C = R / "eval" / "cache"; C.mkdir(exist_ok=True)

def accordion(seed, extra):
    """Real recorded free-reed notes (TinySOL accordion), joined into a melody I chose. The notes are real, the playing is not."""
    N, sa, _, rng = synth.case("harmonium", 50 + seed, notes_only=True); y = np.zeros(14 * 16000)
    nm = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    for a, b, p in N:
        fs = sorted(glob.glob(str(R / f"data/accordion/Acc-ord-{nm[p % 12]}{p // 12 - 1}-mf-*.wav"))); x, r = sf.read(fs[int(rng.integers(len(fs)))])
        x = soxr.resample(x if x.ndim == 1 else x.mean(1), r, 16000); x = x / np.abs(x).max()
        s = int(np.argmax(np.abs(x) > .1)); d = int((b - a + .04) * 16000); x = x[s:s + d].copy(); x[-640:] *= np.linspace(1, 0, 640)[-len(x):]
        i = int(a * 16000); x = x[:len(y) - i]; y[i:i + len(x)] += x
    if extra: y = synth.mix(y, [(synth.tanpura(sa, 14, rng), -8), (synth.tabla(sa, 14, rng), -6)])
    return (y / np.abs(y).max() * .8).astype(np.float32), N, sa % 12

def items():
    for k in synth.CASES:
        for s in (1, 2): yield f"synthetic|{k}|{s}", (lambda k=k, s=s: synth.case(k, s))
    for s in (1, 2): yield f"assembled|accordion notes|{s}", (lambda s=s: accordion(s, False))
    for s in (3, 4): yield f"assembled|accordion notes + tanpura + tabla|{s}", (lambda s=s: accordion(s, True))
    for i in range(1, 41):
        def f(i=i):
            g = [(float(a), float(a) + float(d), 69 + 12 * np.log2(float(h) / 440)) for a, h, d in csv.reader(open(R / f"data/vocadito/Annotations/Notes/vocadito_{i}_notesA1.csv"))]
            return M.load(str(R / f"data/vocadito/Audio/vocadito_{i}.wav")), g, None
        yield f"real|solo voice (vocadito)|{i}", f
    p = R / "data/saraga/meta.json"
    for k, m in enumerate(json.load(open(p)) if p.exists() else []):
        yield f"saraga|{m['title']}|{k}", (lambda m=m: (M.load(str(R / "data/saraga" / m["file"]), 0, 60), None, None))

if __name__ == "__main__":
    which = sys.argv[1]; SHORT = {7, 9, 11, 15, 25, 27, 29, 31, 35}          # odd vocadito ids no longer than 20 s
    out = C / f"{which}.json"; db = json.load(open(out)) if out.exists() else {}
    for key, make in items():
        if key in db: continue
        g, k, s = key.split("|")
        if which == "neural" and g == "real" and int(s) not in SHORT: continue
        x, truth, sa = make()
        if which == "neural" and g == "saraga":
            if int(s) >= 6: continue
            x = x[:30 * 16000]
        t = time.time()
        if which == "neural":
            r = M.neural(x, hop_frac=.5); d = {k2: np.array(v, float).tolist() if k2 != "cents" else v for k2, v in r.items()}
        else:
            m, vp, h = M.pitch_curve(x); d = dict(midi=[None if np.isnan(v) else round(float(v), 3) for v in m], vp=np.round(vp, 3).tolist())
        d.update(truth=None if truth is None else [list(map(float, n)) for n in truth], sa=sa, seconds=len(x) / 16000, took=time.time() - t)
        db[key] = d; json.dump(db, open(out, "w")); print(key, round(d["seconds"]), "s took", round(d["took"], 1), flush=True)
