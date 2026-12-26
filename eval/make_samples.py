"""The two built-in samples. voice: vocadito clip 25 (CC BY 4.0, an odd-numbered test clip). harmonium: made by computer here."""
import sys, shutil
from pathlib import Path
import numpy as np, soundfile as sf
R = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R / "app"), str(R / "eval")]
import synth
shutil.copy(R / "data/vocadito/Audio/vocadito_9.wav", R / "samples/voice.wav")
S = [0, 2, 4, 6, 7, 9, 11, 12]; seq = [(0, 1), (2, .5), (4, .5), (6, .5), (7, 1.5), (9, .5), (7, .5), (6, .5), (4, 1), (2, .5), (4, .5), (2, .5), (0, 1.5), (-1, .5), (2, .5), (4, 1), (6, .5), (9, .5), (11, .5), (12, 1.5), (11, .5), (9, .5), (7, .5), (6, .5), (4, .5), (2, .5), (0, 2)]
t, N = .5, []
for d, b in seq: N.append([t, t + b * .55, 61 + d]); t += b * .55
rng = np.random.default_rng(3); y = synth.harmonium(N, t + .6, rng); sf.write(R / "samples/harmonium.wav", (y / np.abs(y).max() * .7).astype("float32"), 16000, subtype="PCM_16")
