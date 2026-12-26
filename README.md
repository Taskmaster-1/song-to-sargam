# Song to sargam

Turns a recording of one singer or one harmonium into sargam on a harmonium keyboard, with slow-down, repeat and play-along.

![Sargam falling onto a harmonium keyboard](shots/desktop-voice.png)

    ./setup.sh        once: downloads the note reader and Python packages (needs uv)
    ./start.sh        then open http://127.0.0.1:5303   (Ctrl+C to stop)

Everything runs locally; recordings are not saved or sent.

## Result
Note scores: a note counts when the key is right (50 cents) and it starts within 150 ms. P = written notes that are right, R = real notes found.

| Sound | Reader | P | R | F1 |
|---|---|---|---|---|
| REAL solo singing, 20 unseen clips (not Indian classical) | pitch tracking + note model (used) | 81 | 75 | 78 |
| | plain pYIN baseline | 74 | 69 | 71 |
| | a second human listener | 88 | 75 | 81 |
| same, the 9 clips the model also ran | pitch tracking + note model / Dettato | 81 / 85 | 77 / 68 | 79 / 75 |
| REAL reed notes (accordion) joined into tunes by us, 2 clips | Dettato (used) / pYIN | 100 / 100 | 100 / 92 | 100 / 96 |
| the same with synthetic tanpura + tabla, 2 clips | Dettato / pYIN + note model | 17 / 49 | 20 / 57 | 19 / 53 |
| SYNTHETIC harmonium: plain, fast, held Sa, 2 each | Dettato | 100 | 100 | 100 |
| SYNTHETIC harmonium + tanpura + tabla, 2 clips | Dettato | 48 | 52 | 50 |
| SYNTHETIC voice, long meend (0.3 s slides), 2 clips | pitch tracking + note model | 59 | 52 | 55 |

At a strict 50 ms, real singing is 68 / 64 / 66 (second human 81 / 68 / 74). Full tables: `eval/results.txt`.

- Held-Sa harmonium first scored 0 because our own one-line step kept the drone. Fixed, then 100 on three fresh seeds (`eval/fresh_results.txt`).
- Real khyal with accompaniment (Saraga, 12 recordings, 54 hand-labelled phrases, Sa given): 155 of 170 labelled svaras found in order; about 62 with Sa deliberately wrong. The reader wrote 493 svaras there and the labels are shorthand, so its wrong notes could NOT be counted.
- Sa: first guess right on 7 of 12 real khyal recordings, in the first three on 12 of 12. So the page offers three and asks.
- Sureness on unseen singing: notes scored above 0.85 were 92% right, below 0.6 were 46% right. The page dashes notes under 0.7. The harmonium reader's sureness was not checked this way.

## Works / does not
Works: solo voice with small slides, solo harmonium, a held Sa on the harmonium. Does not: tanpura or tabla behind a harmonium, long meend, full songs. One minute is read at a time. Singing takes seconds; harmonium takes roughly the length of the clip on 2 CPU threads.

## Checks
With the server running: `cd tests && npm ci && npx playwright-core install chromium && cd .. && node tests/check.mjs` (headless, muted). Accuracy: `eval/predict.py track|neural`, `eval/score.py`, `eval/confidence.py`, `eval/fresh.py`. Note-model numbers were chosen on even-numbered voice clips; odd ones are the test. The accuracy scripts need the datasets below in `data/`, which is not in this repository.

## Sources and licences
Our own code is MIT licensed (`LICENSE`). `samples/voice.wav` is clip 9 of vocadito, CC BY 4.0. The other recordings and the model files are not stored here.

| What | Licence |
|---|---|
| Dettato code (commit 097b0bd) and the transcriber + evidence weights, safetensors: github.com/kobimusic/dettato | Apache-2.0. Its grouper and drum models (some non-commercial training data) are neither downloaded nor used |
| vocadito, zenodo.org/records/5578807 (test clips; clip 9 is the built-in sample) | CC BY 4.0 |
| TinySOL accordion notes, zenodo.org/records/3685367 | CC BY 4.0 |
| Saraga Hindustani 1.5, zenodo.org/records/4301737 (first ~80 s of 12 recordings, testing only, never ship) | CC BY-NC-SA 4.0 |
| Two short harmonium clips, Wikimedia Commons: "Harmonium (C Major).wav", "C1 cis1 harmonium.ogg" | CC BY-SA 4.0, CC BY-SA 3.0 |
| librosa ISC; PyTorch, numpy, scipy, soundfile BSD; soxr LGPL-2.1; safetensors, playwright-core Apache-2.0; mir_eval MIT | |
| Harmonium sample tune, synthetic test sounds, page and drawings | made here |
