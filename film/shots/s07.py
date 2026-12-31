"""The square cylinder. First the real block in the workshop; then the same machine sawn open at the weaver's end, so that
the block, the corner that is held, the catch, the curved track and the needles are all in one picture. One slow turn, only forwards."""
from .base import *
if bpy:
    from .section import section, thicken, tint, flat
    from loomlib import linkage as LK, machine as MC
c = Clock("s07"); w = c.w
N0 = 440
BARE = w(1, "this") - .12                              # cut: closer, the cards taken off
STAGE = w(1, "drilled") - .30                          # cut: the machine sawn open; it stays in this picture until the end
GAP = w(3, "facing") + .55                             # cut: close to the gap, where the next card meets the needle points
A = Flow((0, .74), (w(1, "pressed"), .84), (w(1, "block"), 1.0))
S = Flow((STAGE, 2.70), (w(1, "needle"), 2.786), (w(1, "finds"), 2.797), (w(1, "somewhere") + .1, 2.832), (w(2, "watch"), 2.93), (w(2, "knives") - .15, 3.0),
         (w(2, "carrying"), 3.055), (w(2, "curved"), 3.092), (w(2, "away", end=True), 3.118), (w(3, "on"), 3.1215), (w(3, "grabs") + .1, 3.1275), (w(3, "corner"), 3.1335), (w(3, "block"), 3.140),
         (w(3, "corner", 2), 3.158), (w(3, "turns"), 3.185), (w(3, "quarter"), 3.235), (w(3, "turn"), 3.256), (GAP, 3.40), (w(4, "pedal"), 3.60), (w(4, "up"), 3.635), (w(4, "fall"), 3.70), (w(4, "swings"), 3.735), (w(4, "in"), 3.788),
         (w(4, "next"), 3.80), (w(4, "read", end=True), 3.84), (c.dur, 3.99))


def loom_phase(t):
    return S(t) if t >= STAGE else N0 + A(t)


K = Cam.key
C1 = Flow((0, K(uvw(-30, 290, -150), 24, 13, .46, 50)), (BARE, K(uvw(-30, 285, -160), 18, 12, .40, 50)), ends=(None, None))
C2 = Flow((BARE, K(uvw(-50, 262, -120), -36, 17, .25, 60)), (w(1, "square"), K(uvw(-44, 266, -170), -30, 14, .215, 60)), (STAGE, K(uvw(-42, 266, -178), -25, 12, .20, 60)), ends=(None, None))
C3 = Flow((STAGE, K(uvw(-14, 264, -175), 14, 6, .125, 80)), (w(1, "finds"), K(uvw(-10, 264, -175), 9, 4, .098, 80)), (w(1, "go", end=True), K(uvw(-10, 264, -175), 8, 4, .094, 80)), (w(2, "knives"), K(uvw(40, 362, -185), 17, 6, .33, 70)),
          (w(2, "track"), K(uvw(-14, 374, -190), 15, 5, .325, 70)), (w(2, "away"), K(uvw(-24, 368, -190), 16, 5, .31, 70)), (w(3, "catch"), K(uvw(-34, 288, -190), 17, 8, .165, 75)), (w(3, "block"), K(uvw(-40, 284, -190), 18, 8, .152, 75)),
          (w(3, "turns"), K(uvw(-44, 278, -190), 22, 8, .158, 75)), (w(3, "turn"), K(uvw(-44, 274, -188), 26, 8, .165, 75)), (GAP, K(uvw(-42, 272, -186), 29, 8, .172, 75)), ends=(0, None))
C4 = Flow((GAP, K(uvw(-52, 266, -150), 52, 11, .130, 60)), (w(4, "pedal"), K(uvw(-50, 266, -150), 50, 10, .128, 60)), (w(4, "swings"), K(uvw(-40, 266, -155), 42, 9, .120, 62)), (w(4, "read"), K(uvw(-12, 266, -165), 27, 7, .108, 66)), (c.dur, K(uvw(-8, 266, -168), 24, 6, .102, 66)), ends=(None, 0))


class SHOT(Shot):
    def which(self, t):
        return "stage" if t >= STAGE else "room"

    def build(self):
        if self.set == "room":
            self.L = build.build_loom(deck=deck("flowers-and-leaves"), parts=("room", "loom", "machine", "hooks", "needles", "chain", "linkage", "props")); tint("iron", (.40, .43, .48)); tint("steel", (.55, .57, .60)); tint("card", (.92, .95, 1.0)); self.day(sun=15); self.area("MachineFill", (-1.15, -1.5, 3.35), (-.12, .15, 2.95), 5, .5, (.95, .97, 1)); self.L.ob["Sley"].hide_render = True
            return
        h = np.random.default_rng(9).random((12, 50, 8)) < .5
        h[3, 0] = [0, 1, 1, 0, 1, 0, 1, 1]; h[4, 0] = [1, 1, 0, 1, 0, 1, 1, 0]; h[2, 0] = [1, 1, 1, 0, 1, 1, 0, 1]
        self.L = L = section(range(1, 51), DK.Deck(h), only=lambda c_, r: c_ <= 3); self.lantern(); co = self.sc.collection
        thicken("proto_hook", .0003)
        for r in range(1, 9): thicken(f"proto_needle_{r}", .0003)
        for n in ("CardCradle", "CardCradleHigh", "AntiTwistGrid", "NeedleRack", "RestBoard", "Lacing"):
            self.fade(0, n)
        tint("card", (.84, .90, 1.0)); tint("cut", (.80, .66, .52)); tint("walnut", (.80, .70, .60))
        LT.clear(); LT.world((.0075, .010, .017), 1.0); LT.look(.15); p = uvw(-20, 290, -180)
        self.area("Key", uvw(330, 620, -900), p, 13, .28, LT.kelvin(4700)); self.area("Fill", uvw(-420, 300, -900), p, 4.5, .7, LT.kelvin(6500))
        self.area("Rim", uvw(-420, 640, 260), p, 7, .35, LT.kelvin(6200)); self.area("Gap", uvw(160, 330, -520), uvw(-60, 264, -150), 2.2, .12, LT.kelvin(5000))

    def lantern(self):
        """the iron end of the block, opened up: four corner bars on a spider; the catch; the hanger with its curved track; the roller."""
        L = self.L; co = self.sc.collection; s = -1; cu, cv = D.CYL_U, D.CYL_V
        flat("film iron dark", "#3A3F47", .55, .42); flat("film bar", "#7C838C", .6, .34); flat("film held", "#9AA3AD", .5, .34); flat("film catch", "#9AA3AD", .5, .34); flat("film post", "#4A3322", 0, .55)
        mats_ = lambda o, m: (o.data.materials.clear(), o.data.materials.append(bpy.data.materials[m]))
        def put(name, g, origin, parent, m):
            o = g.object(name, origin, co, None); mats_(o, m)
            if parent:
                o.parent = L.ob[parent]; pw = Vector(D.CYL_REST if parent == "Cylinder" else D.BATTEN_PIVOT if parent == "CardBatten" else uvw(137.5, 339, 0))
                o.matrix_parent_inverse = Matrix.Identity(4); o.location = Vector(origin) - pw
            L.ob[name] = o; return o
        q = LK.BAR
        for k in range(4):                                # bar 0 is the upper outer one at phase 0 of this pick
            a = math.radians(45 + 90 * k); g = Geo(300 + k); x, y = q * math.sqrt(2) * math.cos(a), q * math.sqrt(2) * math.sin(a)
            g.rod(uvw(cu + x, cv + y, -178), uvw(cu + x, cv + y, -207), LK.BAR_R * D.MM, "iron", 20); g.rod(uvw(cu + x, cv + y, -207), uvw(cu + x, cv + y, -209), .0052, "iron", 20)
            put(f"Bar{k}", g, uvw(cu, cv, 0), "Cylinder", "film bar")
        g = Geo(310)
        for k in range(2):
            a = math.radians(45 + 90 * k); d = np.array([math.cos(a), math.sin(a)]) * q * math.sqrt(2)
            g.beam(np.array(uvw(cu - d[0], cv - d[1], -180)), np.array(uvw(cu + d[0], cv + d[1], -180)), .006, .003, up=Y, bevel=.0006, mat="iron")
        g.rod(uvw(cu, cv, -176), uvw(cu, cv, -216), .0055, "iron", 24); put("Spider", g, uvw(cu, cv, 0), "Cylinder", "film iron dark")
        # the catch, fixed on a pin that goes back into the machine
        pu, pv = LK.CATCH_PIVOT; g = Geo(311)      # the same piece as on the whole machine
        g.plate(LK.catch_outline() * D.MM, .009, MC._side(-196), .0012, "iron"); put("CatchA", g, uvw(pu, pv, 0), None, "film catch")
        g = Geo(312); g.rod(uvw(pu, pv, -205), uvw(pu, pv, 180), .0045, "iron", 18); g.rod(uvw(pu, pv, -203), uvw(pu, pv, -201), .008, "iron", 20); put("CatchPin", g, uvw(pu, pv, 0), None, "film iron dark")
        # hanger: sawn off above the block, an iron strap goes on to the axle
        pvt = cv + D.PIVOT_UP; g = Geo(313); MC.rng(g, (cu - 7, cu + 13), (326, pvt + 20), (-232, -212), bevel=2, length=2); put("Post", g, D.BATTEN_PIVOT, "CardBatten", "film post"); L.ob["Post"].data.materials[0] = mats.get("walnut")
        g = Geo(314); MC.rng(g, (cu - 4, cu + 4), (cv - 7, 345), (-216, -213), bevel=.8); g.rod(uvw(cu, cv, -211), uvw(cu, cv, -219), .010, "iron", 28); put("Hanger", g, D.BATTEN_PIVOT, "CardBatten", "film iron dark")
        outer, slot, gr = LK.swan_neck(15.5)      # the same iron as on the whole machine
        g = Geo(315); g.plate(outer * D.MM, .008, MC._side(-222), .0012, "iron", [slot * D.MM])
        for q_ in (3, -4): p = gr[q_]; MC.rng(g, (p[0] + 10, cu), (p[1] - 7, p[1] + 7), (-226, -218), "iron", 1, 0)
        flat("film track", "#6E757E", .55, .36); put("Track", g, D.BATTEN_PIVOT, "CardBatten", "film track"); self.groove_mid = gr[len(gr) // 2]
        # the arm on the knife frame, with the roller that runs in the track
        g = Geo(316); pts = np.array([(60, 372), (60, 384), (24, 400), (-30, 436), (-85, 438), (-93, 430), (-85, 422), (-34, 421), (8, 388), (20, 372)]); g.plate(pts * D.MM, .008, MC._side(-206), .001, "iron")
        g.rod(uvw(D.ROLLER_U, D.ROLLER_V, -204), uvw(D.ROLLER_U, D.ROLLER_V, -230), .004, "iron", 14); put("Arm", g, uvw(137.5, 339, 0), "Griffe", "film iron dark")
        g = Geo(317); g.rod(uvw(D.ROLLER_U, D.ROLLER_V, -216), uvw(D.ROLLER_U, D.ROLLER_V, -231), .0076, "brass", 28); o = put("Roller", g, uvw(137.5, 339, 0), "Griffe", "film iron dark"); o.data.materials.clear(); o.data.materials.append(mats.get("brass"))

    @staticmethod
    def light_up(name, a, base):
        b = bsdf(bpy.data.materials[name]); b.inputs["Emission Color"].default_value = (.80, .90, 1, 1); b.inputs["Emission Strength"].default_value = .05 * a
        col = mats.srgb(base); b.inputs["Base Color"].default_value = tuple(x + (y - x) * .60 * a for x, y in zip(col, (.26, .36, .47, 1)))

    def at(self, t, f):
        P_ = loom_phase(t); self.state["phase"] = P_
        if self.set == "room":
            L = self.pose(P_); on = t < BARE
            for n in ("Cards", "Lacing", "CardWires"): L.cloud[n].ob.hide_render = not on
            for n in ("MachineFrameFront", "LoomFrameStandFront", "CardBattenFront", "Hammer"): L.ob[n].hide_render = True
            self.cam(C1(t) if on else C2(t)); self.mark("block", uvw(-65.5, 262, -100)); return
        L = self.pose(P_, show="state", show_columns=[1]); fr = L.frame; p = split(P_)[1]; s = fr["cylTravel"]
        L.ob["CatchA"].rotation_euler.y = LK.catch_angle(p)
        named = window(w(3, "catch") - .25, w(3, "turn", end=True) + .3, t, .5); track = window(w(2, "curved") - .3, w(2, "away", end=True) + .4, t, .4)
        self.light_up("film catch", named, "#6E757E"); self.light_up("film bar", 0, "#5C636C"); self.light_up("film track", .7 * track, "#565D66")
        held = L.ob["Bar0"]                                    # the upper outer corner while card 3 works (the block has made three quarter turns)
        held.data.materials[0] = bpy.data.materials["film held"]; self.light_up("film held", named, "#5C636C")
        back = .96 * smooth(w(2, "carrying"), w(2, "curved"), t) * (1 - smooth(w(3, "grabs"), w(3, "corner") + .8, t))        # the rows behind sink into the dark while the knives are up, so that every hook in the light tells its own card
        L.cloud["Hooks"].set(dim=np.where(L.hook_c > 1, back, 0.0))
        close = t >= GAP
        for n in ("Post", "Hanger", "Track", "Arm", "Roller"): L.ob[n].hide_render = close
        self.cam(C4(t) if close else C3(t), fstop=None)
        b = LK.bars(p); th = math.radians(fr["battenDeg"]); g = LK.from_batten(self.groove_mid - np.array([D.CYL_U, D.CYL_V + D.PIVOT_UP]), th)
        self.mark("corner", uvw(b[0][0], b[0][1], -209)); self.mark("catch", uvw(-84, 306, -201)); self.mark("track", uvw(g[0] - 11, g[1] + 8, -226)); self.mark("face", uvw(-3 - s, 250, -158)); self.mark("bore", uvw(-12 - s, D.row_v(3), -175)); self.mark("knives", uvw(D.row_u(4) - 9, 330 + fr["griffe"], -180))
