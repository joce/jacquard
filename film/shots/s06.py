"""From one needle to eight to four hundred; then one push of a full card."""
from .base import *
if bpy:
    from .section import section, thicken, tint
    from loomlib import joints as JO
c = Clock("s06"); w = c.w
STACK = w(1, "stack") - .2
MARCH = w(3, "repeat") + .2, w(3, "hundred") + .6
PUSH = w(4, "push", end=True) + .42
P = Flow((0, 1.0), (MARCH[1], 1.0), (MARCH[1] + 1.5, 1.44), (w(4, "all") - .1, 1.60), (w(4, "once", end=True), 1.785), (PUSH, 1.79), (PUSH + .5, 1.84), (c.dur, 1.90))


def loom_phase(t):
    return P(t)


K = Cam.key
CAM = Flow((0, K(uvw(120, 296, -175), 9, 4, .255, 85)), (STACK, K(uvw(126, 298, -175), 5, 3, .270, 85)), (w(2, "one"), K(uvw(126, 272, -175), 6, 4, .27, 85)), (w(2, "hook"), K(uvw(120, 268, -175), 3, 2, .222, 85)), (w(2, "farthest", end=True), K(uvw(122, 268, -175), 0, 1, .218, 85)),
           (w(2, "touches"), K(uvw(140, 262, -175), 22, 16, .17, 85)), (w(3, "repeat"), K(uvw(140, 262, -170), 24, 16, .24, 80)), (w(3, "hundred"), K(uvw(130, 250, -60), 34, 24, .56, 65)), (w(3, "no"), K(uvw(110, 262, -40), 40, 26, .60, 60)),
           (w(4, "all"), K(uvw(90, 300, -60), 34, 24, .50, 60)), (PUSH, K(uvw(120, 316, -90), 28, 24, .36, 60)), (c.dur, K(uvw(125, 320, -80), 25, 26, .36, 60)))


class SHOT(Shot):
    FOOT = .7                                        # mm: see build

    def build(self):
        d0 = deck("flowers-and-leaves"); h = d0.holes[436:448].copy()
        h[1] = True                                          # nothing is pushed until the real card comes
        rng = np.random.default_rng(2); h[2] ^= rng.random(h[2].shape) < .30                 # a livelier card for the push: about half holes
        h[2, 0] = [1, 0, 1, 1, 0, 1, 0, 1]
        self.L = section(range(1, 51), DK.Deck(h), one=3); thicken("proto_hook", .0005); tint("cut", (.42, .27, .15)); tint("card", (.70, .70, .70)); tint("walnut", (.75, .64, .54))
        me = bpy.data.objects["proto_hook"].data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); q = np.clip((v[:, 2] - .06) / .19, 0, 1)
        v[:, 2] += self.FOOT * D.MM * (1 - q * q * (3 - 2 * q)); me.vertices.foreach_set("co", v.ravel()); me.update()      # the thicker wire stands a little higher on its cord
        self.cords = Cloud("TailCords", JO.long_loop(proto_collection()), len(self.L.hook_n), self.sc.collection, seed=4)      # every hook brings its cord, looped on its bend
        self.rnd = np.random.default_rng(1).random(400); self.section_light(uvw(130, 270, -90), .62, .85); LT.world((.009, .0125, .021), 1.0)
        import bmesh                                     # only the blades of the griffe: its timber would hide the heads
        for n in ("Griffe", "GriffeOne"):
            o = self.L.ob[n]; bm = bmesh.new(); bm.from_mesh(o.data)
            wood = [q for q in bm.faces if o.data.materials[q.material_index].name != "knife"]
            bmesh.ops.delete(bm, geom=wood, context="FACES"); bm.to_mesh(o.data); bm.free()
        o = self.L.ob["Cylinder"]; bm = bmesh.new(); bm.from_mesh(o.data)          # without the brass pegs of the far end, which would look squashed while the block is short
        bmesh.ops.delete(bm, geom=[q for q in bm.faces if o.data.materials[q.material_index].name.startswith("brass")], context="FACES"); bm.to_mesh(o.data); bm.free()
        for n in ("CardCradle", "CardCradleHigh"): self.L.ob[n].hide_render = True
        for n in ("RestBoard", "NeedleBoard", "SpringBox", "Cylinder", "AntiTwistGrid", "Griffe"):
            o = self.L.ob[n]; o["y0"] = o.location.y
        self.cards = self.L.cloud["Cards"].ob

    def at(self, t, f):
        L = self.L; n_, p_ = split(P(t)); PO.pose(L, p_, n_)      # always in full: the copies are moved out of place below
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
        self.cords.set(D.world(L.hook_u, L.lift + JO.STAND + self.FOOT, L.hook_w - D.HOOK_SIDE)); shift(self.cords, up); shift(L.cloud["Hooks"], up); shift(L.cloud["Needles"], up); shift(L.cloud["Springs"], up)
        sh = (kc > .002) & (ar > .002) | ((L.hook_c == 1) & (ar > .002))
        push = L.push / 9; tr = window(w(2, "each") - .1, w(2, "touches") + 1, t, .5)
        glow = np.zeros(400); act = (P(t) > 1.784)
        gold = np.zeros(400); one = (L.hook_c == 1)
        if act: gold = 0 * gold
        for n in ("Hooks", "Needles", "Springs"):
            L.cloud[n].set(shown=sh, push=push * act * (1 if n != "Springs" else .5))
        self.cords.set(shown=sh)
        top = smooth(w(2, "top") - .2, w(2, "top") + .3, t) * (1 - smooth(w(2, "bottom") - .3, w(2, "bottom"), t)); bot = smooth(w(2, "bottom") - .2, w(2, "bottom") + .3, t) * (1 - smooth(w(2, "and") - .1, w(2, "and") + .4, t))
        L.cloud["Hooks"].set(glow=one * ((L.hook_r == 1) * top + (L.hook_r == 8) * bot)); L.cloud["Needles"].set(glow=one * ((L.hook_r == 1) * top + (L.hook_r == 8) * bot))
        # the boards grow back with the columns
        grow = max(.035, float(k.max() if t > MARCH[1] else (k * np.arange(1, 51)).max() / 50))
        for n in ("RestBoard", "NeedleBoard", "SpringBox", "AntiTwistGrid", "Griffe"):
            o = L.ob[n]; o.scale.y = grow; o.location.y = y1 + (o["y0"] - y1) * grow
        for o, y0 in ((L.ob["Cylinder"], y1 - D.OY), (self.cards, y1)): o.scale.y = grow; o.location.y = y0 * (1 - grow)      # the block (seen from the batten) and its cards grow with them
        drop = (1 - heavy(STACK + .5, STACK + 2.0, t)) * .16                    # the other seven knives come down with their hooks
        L.ob["Griffe"].location.z += drop; L.ob["GriffeOne"].location.z = -drop; L.ob["Griffe"].hide_render = t < STACK + .4
        self.fade(0, "AntiTwistGrid", "CardWires", "Lacing")
        self.mark("cards", uvw(-3, 292, -174)); self.cam(CAM(t)); self.state["phase"] = P(t)
        for r in range(1, 9):
            self.mark(f"eye{r}", uvw(D.row_u(r), D.row_v(r) + (1 - a[r - 1]) * 160, -175), float(a[r - 1] > .95)); self.mark(f"tip{r}", uvw(-12, D.row_v(r), -175)); self.mark(f"crook{r}", uvw(D.row_u(r) - 3, 349, -175)); self.mark(f"end{r}", uvw(300, D.row_v(r), -175))
