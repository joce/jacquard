"""The whole loom through one slow pick, with three insets in step."""
from .base import *
c = Clock("s08"); w = c.w
N0 = 438
P = Flow((0, 0), (w(3, "foot") - .05, 0), (w(3, "down", end=True), .04), (w(3, "rise") + .5, .115), (w(3, "next") - .2, .125), (w(3, "place", end=True), .25), (w(3, "shed") - .3, .27), (w(3, "opens", end=True) + .3, .372), (w(4, "shuttle") - .25, .385), (w(4, "crosses", end=True) + .1, .55), (w(5, "foot") - .1, .59), (w(5, "up") + .2, .625), (w(5, "threads"), .675), (w(5, "down") + .3, .705), (w(5, "reed"), .72), (w(5, "beats"), .75), (w(5, "beats") + 1.0, .84), (w(6, "against"), .97), (c.dur, 1.0))


def loom_phase(t):
    return N0 + P(t)


K = Cam.key
IN = {"treadle": w(3, "foot") - 1.7, "machine": w(3, "foot") - 1.4, "shed": w(3, "foot") - 1.1}
# which inset is the large one, from when
STAGE = [(0, "treadle"), (w(3, "chosen") - .35, "machine"), (w(3, "down", 2) - .35, "shed"), (w(5, "foot") - .45, "treadle"), (w(5, "weights") - .1, "shed"), (w(6, "and") - .4, "machine")]
CAM = Flow((0, K((-.05, .30, 1.74), 17, 4, 3.8, 21)), (w(2, "before"), K((-.05, .30, 1.74), 13, 4, 3.55, 21)), (IN["treadle"] + 1.2, K((1.62, .30, 1.78), 10, 4, 3.55, 21)), (c.dur, K((1.62, .30, 1.78), 7, 4, 3.45, 21)))


def stage(t):
    """for every inset 0..1: how large it stands (1 = the large place)."""
    out = {n: 0.0 for n in IN}
    for i, (t0, n) in enumerate(STAGE):
        out[n] = max(out[n], heavy(t0, t0 + .8, t) if i else 1.0) if t >= t0 else out[n]
        for m in out:
            if m != n and t >= t0: out[m] *= 1 - heavy(t0, t0 + .8, t)
    return out


class SHOT(Shot):
    def build(self):
        self.L = build.build_loom(deck=deck("flowers-and-leaves")); self.day(); self.foot_light(); self.ex = self.sc.view_settings.exposure; mats.set_glow(.55)

    def on_view(self, v):
        for n in ("MachineFrameFront", "LoomFrameStandFront", "GriffeFront", "CardBattenFront"):
            self.L.ob[n].hide_render = v == "machine"
        self.L.ob["Bench"].hide_render = v == "treadle"
        vs = self.sc.view_settings; vs.exposure = self.ex if v == "main" else self.ex - .35

    def at(self, t, f):
        self.pose(loom_phase(t), show="state" if t > w(2, "choice") else None); self.cam(CAM(t))
        L = self.L; r = np.clip(L.push / 9, 0, 1) * (t > w(2, "choice")) * .15
        for n in ("Hooks", "Needles", "Springs"): L.cloud[n].set(push=r)
        W, H = self.qv["size"]; sz = (int(W * .56) // 2 * 2, int(H * .62) // 2 * 2)
        self.state.update(phase=loom_phase(t), insets={k: smooth(v, v + .7, t) for k, v in IN.items()}, stage=stage(t))
        if t > IN["machine"]: self.cam(K(uvw(95, 300, -175), -9, 6, .36, 60), "machine", size=sz)
        if t > IN["shed"]: self.cam(K((-.30, .13, 1.0), -72, 9, .34, 45), "shed", size=sz)
        if t > IN["treadle"]: self.cam(K((.14, -.22, .24), -20, 15, .60, 32), "treadle", size=sz)
