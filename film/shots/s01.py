"""Cold open: the shuttle past the lens, the reed, the locked line; out to the flowers; up the harness; the machine; the title."""
from .base import *
try:
    from loomlib import weaver
except ImportError:
    weaver = None
c = Clock("s01"); w = c.w
N0 = 431                                             # an odd pick: the shuttle comes towards the camera
A1, A2 = 2.10, 4.45                                  # cuts: macro | the open shed | macro
UP = w(2, "nobody") - .20
F1, F2 = w(1, "one") - .20, w(2, "and") - .28      # the weaver's feet: "One weaver. One pedal."
DOWN = w(1, "one", 2) - .10                          # the foot goes down
TOPC = w(3, "something") - .25
_P = Flow((0, -.43), (.60, -.25), (1.25, 0.0), (A1, .25), (2.70, .36), (2.88, .383), (3.22, .452), (3.98, .506), (4.28, .565), (A2, .60), (5.05, .75), (5.80, 1.0), ends=(None, 1 / (DOWN - 5.8)))


def loom_phase(t):
    return N0 + (_P(t) if t < 5.8 else 1.0 + (t - 5.8) / (DOWN - 5.8) if t < DOWN else 2.0 + (t - DOWN) / 2.15)


K = Cam.key
SHED = Flow((A1, K((-.13, .176, 1.003), -86, 3.0, .222, 30)), (A2, K((-.15, .180, 1.000), -83, 4.0, .205, 30)), ends=(None, None))      # far enough outside that the lifted edge threads do not bar the view
OPEN = Flow((0, K((.060, .004, 1.0), -38, 25, .040, 70)), (A1, K((.054, .004, 1.0), -35, 27, .046, 70)), ends=(None, None))
CAM = Flow((A2, K((.056, .003, 1.0), -34, 28, .050, 70)), (w(1, "one") - .1, K((.053, .002, 1.0), -32, 30, .066, 70)), (w(1, "pedal", end=True) + .2, K((.03, -.02, 1.0), -28, 34, .16, 58)),
           (w(2, "flowers") + .4, K((.0, -.15, 1.0), -14, 55, .40, 31)), (UP, K((.0, -.17, 1.0), -7, 59, .45, 28)))
FEET = Flow((F1, K((.13, -.22, .245), -21, 15, .68, 30)), (F2, K((.13, -.22, .235), -19, 15, .62, 30)), ends=(None, None))
CLIMB = Flow((UP, K((-.02, .34, 1.62), 14, -12, .62, 30)), (TOPC, K((-.03, .32, 2.18), 10, -20, .55, 30)), ends=(None, None))
TOP = Flow((TOPC, K((-.02, .30, 2.90), -20, 5, .42, 50)), (w(3, "choosing", end=True) + .5, K((-.04, .30, 2.92), -27, 8, .46, 48)), (w(3, "works", end=True) + .9, K((-.18, .32, 2.91), -40, 13, .66, 44)), (c.dur, K((-.34, .34, 2.86), -46, 16, .90, 40)), ends=(None, None))


class SHOT(Shot):
    clip = (.012, 60.0)

    def build(self):
        self.L = build.build_loom(deck=deck("flowers-and-leaves"), yarn=(280, 96, .056)); weaver.build(self.L); self.day(sun=19); self.foot_light(); self.foot_w = bpy.data.lights["Foot"].energy
        self.area("Rake", (-.62, .10, 1.16), (.05, 0, 1.0), 3.4, .035, (1, .95, .86)); self.area("Glint", (.55, .55, 1.30), (.05, .05, 1.0), 1.1, .10, (.80, .90, 1)); self.area("ShedKey", (-.75, -.25, 1.35), (-.25, .15, 1.0), .30, .12, (1, .96, .90))

    def jump(self, a, b):
        return any((a < x) != (b < x) for x in (A1, A2, F1, F2, UP, TOPC))

    def at(self, t, f):
        self.blur(4 if t < F2 else 3 if t < UP else 0); feet = F1 <= t < F2; self.L.show("Weaver*", on=feet)
        if feet: self.L.ob["WeaverStill"].hide_render = True; weaver.pose(self.L, loom_phase(t), take="s01", t=t)
        self.hush(.72 if t < UP else 0); self.pose(loom_phase(t)); self.seen(top=t > UP, low=t < TOPC, harness=t > 5.0 or A1 <= t < A2)
        for n in ("Lingoes", "LeadJoints", "Leashes"): self.L.cloud[n].ob.hide_render = t < UP      # their lit tops would shine through the open warp
        shed = A1 <= t < A2
        if t < A1: self.cam(OPEN(t), fstop=26)
        elif shed: self.cam(SHED(t), fstop=11, focus=(-.22, .17, 1.0))
        elif feet: self.cam(FEET(t))
        elif t < UP: self.cam(CAM(t), fstop=26 if t < 10 else None)
        elif t < TOPC: self.cam(CLIMB(t))
        else: self.cam(TOP(t))
        for n in ("MachineFrameFront", "LoomFrameStandFront"): self.L.ob[n].hide_render = t >= UP
        self.L.ob["Bench"].hide_render = True; self.L.ob["Sley"].hide_render = self.L.ob["Shuttle"].hide_render = UP <= t < TOPC
        k = 1.0 if t >= F1 else 0.0; room = .34 if shed else .46 + .54 * k; self.dim(room, .16 if shed else .45 + .55 * k)      # the macro is lit by one low light, so that every thread throws a shadow
        for n, e in (("ClothKey", 7), ("CoolRim", 34)):
            if n in bpy.data.objects and bpy.data.objects[n].name in self.sc.collection.objects: bpy.data.objects[n].data.energy = e * (.2 if shed else k)
        for n, e in (("Rake", 4.4), ("Glint", 2.0)): bpy.data.objects[n].data.energy = e * (.08 if shed else 1 - k)
        self.fade(1 if t < F1 else 0, "YarnWarp", "YarnWeft")      # after the cut the drawn cloth is finer than a pixel
        bpy.data.lights["Foot"].energy = self.foot_w * 1.7 * feet
        self.state["phase"] = loom_phase(t)
