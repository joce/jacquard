"""Hole, no hole. One hook, one knife, one needle; then the card; then both cases side by side.

The machine is always large. What happens 1.7 m further down is shown in a second picture beside or below it."""
from .base import *
if bpy:
    from .section import section, thicken
c = Clock("s05"); w = c.w
ROW = 3
TOUCH, IN_ = w(6, "pushes") - .1, w(7, "slips") - .2          # the two moments of contact
P = Flow(  # running number of the pick; the loom stands still between equal values
    (0, 0), (w(2, "knife", 2) - .1, 0), (w(2, "knife", 2) + 1.7, .36), (w(2, "goes") - .5, .36), (w(2, "goes") + 1.1, .47),
    (w(3, "left") - .4, .60), (w(3, "left") + 1.0, 1.0), (w(3, "every") + .1, 1.0), (w(3, "rise", end=True) + .1, 1.42),
    (w(3, "every", 2) - .1, 1.60), (w(3, "every", 2) + .9, 2.0), (w(4, "forward", end=True) + .25, 2.0), (w(5, "now") + .15, 2.45), (w(5, "now") + .4, 2.55),
    (w(6, "where") - .3, 2.785), (TOUCH, 2.788), (w(6, "back", end=True) + .5, 2.822), (w(6, "tips") - .1, 2.824), (w(6, "knife", end=True) + .1, 2.90), (w(6, "knife", 2) - .1, 3.0),
    (w(6, "without") + .5, 3.36), (w(6, "stays"), 3.45), (w(6, "down", end=True) + .8, 3.55), (w(7, "where") - .2, 3.785), (IN_, 3.787), (w(7, "through") + .3, 3.84), (w(7, "nothing") + .2, 3.95), (w(7, "stays"), 4.0),
    (w(7, "up") - .15, 4.0), (w(7, "goes") + 1.2, 4.38))
SPLIT = w(8, "hole") - 1.35                      # from here on both cases side by side
Q = Flow((SPLIT, 0), (w(8, "hole") + .1, 0), (w(8, "rises") + 1.0, .42), (w(8, "card") - .4, .47), (w(8, "chooses") - .6, .90), (w(8, "chooses") + .3, 1.0))
FOOT = w(8, "lifting") - .35                      # cut to the pedal
R = Flow((FOOT, 100.0), (FOOT + .25, 100.0), (FOOT + 2.3, 100.36), (c.dur, 100.42))
WEFT = w(8, "rises") + .9, w(8, "hole", 2) + 1.2
THREAD = [(w(2, "goes") - .5, w(4, "that") - .1), (w(6, "knife", 2) - .3, w(7, "where") - .9), (w(7, "up") - .5, SPLIT)]    # when the thread is seen beside the machine


def loom_phase(t):
    return R(t) if t >= FOOT else Q(t) if t >= SPLIT else P(t)


def thread_panel(t):
    return max(window(a, b, t, .45) for a, b in THREAD) if t < SPLIT else 0.0


K = Cam.key


class SHOT(Shot):
    clip = (.02, 60.0)

    def which(self, t):
        return "loom" if t >= FOOT else "main"

    def build(self):
        if self.set == "loom":
            self.L = build.build_loom(deck=deck("flowers-and-leaves")); self.day(); self.foot_light(); return
        h = np.random.default_rng(5).random((8, 50, 8)) < .5
        h[:, 0, :] = [1, 0, 1, 0, 0, 1, 0, 1]
        h[:, 0, ROW - 1] = [1, 1, 1, 0, 1, 1, 1, 0]          # card 3 blank, card 4 hole; card 7 blank
        h[:, 0, [ROW - 2, ROW]] = [[1, 0]] * 8
        self.D1 = DK.Deck(h); front = lambda c, r: c == 1 and r == ROW
        # behind the one hook stands the rest of the machine, dark and out of focus
        self.L = section(range(1, 51), self.D1, only=lambda c, r: front(c, r) or c > 14, one=ROW)
        L = self.L; self.i = int(np.flatnonzero((L.hook_c == 1) & (L.hook_r == ROW))[0])
        thicken("proto_hook", .0005); thicken(f"proto_needle_{ROW}", .0004)
        for n in ("CardCradle", "CardCradleHigh", "GriffeFront"):
            if n in L.ob: L.ob[n].hide_render = True
        m = bpy.data.materials.new("film dusk"); b = bsdf(m); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Alpha"].default_value = .87; b.inputs["Roughness"].default_value = 1; b.inputs["Specular IOR Level"].default_value = 0; m.surface_render_method = "BLENDED"; m.use_transparent_shadow = True
        y = L.w0 + .012 * 0 + .090; me = bpy.data.meshes.new("Dusk"); me.from_pydata([(-3, y, 1), (3, y, 1), (3, y, 5), (-3, y, 5)], [], [(0, 1, 2, 3)]); me.materials.append(m)
        self.dusk = bpy.data.objects.new("Dusk", me); self.sc.collection.objects.link(self.dusk); self.dusk.visible_shadow = False
        kn = bpy.data.materials.new("film blade"); b = bsdf(kn); b.inputs["Base Color"].default_value = mats.srgb("#A9B2BA"); b.inputs["Metallic"].default_value = .7; b.inputs["Roughness"].default_value = .38; b.inputs["Emission Color"].default_value = (.75, .85, 1, 1); b.inputs["Emission Strength"].default_value = .03
        L.ob["GriffeOne"].data.materials.clear(); L.ob["GriffeOne"].data.materials.append(kn)
        self.y = L.w0 - D.HOOK_SIDE * D.MM; self.rig()
        self.section_light(uvw(140, 300, -160), .5, .80); LT.look(.35)
        self.area("RimL", uvw(-120, 520, 60), uvw(100, 300, -177), 3.2, .10, (.80, .90, 1), .5); self.area("RimR", uvw(420, 430, 40), uvw(100, 300, -177), 3.2, .10, (1, .90, .78), .5); self.area("Edge", uvw(-150, 300, -520), uvw(90, 350, -170), 2.2, .25, (.92, .96, 1))

    # the thread among its neighbours, 1.7 m below: its own little stage far to the side, two of them for the two cases
    X, N, STEP = (6.0, 6.36), 9, .017

    def rig(self):
        from loomlib import machine as MC
        co = self.sc.collection; P0 = proto_collection(); self.R = []
        o = {k: bpy.data.objects.get("proto_" + k) or fn().object("proto_" + k, collection=P0) for k, fn in (("mail", MC.proto_mail), ("lingo", MC.proto_lingo))}
        for q in (0, 1):
            self.R.append(dict(cord=Tubes(f"rcord{q}", self.N, 2, .0009, 8, "linen", co), warp=Tubes(f"rwarp{q}", self.N, 9, .0016, 8, "linen", co), mail=Cloud(f"rmail{q}", o["mail"], self.N, co), lingo=Cloud(f"rlingo{q}", o["lingo"], self.N, co)))
        self.weft = Tubes("RigWeft", 1, 60, .0026, 10, "weft", co); mats.set_colour("weft", "#2F66BC")
        for q, x in enumerate(self.X): self.area(f"RKey{q}", (x - .5, -.7, 1.5), (x, .1, 1.0), 5, .3, (1, .88, .72)); self.area(f"RRim{q}", (x + .4, .9, 1.4), (x, .1, 1.0), 6, .3, (.75, .86, 1))

    def set_rig(self, q, lift, glow):
        g, x0 = self.R[q], self.X[q]; k = np.arange(self.N) - self.N // 2; one = (k == 0) * 1.0; x = x0 + k * self.STEP
        zm = D.MAIL_REST + one * lift * D.MM; Y_ = D.MAIL_Y; pts = ((0, 0), (.33, .943), (.34, .97), (.348, .99), (.35, 1), (.352, .99), (.36, .975), (.37, .955), (.80, 0)); A = np.zeros((self.N, 9, 3)); A[:, :, 0] = x[:, None]
        for i, (y, a) in enumerate(pts): A[:, i, 1] = y; A[:, i, 2] = D.CLOTH_Z + (zm - D.CLOTH_Z) * a
        gl = one * glow; g["warp"].update(A); g["warp"].values(glow=gl); g["mail"].set(np.stack([x, 0 * x + Y_, zm], 1), glow=gl * .5); g["lingo"].set(np.stack([x, 0 * x + Y_, zm - .0135], 1), size=np.tile([1.5, 1.5, 1.0], (self.N, 1)))
        g["cord"].update(np.stack([np.stack([x, 0 * x + Y_, zm + .0135], 1), np.stack([x, 0 * x + Y_, zm + .6], 1)], 1)); g["cord"].values(glow=gl)

    def machine(self, P_, pick=None, red_from=0.0):
        """sets the section to phase P_ and lights our own hook only."""
        L = self.L; n, p = split(P_); PO.pose(L, p, n if pick is None else pick + 4 * n)
        i = self.i; m = np.zeros(len(L.lift)); m[i] = 1; lift, push = float(L.lift[i]), float(L.push[i]) / 9; gold = smooth(2, 25, lift); red = push * red_from
        L.cloud["Hooks"].set(glow=m * gold, push=m * red, shown=L.shown); L.cloud["Needles"].set(push=m * red, glow=0 * m, shown=L.shown & ((m == 0) | (self.nb > .01))); L.cloud["Springs"].set(push=m * red * .6, shown=(m > 0) & (self.sp > .01))
        return lift, push, gold, p

    def marks(self, lift, push, p, nm=""):
        u, v = float(D.row_u(ROW)), float(D.row_v(ROW)); hd = 345 * math.sin(math.radians(float(self.L.tilt[self.i]))); g = cycle.griffe(p); s = cycle.cylinder_travel(g); y = -174.825 - 2.2; pt = lambda a, b: uvw(a, b, y)
        for k, q in dict(crook=(u + hd - 3, 349 + lift), hookmid=(u, 215 + lift), foot=(u, 0), knife=(u - 9, 326 + g), needle=(u + 60 + push * 9, v), tip=(-12 + push * 9, v), eye=(u + push * 9, v), spring=(322, v), card=(-1.5 - s, v), prism=(-34 - s, 298)).items(): self.mark(k + nm, pt(*q))

    def on_view(self, v):
        if v in ("hole", "blank"): self.machine(self.q, 4 if v == "hole" else 3, 1.0)

    def at(self, t, f):
        if self.set == "loom":
            self.pose(R(t)); k = heavy(FOOT, c.dur, t); self.fade(0, "Bench"); self.cam(K((.14, -.22, .27 + .03 * k), -20 - 4 * k, 15, .86 + .08 * k, 30)); self.state["phase"] = R(t); return
        W, H = self.qv["size"]; even = lambda a: int(a) // 2 * 2; L = self.L; two = t >= SPLIT
        for r in self.R:
            for k in r.values(): k.ob.hide_render = not two and thread_panel(t) < .01
        self.weft.ob.hide_render = not two
        kn = 1.0 if two else smooth(w(2, "blade") - .5, w(2, "blade") + .4, t); nb = 1.0 if two else smooth(w(4, "needle") - .5, w(4, "needle") + .5, t); sp = 1.0 if two else smooth(w(4, "spring") - .5, w(4, "spring") + .4, t); cd = 1.0 if two else smooth(w(5, "now") - .15, w(5, "now") + .7, t)
        self.nb, self.sp = nb, sp
        see = 1.0 if two else 1 - .999 * max(window(w(5, "now"), TOUCH - .6, t, .5), window(w(7, "where") - 1.2, IN_ - .4, t, .5))
        self.fade(kn, "GriffeOne"); self.fade(0, "Griffe", "AntiTwistGrid"); self.fade(nb * see, "NeedleBoard"); self.fade(sp, "SpringBox"); self.fade(cd, "Cylinder", "Cards"); self.fade(0, "Lacing")
        if two:
            self.q = Q(t); st = []
            for v, pk in (("hole", 4), ("blank", 3)):
                lift, push, gold, p = self.machine(self.q, pk, 1.0); self.marks(lift, push, p, "" if v == "hole" else "2"); st.append((lift, gold)); self.set_rig(0 if v == "hole" else 1, lift, gold)
                self.cam(K(uvw(94, 340, -175), 5, 3, .240, 100), v, size=(even(W / 2), even(H * .64)), fstop=4)
            k = heavy(*WEFT, t); a, b = self.X[0] - .15, self.X[1] + .15; xs = np.linspace(a, a + (b - a) * max(k, .001), 60); self.weft.update(np.stack([xs, 0 * xs + .16, 0 * xs + D.CLOTH_Z + .0], 1)[None]); self.weft.ob.hide_render = k < .005
            x = (self.X[0] + self.X[1]) / 2; self.cam(K((x, .20, 1.004), 0, 23, .128, 70), "main", size=(even(W), even(H * .36))); self.mark("t1", (self.X[0], .35, D.MAIL_REST + st[0][0] * .001)); self.mark("t2", (self.X[1], .35, D.MAIL_REST))
        else:
            red = smooth(TOUCH - .1, TOUCH + .4, t); lift, push, gold, p = self.machine(P(t), None, red); self.marks(lift, push, p)
            k, fs = self.camera(t); self.cam(k, fstop=fs)
            if thread_panel(t) > .01:
                self.set_rig(0, lift, gold); self.cam(K((self.X[0], .31, .985), -34, 9, .200, 60), "thread", size=(even(W * .25), even(H * .44)))
        self.state.update(phase=self.q if two else P(t), two=two, panel=thread_panel(t))

    def camera(self, t):
        whole = K(uvw(182, 216, -175), 7, 3, .475, 85); head = K(uvw(150, 338, -175), 6, 3, .272, 85)
        near_blank, near_hole = K(uvw(4, 275, -175), 3, 2, .062, 85), K(uvw(-2, 275, -175), 3, 2, .052, 85)
        tr = Track(
            (0, K(uvw(112, 45, -175), 16, 7, .17, 85)), (.5, K(uvw(112, 45, -175), 16, 7, .17, 85)), (w(1, "standing"), K(uvw(100, 178, -175), 10, 4, .43, 85)), (w(2, "in"), K(uvw(100, 178, -175), 10, 4, .43, 85)),
            (w(2, "blade") - .1, K(uvw(94, 342, -175), 12, 5, .105, 85)), (w(2, "knife") + .7, K(uvw(94, 342, -175), 12, 5, .105, 85)), (w(2, "knife", 2) - .1, whole), (w(3, "no") - .1, whole),
            (w(4, "runs"), K(uvw(150, 292, -175), 14, 6, .26, 85)), (w(4, "around") - .5, K(uvw(100, 274, -175), 24, 14, .070, 85)), (w(4, "hook") + .5, K(uvw(100, 274, -175), 24, 14, .070, 85)),
            (w(4, "spring") + .1, K(uvw(300, 274, -175), 8, 5, .095, 85)), (w(4, "holds") + .4, K(uvw(300, 274, -175), 8, 5, .095, 85)),
            (w(5, "card") + .2, K(uvw(18, 278, -160), 38, 12, .150, 85)), (w(6, "solid"), K(uvw(6, 276, -165), 34, 9, .085, 85)), (TOUCH + .1, near_blank), (w(6, "back", end=True) + .4, near_blank),
            (w(6, "tips") + .3, head), (w(7, "where") - 1.3, head), (w(7, "hole") - .2, K(uvw(6, 276, -165), 34, 9, .085, 85)), (IN_ + .1, near_hole), (w(7, "through") + .5, near_hole), (w(7, "nothing") + .5, head), (SPLIT, head))
        return tr(t), 2.8
