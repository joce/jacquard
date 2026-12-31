"""One slow pick. A large picture shows the one thing that is being named, from before it starts until it has ended; the
whole loom stands small beside it, always at the same moment. What happens at the same time in the loom (pedal, hooks,
card, shed) is told one after the other: each of these pictures begins again at the start of the foot's way down."""
from .base import *
if bpy:
    from .section import section, thicken
try:
    from loomlib import weaver
except ImportError:
    weaver = None
c = Clock("s08"); w = c.w
N0 = 393                                             # odd: the shuttle comes towards the camera
K = Cam.key
BIG, SMALL = .705, .29                               # shares of the width: large picture (right), whole loom (left)

T = dict(whole=0.0, read=w(2, "the") - .50, pedal=w(3, "foot") - .45, hooks=w(3, "the") - .30, card=w(3, "up") - .35, shed=w(3, "down", 2) - .35,
         shuttle=w(4, "the") - .30, up=w(5, "foot") - .60, weights=w(5, "the") - .20, reed=w(5, "and") + .10, next=w(6, "and") - .40, end=w(6, "needles", end=True) + .45)
ORDER = list(T)
TOUCH = T["read"] + .72                              # the card lies pressed on the needles; words about it appear now
# running phase in each picture
PH = {
    "whole": Flow((0, -.66), (1.2, -.52), (2.6, -.38), (4.4, -.25), (T["read"], -.235), ends=(None, 0)),
    "read": Flow((T["read"], -.235), (TOUCH, -.168), (w(2, "read"), -.07), (w(2, "the", 2) + .3, 0), (T["pedal"], 0)),      # pressed before "read" is said
    "pedal": Flow((T["pedal"], 0), (w(3, "foot"), .005), (w(3, "down", end=True) + .45, .355), (T["hooks"], .37)),
    "hooks": Flow((T["hooks"], 0), (w(3, "chosen"), .01), (w(3, "rise"), .17), (w(3, "rise", end=True) + .5, .35), (T["card"], .37)),
    "card": Flow((T["card"], .06), (w(3, "next"), .12), (w(3, "turns"), .152), (w(3, "place", end=True), .262), (T["shed"], .35), ends=(None, None)),
    "shed": Flow((T["shed"], 0), (w(3, "there"), .03), (w(3, "opens", end=True) + .1, .355), (T["shuttle"], .37)),
    "shuttle": Flow((T["shuttle"], .362), (w(4, "throws") - .15, .38), (w(4, "crosses", end=True) + .55, .552), (T["up"], .585)),
    "up": Flow((T["up"], .56), (w(5, "foot") - .05, .60), (w(5, "up", end=True) + .35, .89), (T["weights"], .905)),
    "weights": Flow((T["weights"], .575), (w(5, "weights"), .60), (w(5, "down", end=True), .895), (T["reed"], .905)),
    "reed": Flow((T["reed"], .905), (T["next"], .97)),
    "next": Flow((T["next"], .97), (T["end"], .995)),      # already there: pressed from the first frame
    "end": Flow((T["end"], 1.0), (c.dur, 1.22), ends=(0, None))}
REED = Flow((T["reed"], .60), (w(5, "swings") - .05, .60), (w(5, "beats"), .75), (T["next"], .75))      # beaten on the closed shed
MARKS = (0, .38, .60, .915)                          # foot down, shuttle, foot up, reed: where these four stand on the ring


def part(t):
    return max((n for n in ORDER if t >= T[n]), key=lambda n: T[n])


def loom_phase(t):
    """phase of the picture that is on the screen."""
    return N0 + PH[part(t)](t)


def reed_phase(t):
    return REED(t) if part(t) in ("up", "weights", "reed", "next") and PH[part(t)](t) > .5 else None


def ring(t):
    """where the picture on the screen stands in the pick, 0..1 (the late beat of the reed has its own mark)."""
    if t < T["pedal"]: return 0.0
    if t < T["reed"]: return PH[part(t)](t)          # also where the same moment is shown again
    if t < T["next"]: return .905 + .06 * (REED(t) - .60) / .15
    return .965 + .035 * smooth(T["next"], w(6, "needles"), t)


WHOLE = Flow((0, K((.10, .30, 1.70), 24, 5, 3.7, 21)), (T["read"], K((-.06, .32, 1.86), 13, 3, 3.05, 21)), ends=(None, None))
END = Flow((T["end"], K((.02, .30, 1.74), 12, 4, 3.5, 21)), (c.dur, K((.02, .30, 1.74), 10, 4, 3.4, 21)), ends=(None, None))
LOOM = Flow((T["read"], K((.0, .42, 1.74), 24, 4, 3.75, 78)), (c.dur, K((.0, .42, 1.74), 15, 4, 3.65, 78)), ends=(None, None))
CAMS = {
    "read": Flow((T["read"], K(uvw(-14, 262, -178), -26, 7, .125, 70)), (w(2, "read"), K(uvw(0, 264, -178), -20, 6, .115, 70)), (w(2, "choice") - .3, K(uvw(30, 270, -178), -14, 6, .15, 70)), (w(2, "made"), K(uvw(118, 312, -178), -8, 5, .21, 70)), (T["pedal"], K(uvw(126, 316, -178), -7, 5, .20, 70)), ends=(None, None)),
    "pedal": Flow((T["pedal"], K((.13, -.22, .24), -21, 15, .66, 30)), (T["hooks"], K((.13, -.22, .235), -19, 15, .64, 30)), ends=(None, None)),
    "hooks": Flow((T["hooks"], K(uvw(125, 345, -190), -8, 7, .30, 65)), (T["card"], K(uvw(130, 375, -190), -5, 6, .30, 65)), ends=(None, None)),
    "card": Flow((T["card"], K(uvw(-80, 270, -120), -52, 20, .30, 60)), (T["shed"], K(uvw(-84, 268, -120), -48, 18, .28, 60)), ends=(None, None)),
    "shed": Flow((T["shed"], K((-.30, .16, 1.0), -76, 6, .30, 48)), (T["shuttle"], K((-.30, .16, 1.0), -73, 7, .29, 48)), ends=(None, None)),
    "shuttle": Flow((T["shuttle"], K((-.20, .17, .995), -84, 3, .27, 27)), (T["up"], K((-.20, .17, .995), -82, 4, .25, 27)), ends=(None, None)),
    "up": Flow((T["up"], K((.13, -.22, .235), -19, 15, .64, 30)), (T["weights"], K((.13, -.22, .24), -21, 15, .66, 30)), ends=(None, None)),
    "weights": Flow((T["weights"], K((-.22, .37, .87), -114, 6, .56, 48)), (T["reed"], K((-.22, .37, .87), -110, 6, .54, 48)), ends=(None, None)),
    "reed": Flow((T["reed"], K((-.20, .09, 1.0), -52, 20, .34, 48)), (w(5, "beats"), K((-.18, .05, 1.0), -46, 24, .28, 48)), (T["next"], K((-.15, .01, 1.0), -38, 32, .15, 52)), ends=(None, 0)),
    "next": Flow((T["next"], K(uvw(-24, 268, -178), -24, 8, .19, 68)), (w(6, "against"), K(uvw(10, 268, -178), -18, 7, .15, 70)), (T["end"], K(uvw(20, 270, -178), -15, 7, .14, 70)), ends=(None, None))}
FAR = "#065088"                                     # weft of the small and the wide pictures, see Shot.far_blue
MACHINE = ("hooks", "card")
PEDAL = ("pedal", "up")


def chosen(t):
    """light on the needles and hooks that found a hole."""
    return smooth(w(2, "choice") - .2, w(2, "choice") + .5, t) if part(t) == "read" else smooth(w(6, "against"), w(6, "needles"), t)


FRONT = ("MachineFrameFront", "LoomFrameStandFront", "GriffeFront", "CardBattenFront")


CUT = ("read", "next")                               # these two look into the machine, sawn open; the small loom beside them is drawn by s08l.py


class SHOT(Shot):
    def which(self, t):
        return "cut" if part(t) in CUT else "loom"

    def jump(self, a, b):
        return part(a) != part(b)

    def build(self):
        if self.set == "cut":
            self.L = section(range(1, 51), deck("flowers-and-leaves"), only=lambda c, r: c == 1);      # one column alone
            thicken("proto_hook", .0003)
            for r in range(1, 9): thicken(f"proto_needle_{r}", .00025)
            for n in ("CardCradle", "CardCradleHigh", "GriffeFront"):
                if n in self.L.ob: self.L.ob[n].hide_render = True
            for n in ("Lacing", "CardWires"): self.L.cloud[n].ob.hide_render = True      # they would hang in the air past the sawn end
            self.section_light(uvw(120, 290, -160), .5, .55); LT.look(.35)
            self.area("RimL", uvw(-120, 520, 60), uvw(100, 300, -177), 3.2, .10, (.80, .90, 1), .5); self.area("RimR", uvw(420, 430, 40), uvw(100, 300, -177), 3.2, .10, (1, .90, .78), .5); mats.set_glow(1.0); return
        self.L = build.build_loom(deck=deck("flowers-and-leaves")); weaver.build(self.L); self.L.cloud["Weft"].r *= 3.2; self.L.weft_mark = mats.srgb("#6FA8F5"); self.day(); self.foot_light(); self.ex = self.sc.view_settings.exposure; mats.set_glow(.35)

    def on_view(self, v):
        if self.set == "cut": return
        q = self.part; big = v == "main" and q not in ("whole", "end")
        for n in FRONT: self.L.ob[n].hide_render = big and q in MACHINE
        self.L.ob["Bench"].hide_render = big
        self.L.ob["LoomFrame"].hide_render = big and q in ("shed", "weights", "shuttle", "reed")
        for n in ("LoomFrameStand", "LoomFrameStandFront"): self.L.ob[n].hide_render = big and (q == "weights" or n.endswith("Front") and q in MACHINE)
        self.L.ob["ComberBoard"].hide_render = big and q == "weights"      # its stand would cut through the picture; the board itself is above it
        self.L.ob["WeaverFoot"].hide_render = not (big and q in PEDAL); self.L.ob["WeaverStill"].hide_render = True      # the still leg would stand as a black mass at the edge
        self.far_blue(None if big else FAR)
        self.sc.view_settings.exposure = self.ex + ({"pedal": .35, "up": .35, "card": -.9, "weights": -.85, "shuttle": -.95, "shed": -.7}.get(q, -.4) if big else 0)
        PO.by_end(self.L, ("Lingoes", "LeadJoints", "Leashes", "Mails", "MailJoints"), dim=np.full(len(self.L.end_x), .93 if big and q in PEDAL else 0.0))        # the bright weights behind the foot would draw the eye

    def at(self, t, f):
        q = self.part = part(t); P = loom_phase(t); tb = w(5, "beats") + .02
        self.L.newest = 1 - smooth(tb + 1.5, tb + 2.6, t) if q == "reed" else 0.0      # the line just beaten in stays marked for a moment (cloth.draw_weft shows it from the beat on)
        L = self.pose(P, reed_phase(t), show="state")
        self.state.update(phase=P, part=q, ring=ring(t)); W, H = self.qv["size"]; big = (round(W * BIG / 2) * 2, H); r = np.clip(L.push / 9, 0, 1)
        if self.set == "cut":                            # the first column speaks, the others stand dark behind it
            one = L.hook_c == 1; hole = L.deck.full(split(P)[0] + (P % 1 > .47))[L.hook_n]
            for n in ("Hooks", "Needles", "Springs"): L.cloud[n].set(dim=np.where(one, 0, .94), push=np.where(one & ~hole, r, 0), glow=np.where(one & hole & (n != "Springs"), .55 * chosen(t), 0))
            self.blur(3 if t < TOUCH else 0); self.cam(CAMS[q](t), size=big); return
        for n in ("Hooks", "Needles", "Springs"): L.cloud[n].set(push=r * .35)
        if q in PEDAL: weaver.pose(L, P, take={"pedal": "s08a", "up": "s08b"}[q], t=t)
        self.blur({"shuttle": 5, "whole": 2, "reed": 2, "end": 2}.get(q, 0))
        if q in ("whole", "end"):
            self.cam((WHOLE if q == "whole" else END)(t)); return
        self.cam(CAMS[q](t), size=big); self.cam(LOOM(t), "loom", size=(round(W * SMALL / 2) * 2, H))
