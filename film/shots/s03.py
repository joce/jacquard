"""The problem: two choices for plain cloth, a new choice on every line for a flower, and the cords pulled by hand."""
from .base import *
c = Clock("s03"); w = c.w
PLAIN = 93                                         # cards of plain weave before the flower
DRAW = w(3, "before") - .75
BUT = w(2, "but") - .22                              # from here on the weaver throws the lines of the flower
# The pace of a hand: about two seconds a pick, at least a third of a second for the swing of the reed. The first line of the
# flower is woven like that. Then a time lapse, one line after the other without leaving one out: the loom is seen at the same
# moment of every pick (reed drawn back, shuttle at rest), the threads take the places that the line needs, and the cloth moves
# on by one line. At the end the hand's pace again. No cut.
T0, T1, STEPS = 12.2, 15.2, 13                       # time lapse: from pick 94 to pick 107
P1 = Flow((0, 90), (2.1, 90.05), (3.75, 90.36), (4.45, 90.60), (4.85, 90.76), (5.35, 91.0), (6.2, 91.36), (6.9, 91.60), (7.3, 91.76), (7.8, 92.0), (8.55, 92.36), (9.12, 92.60), (9.46, 92.76),
          (9.80, 93.0), (10.45, 93.36), (11.0, 93.60), (11.36, 93.76), (11.72, 94.0), (T0, 94.34), ends=(0, None))
P2 = Flow((T1, PLAIN + 1 + STEPS + .34), (15.85, PLAIN + 1 + STEPS + .60), (16.22, PLAIN + 1 + STEPS + .76), (16.7, PLAIN + 2 + STEPS), (17.4, PLAIN + 2 + STEPS + .36), (DRAW + .1, PLAIN + 2 + STEPS + .42), ends=(None, None))
LOW = .05                                            # phase at which all threads lie down


def lapse(t):
    """number of the line and place in its step 0..1; it starts and ends slowly, in the middle of a step, with the shed open."""
    q = clamp((t - T0) / (T1 - T0)); slow = .55; x = STEPS * (slow * q + (1 - slow) * (q - math.sin(2 * math.pi * q) / (2 * math.pi))) + .5
    k = min(int(x), STEPS); return k, x - k


def P(t):
    t = min(t, DRAW + .1)
    if T0 < t < T1: k, u = lapse(t); return PLAIN + 1 + k + LOW + (.34 - LOW) * math.sin(math.pi * u)
    return (P1 if t <= T0 else P2)(t)


def loom_phase(t):
    return None if T0 < t < T1 else P(t)


K = Cam.key
CAM = Track((0, K((.085, -.03, 1.0), -14, 46, .31, 50)), (BUT, K((.085, -.03, 1.0), -13, 47, .31, 50), "smooth"), (DRAW, K((.09, -.035, 1.0), -10, 45, .30, 50), "smooth"))
# Three views of the drawloom. The string of the lac that is pulled runs out of the picture, to the helper's hand: it hangs slack, then tightens.
VIEWS = (DRAW, w(3, "stood") + .55, w(3, "line") - .12, c.dur)
DRAWN = (((18.35, 5, 1.75),), ((w(3, "pulled") + .02, 15, 9),), ((w(3, "line") + .02, 11, 1.02), (w(3, "line", 2) + .55, 12, 9)))      # moment, lac, held for
PULLS = [p[0] for v in DRAWN for p in v]
_z = lambda k: .62 + .046 * k
DCAM = (Track((VIEWS[0], K((.010, .215, .700), -40, 9, .60, 55)), (VIEWS[1], K((.010, .210, .755), -34, 7, .54, 55), "smooth")),      # the bar at the bottom, the ropes tied to it
        Track((VIEWS[1], K((-.080, .245, _z(15) - .004), -26, 11, .24, 70)), (VIEWS[2], K((-.060, .230, _z(15) - .016), -32, 9, .22, 70), "smooth")),
        Track((VIEWS[2], K((.020, .190, _z(12) + .02), -50, 4, .50, 55)), (VIEWS[3], K((.020, .190, _z(12) + .03), -43, 5, .45, 55), "smooth")))
view = lambda t: 0 if t < VIEWS[1] else 1 if t < VIEWS[2] else 2


class SHOT(Shot):
    def jump(self, a, b):
        return (a < DRAW) != (b < DRAW) or view(a) != view(b)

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

    def build_draw(self):
        from loomlib import room as RM, drawboy
        for k, g in RM.room(True).items():
            g.object(k, collection=self.sc.collection)
        self.simple = drawboy.Simple(self.sc.collection)
        self.rail = Geo(5); self.rail.beam((-.75, .3, 2.45), (.75, .3, 2.45), .07, .09); self.rail.rod((-.75, drawboy.BAR[0], drawboy.BAR[1]), (.75, drawboy.BAR[0], drawboy.BAR[1]), drawboy.BAR_R, "walnut", 40)
        for s in (-1, 1): self.rail.beam((s * .72, .3, 0), (s * .72, .3, 2.6), .08, .08, up=Y)
        self.rail.object("DrawFrame", collection=self.sc.collection)
        self.day(sun=.0, sky=.35, fill=.25, lamp_power=.6, exposure=.4); LT.world((.10, .12, .17), .35)
        if self.sc.render.engine == "CYCLES": self.sc.view_settings.exposure -= .35; LT.world((.10, .12, .17), .10)      # half-light: one low lamp from the side
        self.area("CordKey", (-1.45, -.35, 1.85), (-.15, .3, 1.3), 52, .16, (1, .74, .46)); self.area("CordRim", (1.6, 1.6, 2.4), (0, .3, 1.3), 30, .7, (.62, .76, 1))

    def at(self, t, f):
        self.state["phase"] = P(min(t, DRAW))
        if self.set == "draw":
            v = view(t); k = DCAM[v](t); q = smooth(DRAWN[1][0][0] + .15, DRAWN[1][0][0] + .75, t); self.simple.pose(t, DRAWN[v]); self.blur(4)
            self.cam(k, fstop=(7, 9, 8)[v], focus=((.04, .22, k[2]), (-.10, .28 - .08 * q, k[2]), (.02, .20, k[2]))[v]); return
        fast = T0 < f / FPS < T1; self.blur(3 if fast else 6)
        if fast:                                         # the step belongs to the frame, also while its shutter is open
            k, _ = lapse(f / FPS); j, u = lapse(clamp(t, T0, T1)); u = clamp(u + (j - k)); n, p = PLAIN + 1 + k, LOW + (.34 - LOW) * math.sin(math.pi * u); q = n
            old = cycle.frame; cycle.frame = lambda x: {**old(x), "reed": float(cycle.REED_BACK if hasattr(cycle, "REED_BACK") else D.REED_BACK / D.MM)}
            L = self.L; L.slide = L.pitch * (1 - smooth(0, .75, u)) if k else 0.0      # the cloth moves on by one line, and with it the fell, the turns and the thread that comes out of it
            try: PO.pose(L, p, n)
            finally: cycle.frame = old; L.slide = 0.0
            self._posed = None
        else:
            self.pose(P(t)); L = self.L; n, p = split(P(t)); q = n if p < .93 else n + 1
        self.cam(CAM(t))
        row = self.d.row(q)[self.d.end_hook()]
        self.state.update(row="".join("1" if a else "0" for a in row), n=q, p=p, start=PLAIN)
        r = max(.02, L.frame["reed"] * D.MM)
        for i in range(24):
            self.mark(f"e{i}", (L.end_x[i], .0, 1.0)); self.mark(f"m{i}", (L.end_x[i], min(.16, r * .75), 1.0 + (.03 if row[i] and .1 < p < .85 else 0)))
