"""Look tests. One turn of the GPU per call:
  uv run python gpu.py -- blender -b --factory-startup -P lookdev/lookdev.py -- <what> <CYCLES|EEVEE> [samples]
what: wide, section, macro (stills with times), phases_front, phases_side, phases_wide (contact sheets for the check)"""
import sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import bpy, numpy as np
from loomlib import bake, build, light, mats, pose, dims as D, deck as DK
what, engine, *rest = sys.argv[sys.argv.index("--") + 1:]
OUT = Path(r"C:\code\jacquard\film\lookdev"); DECKS = Path(r"C:\code\jacquard\shared\decks")
flowers = DK.load(DECKS / "flowers-and-leaves.deck.json")
build.reset(); sc = bpy.context.scene
fast = engine == "EEVEE" and what not in ("section", "phases_front")
if fast or what == "macro" or what == "phases_side": mats.MODE = "tiled"
n = (D.OX, D.OY - .178, D.OZ)
if what == "wide":
    L = build.build_loom(deck=flowers); light.workshop_light(exposure=0)
    cam = ((2.35, -3.2, 1.55), (-.18, .45, 1.95), 24); ph = .45; spp = 24
elif what in ("section", "phases_front"):
    L = build.build_loom(parts=("machine", "hooks", "needles", "harness", "chain"), columns=8, deck=DK.random_deck(24, seed=4)); light.section_light()
    cam = ((n[0] + .10, n[1] - 1.0, n[2] + .30), (n[0] + .115, n[1], n[2] + .215), 60, 8); ph = .20; spp = 48
elif what == "macro":
    L = build.build_loom(parts=("loom", "harness", "warp", "cloth"), deck=flowers, yarn=(260, 90)); light.workshop_light(exposure=0)
    cam = ((.030, -.085, 1.055), (.0, -.004, 1.0), 60, 8); ph = .45; spp = 32
else:
    L = build.build_loom(deck=flowers, room_front=False); light.workshop_light(exposure=.2)
    cam = ((1.2, .10, 1.07), (0, .15, 1.0), 36) if what == "phases_side" else ((2.35, -3.2, 1.55), (-.18, .45, 1.95), 24); spp = 16
if fast: bake.use_light(L)
if rest: spp = int(rest[0])
if what.startswith("phases"):
    light.settings(engine, spp, percent=50 if what != "phases_wide" else 34); light.camera(*cam)
    for p in (0, .12, .18, .25, .34, .45, .75, .83):
        pose.pose(L, p, 7, show="state", show_columns=[1]) if what == "phases_front" else pose.pose(L, p, 105)
        sc.render.filepath = str(OUT / "phases" / f"{what}_{p:.2f}.png"); bpy.ops.render.render(write_still=True)
else:
    light.settings(engine, spp); light.camera(*cam); ts = []
    for k in range(3):
        t = time.time(); pose.pose(L, ph + .002 * k, 105); sc.render.filepath = str(OUT / f"{what}_{engine.lower()}_{k}.png"); bpy.ops.render.render(write_still=True); ts.append(time.time() - t)
    for k in (0, 1):                                   # keep the last one
        (OUT / f"{what}_{engine.lower()}_{k}.png").unlink(missing_ok=True)
    (OUT / f"{what}_{engine.lower()}_2.png").replace(OUT / f"{what}_{engine.lower()}.png")
    line = f"{what:8s} {engine:7s} {spp:3d} samples  1920x1080  first {ts[0]:5.1f} s, then {min(ts[1:]):4.2f} s per frame"
    print("LOOK", line, flush=True)
    with open(OUT / "timings.txt", "a", encoding="utf-8") as f: f.write(line + "\n")
