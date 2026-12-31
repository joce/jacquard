"""The small whole loom beside the two sawn-open pictures of s08 (they live in another scene)."""
from .base import *
from . import s08 as Z                               # after base, which has a Z of its own


class SHOT(Shot):
    def build(self):
        self.L = build.build_loom(deck=deck("flowers-and-leaves")); self.day(); self.foot_light(); mats.set_glow(.35); self.far_blue(Z.FAR)

    def at(self, t, f):
        L = self.pose(Z.loom_phase(t), Z.reed_phase(t), show="state")
        for n in ("Hooks", "Needles", "Springs"): L.cloud[n].set(push=np.clip(L.push / 9, 0, 1) * .35)
        W, H = self.qv["size"]; self.cam(Z.LOOM(t), size=(round(W * Z.SMALL / 2) * 2, H))
