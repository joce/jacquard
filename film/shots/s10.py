"""From picture to card: point paper, one line, groups of eight, holes; then the tie points; then the chain."""
from .base import *
c = Clock("s10"); w = c.w
CELL = .002
LINE = 393                                         # the line of the design that becomes a card
TIES = w(5, "large") - .45, w(6, "then") - .45
LIFT = w(3, "take") - .1; CUT = w(3, "cut") - .15; STAND = w(3, "stand") - .1; PUNCH = w(3, "one", 2) + .1
CARD_X, CARD_Y, CARD_Z = .006, LINE * CELL - .017, .022       # column 1, row 1 of the card


def group_start(k):
    """time at which group k (0..49) starts to stand up: the first one slowly, then a wave."""
    return STAND if k == 0 else PUNCH + 1.0 + (k - 1) * .058


def group_len(k):
    return PUNCH - STAND if k == 0 else 1.15


def loom_phase(t):
    return None


K = Cam.key
YL = LINE * CELL
CAM = Flow((0, K((-.215, .50, .0), -16, 48, .15, 60)), (w(1, "from", 1), K((-.20, .50, .0), -14, 50, .16, 60)), (w(2, "design"), K((.36, .50, 0), -8, 62, 1.02, 45)), (w(2, "painted"), K((.38, .50, 0), -6, 64, .98, 45)), (w(2, "paper", end=True) + .3, K((.62, .86, 0), -4, 74, .16, 50)),
           (w(2, "card"), K((.62, .85, 0), -4, 74, .15, 50)), (LIFT + .3, K((.064, YL - .004, .01), -4, 70, .085, 60)), (CUT + .8, K((.056, YL - .012, .012), -4, 69, .088, 60)), (STAND + .7, K((.060, YL - .027, .012), -3, 68, .100, 60)), (PUNCH + 1.1, K((.060, YL - .028, .012), -3, 67, .100, 60)), (w(4, "that") + .2, K((.17, YL - .02, .01), -3, 66, .28, 52)), (w(4, "never"), K((.24, YL + .02, .0), -2, 64, .62, 50)), (w(4, "picture"), K((.30, YL + .05, .0), -2, 64, .74, 48)),
           (w(5, "trick"), K((.66, .83, 0), -4, 74, .11, 50)), (TIES[0], K((.66, .83, 0), -4, 74, .10, 50)))
TCAM = Track((TIES[0], K((0, 0, 0), -26, 34, .20, 60)), (w(5, "so") - .3, K((0, 0, 0), -18, 38, .19, 60), "smooth"), (w(5, "each"), K((.0, -.005, 0), -12, 44, .12, 60)), (TIES[1], K((0, -.005, 0), -8, 46, .115, 60), "smooth"))
CH = Flow((TIES[1], K(uvw(-150, 255, -60), -42, 22, .22, 55)), (w(6, "edge", 2), K(uvw(-190, 240, -50), -44, 20, .26, 55)), (w(6, "first"), K((-.55, .32, 2.80), -44, 14, .85, 42)), (w(6, "limit"), K((-.62, .34, 2.72), -52, 12, 1.25, 38)), (c.dur, K((-.62, .34, 2.72), -54, 12, 1.32, 38)))
S = Flow((TIES[1], 0), (c.dur, 11), ends=(None, None))


class SHOT(Shot):
    def which(self, t):
        return "paper" if t < TIES[0] else "ties" if t < TIES[1] else "chain"

    def build(self):
        self.d = deck("flowers-and-leaves"); getattr(self, "build_" + self.set)()

    # -- the painted design on the table
    def build_paper(self):
        from loomlib import machine as MC
        d, q = self.d, 8; a = d.holes.reshape(d.n, -1)
        rng = np.random.default_rng(1); lin = lambda h: np.array(mats.srgb(h)[:3])
        img = np.empty((480 * q, 400 * q, 4), np.float32); img[..., 3] = 1
        big = np.kron(a, np.ones((q, q), bool)); wash = np.kron(rng.uniform(.90, 1.06, a.shape), np.ones((q, q)))
        img[..., :3] = np.where(big[..., None], lin("#C08A2C"), lin("#EDE3CB")) * wash[..., None]
        yy, xx = np.mgrid[0:480 * q, 0:400 * q]
        thin = (yy % q == 0) | (xx % q == 0); eight = (yy % (8 * q) < 2) | (xx % (8 * q) < 2)
        img[thin, :3] = img[thin, :3] * .62 + lin("#5A4632") * .2; img[eight, :3] = img[eight, :3] * .25 + lin("#4A3420") * .6
        im = bpy.data.images.new("paper", 400 * q, 480 * q, alpha=False, float_buffer=True, is_data=True); im.pixels.foreach_set(img.ravel()); im.update(); im.pack()
        def mat(name, col=None, tex=None, rough=.8):
            m = bpy.data.materials.new("film " + name)
            if m.node_tree is None: m.use_nodes = True
            b = bsdf(m); b.inputs["Roughness"].default_value = rough
            if tex:
                n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = tex; g_ = m.node_tree.nodes.new("ShaderNodeVectorMath"); g_.operation = "SCALE"; g_.inputs["Scale"].default_value = 1; self.paper_dim = g_.inputs["Scale"]
                m.node_tree.links.new(n.outputs[0], g_.inputs[0]); m.node_tree.links.new(g_.outputs[0], b.inputs["Base Color"])
            else: b.inputs["Base Color"].default_value = mats.srgb(col)
            return m
        def quad(name, x0, y0, x1, y1, z, m):
            me = bpy.data.meshes.new(name); me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name="UVMap")
            uv.data.foreach_set("uv", np.array([0, 0, 1, 0, 1, 1, 0, 1], np.float32)); me.materials.append(m); o = bpy.data.objects.new(name, me); self.sc.collection.objects.link(o); return o
        quad("Design", 0, 0, .8, .96, .0006, mat("design", tex=im)); quad("Sheet", -.03, -.03, .83, .99, .0003, mat("sheet", "#E4D8BC"))
        g = Geo(8); [g.box((2.6, .24, .03), frame((.3, -.7 + .245 * k, -.0152)), .002, "walnut", 0) for k in range(10)]; g.object("Table", collection=self.sc.collection)
        def tile(name, m):
            me = bpy.data.meshes.new(name); h = .5; v = [(x, y, z) for z in (0, .10) for x, y in ((-h, -h), (h, -h), (h, h), (-h, h))]
            me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]); me.materials.append(m); o = bpy.data.objects.new(name, me); proto_collection().objects.link(o); return o
        row = self.row = d.row(LINE); self.i1, self.i0 = np.flatnonzero(row), np.flatnonzero(~row)
        self.tg = Cloud("TilesGold", tile("tile_gold", mat("gold", "#E0A028")), len(self.i1), self.sc.collection); self.tb = Cloud("TilesBlue", tile("tile_blue", mat("blue", "#EDE3CB")), len(self.i0), self.sc.collection)
        gap = quad("Slot", 0, YL, .8, YL + CELL, .0008, mat("slot", "#5A4630")); self.slot = gap
        # the card, face up: column 1 at the left, row 1 at the top (far) edge
        R = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0)))
        def card(name, k):
            o = MC.card(d.full(k).reshape(50, 8), 20).object(name, collection=self.sc.collection); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = R.to_quaternion(); return o
        cw, rv = D.col_w(np.arange(1, 51)) * D.MM, (D.row_v(np.arange(1, 9)) - D.CYL_V) * D.MM; self.cw, self.rv = cw, rv
        self.card = card("TheCard", LINE); full = d.full(LINE).reshape(50, 8)
        self.steps = [MC.card(np.where(np.arange(50)[:, None] < k, full, False), 20).object(f"card_step{k}", collection=proto_collection()).data for k in range(51)]        # punched as far as column k
        self.order = sorted(range(50), key=group_start); assert self.order == list(range(50))
        self.cpos = np.array([CARD_X - cw[0], CARD_Y - rv[0], CARD_Z]); self.card.location = self.cpos
        self.old = card("OldCard", 300); self.old.location = (-.215, .50, .004); self.old.rotation_quaternion = Matrix.Rotation(.12, 3, "Z").to_quaternion() @ R.to_quaternion()
        me = bpy.data.meshes.new("plug"); A = np.linspace(0, 2 * np.pi, 25)[:-1]; r = .00232; v = [(r * math.cos(x), r * math.sin(x), z) for z in (-.0012, .00004) for x in A]
        me.from_pydata(v, [], [tuple(range(24, 48))] + [tuple(range(23, -1, -1))] + [(i, (i + 1) % 24, 24 + (i + 1) % 24, 24 + i) for i in range(24)]); me.materials.append(mats.get("card")); po = bpy.data.objects.new("plug", me); proto_collection().objects.link(po)
        self.plug = Cloud("Plugs", po, len(self.i1), self.sc.collection)
        LT.clear(); LT.world((.05, .06, .09), .5); LT.look(.1)
        self.area("Lamp", (-.25, 1.15, .95), (.3, .5, 0), 11, .22, (1, .80, .55)); self.area("Sky", (-1.6, .2, 1.5), (.3, .4, 0), 9, 1.4, (.70, .82, 1)); self.area("Fill", (.8, -.9, 1.4), (.3, .4, 0), 6, 1.2, (1, .92, .8))

    def tiles(self, idx, t):
        c_, r = idx // 8, idx % 8; n = len(idx)
        st = np.array([group_start(k) for k in c_]); ln = np.array([group_len(k) for k in c_]); x = np.clip((t - st) / ln, 0, 1); hv = lambda q: q ** 3 * (q * (6 * q - 15) + 10)
        lift = heavy(LIFT, LIFT + .7, t); part = heavy(CUT, CUT + .9, t); tu = hv(np.clip(x / .62, 0, 1)); go = hv(np.clip((x - .25) / .62, 0, 1)); down = np.clip((x - .87) / .13, 0, 1)
        th = -tu * np.pi / 2; pitch = CELL + (.00685 - CELL) * go
        px = (c_ * 8 + .5) * CELL + c_ * .004 * part; py = np.full(n, YL + CELL / 2); pz = .001 + .020 * lift + .012 * np.sin(np.pi * np.clip(x, 0, 1))
        cx, cy = self.cpos[0] + self.cw[c_], self.cpos[1] + self.rv[0]
        ox, oy = px + (cx - px) * go, py + (cy - py) * go
        pos = np.stack([ox + np.cos(th) * r * pitch, oy + np.sin(th) * r * pitch, pz * (1 - go) + go * (CARD_Z + .010 * (1 - down) + .0002)], 1)
        size = CELL * .96 + (.0042 - CELL * .96) * go; a = 1 - np.clip((t - st - ln) / .22, 0, 1)
        q = np.stack([np.cos(th / 2), 0 * th, 0 * th, np.sin(th / 2)], 1)
        return pos, q, np.repeat((size * a)[:, None], 3, 1), a > .01, st + ln

    def at_paper(self, t):
        on = t > LIFT - .05
        for cl, idx in ((self.tg, self.i1), (self.tb, self.i0)):
            p, q, s, sh, land = self.tiles(idx, t); cl.set(p, rot=q, size=s, shown=sh & on)
        self.slot.hide_render = not on
        c_, r = self.i1 // 8, self.i1 % 8; land = np.array([group_start(k) + group_len(k) for k in c_]); dt = np.maximum(0, t - land)
        z = CARD_Z - .5 * 1.6 * dt ** 2; self.plug.set(np.stack([self.cpos[0] + self.cw[c_], self.cpos[1] + self.rv[r], z], 1), shown=(z > .0008) & (t >= land)); self.card.data = self.steps[sum(t >= group_start(k) + group_len(k) for k in range(50))]
        self.paper_dim.default_value = 1 - .72 * heavy(LIFT - .2, LIFT + .8, t) * (1 - heavy(w(4, "that"), w(4, "never"), t))
        cin = heavy(LIFT + .2, CUT + .5, t); vis = t > LIFT + .1
        off = (0, -(1 - cin) * .16, 0); self.card.location = self.cpos + np.array(off); self.card.hide_render = not vis; self.plug.ob.location = off; self.plug.ob.hide_render = not vis
        self.cam(CAM(t))
        for k in range(9): self.mark(f"g{k}", (k * 8 * CELL + (k * .004) * heavy(CUT, CUT + .9, t), YL + CELL, .022))
        p, q, s, sh, land = self.tiles(np.arange(8), t)
        for r_ in range(8): self.mark(f"s{r_+1}", p[r_])
        for r_ in range(8): self.mark(f"h{r_+1}", (self.cpos[0] + self.cw[0], self.cpos[1] + self.rv[r_], CARD_Z))
        cc, rr = 311, 428                                      # the column and the line shown while the words are said
        for n, (x, y) in dict(c0=(cc, 380), c1=(cc + 1, 380), c2=(cc + 1, 480), c3=(cc, 480), l0=(200, rr), l1=(400, rr), l2=(400, rr + 1), l3=(200, rr + 1)).items(): self.mark(n, (x * CELL, y * CELL, .0007))
        self.mark("card", self.cpos + (0.10, -.035, 0)); self.mark("line", (.10, YL, .02))

    # -- why a figure needs ties
    NT, NP = 44, 44

    def build_ties(self):
        n, m = self.NT, self.NP; self.pt = .0042; i, j = np.mgrid[0:n, 0:m]
        x, y = (i - n / 2 + .5) / (n / 2), (j - m / 2 + .5) / (m / 2); r = np.hypot(x, y); a = np.arctan2(y, x)
        self.fig = r < .50 + .26 * np.abs(np.cos(2.5 * a + .4)); self.tie = (3 * i + j) % 8 == 0
        self.tw = Tubes("TieWarp", n, m * 4, .00165, 8, "warp", self.sc.collection); self.tf = Tubes("TieWeft", m, n * 3, .00165, 8, "weft", self.sc.collection)
        LT.clear(); LT.world((.05, .06, .09), .5); LT.look(.2)
        self.area("Key", (-.7, .35, .42), (0, 0, 0), 5.5, .20, (1, .86, .66)); self.area("Fill", (.5, -.7, .8), (0, 0, 0), 3.2, .7, (.75, .85, 1))

    def at_ties(self, t):
        k = heavy(w(5, "tied") - .9, w(5, "down") + .2, t); n, m, p = self.NT, self.NP, self.pt; h = .0011
        solid = np.where(self.fig, True, self.tie); tied = np.where(self.fig, ~self.tie, self.tie)
        def top(a, loose):
            z = np.where(a, h, -h).astype(float); b = np.zeros_like(z); q = np.zeros_like(z)
            for i in range(n):
                j = 0
                while j < m:
                    if a[i, j]:
                        e = j
                        while e + 1 < m and a[i, e + 1]: e += 1
                        L = e - j + 1; s = (np.arange(L) + .5) / L; b[i, j:e + 1] = np.sin(np.pi * s) * max(0, L - 7) * .00044 * loose; q[i, j:e + 1] = np.sin(2 * np.pi * s + i) * max(0, L - 7) * .00016 * loose; j = e
                    j += 1
            return z + b, q
        (z0, q0), (z1, q1) = top(solid, 1.0), top(tied, 1.0); z, q = z0 + (z1 - z0) * k, q0 + (q1 - q0) * k
        wob = 1 + .35 * np.sin(np.arange(n) * 2.3)[:, None]; q = q * np.sign(np.sin(np.arange(n) * 1.7))[:, None] * wob
        J = np.linspace(-.5, m - .5, m * 4); jj = np.arange(m)
        cub = lambda A: np.array([np.interp(J, jj, A[i]) for i in range(n)])
        ker = np.array([.25, .5, .25]); sm = lambda A: np.apply_along_axis(lambda v: np.convolve(np.pad(v, 1, "edge"), ker, "valid"), 1, A)
        Z, X_ = sm(sm(cub(z))), sm(cub(q)); xs = (np.arange(n) - n / 2 + .5) * p; ys = (J - m / 2 + .5) * p
        self.tw.update(np.stack([xs[:, None] + X_, np.broadcast_to(ys, Z.shape), Z], 2))
        hi = 311 % 1 + 22; gl = np.zeros(n); gl[hi] = smooth(w(5, "each") - .2, w(5, "thread") + .2, t); self.tw.values(glow=gl)
        a = (solid * (1 - k) + tied * k).T; I = np.linspace(-.5, n - .5, n * 3); zf = np.array([np.interp(I, np.arange(n), -h * (2 * a[j] - 1) * .55) for j in range(m)])
        self.tf.update(np.stack([np.broadcast_to((I - n / 2 + .5) * p, zf.shape), np.broadcast_to(((np.arange(m) - m / 2 + .5) * p)[:, None], zf.shape), sm(zf)], 2))
        self.cam(TCAM(t)); js = [j for j in range(m) if self.fig[hi, j] and self.tie[hi, j]]
        for q_, j in enumerate(js[:6]): self.mark(f"tie{q_}", (xs[hi], (j - m / 2 + .5) * p, h))
        self.state["ties"] = len(js); self.mark("loose", (xs[14], .0, .004))

    # -- the chain
    def build_chain(self):
        self.L = build.build_loom(deck=self.d, parts=("room", "machine", "chain", "hooks", "needles")); self.day(sun=22)

    def at_chain(self, t):
        self.pose(60 + S(t)); self.fade(0, "MachineFrameFront", "CardBattenFront", "GriffeFront"); self.cam(CH(t)); self.state["phase"] = 60 + S(t)

    def at(self, t, f):
        self.state["set"] = self.set; getattr(self, "at_" + self.set)(t)
