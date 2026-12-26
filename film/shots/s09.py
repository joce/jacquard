"""One hook, three cords, three threads, three flowers."""
from .base import *
c = Clock("s09"); w = c.w
HOOK = 89                                           # 0-based: a place in the middle of the great rose (seen on the upper side)
N0 = 436
P = Flow((0, 0), (w(1, "so") + .1, 0), (w(1, "pulls") + .5, .38), (w(1, "cloth", end=True), .47), (w(2, "one"), .75), (w(2, "one") + .5, 1.0), (w(2, "made"), 1.0), (w(2, "times", end=True), 1.40), (w(2, "why"), 1.55), (c.dur, 2.1), ends=(0, None))


def loom_phase(t):
    return N0 + P(t)


K = Cam.key
CAM = Flow((0, K(uvw(150, 230, 40), 22, 16, .56, 50)), (w(1, "hooks"), K(uvw(150, 230, 60), 18, 13, .54, 50)), (w(1, "hook", 1) + .1, K(uvw(90, 250, -40), 14, 8, .40, 50)), (w(1, "cords") + .2, K((-.01, .40, 2.35), 9, 5, 1.05, 40)), (w(1, "spaced"), K((0, .33, 1.36), 3, 12, 1.0, 36)),
           (w(1, "cloth"), K((0, .10, 1.02), 0, 34, .64, 38)), (w(2, "one"), K((0, -.10, 1.0), 0, 52, .50, 42)), (c.dur, K((0, -.16, 1.0), 0, 60, .42, 45)))


class SHOT(Shot):
    def build(self):
        d = deck("flowers-and-leaves"); d.holes = d.holes.copy(); d.holes[N0:N0 + 2, HOOK // 8, HOOK % 8] = True
        self.L = build.build_loom(deck=d); self.day(); mats.set_glow(2.4); self.rnd = np.random.default_rng(3).random(400)
        self.ends = [HOOK + 400 * k for k in range(3)]

    def at(self, t, f):
        L = self.L; g = smooth(w(1, "so") - .1, w(1, "each") + .3, t); run = smooth(w(1, "pulls"), w(1, "three", 1) + .4, t); g2 = 1 - .55 * smooth(w(2, "that"), w(2, "repeats"), t)
        self.pose(loom_phase(t), glow_hooks={HOOK: g * g2}, glow_ends={e: run * g2 for e in self.ends})
        gone = smooth(w(1, "twelve"), w(1, "so") + .1, t); sh = self.rnd >= gone * 1.02; sh[HOOK] = True
        L.cloud["Hooks"].set(shown=sh); L.cloud["Needles"].set(shown=sh & (gone < .02)); L.cloud["Springs"].set(shown=sh & (gone < .02))
        self.seen(top=t < w(1, "spaced"), low=t > w(1, "cords"))
        a = 1 - .999 * smooth(.0, w(1, "hundred"), t); b = 1 - .999 * smooth(w(1, "to"), w(1, "spaced"), t)
        self.fade(a, "MachineFrameFront", "LoomFrameStandFront", "GriffeFront", "CardBattenFront"); self.fade(b, "LoomFrame", "Sley", "Shuttle")
        q = 1 - .72 * smooth(w(1, "twelve"), w(1, "each"), t) * (1 - smooth(w(1, "cloth") - .3, w(2, "one"), t)); self.dim(.35 + .65 * q, q)
        self.cam(CAM(t)); self.state["phase"] = loom_phase(t)
        for i, e in enumerate(self.ends):
            top = uvw(D.row_u(HOOK % 8 + 1) - 5, -160 + L.lift[HOOK], float(D.col_w(HOOK // 8 + 1)))
            for j, q_ in enumerate((top, (L.end_x[e], L.end_y[e], D.COMBER_Z), (L.end_x[e], L.end_y[e], D.MAIL_REST + L.end_lift[e]), (L.end_x[e], 0, 1.0))): self.mark(f"w{i}_{j}", q_, run)
            self.mark(f"t{i}", (L.end_x[e], .06, 1.0)); self.mark(f"b{i}", (L.end_x[e], .35, D.COMBER_Z)); self.mark(f"rose{i}", (L.end_x[e], -(loom_phase(t) - 139) * .0006, 1.0))
        self.mark("hook", uvw(D.row_u(HOOK % 8 + 1), 300 + L.lift[HOOK], float(D.col_w(HOOK // 8 + 1))))
