"""Hole, no hole. One hook, one knife, one needle; then the card; then both cases side by side.

The machine is always large. What happens 1.7 m further down is shown in a second picture beside or below it."""
from .base import *
if bpy:
    from .section import section, thicken, tint
    from loomlib import weaver, joints as JO, knots as KN, machine as MC, cloth as CL
c = Clock("s05"); w = c.w
ROW = 3
TOUCH, IN_ = w(6, "pushes") - .1, w(7, "slips") - .2          # the two moments of contact
NEW = w(5, "now") - .30                          # cut: the block with its card comes in
CUT1, CUT2 = w(2, "in") - .15, w(4, "that") - .12          # cuts: to the blade; to the needle
P = Flow(  # running number of the pick; the loom stands still between equal values
    (0, 0), (w(2, "knife", 2) - .1, 0), (w(2, "knife", 2) + 1.7, .36), (w(2, "goes") - .5, .37), (w(2, "goes") + 1.1, .47),
    (w(3, "left") - .4, .60), (w(3, "left") + 1.0, 1.0), (w(3, "every") + .1, 1.0), (w(3, "rise", end=True) - .15, 1.42),
    (w(3, "every", 2) - .1, 1.60), (w(3, "every", 2) + .9, 2.0), (w(4, "forward", end=True) + .1, 2.0), (NEW, 2.60), (w(5, "card"), 2.70),
    (w(6, "where") - .1, 2.772), (w(6, "solid"), 2.783), (TOUCH, 2.788), (w(6, "back", end=True) + .5, 2.822), (w(6, "tips") - .1, 2.826), (w(6, "knife", end=True) + .1, 2.90), (w(6, "knife", 2) - .1, 3.0),
    (w(6, "without") + .5, 3.36), (w(6, "stays"), 3.45), (w(6, "down", end=True) + .8, 3.55), (w(7, "where") - .2, 3.76), (w(7, "hole"), 3.781), (IN_, 3.787), (w(7, "through") + .3, 3.84), (w(7, "nothing") + .2, 3.95), (w(7, "stays"), 4.0),
    (w(7, "up") - .15, 4.0), (w(7, "goes") + 1.2, 4.38))
SPLIT = w(8, "hole") - 1.35                      # from here on both cases side by side
Q = Flow((SPLIT, 0), (w(8, "hole") + .1, 0), (w(8, "rises") + 1.0, .42), (w(8, "card") - .1, .55), (w(8, "nothing", end=True), .74), (w(8, "chooses") - .7, .80), (w(8, "chooses") + .25, .92), (w(8, "lifting"), .99))
FOOT = w(8, "lifting") - .35                      # cut to the pedal
R = Flow((FOOT, 99.96), (FOOT + .3, 100.0), (FOOT + 2.3, 100.36), (c.dur, 100.42))
WEFT = w(8, "rises") + .9, w(8, "hole", 2) + 1.2
THREAD = [(w(2, "goes") - .5, CUT2), (w(6, "knife", 2) - .3, w(7, "where") - .9), (w(7, "up") - .5, SPLIT)]    # when the thread is seen beside the machine


def loom_phase(t):
    return R(t) if t >= FOOT else Q(t) if t >= SPLIT else P(t)


def thread_panel(t):
    return max(window(a, b, t, .45) for a, b in THREAD) if t < SPLIT else 0.0


K = Cam.key
LIFTED = 1.25                                    # mm: the thick hook of this scene stands on the loop of its cord
PANE = .60                                       # height of the upper halves


class SHOT(Shot):
    clip = (.02, 60.0)

    def which(self, t):
        return "loom" if t >= FOOT else "main"

    def build(self):
        if self.set == "loom":
            self.L = build.build_loom(deck=deck("flowers-and-leaves")); weaver.build(self.L); self.day(); self.foot_light(); bpy.data.lights["Foot"].energy *= 1.7; return
        h = np.random.default_rng(5).random((8, 50, 8)) < .5
        h[:, 0, :] = [1, 0, 1, 0, 0, 1, 0, 1]
        h[:, 0, ROW - 1] = [1, 1, 0, 0, 1, 1, 0, 0]          # card 3 blank, card 4 hole; side by side: 4 and 5 against 6 and 7
        h[:, 0, [ROW - 2, ROW]] = [[1, 0]] * 8
        self.D1 = DK.Deck(h); front = lambda c, r: c == 1 and r == ROW
        # behind the one hook stands the rest of the machine, dark and out of focus
        self.L = section(range(1, 51), self.D1, only=lambda c, r: front(c, r) or c > 14, one=ROW)
        L = self.L; self.i = int(np.flatnonzero((L.hook_c == 1) & (L.hook_r == ROW))[0])
        g_ = MC.proto_hook(12, 41); bpy.data.objects["proto_hook"].data = g_.mesh("proto_hook_round"); thicken("proto_hook", .0012); self.stand(); self.board(); thicken(f"proto_needle_{ROW}", .0006); tint("cut", (.36, .26, .155), .12); tint("walnut", (.62, .52, .42)); tint("card", (.60, .63, .70))
        for n in ("CardCradle", "CardCradleHigh", "GriffeFront"):
            if n in L.ob: L.ob[n].hide_render = True
        m = bpy.data.materials.new("film dusk"); b = bsdf(m); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Alpha"].default_value = .86; b.inputs["Emission Color"].default_value = (.30, .45, .80, 1); b.inputs["Emission Strength"].default_value = .022; b.inputs["Roughness"].default_value = 1; b.inputs["Specular IOR Level"].default_value = 0; m.surface_render_method = "BLENDED"; m.use_transparent_shadow = True
        y = L.w0 + .090; me = bpy.data.meshes.new("Dusk"); me.from_pydata([(-3, y, 1), (3, y, 1), (3, y, 5), (-3, y, 5)], [], [(0, 1, 2, 3)]); me.materials.append(m)
        self.dusk = bpy.data.objects.new("Dusk", me); self.sc.collection.objects.link(self.dusk); self.dusk.visible_shadow = False
        kn = bpy.data.materials.new("film blade"); b = bsdf(kn); b.inputs["Base Color"].default_value = mats.srgb("#A9B2BA"); b.inputs["Metallic"].default_value = .7; b.inputs["Roughness"].default_value = .38; b.inputs["Emission Color"].default_value = (.75, .85, 1, 1); b.inputs["Emission Strength"].default_value = .03
        L.ob["GriffeOne"].data.materials.clear(); L.ob["GriffeOne"].data.materials.append(kn)
        self.y = L.w0 - D.HOOK_SIDE * D.MM; self.rig()
        self.section_light(uvw(140, 300, -160), .5, .80); LT.look(.35)
        self.area("RimL", uvw(-120, 520, 60), uvw(100, 300, -177), 2.0, .10, (.80, .90, 1), .5); self.area("RimR", uvw(420, 430, 40), uvw(100, 300, -177), 3.2, .10, (1, .90, .78), .5); self.area("Edge", uvw(-150, 300, -520), uvw(90, 350, -170), 2.2, .25, (.92, .96, 1))

    def stand(self):
        """the thickened wire must not sink into the board: up by what it has grown, and at the foot by the loop under the bend."""
        o = bpy.data.objects["proto_hook"]; me = o.data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
        k = np.clip((v[:, 2] - .06) / .19, 0, 1); v[:, 2] += (1.2 + LIFTED * (1 - k * k * (3 - 2 * k))) * D.MM; me.vertices.foreach_set("co", v.ravel()); me.update()

    HOLE, FRONT, UNDER = 3.0, 4.6, 3.25               # mm: radius of the holes in the board of this scene; the saw cut stands this far in front of ours; the holes are under the taut cords, this far in front of the wire

    def board(self):
        """the board under the hooks, sawn off in front of our hook and not through it; only our hole is cut open to the front."""
        r, a = self.HOLE, (self.L.w0 - D.OY) / D.MM - D.HOOK_SIDE - self.UNDER; U = D.row_u(np.arange(1, 9)) - 5; f = a - self.FRONT; m = a + 3.425; u0, u1, w1 = 22.5, 252.5, 200.0; mm = D.MM; g = Geo(21)
        class Same:                                  # one piece of timber: the grain runs on from part to part
            def uniform(self, *q): return np.array([.3, -.2, .1])
        g.rng = Same(); q = np.linspace(0, 2 * math.pi, 48, False); arc = np.linspace(math.pi, 0, 25); c = float(U[ROW - 1])
        out = [(u0, f), (c - r, f), *[(c + r * math.cos(x), a + r * math.sin(x)) for x in arc], (c + r, f), (u1, f), (u1, m), (u0, m)]
        F = frame(uvw(0, -9.5, 0), X, Y, Z); g.plate(np.array(out) * mm, 19 * mm, F, .00003, "walnut", [np.stack([u + r * np.cos(q), a + r * np.sin(q)], 1) * mm for u in U if u != c])
        W_ = D.col_w(np.arange(2, 51)) - D.HOOK_SIDE - self.UNDER
        for z, up in ((0, 1), (-19, -1)):
            G = frame(uvw(0, z, 0), X, Y * up, Z * up); g.bored(U * mm, np.sort(W_ * up) * mm, (u0 * mm, u1 * mm, *(sorted((m * up * mm, w1 * up * mm)))), r * mm, 24, .019 if up > 0 else .002, G, "walnut", "dark", False, chamfer=.0003)
        MC._skirt(g, (u0, u1), (-19, 0), (m, w1), skip=((1, -1),)); g.g = [np.stack([2 * q_[:, 0] + .11, 2 * (q_[:, 2] - 2.655) + .07, q_[:, 1]], 1) for q_ in g.v]      # the grain runs along the board: the cut shows end grain
        o = self.L.ob["RestBoard"]; o.data = g.mesh("RestBoardCut", tuple(o.location)); me = o.data; me.materials.append(mats.get("cut")); n = len(me.materials) - 1
        for p in me.polygons:                         # fresh saw cuts: the front, and the walls of the open hole
            x, y = (p.center.x + o.location.x - D.OX) / mm, (p.center.y + o.location.y - D.OY) / mm
            if abs(p.normal.z) < .5 and (y < f + .5 or abs(x - c) < r + .5 and y < a + r + .5): p.material_index = n

    # the thread among its neighbours, 1.7 m below: its own little stage far to the side, two of them for the two cases.
    # A coarse, narrow cloth with its warp, mails, reed, race, shuttle and weft. Warp, cords, reed and race leave the picture; the
    # weft is laid by the shuttle and pushed home by the reed. The two stages differ in one thing: our thread is up or down.
    X, STEP, HALF, OLD = (6.0, 9.0), .014, 6, 40            # places; spacing of the threads; threads on each side of ours; picks woven before
    FINE = 8                                                 # rings of a weft from one warp thread to the next
    WR, FR, PP, AW, AF = .0015, .0021, .0047, .0006, .0031     # radii of warp and weft, spacing of the wefts, crimp of warp and weft
    EYE = np.array([1.9, 1.3, 1.25])                          # size of the mails: the thread has room in the eye

    def rig(self):
        from loomlib import loom as LM
        co = self.sc.collection; P0 = proto_collection(); self.R = []; self.k = np.arange(-self.HALF, self.HALF + 1); self.N = n = len(self.k); one = self.k == 0
        for m, col in (("cream", "#F0E6D0"), ("cord_plain", "#A08C68")): mats.MAKERS[m] = mats._thread(mats.srgb(col), 0, .5, strength=1.1)      # smooth: a twist this fine only flickers
        o = {k: bpy.data.objects.get("proto_" + k) or fn().object("proto_" + k, collection=P0) for k, fn in (("mail", MC.glass_mail), ("lingo", MC.proto_lingo))}; JO.mail_joints(P0); knot = bpy.data.objects["mail_joint_0"]; q_ = JO.lines(); self.tie = [q_["mail_a"][0], q_["mail_b"][0], q_["mail_c"][0], q_["mail_c"][-1]]      # where the strands leave the knots
        dim = np.where(one, 0.0, .74); self.W = n * self.FINE + 1 + CL.RINGS; _, yp, zp = D.SLEY_PIVOT; zc = zp - D.SLEY_R; race = zc - D.RACE_DROP
        g = Geo(95)                                              # reed and race hang from the pivot of the sley, high above the picture
        for x in (np.arange(n + 1) - n / 2) * self.STEP: g.box((.0005, .0034, .29), frame((x, yp - D.REED_HALF + .0017, zc + .085)), 0, "iron")
        T = frame((0, yp + D.SHUTTLE_LY, race)) @ np.array([[1, 0, 0, 0], [0, math.cos(D.RACE_TILT), -math.sin(D.RACE_TILT), 0], [0, math.sin(D.RACE_TILT), math.cos(D.RACE_TILT), 0], [0, 0, 0, 1]])
        g.box((2.0, .074, .070), T @ frame((0, .001, -.035)), .004, "walnut", 0)
        for q in (0, 1):
            r = dict(cord=Tubes(f"rcord{q}", 2 * n, 2, .00052, 8, "ply", co), leash=Tubes(f"rleash{q}", 2 * n, 2, .00052, 8, "ply", co), knot=Cloud(f"rknot{q}", knot, n, co), warp=Tubes(f"rwarp{q}", n, self.OLD * 4 + 4 + sum(CL.GIVE_N), self.WR, 16, "cream", co, up=(0, 0, 1)),
                     cloth=Tubes(f"rcloth{q}", self.OLD, self.W, self.FR, 14, "weft", co, up=(0, 0, 1)), mail=Cloud(f"rmail{q}", o["mail"], n, co), lingo=Cloud(f"rlingo{q}", o["lingo"], n, co), weft=Tubes(f"RigWeft{q}", 1, self.FINE + 1 + 2 * CL.RINGS + n * self.FINE + 7, self.FR, 16, "weft", co, up=(0, 0, 1)))
            r["mail"].set(dim=dim * .6, size=np.tile(self.EYE, (n, 1))); r["lingo"].set(dim=dim); r["knot"].set(dim=dim, size=np.tile(self.EYE, (n, 1))); r["cord"].values(dim=np.repeat(dim, 2)); r["leash"].values(dim=np.repeat(dim, 2)); r["warp"].values(dim=dim)
            if q == 0: from .section import flat; dent = flat("film dent", "#8E979F", 0, .45)
            r["reed"] = g.object(f"RigReed{q}", D.SLEY_PIVOT, co); r["reed"].location.x = self.X[q]
            for sl in r["reed"].material_slots: sl.material = dent if sl.material.name.startswith("iron") else sl.material
            r["shuttle"] = LM.shuttle(self.FR).object(f"RigShuttle{q}", (0, 0, 0), co); r["shuttle"].rotation_euler.x = -math.atan(D.SHED); r["woven"] = None; self.R.append(r)
        self.neck = Cloud("OurCord", JO.teaching_cord(P0, 420), 1, co)      # looped on the bend of the hook; both strands go down through the board
        self.back = Cloud("BackLoops", JO.teaching_loop(P0), len(self.L.hook_n), co); self.back.set(shown=self.L.shown & (np.arange(len(self.L.hook_n)) != self.i), dim=np.full(len(self.L.hook_n), .86))      # the same on the hooks behind, in the dark like them
        mats.set_colour("weft", "#2C5FB0")
        for q, x in enumerate(self.X): self.area(f"RKey{q}", (x - .5, -.55, 1.75), (x, .12, 1.0), 8, .35, (1, .90, .76)); self.area(f"RRim{q}", (x + .45, .95, 1.5), (x, .12, 1.0), 9, .35, (.75, .86, 1))

    ease = staticmethod(lambda x: x * x * (3 - 2 * x))

    def now(self, state):
        """the pick of the scene: ours up or down, the others down; the outermost thread at each edge weaves plain, as always: up."""
        return np.where(self.k == 0, state, np.where(np.abs(self.k) == self.HALF, 1.0, -1.0))

    def over(self, last, state):
        """which warp threads lie over each woven weft, newest first: +1 over, -1 under. Plain cloth, then the pick of the scene."""
        j = np.arange(self.OLD + 2); S = np.where((self.k[None] + (last - j)[:, None]) % 2 == 0, 1.0, -1.0)
        if last == 0: S[0] = self.now(state)
        return S

    def set_rig(self, q, lift, glow, state=1, p=0.0, fly=None):
        """fly: None = only the thread is shown rising and sinking, nothing is woven; else 0..1 = way of the shuttle in phase p."""
        g, x0, n, k = self.R[q], self.X[q], self.N, self.k; one = (k == 0) * 1.0; x = x0 + k * self.STEP; Zc, Y_ = D.CLOTH_Z, D.MAIL_Y; pp, D_ = self.PP, self.WR + self.FR
        weave = fly is not None; last = 0 if weave and p >= .75 - 1e-6 else -1; reed = cycle.reed(p) * D.MM if weave else D.REED_BACK
        now = self.now(state); rise = one * lift + (np.abs(k) == self.HALF) * (cycle.hook_state(p, ROW, True, False)["lift"] if weave else 0.0)      # the edge threads rise for this line in both cases
        off = -pp * ((cycle.takeup(p) if weave else 0.0) - 1 - last); S = self.over(last, state); low_ = Zc - D.SHED * Y_; zm = low_ + rise * D.MM; play = KN.EYE[1] * D.MM * self.EYE[2] - self.WR; mz = zm - play; zm = zm - 2 * play * self.ease(np.clip((zm - Zc + .005) / .010, 0, 1))      # the thread lies against the upper end of its eye while the weight pulls, against the lower when the cord does
        front = D.reed_front(reed, self.FR) - self.FR                                            # the reed pushes with its front edge
        # wefts: across every thread, over or under it, easing from one to the next between them; each turns into the next at the edge
        W = n * self.FINE + 1; e = .30; H_ = self.FINE + 1; u = np.linspace(-e, n - 1 + e, W); i = np.clip(np.floor(u).astype(int), 0, n - 1); i1 = np.minimum(i + 1, n - 1); f = self.ease(np.clip(u - i, 0, 1)); wx = (u - self.HALF) * self.STEP; w_ = float(wx[-1])
        crimp = lambda s: -(s[..., i] * (1 - f) + s[..., i1] * f) * self.AF; own = np.array(mats.silk("#2C5FB0")[:3]); LL = 2 * w_ + 2.1 * pp; rg = np.arange(1, CL.RINGS + 1) / CL.RINGS; B_ = .85      # one thread: place on it = line * LL + way from the edge
        if g["woven"] != (last, state):
            m = self.OLD; Z_ = crimp(S[:m]); Q = np.empty((m, self.W, 3)); A_ = np.empty((m, self.W)); o, y, h = CL.turn(pp, B_ * pp)
            for r in range(m):                               # every line runs the way the shuttle went and ends with its turn; even picks ran to the right
                d = 1 if (last - r) % 2 == 0 else -1; Q[r, :W, 0] = d * wx; Q[r, :W, 1] = -r * pp; Q[r, :W, 2] = Z_[r][::d]; E = Q[r, W - 1]; A_[r] = (last - r) * LL + np.r_[wx + w_, 2 * w_ + (LL - 2 * w_) * rg]
                Q[r, W:] = np.stack([E[0] + d * o, E[1] + y, E[2] + (Z_[r - 1][::d][-1] - E[2]) * h], 1) if r else E + np.outer(rg * 6e-5, [d, 0, 0])
            Q += [x0, 0, Zc]; CL.dress(g["cloth"], Q, self.FR, A_, own * CL.tone(A_)[..., None], 1.0); g["woven"] = (last, state)
        g["cloth"].ob.location.y = off
        # the shuttle glides on the lower threads just before the reed; its thread comes out of the last line, goes round the outermost
        # warp thread and runs straight to its eye. The reed pushes it home and draws the bow at the edge in to a turn like the others.
        low = lambda y: Zc - D.SHED * y; sy = D.REED_BACK - .030; sx = -.50 + 1.0 * (fly or 0.0)
        g["shuttle"].location = (x0 + sx, sy, low(sy) + self.WR + .0004); g["shuttle"].hide_render = not weave or not -.49 < sx < .49
        dl = 1 if last == 0 else -1; ex = sx; ey = sy + D.SHUTTLE_EYE[0]; ez = low(sy) + .016 - Zc; cross = (off + .05, 0 * x, 0 * x, 0.0); rho = 1.7 * pp; stub = np.stack([dl * wx[-H_:], np.full(H_, off), crimp(S[0])[::dl][-H_:]], 1); z0 = stub[-1, 2]; a0 = last * LL + wx[-H_:] + w_
        length = lambda P: np.cumsum(np.linalg.norm(np.diff(np.vstack([[0, 0], P]), axis=0), axis=1))
        # while the shuttle comes nearer its thread is slack and trails in a fold behind the eye (cloth.slack)
        fold = CL.slack((-ex - w_, ey - off), (.50 - w_, ey - off), rho, self.FR) if last and fly and fly > 0 else None
        if fold is not None:
            F, turn_, sag = fold; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(F, axis=0), axis=1))]; u = np.clip(l / max(l[turn_], 1e-9), 0, 1); v = self.ease(np.clip((l - l[turn_]) / max(l[-1] - l[turn_], 1e-9), 0, 1)); zt = ez + (-D.SHED * F[turn_, 1] + self.FR - ez) * float(self.ease(min(1.0, sag / CL.SAG)))
            F = np.column_stack([F, np.where(l <= l[turn_], z0 + (zt - z0) * u - sag * np.sin(math.pi * u), zt + (ez - zt) * v)])
        if fold is not None and ex <= -w_ + 1e-6:
            T = CL.spread(F, W + 2 * CL.RINGS + 7)[1:]; l = length(T[:, :2]); Pw = np.vstack([stub, np.stack([dl * (w_ + T[:, 0]), off + T[:, 1], T[:, 2]], 1)]); al = np.r_[a0, last * LL + 2 * w_ + l]
        elif last == 0 or ex <= -w_ + 1e-6:
            T, _ = CL.round_to((dl * ex - w_, ey - off), rho, CL.RINGS, W + CL.RINGS + 6); l = length(T); Pw = np.vstack([stub, np.stack([dl * (w_ + T[:, 0]), off + T[:, 1], z0 + (ez - z0) * l / l[-1]], 1)]); al = np.r_[a0, last * LL + 2 * w_ + l]
        else:
            (o, y, h), (To, Ty), aT = CL.open_bow((-ex - w_, ey - off), rho, front - off, pp, B_); q = np.minimum(wx, min(ex, w_)); laid = lambda q: off + Ty + (ey - off - Ty) * (q + w_ + To) / (ex + w_ + To)
            
            if fold is not None:
                gi = np.flatnonzero((F[1:, 0] <= 0) & (np.arange(1, len(F)) > turn_))[0] + 1; tt = F[gi - 1, 0] / max(F[gi - 1, 0] - F[gi, 0], 1e-9); pt = F[gi - 1] + (F[gi] - F[gi - 1]) * tt; Fb = CL.spread(np.vstack([F[:gi], pt]), CL.RINGS + 1)[1:]; To, Ty = 0.0, float(pt[1])
            yw = np.minimum(laid(q), front); s = (q + w_ + To) / (ex + w_ + To); cc = np.clip(1 - np.maximum(yw, min(front, .05)) / .022, 0, 1) ** 2; lw = -D.SHED * np.maximum(yw, 0)
            over = np.maximum(lw + D_ + .0001, z0 + (ez - z0) * s); hh = (now[i] > 0) * (1 - f) + (now[i1] > 0) * f
            z = CL.between(lw, float(rise[0]) * D.MM * np.maximum(yw, 0) / Y_, over, D_ + .0001, hh, CL.WAVE * self.STEP) * (1 - cc) + crimp(now) * cc; m = float(self.ease(np.clip((ex + w_) / .05, 0, 1))); z = z * m + (z0 + (ez - z0) * s) * (1 - m); t = math.atan2(ey - off - Ty, ex + w_ + To) * (1 - float(self.ease(np.clip((float(laid(w_)) - front) / .012, 0, 1))))
            if fold is not None: o, y, zf = Fb[:, 0], Fb[:, 1], Fb[:, 2]; z = z + (zf[-1] + (ez - zf[-1]) * s - z) * (1 - m); h = (zf + (z[0] - zf[-1]) * rg ** 4 - z0) / (z[0] - z0 if abs(z[0] - z0) > 1e-6 else 1e-6)
            if ex > w_: C_, S_ = math.cos(t), math.sin(t); v = (ex - w_, ey - yw[-1]); T, _ = CL.round_to((v[0] * C_ + v[1] * S_, v[1] * C_ - v[0] * S_), rho, CL.RINGS, 6); T = CL.spread(np.vstack([[0, 0], np.stack([T[:, 0] * C_ - T[:, 1] * S_, T[:, 0] * S_ + T[:, 1] * C_], 1)]), CL.RINGS + 7)[1:]
            else: T = np.array([ex - q[-1] + 1e-9, ey - yw[-1]]) * np.linspace(0, 1, CL.RINGS + 7)[1:, None]
            l = length(T); Pw = np.vstack([stub, np.stack([-(w_ + o), off + y, z0 + (z[0] - z0) * h], 1), np.stack([q, yw, z], 1), np.stack([q[-1] + T[:, 0], yw[-1] + T[:, 1], z[-1] + (ez - z[-1]) * l / max(l[-1], 1e-9)], 1)])
            al = np.r_[a0, last * LL + 2 * w_ + (LL - 2 * w_) * rg, q + w_, q[-1] + w_ + l]; at = lambda v: np.interp(k * self.STEP, wx, v); cross = (at(yw), at(z), self.ease(np.clip((ex - k * self.STEP) / .02, 0, 1)), at(cc))
        CL.dress(g["weft"], (Pw + [x0, 0, Zc])[None], self.FR, al[None], (own * CL.tone(al)[:, None])[None], 1.0); g["path"] = Pw + [x0, 0, Zc]
        # warp: through the cloth, then straight to its eye and on to the back (it leaves the picture there); where the new weft lies
        # it gives way a little, over it or under it
        m = self.OLD * 4 + 1; j = np.arange(m); r, f_ = j // 4, self.ease((j % 4) / 4); G = 3 + sum(CL.GIVE_N); A = np.empty((n, m + G, 3)); A[:, :, 0] = x[:, None]
        A[:, G:, 1] = off - j / 4 * pp; A[:, G:, 2] = Zc + (S[r] * (1 - f_[:, None]) + S[r + 1] * f_[:, None]).T * self.AW; yw, zw, on, c = cross
        ya, za = CL.give_way(off, A[:, G, 2], Y_, zm, yw, Zc + zw, now > 0, (D_ + .0001) * (1 - c) + (self.AW + self.AF) * c, c, on, .020, pp); A[:, 3:G, 1], A[:, 3:G, 2] = ya[:, :-1], za[:, :-1]
        for i_, (y, z) in enumerate(((1.45, 0 * x + Zc), (Y_ + .004, zm + (Zc - zm) * .004 / 1.1), (Y_, zm))): A[:, i_, 1], A[:, i_, 2] = y, z
        g["warp"].update(A); fade = np.r_[np.ones(G), np.exp(-j / 30.0)]; g["warp"].values(glow=(one * glow)[:, None] * fade)
        # the edge threads rise too, but nobody speaks of them: while they are up they sink into the dark
        hush = np.where(np.abs(k) == self.HALF, .17 * np.clip(rise / 12, 0, 1), 0.0); dim = np.where(k == 0, 0.0, .74) + hush
        g["warp"].values(dim=np.where(k == 0, 0.0, .74)[:, None] + hush[:, None] * np.r_[np.ones(G), np.exp(-j / 4.0)]); g["mail"].set(dim=dim * .6 + hush * 2); g["knot"].set(dim=dim); g["lingo"].set(dim=dim); g["cord"].values(dim=np.repeat(dim, 2)); g["leash"].values(dim=np.repeat(dim, 2))
        gl = one * glow; col = lambda z, v=(0, 0, 0): np.stack([x + v[0] * self.EYE[0] * D.MM, 0 * x + Y_ + v[1] * self.EYE[1] * D.MM, z + v[2] * self.EYE[2] * D.MM], 1); two = lambda q: np.stack(q, 1).reshape(-1, 2, 3); T_ = self.tie
        g["mail"].set(col(mz), glow=gl * .25); g["knot"].set(col(mz), glow=gl); g["lingo"].set(col(mz - .20)); g["cord"].update(two([np.stack([col(mz, v), col(mz, (0, math.copysign(KN.BOARD_OFF, v[1]), KN.BOARD_UP))], 1) for v in T_[:2]])); g["cord"].values(glow=np.repeat(gl, 2)); g["leash"].update(two([np.stack([col(mz, v), col(mz, (0, float(KN.down_line(np.array(-159.0), math.copysign(1, v[1]))[1]), -159.0))], 1) for v in T_[2:]]))
        g["reed"].rotation_euler.x = D.sley_angle(reed, self.FR)

    def rig_seen(self, which):
        """which: the stage that the camera looks at (0, 1), or None."""
        for q, r in enumerate(self.R):
            for n in ("cord", "knot", "leash", "warp", "cloth", "mail", "lingo", "weft"): r[n].ob.hide_render = q != which
            r["reed"].hide_render = q != which
            if q != which: r["shuttle"].hide_render = True

    def machine(self, P_, first=None, red_from=0.0, cards=True):
        """sets the section to phase P_ and lights our own hook only. first: number of the card at P_ = 0."""
        L = self.L; n, p = split(P_); i = self.i; h = cycle.griffe(p); s = cycle.cylinder_travel(h)
        def alone(lift, tilt, push, facing):         # one hook on its own: without the small nudge of the passing knife, and free before there is a card
            lift, tilt, push = lift.copy(), tilt.copy(), push.copy()
            q = 0.0 if facing[i] or not cards else max(0.0, cycle.NEEDLE_TRAVEL - s)
            push[i] = q; tilt[i] = math.degrees(math.atan2(q * cycle.HOOK / cycle.needle_eye_v(ROW), cycle.HOOK))
            return lift, tilt, push
        PO.pose(L, p, n if first is None else first + n, adjust=alone)
        self.neck.set([uvw(float(D.row_u(ROW)), float(L.lift[i]) + 1.2 + LIFTED, float(L.hook_w[i]) - D.HOOK_SIDE)], glow=np.array([.5 * smooth(2, 25, float(L.lift[i]))])); self.back.set(D.world(L.hook_u, L.lift + 1.2 + LIFTED, L.hook_w - D.HOOK_SIDE))
        m = np.zeros(len(L.lift)); m[i] = 1; lift, push = float(L.lift[i]), float(L.push[i]) / 9; gold = smooth(2, 25, lift); red = push * red_from
        L.cloud["Hooks"].set(glow=m * gold, push=m * red, shown=L.shown); L.cloud["Needles"].set(push=m * red, glow=0 * m, shown=L.shown & (self.nb > .01)); L.cloud["Springs"].set(push=m * red * .6, shown=(m > 0) & (self.sp > .01))
        return lift, push, gold, p

    def marks(self, lift, push, p, nm=""):
        u, v = float(D.row_u(ROW)), float(D.row_v(ROW)); hd = 345 * math.sin(math.radians(float(self.L.tilt[self.i]))); g = cycle.griffe(p); s = cycle.cylinder_travel(g); y = -174.825 - 2.2; pt = lambda a, b: uvw(a, b, y)
        for k, q in dict(crook=(u + hd - 3, 349 + lift), hookmid=(u, 215 + lift), foot=(u, 0), knife=(u - 9, 326 + g), needle=(u + 60 + push * 9, v), tip=(-12 + push * 9, v), eye=(u + push * 9, v), spring=(322, v), card=(-1.5 - s, v), prism=(-34 - s, 298)).items(): self.mark(k + nm, pt(*q))

    def on_view(self, v):
        if self.set == "main" and self.state.get("two"):            # each lower picture shows its own thread only
            self.rig_seen({"main": 0, "stays": 1}.get(v))
            if v in ("main", "stays"): self.set_rig(*self.low[v])
        elif self.set == "main": self.rig_seen(0 if v == "thread" else None)      # the small picture shows our thread, the large one does not
        if v in ("hole", "blank"): self.machine(self.q, 4 if v == "hole" else 6, 1.0)

    def at(self, t, f):
        if self.set == "loom":
            self.pose(R(t)); weaver.pose(self.L, R(t), take="s05", t=t); k = heavy(FOOT, c.dur, t); self.fade(0, "Bench"); self.cam(K((.13, -.30, .235 + .01 * k), 25 - 5 * k, 9, .60 + .04 * k, 40)); self.state["phase"] = R(t); return
        W, H = self.qv["size"]; even = lambda a: int(a) // 2 * 2; L = self.L; two = t >= SPLIT
        self.rig_seen(None)
        # parts are added at the cuts, never dissolved
        kn, nb, sp, cd = (float(two or t >= x) for x in (CUT1, CUT2, CUT2, NEW)); self.nb, self.sp = nb, sp
        self.fade(kn, "GriffeOne"); self.fade(0, "Griffe", "AntiTwistGrid"); self.fade(nb, "NeedleBoard"); self.fade(sp, "SpringBox"); self.fade(cd, "Cylinder", "Cards"); self.fade(0, "Lacing")
        if two:
            self.q = Q(t); self.low = {}; k = self.k_ = heavy(*WEFT, t)
            for v, pk in (("hole", 4), ("blank", 6)):
                lift, push, gold, p = self.machine(self.q, pk, 1.0); self.marks(lift, push, p, "" if v == "hole" else "2"); self.low["main" if v == "hole" else "stays"] = (0 if v == "hole" else 1, lift, gold * .5, 1 if v == "hole" else -1, p, k)
                a_ = 1 - smooth(SPLIT, SPLIT + 2.2, t); self.cam(K(uvw(86, 335, -175), 5 + 3 * a_, 3, .235 + .016 * a_, 100), v, size=(even(W / 2), even(H * PANE)), fstop=4)
            for q, v in ((0, "main"), (1, "stays")): self.cam(self.side(q), v, size=(even(W / 2), even(H * (1 - PANE))))
        else:
            red = smooth(TOUCH - .1, TOUCH + .4, t); lift, push, gold, p = self.machine(P(t), None, red, t >= NEW); self.marks(lift, push, p)
            k, fs = self.camera(t); self.cam(k, fstop=fs)
            if thread_panel(t) > .01:
                self.set_rig(0, lift, gold * .5); self.cam(self.side(0, .225), "thread", size=(even(W * .325), even(H * .44)))
        self.state.update(phase=self.q if two else P(t), two=two, weft=self.k_ if two else 0.0, panel=thread_panel(t))

    def side(self, q, high=.185):
        """the thread among its neighbours from the side, with the edge of the cloth: what is lifted stands plainly higher."""
        return K((self.X[q], .165, .995), -34, 14, high, 60)

    def camera(self, t):
        whole = K(uvw(204, 224, -175), 7, 3, .455, 85); head = K(uvw(160, 336, -175), 6, 3, .270, 85); near = K(uvw(150, 333, -175), 2, 2, .247, 85)       # a slow approach: the picture never stands still
        near_blank, near_hole = K(uvw(4, 275, -175), 3, 2, .062, 85), K(uvw(-2, 275, -175), 3, 2, .052, 85)
        tr = Track(
            (0, K(uvw(96, 0, -177), 13, 13, .058, 75)), (w(1, "single"), K(uvw(96, 0, -177), 16, 11, .062, 75)), (w(1, "standing"), K(uvw(104, 50, -175), 20, 5, .17, 60)), (w(1, "board"), K(uvw(118, 172, -175), 22, -4, .40, 45)), (CUT1, K(uvw(118, 176, -175), 19, -4, .405, 45)),
            (CUT1, K(uvw(94, 340, -175), 16, 6, .120, 85), "cut"), (w(2, "knife") + .7, K(uvw(94, 342, -175), 11, 5, .100, 85)), (w(2, "knife", 2) - .1, whole), (CUT2, K(uvw(206, 226, -175), 9, 3, .455, 85), "smooth"),
            (CUT2, K(uvw(120, 285, -175), 16, 7, .25, 85), "cut"), (w(4, "across"), K(uvw(165, 283, -175), 13, 6, .235, 85)), (w(4, "around") - .5, K(uvw(100, 274, -175), 24, 14, .070, 85)), (w(4, "hook") + .7, K(uvw(100, 274, -175), 20, 12, .066, 85)),
            (w(4, "spring") + .1, K(uvw(300, 274, -175), 8, 5, .095, 85)), (NEW, K(uvw(300, 274, -175), 5, 4, .088, 85)),
            (NEW, K(uvw(14, 280, -165), 36, 11, .165, 85), "cut"), (w(6, "solid"), K(uvw(6, 276, -165), 33, 9, .085, 85)), (TOUCH + .1, near_blank), (w(6, "back", end=True) + .4, near_blank),
            (w(6, "tips") + .3, head), (w(7, "where") - 1.3, near, "smooth"), (w(7, "hole") - .2, K(uvw(6, 276, -165), 33, 9, .085, 85)), (IN_ + .1, near_hole), (w(7, "through") + .5, near_hole), (w(7, "nothing") + .5, head), (SPLIT, near, "smooth"))
        k = tr(t); return k, 2.8 * max(1.0, .22 / math.exp(k[5])) ** 1.25 if t < CUT1 else 2.8      # so near, the whole loop must be sharp
