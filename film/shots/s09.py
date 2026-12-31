"""One hook, three cords, three threads, three flowers."""
from .base import *
c = Clock("s09"); w = c.w
HOOK = 89                                           # 0-based: a place in the middle of the great rose (seen on the upper side)
N0 = 436
P = Flow((0, 0), (w(1, "so") + .1, 0), (w(1, "pulls") + .5, .38), (w(1, "cloth", end=True), .47), (w(2, "one"), .75), (w(2, "one") + .5, 1.0), (w(2, "made"), 1.0), (w(2, "times", end=True), 1.40), (w(2, "why"), 1.55), (c.dur, 2.1), ends=(0, None))


def loom_phase(t):
    return N0 + P(t)


K = Cam.key
CUT = w(1, "three", 2) - .12                         # cut: from the cords above to the threads below
CAM = Flow((0, K(uvw(150, 235, 40), 24, 15, .50, 50)), (w(1, "hundred") + .2, K(uvw(145, 235, 50), 19, 13, .47, 50)), (w(1, "threads"), K(uvw(130, 240, 20), 16, 11, .44, 50)), (w(1, "so"), K(uvw(115, 250, 0), 14, 9, .46, 50)), (w(1, "pulls"), K(uvw(118, 120, 0), 11, 7, .80, 46)), (w(1, "three") + .25, K((-.02, .38, 2.52), 9, 5, 1.52, 42)), (CUT, K((-.02, .38, 2.47), 8, 5, 1.56, 42)), ends=(None, None))
LOW = Flow((CUT, K((0, .34, 1.50), 3, 9, 1.02, 36)), (w(1, "spaced"), K((0, .33, 1.34), 3, 12, .98, 36)), (w(1, "cloth"), K((0, .10, 1.02), 0, 34, .64, 38)), (w(2, "one"), K((0, -.10, 1.0), 0, 52, .50, 42)), (c.dur, K((0, -.16, 1.0), 0, 60, .42, 45)))


class SHOT(Shot):
    def build(self):
        d = deck("flowers-and-leaves"); d.holes = d.holes.copy(); d.holes[N0:N0 + 2, HOOK // 8, HOOK % 8] = True
        from .section import tint
        self.L = build.build_loom(deck=d); tint("iron", (.40, .43, .48)); tint("card", (.92, .95, 1.0)); self.day(); mats.set_glow(2.4)
        self.area("Even", (0, -1.3, 2.3), (0, -.1, 1.0), 16, 1.2, (.93, .96, 1))
        m = bpy.data.materials.new("film black"); b = bsdf(m); b.inputs["Base Color"].default_value = (.004, .0035, .003, 1); b.inputs["Specular IOR Level"].default_value = 0; b.inputs["Roughness"].default_value = 1
        a_, b_ = uvw(58, -152, 190), uvw(215, -152, 190); z_ = D.COMBER_Z + .006; me = bpy.data.meshes.new("Backing"); me.from_pydata([(-.345, .415, z_), (.345, .415, z_), b_, a_], [], [(0, 1, 2, 3)]); me.materials.append(m)      # stands behind the cords: without the pale wall in their gaps they do not shimmer
        self.backing = bpy.data.objects.new("Backing", me); self.sc.collection.objects.link(self.backing); self.backing.visible_shadow = False
        self.ends = [HOOK + 400 * k for k in range(3)]

    def at(self, t, f):
        L = self.L; g = smooth(w(1, "threads") + .2, w(1, "so") + .1, t); run = smooth(w(1, "pulls") - .1, w(1, "three", 1) + .2, t); g2 = 1 - .55 * smooth(w(2, "that"), w(2, "repeats"), t)
        self.pose(loom_phase(t), glow_hooks={HOOK: g * g2}, glow_ends={e: run * g2 for e in self.ends})
        dark = .96 * smooth(w(1, "threads") + .1, w(1, "so") + .2, t) * (1 - smooth(w(1, "spaced"), w(1, "cloth"), t)); PO.dim_except(L, self.ends, dark)       # all four hundred stay; the others sink into the dark
        low = t >= CUT; self.seen(top=not low, low=t > w(1, "cords") - .3)
        for n in ("MachineFrameFront", "LoomFrameStandFront", "GriffeFront", "CardBattenFront", "Hammer", "Bench", "AntiTwistGrid"): L.ob[n].hide_render = True
        for n in ("LoomFrame", "Sley", "Shuttle"): L.ob[n].hide_render = low
        self.backing.hide_render = t < w(1, "pulls") - .2
        q = 1 - .72 * smooth(w(1, "threads") + .1, w(1, "each"), t) * (1 - smooth(w(1, "cloth") - .3, w(2, "one"), t)); sun = q * (1 - smooth(w(1, "so"), w(1, "pulls"), t)); self.dim(.30 + .70 * q, sun)      # no patch of sun on the warp
        bpy.data.lights["Even"].energy = 16 * smooth(w(1, "spaced"), w(2, "one"), t)
        self.cam(LOW(t) if low else CAM(t)); self.state["phase"] = loom_phase(t)
        u_, w_ = D.row_u(HOOK % 8 + 1), float(D.col_w(HOOK // 8 + 1)) - D.HOOK_SIDE; h_ = L.lift[HOOK]
        for j, q_ in enumerate(((u_, 348 + h_), (u_, 2 + h_), (u_ - 5, -290 + h_))): self.mark(f"h{j}", uvw(*q_, w_), g if t < CUT else 0.0)
        for i, e in enumerate(self.ends):
            top = uvw(D.row_u(HOOK % 8 + 1) - 5, -290 + L.lift[HOOK], float(D.col_w(HOOK // 8 + 1)))
            for j, q_ in enumerate((top, (L.end_x[e], L.end_y[e], D.COMBER_Z), (L.end_x[e], L.end_y[e], D.MAIL_REST + L.end_lift[e]), (L.end_x[e], 0, 1.0))): self.mark(f"w{i}_{j}", q_, run)
            self.mark(f"t{i}", (L.end_x[e], .06, 1.0)); self.mark(f"b{i}", (L.end_x[e], .35, D.COMBER_Z)); self.mark(f"rose{i}", (L.end_x[e], -(loom_phase(t) - 139) * .0006, 1.0))
        self.mark("hook", uvw(D.row_u(HOOK % 8 + 1), 300 + L.lift[HOOK], float(D.col_w(HOOK // 8 + 1))))
