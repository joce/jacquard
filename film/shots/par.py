"""starts several Blenders side by side inside one turn of the GPU queue: par.py n blender ... todo-list ..."""
import subprocess, sys
from pathlib import Path
n = int(sys.argv[1]); cmd = sys.argv[2:]; i = cmd.index("--") + 3; fr = Path(cmd[i]).read_text().split(","); ps = []
block = 6                                             # neighbouring frames stay together, so that held poses are not sent twice
for k in range(n):
    mine = [f for j, f in enumerate(fr) if (j // block) % n == k]
    if not mine: continue
    p = Path(cmd[i] + f".{k}"); p.write_text(",".join(mine)); c = list(cmd); c[i] = str(p)
    ps.append(subprocess.Popen(c, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace"))
outs = [p.communicate()[0] for p in ps]
for o in outs: print(o)
if any("[run] done" not in o for o in outs): print("[par] one of them FAILED"); sys.exit(1)
