"""Names and dates over the resting loom; the finished silk on a table by the window; then it is turned over."""
from .base import *
c = Clock("s12"); w = c.w
TABLE = w(3, "one") - 1.1                            # cut: the finished length on the table
FILL = w(3, "all") - .45                             # cut: the silk fills the picture
CLOTH = TABLE                                        # (name used by the overlay)
TURN = w(3, "back", end=True) + .30, w(4, "front", end=True) + .30
TITLE = c.dur - 10.5
PAST = w(1, "bouchon") - .22, w(1, "in") - .25      # three small pictures: what was there before
QUOTE = w(2, "in") - .35                             # cut: over the finished flowers
K = Cam.key
CAM = Flow((0, K((-.1, .30, 1.72), 50, 6, 3.4, 21)), (PAST[0], K((-.1, .30, 1.80), 42, 6, 3.1, 21)), ends=(0, None))
WHOLE = Flow((PAST[1], K((-.12, .28, 1.62), 30, 7, 3.35, 22)), (QUOTE, K((-.12, .30, 1.90), 8, 7, 2.65, 23)), ends=(None, None))
OVER = Flow((QUOTE, K((-.10, -.19, 1.0), -14, 50, .34, 50)), (TABLE, K((.10, -.21, 1.0), 6, 56, .27, 50)), ends=(None, None))
TT = np.array([-1.30, -.34, .80])                    # middle of the table top
CT = Flow((TABLE, K(TT + (.42, .16, .22), 10, 15, 1.95, 30)), (w(3, "silk"), K(TT + (.22, .06, .10), 13, 20, 1.42, 36)), (FILL, K(TT + (-.02, -.02, .02), 16, 36, .74, 48)), ends=(None, None))
CS = Flow((FILL, K((0, .02, 0), -5, 58, .385, 60)), (TURN[0], K((0, .01, 0), -3, 57, .375, 60)), (TURN[1] + 1.8, K((0, 0, .01), 2, 55, .370, 60)), (TURN[1] + 4.2, K((.02, .0, .01), 3, 54, .355, 60)),
          (TURN[1] + 7.6, K((.090, .012, .012), 8, 62, .056, 70)), (TURN[1] + 9.6, K((.100, .020, .012), 10, 60, .054, 70)), (TITLE + .8, K((.01, 0, .01), 4, 55, .340, 60)), (c.dur, K((0, 0, .01), 1, 56, .365, 60)))


def loom_phase(t):
    return 469 + min(1.0, .52 + t * .19)             # the last pick is just finished; then the loom rests


class SHOT(Shot):
    def which(self, t):
        return "silk" if t >= FILL else "past" if PAST[0] <= t < PAST[1] else "loom"

    def engine_of(self, name):
        return "CYCLES" if name == "silk" else None

    def build(self):
        from loomlib import cloth as CL
        self.d = d = deck("flowers-and-leaves")
        if self.set == "past": return self.build_past()
        if self.set == "loom":
            from .section import tint
            self.L = build.build_loom(deck=d); tint("iron", (.40, .43, .48)); self.day(lamp_power=1.6, exposure=.45)
            self.area("TableSun", (-2.45, -.95, 1.62), tuple(TT), 16, .5, (.96, .97, 1))
            g = Geo(77); g.box((.86, 1.62, .035), frame(TT - (0, 0, .0185)), .004, "walnut", 1)
            for sx in (-1, 1):
                for sy in (-1, 1): g.beam(TT + (sx * .38, sy * .74, -.036), TT + (sx * .38, sy * .74, -.80), .055, .055, up=Y)
            for sy in (-1, 1): g.beam(TT + (-.38, sy * .74, -.09), TT + (.38, sy * .74, -.09), .03, .08)
            g.object("SilkTable", collection=self.sc.collection)
            o = self.length = CL.panel(d, 2300, grid=(60, 120), selvage=12); n = len(o.data.vertices); v = np.empty(n * 3); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); v[:, 2] = .0025 + .0035 * (1 + np.sin(v[:, 0] * 21 + v[:, 1] * 4)) * (.5 + .5 * np.sin(v[:, 1] * 9 + 1))
            o.data.vertices.foreach_set("co", v.ravel()); o.data.update(); o.location = TT; return
        self.W, self.H = .72, 1.30; self.nx, self.ny = 260, 90
        self.silk = CL.panel(d, int(self.H / .0006), grid=(self.nx, self.ny), first=190); self.satin(self.silk); v = np.empty(len(self.silk.data.vertices) * 3); self.silk.data.vertices.foreach_get("co", v); v = v.reshape(self.ny + 1, self.nx + 1, 3); self.x0, self.y0 = v[..., 0], v[..., 1]
        g = Geo(78); g.box((2.6, 2.6, .03), frame((.2, 0, -.040)), .003, "walnut", 1); g.object("SilkTable", collection=self.sc.collection)
        # the ply below lies with its face up: a long length folded back on itself shows the other side
        o = CL.panel(d, int(self.H / .0006), grid=(180, 160), first=60, name="Face"); self.satin(o); q_ = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", q_); q_ = q_.reshape(-1, 3)
        q_[:, 0] *= -1.0; q_[:, 2] = self.folds(q_[:, 0] + .13, q_[:, 1]); o.data.vertices.foreach_set("co", q_.ravel()); o.data.update(); o.location = (0, 0, .012); self.face = o
        # the last sun, low, through a tall window with bars, far to the left behind the table
        self.sunv = np.array([.80, -.52, -.235]); self.sunv /= np.linalg.norm(self.sunv); q = -self.sunv * 2.3; right = np.cross(self.sunv, Z); right /= np.linalg.norm(right); up = np.cross(right, self.sunv)
        b = Geo(79); fr = lambda a, u: q + right * a + up * u
        for a in (-.62, -.21, .21, .62): b.beam(fr(a, -1.3), fr(a, 1.3), .05 if abs(a) > .5 else .028, .03, up=right)
        for u in np.linspace(-1.3, 1.3, 7): b.beam(fr(-.62, u), fr(.62, u), .028, .03, up=up)
        for s in (-1, 1): b.box((2.0, .02, 4.4), frame(fr(s * 1.62, 0), right, self.sunv, up), .001, "walnut")
        b.object("Bars", collection=self.sc.collection)
        LT.clear(); LT.world((.10, .14, .22), .60); LT.look(.30, "AgX - High Contrast")
        LT.lamp("Sun", "SUN", tuple(q * 2), energy=2.9, color=LT.kelvin(5200), size=math.radians(1.2), direction=tuple(self.sunv))
        self.area("Sky", (-1.4, 1.5, 1.1), (0, 0, 0), 26, 1.3, (.70, .84, 1)); self.area("Front", (.6, -1.6, 1.6), (0, 0, 0), 9, 1.2, (1, .95, .88))

    # -- Bouchon, Falcon, Vaucanson: three small stages in the dark
    XB, XF, NL = 8.0, 12.0, 60

    def build_past(self):
        from loomlib import machine as MC
        from .section import tint, flat
        h = self.d.holes[430:454].copy(); self.L = L = build.build_loom(deck=DK.Deck(h), parts=("loom", "machine", "hooks", "needles", "harness", "chain", "linkage")); co = self.sc.collection
        tint("card", (.92, .95, 1.0)); tint("iron", (.40, .43, .48)); mm = D.MM
        # a strip of punched paper between two rollers, a bored bar behind it, one row of needles before it
        p = 6.85 * mm; ys = D.col_w(np.arange(1, 51)) * mm; zs = (np.arange(self.NL) - self.NL / 2) * p; a = self.d.holes.reshape(self.d.n, -1)[330:330 + self.NL, 60:110].T; self.blank = a
        g = Geo(90); w_, hz = .190, self.NL / 2 * p + .01
        for F, m, yy in ((frame((0, 0, 0), Y, Z, X), a, ys), (frame((-.0004, 0, 0), -Y, Z, -X), a[::-1], -ys[::-1])): g.bored(yy, zs, (-w_, w_, -hz, hz), 2.5 * mm, 16, .0002, F, "paper", "paper", False, mask=m)
        self.paper = g.object("Strip", collection=co)
        g = Geo(91); q = np.array([self.XB, 0, 2.0])
        for s_ in (-1, 1): g.rod(q + (-.030, -.215, s_ * .115), q + (-.030, .215, s_ * .115), .026, "walnut", 40); g.rod(q + (-.030, -.235, s_ * .115), q + (-.030, .235, s_ * .115), .007, "iron", 20)
        g.box((.012, .40, .030), frame(q + (-.0185, 0, 0)), .002, "walnut", 1); g.bored(ys, [0.0], (-.20, .20, -.015, .015), 2.5 * mm, 24, .0098, frame(q + (-.0026, 0, 0), Y, Z, X), "walnut", "dark", True)      # a bore behind every place in the line: the needle's point goes in where there is a hole
        for s_ in (-1, 1): g.box((.0100, .40, .0006), frame(q + (-.0076, 0, s_ * .0147)), .0001, "walnut", 1); g.box((.0100, .0006, .030), frame(q + (-.0076, s_ * .1997, 0)), .0001, "walnut")
        self.bar = g.object("Bar", collection=co)
        g = Geo(92); g.box((.014, .40, .046), frame(q + (.050, 0, -.0305)), .002, "walnut", 1); g.box((.014, .40, .046), frame(q + (.050, 0, .0305)), .002, "walnut", 1); g.box((.012, .40, .016), frame(q + (.170, 0, -.012)), .002, "walnut", 1); self.rack = g.object("Rack", collection=co)
        g = Geo(93); g.rod((0, 0, 0), (.205, 0, 0), .0012, "wire", 10); pc = proto_collection("PastWire"); o = g.object("past_wire", collection=pc); self.wires = Cloud("PastWires", o, 50, co); self.wy = ys
        import bmesh
        o = L.ob["Griffe"]; bm = bmesh.new(); bm.from_mesh(o.data)          # without the arm that drives Jacquard's card block
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if o.data.materials[f.material_index].name.startswith(("iron", "brass")) and (f.calc_center_median().x + o.location.x - D.OX) / mm < 95 and abs(f.calc_center_median().y + o.location.y - D.OY) / mm > 192], context="FACES"); bm.to_mesh(o.data); bm.free()
        o = L.ob["Cylinder"]; bm = bmesh.new(); bm.from_mesh(o.data)        # Falcon's plain square prism: no iron end pieces
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if o.data.materials[f.material_index].name.startswith(("iron", "steel"))], context="FACES"); bm.to_mesh(o.data); bm.free()
        LT.clear(); LT.world((.0075, .010, .017), 1.0); LT.look(.25)
        for x, z, k in ((self.XB, 2.0, 1.0),):
            self.area(f"Key{x}", (x + .75, -.95, z + .55), (x, 0, z), 15 * k, .30, LT.kelvin(4600)); self.area(f"Rim{x}", (x - .5, .7, z + .8), (x, 0, z), 14 * k, .4, LT.kelvin(6300)); self.area(f"Low{x}", (x + .9, -.6, z - .6), (x, 0, z), 3 * k, .5, LT.kelvin(6000))
        t_ = uvw(137, 330, 0); self.area("KeyV", (t_[0] - 1.1, t_[1] - 1.7, t_[2] + .8), t_, 60, .5, LT.kelvin(4600)); self.area("RimV", (t_[0] + .9, t_[1] + 1.4, t_[2] + .9), t_, 50, .6, LT.kelvin(6300)); self.area("LowV", (t_[0] + .8, t_[1] - 1.8, t_[2] - .9), t_, 14, .8, LT.kelvin(6000))
        self.area("KeyF", uvw(620, 560, -900), uvw(-20, 230, -80), 22, .35, LT.kelvin(4700))
        self.gone = ["Cylinder", "CylinderFront", "CardBatten", "CardBattenFront", "Catch", "CatchPost", "Hammer", "CardCradle", "CardCradleHigh", "Cards", "Lacing", "CardWires", "Needles", "Springs", "NeedleBoard", "SpringBox", "NeedleRack", "MachineFrameFront", "LoomFrameStandFront", "GriffeFront", "Bench", "Sley", "Shuttle"]

    def at_past(self, t):
        u = t - PAST[0]; self.pf, self.pv = 2.02 + .36 * max(0, t - w(1, "falcon") + .3), 2.0 + .22 * max(0, t - w(1, "vaucanson") + .3)       # Falcon: the chain on its square block; Vaucanson: hooks and knives
        # Bouchon: the strip moves on by one line while it is away from the needles, then it is pressed against them
        n, p = split(u / 1.7); out = 1 - smooth(.42, .60, p) + smooth(.90, 1.0, p) if p < .9 else smooth(.90, 1.0, p); line = n + smooth(.06, .36, p); x = -.016 * out
        self.paper.location = (self.XB + x, 0, 2.0 + (10 - line) * 6.85 * D.MM - .5 * 0); self.bar.location.x = self.bar_x = x
        k = int(self.NL / 2 - 10 + n + (1 if p > .2 else 0)); hole = self.blank[:, k]; push = np.where(hole, 0, np.maximum(0, .010 + x)); self.wires.set(np.stack([self.XB - .0098 + push, self.wy, np.full(50, 2.0)], 1), push=np.where(hole, 0, push / .010))
        W, H = self.qv["size"]; z = (int(W * .30) // 2 * 2, int(H * .60) // 2 * 2); g = .02 * u
        self.cam(K((20, 20, 9), 0, 0, 1), "main")
        self.cam(K((self.XB + .04, 0, 2.0), 50 - 90 * g * .3, 13, .40, 60), "bouchon", size=z); self.cam(K(uvw(-50, 212, -110), 38 - 50 * g, 14, .40, 60), "falcon", size=z); self.cam(K(uvw(135, 330, -60), -30 + 60 * g, 13, .60, 50), "vaucanson", size=z)
        self.state["past"] = True

    def on_view(self, v):
        if self.set != "past": return
        if v in ("falcon", "vaucanson"): n, p = split(self.pf if v == "falcon" else self.pv); PO.pose(self.L, p, n)
        for n in self.gone:
            o = self.L.ob.get(n) or (self.L.cloud[n].ob if n in self.L.cloud else None)
            if o: o.hide_render = not (v == "falcon" and n in ("Cylinder", "Cards", "Lacing")); bpy.data.objects["KeyF"].hide_render = v != "falcon"
        for o in ("LoomFrame", "LoomFrameStand", "MachineFrame", "Griffe", "Hooks", "TopShaft", "Strap", "Rope", "AntiTwistGrid", "RestBoard", "Harness", "TwineJoints", "Sleepers", "NeckCords", "NeckJoints", "HookLoops", "Leashes", "Mails", "MailJoints", "Lingoes", "LeadJoints", "ComberBoard"):
            o = self.L.ob.get(o) or (self.L.cloud[o].ob if o in self.L.cloud else None)
            if o: o.hide_render = v == "falcon"

    @staticmethod
    def folds(a, b):
        """long soft folds of a sheet that has been laid down by hand."""
        return .0100 * np.sin(a * 13 + b * 2.6 + .4) + .0060 * np.sin(a * 24 - b * 4.2) + .0030 * np.sin(b * 11 + a * 7) + .0016 * np.sin(a * 47 + b * 9)

    @staticmethod
    def satin(o):
        """silk thread shines in its own colour."""
        from loomlib import cloth as CL
        if hasattr(CL, "hero"): CL.hero(o, shine=.45); return
        for m in o.data.materials:
            b = bsdf(m); b.inputs["Metallic"].default_value = .50; b.inputs["Anisotropic"].default_value = .85

    def drape(self, t):
        """the upper ply: a fold runs across it from right to left and lays it over; the ply below shows the other face."""
        W, H = self.W, self.H; s = self.x0; yy = self.y0 / H + .5; dur = TURN[1] - TURN[0]
        u = np.clip((t - TURN[0] - .55 * yy) / (dur - .55), 0, 1); e = u * u * (3 - 2 * u); e = .6 * e + .4 * u
        f = W / 2 + .02 - e * (W + .34); lift = np.clip((W / 2 + .02 - f) / .10, 0, 1)
        R = (.010 + .046 * np.sin(np.pi * np.clip(e * 1.02, 0, 1)) ** .7) * lift + .002
        beyond = s - f
        flat = beyond <= 0; arc = (beyond > 0) & (beyond < np.pi * R); over = beyond >= np.pi * R; a = np.clip(beyond / R, 0, np.pi); d = beyond - np.pi * R
        X_ = np.where(flat, s, np.where(arc, f + R * np.sin(a), f - d)); base = .012 + self.folds(X_ + .13, self.y0) + .0055; near = np.exp(-(np.maximum(0, -beyond) / .07) ** 2)
        zo = 2 * R * np.exp(-np.maximum(0, d) / .20) + base + .012 + (.030 * lift * np.sin(2 * np.pi * d / .27 - 4.6 * (t - TURN[0]) + yy * 1.5) + .055 * np.exp(-((W / 2 - s) / .09) ** 2)) * np.clip(d / .10, 0, 1) * np.sin(np.pi * np.clip(e, .02, .98))
        Zz = np.where(flat, base + .010 * near * lift, np.where(arc, base + R * (1 - np.cos(a)), np.maximum(zo, base + .008)))
        return np.stack([X_, self.y0, Zz], 2)

    def at(self, t, f):
        if self.set == "past": return self.at_past(t)
        if self.set == "loom":
            self.pose(loom_phase(t)); over = QUOTE <= t < TABLE; on = t >= TABLE
            for o in (self.length, bpy.data.objects["SilkTable"]): o.hide_render = not on             # the table comes with its own words
            for n in ("Bench", "LoomFrameStandFront") if over else ("Bench",): L_ = self.L.ob[n]; L_.hide_render = over
            self.dim(.75 if over else 1.0, .35 if over else 1.0)
            true = self.sc.render.engine == "CYCLES"; far = not over and t >= PAST[1]      # seen from far the gold mixes into the blue: a purer weft keeps it blue
            if far or true:                                    # always set, also back to its own: frames must not depend on the ones before
                for m in bpy.data.materials:
                    if m.node_tree and (n := m.node_tree.nodes.get("weft colour")): n.outputs[0].default_value = mats.silk(("#005A8C" if true else "#12406F") if on else "#0E4880" if far else self.d.shuttles[0]["color"])
            if true:
                if not hasattr(self, "ex0"): self.ex0 = self.sc.view_settings.exposure
                self.sc.view_settings.exposure = self.ex0 - (.10 if on else 0); bpy.data.lights["TableSun"].energy = .4 if on else 16
                if on:                                           # the table stands close to the window: less sky, so that the sun through the bars draws on the silk
                    for n, k in (("Sky", .40), ("Sun", 1.8)): o = bpy.data.objects[n]; o.data.energy = o["e0"] * k
            self.cam(CT(t) if on else OVER(t) if over else WHOLE(t) if t >= PAST[1] else CAM(t)); self.state["phase"] = loom_phase(t); return
        pr = clamp((t - TURN[0]) / (TURN[1] - TURN[0])); bpy.data.lights["Front"].energy = 9 + 30 * math.sin(math.pi * pr) ** 1.5       # soft light enters behind the fold, so that its shadow never swallows the gold
        self.silk.data.vertices.foreach_set("co", self.drape(t).astype(np.float32).ravel()); self.silk.data.update()
        stop = 11 * (64 / 11) ** (1 - smooth(TURN[1] + 4.6, TURN[1] + 6.2, t) * (1 - smooth(TITLE - .6, TITLE + .7, t)))       # the blur comes and goes softly
        self.cam(CS(t), fstop=stop if stop < 60 else None)
