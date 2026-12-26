"""The square cylinder: swing out, quarter turn, swing back."""
from .base import *
if bpy:
    from .section import section, thicken
c = Clock("s07"); w = c.w
N0 = 440
SEC = (w(1, "drilled") - .2, w(1, "go", end=True) + 1.0)              # seen in section while the bores are explained
P = Flow((0, 0), (w(2, "knives") + .1, 0), (w(2, "chosen"), .055), (w(2, "swings") - .1, .10), (w(2, "away", end=True) + .1, .36), (w(2, "away", end=True) + .7, .56), (w(3, "on") + .2, .97), (w(3, "way"), 1.0),
         (w(3, "catch"), 1.10), (w(3, "grabs"), 1.118), (w(3, "corner") + .3, 1.128), (w(3, "block") + .1, 1.135), (w(3, "corner", 2), 1.16), (w(3, "cannot"), 1.178), (w(3, "turns") + 1.0, 1.25), (w(3, "quarter"), 1.29), (w(3, "facing"), 1.36), (w(4, "pedal") - .2, 1.55), (w(4, "up") + .3, 1.63), (w(4, "fall"), 1.70), (w(4, "in"), 1.835), (w(4, "read"), 1.95), (c.dur, 2.0))
Q = Flow((SEC[0], 2.55), (w(1, "needle") - .3, 2.785), (w(1, "finds"), 2.80), (w(1, "somewhere"), 2.86), (SEC[1], 2.90))


def loom_phase(t):
    return N0 + P(t)


K = Cam.key
CAM = Flow((0, K(uvw(-40, 285, -170), -34, 15, .30, 65)), (w(1, "block"), K(uvw(-40, 278, -180), -30, 13, .26, 65)), (w(1, "square", end=True), K(uvw(-36, 268, -200), -12, 6, .20, 65)), (w(2, "watch"), K(uvw(-20, 320, -200), -32, 10, .56, 65)),
           (w(2, "hooks"), K(uvw(-10, 330, -200), -30, 10, .46, 65)), (w(2, "iron"), K(uvw(-52, 372, -230), -16, 6, .33, 65)), (w(2, "away") + .4, K(uvw(-60, 368, -230), -15, 6, .34, 65)), (w(3, "on"), K(uvw(-50, 320, -220), -18, 7, .32, 65)), (w(3, "grabs"), K(uvw(-58, 292, -225), -14, 6, .21, 70)), (w(3, "turns") + 1, K(uvw(-72, 290, -225), -14, 6, .21, 70)), (w(3, "facing"), K(uvw(-50, 290, -200), -26, 10, .32, 65)), (w(4, "knives"), K(uvw(-30, 325, -210), -30, 10, .52, 65)), (c.dur, K(uvw(-24, 325, -210), -32, 11, .54, 65)))


class SHOT(Shot):
    def which(self, t):
        return "sec" if SEC[0] <= t < SEC[1] else "main"

    def build(self):
        if self.set == "sec":
            h = np.random.default_rng(9).random((8, 50, 8)) < .5; h[3, 0] = [0, 1, 1, 0, 1, 0, 1, 1]
            self.L = section(range(1, 13), DK.Deck(h)); self.section_light(uvw(30, 264, -160), .42, 1.3); self.fade(0, "AntiTwistGrid"); return
        self.L = build.build_loom(deck=deck("flowers-and-leaves"), parts=("room", "loom", "machine", "hooks", "needles", "chain", "linkage", "props")); self.day();  self.area("MachineFill", (-1.15, -1.5, 3.35), (-.12, .15, 2.95), 4, .5, (.95, .97, 1)); self.L.ob["Sley"].hide_render = True

    def at(self, t, f):
        if self.set == "sec":
            self.pose(Q(t), show="state", show_columns=[1]); k = heavy(SEC[0], SEC[1], t)
            self.cam(K(uvw(-8, 264, -175), 10 - 10 * k, 6 - 6 * k, .115 - .02 * k, 85)); s = cycle.cylinder_travel(self.L.frame["griffe"])
            self.mark("bore", uvw(-12 - s, D.row_v(3), -175)); self.mark("tip", uvw(-12, D.row_v(2), -175)); self.state["phase"] = Q(t); return
        self.pose(loom_phase(t)); L = self.L; fr = L.frame
        bare = 1 - smooth(w(1, "block") - 1.0, w(1, "block"), t) if t < SEC[0] else 1.0         # without cards for a moment: the block itself
        self.fade(max(bare, .0), "Cards", "Lacing", "CardWires")
        self.fade(.0, "MachineFrameFront", "LoomFrameStandFront")
        off = max(window(w(1, "this") - .6, SEC[0] + .5, t, .6), window(w(3, "way"), w(4, "pedal") - .2, t, .8)); self.fade(1 - .999 * off, "CardBattenFront")
        self.cam(CAM(t)); self.state["phase"] = loom_phase(t)
        s = fr["cylTravel"]; from loomlib import linkage as LK
        b = LK.bars(split(P(t))[1]); self.mark("corner", uvw(b[0][0], b[0][1], -232)); self.mark("prism", uvw(-34 - s, 264, -240)); self.mark("face", uvw(-34 - s, 264 + 31, -120))
        self.mark("catch", uvw(-45, 312, -226)); self.mark("roller", uvw(D.ROLLER_U, D.ROLLER_V + fr["griffe"], -277)); self.mark("knives", uvw(150, 340 + fr["griffe"], -200)); self.mark("needles", uvw(-8, 264, -150)); self.mark("hammer", uvw(-34 - s, 340, -240))
