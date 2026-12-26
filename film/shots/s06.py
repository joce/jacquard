"""From one needle to eight to four hundred; then one push of a full card."""
from .base import *
if bpy:
    from .section import section, thicken
c = Clock("s06"); w = c.w
STACK = w(1, "stack") - .2
MARCH = w(3, "repeat") + .2, w(3, "hundred") + .6
PUSH = w(4, "push", end=True) + .42
P = Flow((0, 1.0), (MARCH[1], 1.0), (MARCH[1] + 1.5, 1.44), (w(4, "all") - .1, 1.60), (w(4, "once", end=True), 1.785), (PUSH, 1.79), (PUSH + .5, 1.84), (c.dur, 1.90))


def loom_phase(t):
    return P(t)


K = Cam.key
CAM = Flow((0, K(uvw(133, 300, -175), 0, 0, .27, 85)), (STACK, K(uvw(133, 300, -175), 0, 0, .27, 85)), (w(2, "one"), K(uvw(140, 262, -175), 6, 4, .27, 85)), (w(2, "hook"), K(uvw(140, 264, -175), 0, 0, .20, 85)), (w(2, "farthest", end=True), K(uvw(140, 264, -175), 0, 0, .20, 85)),
           (w(2, "touches"), K(uvw(140, 262, -175), 22, 16, .17, 85)), (w(3, "repeat"), K(uvw(140, 262, -170), 24, 16, .24, 80)), (w(3, "hundred"), K(uvw(130, 250, -60), 34, 24, .56, 65)), (w(3, "no"), K(uvw(110, 262, -40), 40, 26, .60, 60)),
           (w(4, "all"), K(uvw(90, 300, -60), 34, 24, .50, 60)), (PUSH, K(uvw(120, 316, -90), 28, 24, .36, 60)), (c.dur, K(uvw(125, 320, -80), 25, 26, .36, 60)))


class SHOT(Shot):
    def build(self):
        d0 = deck("flowers-and-leaves"); h = d0.holes[436:448].copy()
        h[1] = True                                          # nothing is pushed until the real card comes
        rng = np.random.default_rng(2); h[2] ^= rng.random(h[2].shape) < .30                 # a livelier card for the push: about half holes
        h[2, 0] = [1, 0, 1, 1, 0, 1, 0, 1]
        self.L = section(range(1, 51), DK.Deck(h), one=3); thicken("proto_hook", .0003)
        self.rnd = np.random.default_rng(1).random(400); self.section_light(uvw(130, 270, -90), .62, .85)
        import bmesh                                     # only the blades of the griffe: its timber would hide the heads
        for n in ("Griffe", "GriffeOne"):
            o = self.L.ob[n]; bm = bmesh.new(); bm.from_mesh(o.data)
            wood = [q for q in bm.faces if o.data.materials[q.material_index].name != "knife"]
            bmesh.ops.delete(bm, geom=wood, context="FACES"); bm.to_mesh(o.data); bm.free()
        for n in ("CardCradle", "CardCradleHigh"): self.L.ob[n].hide_render = True
        for n in ("RestBoard", "NeedleBoard", "SpringBox", "Cylinder", "AntiTwistGrid", "Griffe"):
            o = self.L.ob[n]; self.L.ob[n]["y0"] = o.location.y

    def at(self, t, f):
        L = self.L; self.pose(P(t))
        g3 = 1 - smooth(w(2, "eight") - .2, w(2, "above"), t)
        # rows arrive from the third outwards
        born = {r: STACK + .25 * abs(r - 3) + (0 if r != 3 else -9) for r in range(1, 9)}
        a = np.array([heavy(born[r], born[r] + .9, t) for r in range(1, 9)])
        k = np.array([smooth(MARCH[0] + (q - 2) / 48 * (MARCH[1] - MARCH[0] - .9), MARCH[0] + (q - 2) / 48 * (MARCH[1] - MARCH[0] - .9) + .9, t) if q > 1 else 1.0 for q in range(1, 51)])
        kc = k[L.hook_c - 1]; ar = a[L.hook_r - 1]
        y1 = D.OY + float(D.col_w(1)) * D.MM; yy = D.OY + L.hook_w * D.MM
        dy = (y1 - yy) * (1 - kc)
        def shift(cl, dz=0.0, dyy=dy):
            me = cl.me; co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); co[:, 1] += dyy; co[:, 2] += dz; me.vertices.foreach_set("co", co.ravel())
        up = (1 - ar) * .16
        shift(L.cloud["Hooks"], up); shift(L.cloud["Needles"], up); shift(L.cloud["Springs"], up)
        sh = (kc > .002) & (ar > .002) | ((L.hook_c == 1) & (ar > .002))
        push = L.push / 9; tr = window(w(2, "each") - .1, w(2, "touches") + 1, t, .5)
        glow = np.zeros(400); act = (P(t) > 1.784)
        gold = np.zeros(400); one = (L.hook_c == 1)
        if act: gold = 0 * gold
        for n in ("Hooks", "Needles", "Springs"):
            L.cloud[n].set(shown=sh, push=push * act * (1 if n != "Springs" else .5))
        top = smooth(w(2, "top") - .2, w(2, "top") + .3, t) * (1 - smooth(w(2, "bottom") - .3, w(2, "bottom"), t)); bot = smooth(w(2, "bottom") - .2, w(2, "bottom") + .3, t) * (1 - smooth(w(2, "and") - .1, w(2, "and") + .4, t))
        L.cloud["Hooks"].set(glow=one * ((L.hook_r == 1) * top + (L.hook_r == 8) * bot)); L.cloud["Needles"].set(glow=one * ((L.hook_r == 1) * top + (L.hook_r == 8) * bot))
        # the boards grow back with the columns
        grow = max(.035, float(k.max() if t > MARCH[1] else (k * np.arange(1, 51)).max() / 50))
        for n in ("RestBoard", "NeedleBoard", "SpringBox", "AntiTwistGrid", "Griffe"):
            o = L.ob[n]; o.scale.y = grow; o.location.y = y1 + (o["y0"] - y1) * grow
        self.fade(1 - g3, "Griffe"); self.fade(1 if a.max() > 0 else 0, "Hooks")
        cd = smooth(MARCH[1] + .6, MARCH[1] + 1.5, t)
        self.fade(cd, "Cylinder", "Cards", "Lacing"); self.fade(0, "AntiTwistGrid", "CardWires")
        self.cam(CAM(t)); self.state["phase"] = P(t)
        for r in range(1, 9):
            self.mark(f"eye{r}", uvw(D.row_u(r), D.row_v(r) + (1 - a[r - 1]) * 160, -175), float(a[r - 1] > .95)); self.mark(f"tip{r}", uvw(-12, D.row_v(r), -175)); self.mark(f"crook{r}", uvw(D.row_u(r) - 3, 349, -175)); self.mark(f"end{r}", uvw(300, D.row_v(r), -175))
