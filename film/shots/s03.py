"""The problem: two choices for plain cloth, a new choice on every line for a flower, and the cords pulled by hand."""
from .base import *
c = Clock("s03"); w = c.w
PLAIN = 100                                        # cards of plain weave before the flower
DRAW = w(3, "before") - .75
P = Flow((0, 90), (w(1, "odd") - .45, 90), (w(1, "odd") + .5, 90.36), (w(1, "then") - .25, 90.9), (w(1, "even") - .1, 91.0), (w(1, "threads", 2) + .1, 91.36), (w(1, "two") - .1, 92), (w(1, "ever", end=True) + .6, 98), (w(2, "flower"), 100.2),
         (w(2, "line"), 103.1), (w(2, "different", end=True), 106), (w(2, "told"), 109.2), (w(2, "up"), 111.36), (w(2, "down"), 112.36), (w(2, "every", 2), 114), (DRAW + .1, 121), ends=(0, None))


def loom_phase(t):
    return P(t)


K = Cam.key
CAM = Track((0, K((.085, -.03, 1.0), -14, 46, .31, 50)), (w(1, "ever"), K((.085, -.03, 1.0), -14, 46, .31, 50)), (w(2, "different") + 1, K((.10, -.055, 1.0), -8, 55, .335, 50)), (DRAW, K((.10, -.055, 1.0), -8, 55, .335, 50)))
PULLS = [w(3, "pulled") - .4 + 1.12 * k for k in range(-2, 9)]


class SHOT(Shot):
    def which(self, t):
        return "draw" if t >= DRAW else "main"

    def build(self):
        if self.set == "draw":
            return self.build_draw()
        f = deck("little-flower"); h = np.zeros((PLAIN + 48, 3, 8), bool)
        i, j = np.mgrid[0:PLAIN, 0:24]; h[:PLAIN] = ((i + j) % 2 == 0).reshape(PLAIN, 3, 8)
        h[PLAIN:PLAIN + 24] = f.holes; h[PLAIN + 24:] = f.holes
        self.d = DK.Deck(h, repeats=1)
        self.L = build.build_loom(parts=("room", "loom", "harness", "warp", "cloth", "hooks"), deck=self.d); self.day(sun=16, fill=1.5)

    # the simple of a drawloom: hanging cords, pulled aside in groups by loops
    M = 72

    def build_draw(self):
        from loomlib import room as RM
        for k, g in RM.room(True).items():
            g.object(k, collection=self.sc.collection)
        self.cords = Tubes("DrawCords", self.M, 40, .0022, 8, "linen", self.sc.collection)
        self.loops = Tubes("DrawLoops", len(PULLS), 24, .0024, 8, "rope", self.sc.collection)
        self.rail = Geo(5); self.rail.beam((-.75, .3, 2.45), (.75, .3, 2.45), .07, .09); self.rail.beam((-.75, .3, .42), (.75, .3, .42), .07, .09)
        for s in (-1, 1): self.rail.beam((s * .72, .3, 0), (s * .72, .3, 2.6), .08, .08, up=Y)
        self.rail.object("DrawFrame", collection=self.sc.collection)
        self.day(sun=.0, sky=.35, fill=.25, lamp_power=.6, exposure=.4); LT.world((.10, .12, .17), .35)
        self.area("CordKey", (-1.35, -.55, 1.75), (0, .3, 1.3), 60, .16, (1, .74, .46)); self.area("CordRim", (1.6, 1.6, 2.4), (0, .3, 1.3), 30, .7, (.62, .76, 1))

    def at(self, t, f):
        self.state["phase"] = P(min(t, DRAW))
        if self.set == "draw":
            x = (np.arange(self.M) + .5) / self.M * 1.1 - .55; z = np.linspace(2.42, .45, 40); s = (z[:, None] - 1.25) / .62
            off = np.zeros((self.M, 40)); rng = np.random.default_rng(4); LP = np.zeros((len(PULLS), 24, 3))
            for k, t0 in enumerate(PULLS):
                a = heavy(t0, t0 + .42, t) * (1 - heavy(t0 + .74, t0 + 1.10, t))
                sel = rng.random(self.M) < .24
                sel &= (np.arange(self.M) // 6 + k) % 3 != 0
                off += np.where(sel, a, 0)[:, None] * np.exp(-s[:, 0] ** 2 * 2.2)[None] * .26
                q = np.linspace(0, 1, 24); LP[k] = np.stack([q * 1.0 - .5, np.full(24, .3 - .27 * a), 1.25 + 0 * q - .03 * np.sin(q * np.pi)], 1) if a > .02 else (0, 5, 0)
            off = np.minimum(off, .27)
            Q = np.stack([np.broadcast_to(x[:, None], off.shape), .3 - off, np.broadcast_to(z[None], off.shape)], 2)
            self.cords.update(Q); self.cords.values(glow=np.clip(off.max(1) / .26, 0, 1) * .16); self.loops.update(LP)
            k = (t - DRAW) / (c.dur - DRAW); self.cam(K((.02, .2, 1.30), -44 + 14 * k, 6, 1.00 - .10 * k, 40), fstop=4, focus=(-.1, .15, 1.3)); return
        self.pose(P(t)); L = self.L; n, p = split(P(t)); q = n if p < .93 else n + 1
        self.cam(CAM(t))
        row = self.d.row(q)[self.d.end_hook()]
        self.state.update(row="".join("1" if a else "0" for a in row), n=q, p=p, start=PLAIN)
        r = max(.02, L.frame["reed"] * D.MM)
        for i in range(24):
            self.mark(f"e{i}", (L.end_x[i], .0, 1.0)); self.mark(f"m{i}", (L.end_x[i], min(.16, r * .75), 1.0 + (.03 if row[i] and .1 < p < .85 else 0)))
