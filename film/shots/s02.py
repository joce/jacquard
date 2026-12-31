"""One pick, with 24 thick threads, seen from the side."""
from .base import *
c = Clock("s02"); w = c.w
N0 = 24
P = Flow((0, 0), (w(2, "lift") - .35, 0), (w(2, "them", end=True) + .1, .20), (w(2, "opens") + .3, .36), (w(2, "throws") - .05, .378), (w(2, "gap", 2, True) + .55, .555), (w(3, "threads") - .1, .60), (w(3, "down", end=True) + .1, .895), (w(3, "home"), .93), (w(3, "in", end=True), 1.0), (w(4, "which") - .1, 1.0), (c.dur - .2, 1.36))
REED = Flow((0, .60), (w(3, "reed") - .15, .60), (w(3, "beats") + .05, .75), (c.dur, .75))      # the threads come down first, then the hand swings the reed
CUT = w(2, "the", 3) + .05                           # the weaver throws: a wider picture, now with reed and shuttle


def reed_phase(t):
    return REED(t) if t < w(4, "which") - .2 else None


def loom_phase(t):
    return N0 + P(t)


K = Cam.key
CAM = Track((0, K((.005, -.03, 1.0), -41, 32, .30, 50)), (w(1, "these") - .5, K((0, -.02, 1.0), -46, 30, .27, 50), "smooth"), (w(1, "warp") + .5, K((0, .36, .99), -66, 17, .62, 50)), (w(1, "loom", end=True), K((0, .36, .99), -68, 16, .60, 50)), (w(2, "lift") + .4, K((0, .20, 1.0), -72, 8, .42, 50)),
            (w(2, "shed"), K((0, .13, 1.0), -74, 7, .38, 50)), (CUT - .002, K((0, .13, 1.0), -74, 7, .37, 50)), (CUT - .001, K((-.03, .13, .99), -56, 17, .62, 45), "cut"), (w(2, "carries"), K((-.02, .13, .99), -58, 16, .58, 45)), (w(2, "weft") + .2, K((0, .12, 1.0), -68, 11, .40, 50)), (w(3, "reed") - .2, K((0, .12, 1.0), -74, 8, .40, 50)), (w(3, "home") + .5, K((0, .06, 1.0), -68, 13, .27, 50)), (w(3, "in", end=True), K((0, .02, 1.0), -62, 18, .17, 50)),
            (w(4, "pick") + .4, K((0, -.01, 1.0), -50, 32, .20, 50)), (w(4, "next"), K((0, -.012, 1.0), -45, 34, .19, 50), "smooth"), (w(4, "which") + 1.2, K((0, .10, 1.0), -66, 14, .36, 50)))


class SHOT(Shot):
    def build(self):
        d = deck("little-flower"); d.repeats = 1; self.d = d
        self.L = build.build_loom(parts=("room", "loom", "harness", "warp", "cloth", "hooks"), deck=d); self.day(sun=13, fill=1.5)

    def jump(self, a, b):
        return (a < CUT) != (b < CUT)

    def at(self, t, f):
        self.L.weft_to = 3.0 if t < CUT else None                    # without the shuttle the weft runs out of the picture from the last line's edge
        self.pose(loom_phase(t), reed_phase(t)); L = self.L; self.blur(4 if CUT < t < w(4, "that") else 0)
        n, p = split(loom_phase(t)); y = L.end_y
        k = smooth(w(2, "lift") - .3, w(2, "them"), t)
        up = np.flatnonzero(L.end_lift > .02)
        i = int(up[len(up) // 2]) if len(up) else 10
        self.cam(CAM(t))
        for o in (L.ob["Sley"], L.ob["Shuttle"], L.cloud["Weft"].ob): o.hide_render = t < CUT      # out of the picture until the weaver throws
        sh = L.ob["Shuttle"]; sh_w = np.array(L.ob["Sley"].matrix_basis @ sh.matrix_basis.translation)
        self.mark("warp", (L.end_x[2], .56, .985)); self.mark("shed", (0, .16, 1.0)); self.mark("shuttle", sh_w + (0, 0, .02)); self.mark("fell", (0, 0, 1.0))
        a = D.sley_angle(L.frame["reed"] * D.MM); r = L.frame["reed"] * D.MM
        self.mark("reed", (-.05, r, 1.045)); self.mark("weft", (L.cloth_w / 2 * -.2, min(.12, r * .5), 1.0)); self.mark("line", (0, -.003, 1.002))
        self.mark("selv0", (-L.edge_w, -.001, 1.002)); self.mark("selv1", (L.edge_w, -.001, 1.002)); self.state["phase"] = loom_phase(t); self.state["reed"] = r
