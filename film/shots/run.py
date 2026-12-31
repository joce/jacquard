"""Runs inside Blender: run.py -- shot quality listfile seconds render|data"""
import sys, time, importlib, traceback
from pathlib import Path
t0 = time.time()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sid, quality, lst, secs, mode = sys.argv[sys.argv.index("--") + 1:]
if quality == "final": secs = max(float(secs), 220)      # building the loom takes 18 s: longer turns waste less
try:
    S = importlib.import_module("shots." + sid).SHOT(sid, quality)
    fr = [int(x) for x in Path(lst).read_text().split(",")]
    S.setup(S.which(fr[0] / 24))
    t1 = time.time(); n = 0
    print(f"[run] {sid} built in {t1-t0:.1f}s", flush=True)
    for f in fr:
        S.do(f, pictures=mode == "render"); n += 1
        if time.time() - t0 > float(secs):
            break
    print(f"[run] done {sid}: {n} frames, {(time.time()-t1)/max(n,1):.2f}s each (pose {S.tpose/max(n,1):.2f}s)", flush=True)
except Exception:
    traceback.print_exc(); print("[run] FAILED", flush=True)
