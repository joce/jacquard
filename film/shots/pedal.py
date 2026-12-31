"""Not a shot of the film: the pedal with the weaver's foot at 400 phases of one pick, used as a small picture in s05 and s07.
run: uv run python gpu.py -- blender -b --factory-startup -noaudio -P shots/run.py -- pedal final <list> 100 render"""
from .base import *
if bpy:
    from loomlib import weaver
N = 400
K = Cam.key


class SHOT(Shot):
    def __init__(self, sid, qual):
        super().__init__("s05", "true" if qual == "true" else "final"); self.dir = FILM / "renders" / ("pedal_true" if qual == "true" else "pedal"); self.dir.mkdir(parents=True, exist_ok=True)

    def build(self):
        self.L = build.build_loom(deck=deck("flowers-and-leaves")); weaver.build(self.L); self.day(); self.foot_light(); bpy.data.lights["Foot"].energy *= 1.7; self.fade(0, "Bench")

    def at(self, t, f):
        p = f / N; self.pose(100 + p); weaver.pose(self.L, p); self.cam(K((.115, -.30, .245), 30, 9, .62, 40), size=(720, 528)); self.state["phase"] = p
