"""One pick, with 24 thick threads, seen from the side."""
from .base import *
c = Clock("s02"); w = c.w
N0 = 24
P = Flow((0, 0), (w(2, "lift") - .35, 0), (w(2, "them", end=True) + .1, .20), (w(2, "opens") + .3, .36), (w(2, "shuttle") - .1, .378), (w(2, "weft"), .46), (w(2, "gap", 2, True) + .1, .56),
         (w(3, "reed") - .5, .60), (w(3, "home"), .75), (w(3, "threads"), .765), (w(3, "down", end=True) + .1, .90), (w(3, "in", end=True), 1.0), (w(4, "which") - .1, 1.0), (c.dur - .2, 1.36))


def loom_phase(t):
    return N0 + P(t)


K = Cam.key
CAM = Track((0, K((0, -.02, 1.0), -46, 30, .27, 50)), (w(1, "these") - .5, K((0, -.02, 1.0), -46, 30, .27, 50)), (w(1, "warp") + .5, K((0, .36, .99), -66, 17, .62, 50)), (w(1, "loom", end=True), K((0, .36, .99), -68, 16, .60, 50)), (w(2, "lift") + .4, K((0, .20, 1.0), -72, 8, .42, 50)),
            (w(2, "shed"), K((0, .13, 1.0), -74, 7, .38, 50)), (w(2, "shuttle") - .1, K((0, .13, 1.0), -74, 7, .38, 50)), (w(2, "carries") + .3, K((-.10, .12, .99), -64, 15, .52, 45)), (w(2, "weft") + .2, K((0, .12, 1.0), -72, 9, .40, 50)), (w(3, "reed") - .2, K((0, .12, 1.0), -74, 8, .40, 50)), (w(3, "home") + .5, K((0, .06, 1.0), -68, 13, .27, 50)), (w(3, "in", end=True), K((0, .02, 1.0), -62, 18, .17, 50)),
            (w(4, "pick") + .4, K((0, -.01, 1.0), -50, 32, .20, 50)), (w(4, "next"), K((0, -.01, 1.0), -50, 32, .20, 50)), (w(4, "which") + 1.2, K((0, .10, 1.0), -66, 14, .36, 50)))


class SHOT(Shot):
    def build(self):
        d = deck("little-flower"); d.repeats = 1; self.d = d
        self.L = build.build_loom(parts=("room", "loom", "harness", "warp", "cloth", "hooks"), deck=d); self.day(sun=13, fill=1.5)

    def at(self, t, f):
        self.pose(loom_phase(t)); L = self.L
        n, p = split(loom_phase(t)); y = L.end_y
        k = smooth(w(2, "lift") - .3, w(2, "them"), t)
        up = np.flatnonzero(L.end_lift > .02)
        i = int(up[len(up) // 2]) if len(up) else 10
        self.cam(CAM(t)); self.fade(smooth(w(2, "called"), w(2, "shuttle") - .3, t), "Sley", "Shuttle"); self.fade(smooth(w(2, "called"), w(2, "shuttle") - .3, t) , "Weft")
        sh = L.ob["Shuttle"]; sh_w = np.array(L.ob["Sley"].matrix_basis @ sh.matrix_basis.translation)
        self.mark("warp", (L.end_x[2], .56, .985)); self.mark("shed", (0, .16, 1.0)); self.mark("shuttle", sh_w + (0, 0, .02)); self.mark("fell", (0, 0, 1.0))
        a = D.sley_angle(L.frame["reed"] * D.MM); r = L.frame["reed"] * D.MM
        self.mark("reed", (-.05, r, 1.045)); self.mark("weft", (L.cloth_w / 2 * -.2, min(.12, r * .5), 1.0)); self.mark("line", (0, -.003, 1.002))
        self.mark("selv0", (-L.cloth_w / 2, -.001, 1.002)); self.mark("selv1", (L.cloth_w / 2, -.001, 1.002)); self.state["phase"] = loom_phase(t); self.state["reed"] = r
