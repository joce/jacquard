"""Render shots of the film. One Blender per batch, batches go through gpu.py so that others get their turn.

  uv run python render.py --shot s05 [--quality draft|final] [--frames a:b] [--step n] [--batch seconds] [--force]
  uv run python render.py --shot all ...           every shot, one after the other
  uv run python render.py --shot s05 --data        only write the anchor data (no pictures, no GPU queue)
"""
import argparse, os, subprocess, sys, time
from pathlib import Path

FILM = Path(__file__).resolve().parent
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
sys.path.insert(0, str(FILM))
from shots.timing import Clock, shots


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--shot", required=True); p.add_argument("--quality", default="draft")
    p.add_argument("--frames"); p.add_argument("--step", type=int, default=1); p.add_argument("--batch", type=float, default=100)
    p.add_argument("--force", action="store_true"); p.add_argument("--data", action="store_true")
    p.add_argument("--procs", type=int, default=1, help="Blenders side by side in one turn (most of the time is spent on the CPU)"); p.add_argument("--list", help="exact frames, comma separated")
    a = p.parse_args()
    for sid in shots() if a.shot == "all" else a.shot.split(","):
        n = Clock(sid[:3]).frames; d = FILM / "renders" / a.quality / sid
        lo, hi = (int(x) if x else y for x, y in zip((a.frames or ":").split(":"), (0, n)))
        want = [int(x) for x in a.list.split(",")] if a.list else list(range(lo, min(hi, n), a.step))
        ext = ".json" if a.data else ".png"
        if a.force:
            for f in want:
                (d / f"{f:05d}{ext}").unlink(missing_ok=True)
        fails = 0; t0 = time.time()
        while left := [f for f in want if not (d / f"{f:05d}{ext}").exists()]:
            lst = FILM / "build" / "director" / f"todo_{sid}_{a.quality}{'_data' if a.data else ''}_{os.getpid()}.txt"
            lst.parent.mkdir(parents=True, exist_ok=True); lst.write_text(",".join(map(str, left)))
            cmd = [BLENDER, "-b", "--factory-startup", "-noaudio", "-P", str(FILM / "shots" / "run.py"), "--",
                   sid, a.quality, str(lst), str(a.batch), "data" if a.data else "render"]
            if not a.data:
                if a.procs > 1 and len(left) > 8:
                    cmd = [sys.executable, str(FILM / "shots" / "par.py"), str(a.procs)] + cmd
                cmd = [sys.executable, str(FILM / "gpu.py"), "--"] + cmd
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            out = (r.stdout or "") + (r.stderr or "")
            for l in out.splitlines():
                if l.startswith(("[", "Traceback", "  File")) or "Error" in l:
                    print(l, flush=True)
            if "[run] done" in out and "[par] one" not in out and len([f for f in want if not (d / f"{f:05d}{ext}").exists()]) < len(left):
                fails = 0
            else:
                fails += 1; print(f"[render] {sid}: batch failed ({fails})", flush=True)
                if fails >= 2:
                    print(out[-1500:]); break
        print(f"[render] {sid} {a.quality}: finished in {time.time()-t0:.0f}s", flush=True)


main()
