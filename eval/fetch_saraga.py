"""Fetch only the opening ~75 s of 12 Saraga Hindustani recordings (CC BY-NC-SA 4.0), for local testing. Usage: fetch_saraga.py ANNOTATIONS_DIR OUT_DIR"""
import glob, json, os, sys
from remote_zip import open_zip
ann, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
rows, seen = [], set()
for f in sorted(glob.glob(ann + "/**/*mphrases*", recursive=True)):          # rule fixed in advance: >= 3 phrases in the first 60 s,
    ph = [l.split("\t") for l in open(f, encoding="utf8") if l.strip()]       # at most 3 recordings per singer
    ph = [(float(l[0]), float(l[2]), l[-1].strip()) for l in ph if l[-1].strip().isalpha()]
    ph = [p for p in ph if p[0] + p[1] < 60]; who = f.split("/")[-3].split(" by ")[-1]
    if len(ph) < 3 or sum(w == who for w, *_ in rows) >= 3: continue
    ct = f.replace("mphrases-manual", "ctonic")
    if os.path.exists(ct): rows.append((who, f, float(open(ct).read().split()[0]), ph))
rows = rows[:12]; z = open_zip("https://zenodo.org/api/records/4301737/files/saraga1.5_hindustani.zip/content")
names = z.namelist(); meta = []
for k, (who, f, sa, ph) in enumerate(rows):
    tail = "/".join(f.split("/")[-3:]).replace(".mphrases-manual.txt", ".mp3.mp3")
    n = next(x for x in names if x.endswith(tail) and "MACOSX" not in x); p = f"{out}/{k:02d}.mp3"
    if not os.path.exists(p):
        with z.open(n) as r: d = r.read(3_300_000)
        open(p, "wb").write(d)
    meta.append(dict(file=f"{k:02d}.mp3", title=tail.split("/")[-2], singer=who, sa_hz=sa, phrases=ph)); print(k, tail.split("/")[-2], who, sa, len(ph), flush=True)
json.dump(meta, open(out + "/meta.json", "w"), indent=1)
