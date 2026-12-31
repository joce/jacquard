"""Running: every pick lies on a bar of the score, cuts on the bar; at the end each beat stands for a hundred picks and
the garden comes out of the loom."""
from .base import *
if bpy: from loomlib import cloth as CL
try:
    from loomlib import weaver
except ImportError:
    weaver = None
c = Clock("s11"); w = c.w
K = Cam.key
F, SH, RE, CA = w(2, "foot"), w(2, "shuttle"), w(2, "reed"), w(2, "card")
_n = 12; _l = np.linspace(1, .72, _n); _go = CA + (CA - F) / 3; _l *= (c.dur - .55 - _go) / _l.sum()      # the same bars as audio/score.py s11()
BARS = [float(x) for x in _go + np.concatenate([[0], np.cumsum(_l)])]
S1, S2, S3, S4 = w(1, "pedal") - .30, w(1, "shuttle") - .22, w(1, "reed") - .22, w(1, "machine") - .42      # cuts: pedal, shuttle, reed, hooks
_P = Flow((0, -3.35), (S1, -2.0), (S2 - .02, -1.655), (S2 + .12, -1.622), (S3 - .05, -1.44), (S3 + .06, -1.40), (w(1, "reed", end=True) + .05, -1.25), (S4, -1.18), (w(1, "only") - .2, -1.0), (w(1, "chooses") + .1, -.95), (w(1, "threads", end=True), -.64), (F - .75, -.10), (F - .08, 0.0),
         (F + .55, .34), (SH - .05, .375), (SH + .55, .56), (RE - .25, .64), (RE + .05, .75), (CA - .1, .80), (CA + .25, .84), (BARS[0], 1.0), ends=(None, None))
FIRST = 247                                         # pick on the loom when the words "foot, shuttle" are said
LAPSE = 6                                           # bar at which the time lapse starts


def loom_phase(t):
    if t < BARS[0]: return _P(t)
    i = max(k for k, b in enumerate(BARS) if t >= b)
    if i >= len(BARS) - 1: return float(len(BARS))
    x = (t - BARS[i]) / (BARS[i + 1] - BARS[i]); return i + 1 + x


_tun = lambda y, h: K((-.20, .17, .995), y, 3, h, 27)
CAMS = {  # the camera at the start and at the end of the cut
    "wide": (K((.0, .20, 1.45), 46, 8, 2.7, 22), K((0, .10, 1.32), 38, 10, 2.25, 22)),
    "pedal": (K((.13, -.22, .24), -21, 15, .67, 30), K((.13, -.22, .24), -20, 15, .64, 30)), "tunnel": (_tun(-84, .24), _tun(-82, .225)), "beat": (K((-.18, .08, 1.0), -48, 22, .30, 48), K((-.18, .06, 1.0), -46, 23, .27, 48)),
    "choose": (K(uvw(110, 330, -70), 22, 22, .44, 60), K(uvw(110, 336, -50), 14, 25, .40, 60)),
    "foot": (K((.16, -.23, .20), -19, 16, .60, 34), K((.16, -.23, .20), -19, 16, .58, 34)),
    "shuttle": (_tun(-84, .24), _tun(-83, .23)), "reed": (K((.02, .07, 1.0), -56, 17, .30, 50), K((.02, .05, 1.0), -56, 17, .27, 50)),
    "across": (K((0, .12, 1.0), -24, 24, .58, 40), K((0, .12, 1.0), -21, 24, .56, 40)), "card": (K(uvw(-50, 292, -120), -40, 16, .36, 60), K(uvw(-50, 292, -120), -38, 16, .33, 60)),
    "field": (K(uvw(170, 335, 40), 58, 24, .34, 60), K(uvw(170, 335, -20), 50, 26, .32, 60)), "chain": (K((-.62, .34, 2.74), -50, 13, 1.25, 38), K((-.60, .34, 2.74), -46, 12, 1.15, 38)), "needles": (K(uvw(40, 290, -100), 34, 22, .30, 60), K(uvw(40, 290, -60), 30, 22, .28, 60)),
    "prism": (K(uvw(-70, 280, -120), -50, 19, .32, 60), K(uvw(-74, 280, -120), -46, 18, .30, 60)), "cloth": (K((0, -.10, 1.0), -14, 44, .52, 45), K((0, -.17, 1.0), 0, 54, .46, 45))}
PATHS = [(0, "wide"), (S1, "pedal"), (S2, "tunnel"), (S3, "beat"), (S4, "choose"), (F - .20, "foot"), (SH - .10, "shuttle"), (RE - .22, "reed"), (CA - .12, "card"),
        (BARS[0], "field"), (BARS[1], "tunnel"), (BARS[2], "chain"), (BARS[3], "needles"), (BARS[4], "beat"), (BARS[5], "prism"), (BARS[LAPSE], "cloth")]
# Seen through the shed, the near arm of the sley sweeps past the lens whenever the reed moves. That view is therefore on
# the screen only while the reed is held back (phase .30 to .60): its neighbours start earlier or stay longer.
SHIFT = {1: w(1, "the", 2) - .10, 7: 375.5 / FPS, 10: 491.5 / FPS, 11: 506.5 / FPS}      # number of the cut -> its moment; the cameras keep the times of PATHS
CUTS = [(SHIFT.get(i, t), v) for i, (t, v) in enumerate(PATHS)]
W2, W3, W4, B = CUTS[6][0], CUTS[7][0], CUTS[8][0], CUTS[9][0]


FAR = "#065088"                                     # weft in the wide view, see Shot.far_blue
HEAD = 760                                          # plain blue cloth before the flowers of the time lapse
START = 118                                         # lines of flowers already woven when we come back to the cloth


def garden():
    """a new length: plain blue ground, then the design. Its first lines are cleared of what the lower edge of the
    pattern cuts off (tips of a leaf and of a blossom that belong to the repeat before), so that nothing floats there."""
    f = deck("flowers-and-leaves"); i, j = np.mgrid[0:HEAD, 0:400]; ground = lambda a, b: (3 * a + b) % 8 == 0
    one = f.holes.reshape(f.n, 400).copy()
    for r, a, b in ((14, 44, 100), (4, 139, 150), (13, 222, 290), (9, 332, 368)):
        q = np.mgrid[0:r, a:b]; one[:r, a:b] = ground(q[0], q[1])
    return DK.Deck(np.concatenate([ground(i, j).reshape(HEAD, 50, 8), one.reshape(f.n, 50, 8), f.holes]), warp=f.warp, shuttles=f.shuttles, repeats=f.repeats)


def cut_at(t):
    return max(i for i, q in enumerate(CUTS) if t >= q[0])


def on_loom(t):
    """pick number and phase the loom is set to: the time lapse adds many picks at every beat while the shed is closed."""
    n, p = split(loom_phase(t))
    if n <= LAPSE: return FIRST + n, p
    # the threads that rise are those of one line and change only while the shed is closed; the shuttle goes to and fro
    b = BARS[min(n - 1, len(BARS) - 1)]; return HEAD + START + 8 * int(woven(b) // 8) + n % 2, p


def _woven():
    """The time lapse as a camera would see it: the loom gathers speed, from about a line a second to many lines a second,
    and comes to rest with the last card. Lines woven since its start, at every hundredth of a second."""
    t = np.arange(0, BARS[-1] - BARS[LAPSE] + .01, .01); T = t[-1]; g = smooth
    r = np.array([1.0 + 60 * g(.6, 4.6, x) ** 2 for x in t]) * np.array([1 - g(T - 1.1, T - .05, x) for x in t])
    G = np.concatenate([[0], np.cumsum(r[:-1] * .01)]); return t, G * (480 - START) / G[-1]


_WT, _WG = _woven()


def woven(t):
    return float(np.interp(t - BARS[LAPSE], _WT, _WG))


class SHOT(Shot):
    def jump(self, a, b):
        return cut_at(a) != cut_at(b)

    def which(self, t):
        return "lapse" if t >= BARS[LAPSE] else "loom"

    def build(self):
        self.L = build.build_loom(deck=garden() if self.set == "lapse" else deck("flowers-and-leaves")); weaver.build(self.L); self.L.cloud["Weft"].r *= 1.6; self.day(sun=19); self.foot_light(); self.ex = self.sc.view_settings.exposure; mats.set_glow(.45)

    def at(self, t, f):
        i = cut_at(t); t0, v = PATHS[i]; e = PATHS[i + 1][0] if i + 1 < len(PATHS) else c.dur
        n, p = on_loom(t); n0, p0 = on_loom(f / FPS)
        PO.pose(self.L, p, n, show="state" if v == "choose" else None); weaver.pose(self.L, p, **({"take": "s11p" if v == "pedal" else "s11f", "t": t} if v in ("pedal", "foot") else {})); L = self.L; self.blur(4)
        if self.set == "lapse":                          # the cloth itself moves on without a step, line by line
            L.cloth_pick.outputs[0].default_value = (HEAD + START + woven(f / FPS)) % L.deck.n + .5; L.cloth_mat.node_tree.nodes["fell"].outputs[0].default_value = 0.0; CL.place_turns(L, HEAD + START + woven(f / FPS))
            self.state["card"] = START + int(round(woven(t)))
        top = ("wide", "card", "choose", "chain", "needles", "prism", "field")
        self.seen(top=v in top, low=v in ("wide", "shuttle", "tunnel", "across", "reed", "beat", "cloth"), harness=v not in ("foot", "pedal"))
        hide = lambda yes, *obs: [setattr(L.ob[o], "hide_render", bool(yes)) for o in obs]
        hide(v in ("card", "choose", "needles", "prism", "chain", "field"), "MachineFrameFront", "LoomFrameStandFront"); hide(v in ("choose", "needles", "field"), "GriffeFront", "CardBattenFront")
        hide(v in ("tunnel", "shuttle", "across", "beat", "cloth"), "LoomFrame"); hide(v != "wide", "Bench")
        L.cloud["Rope"].ob.hide_render = v == "field"; L.show("Weaver*", on=v in ("foot", "pedal")); hide(True, "WeaverStill")
        (L.cloud["Hooks"].set(push=0 * L.push), L.cloud["Needles"].set(push=0 * L.push), L.cloud["Springs"].set(push=0 * L.push)) if v == "choose" else None; self.hush(.72 if v in ("tunnel", "shuttle", "beat", "reed", "cloth", "across") else 0); self.far_blue(FAR if v == "wide" else None)
        self.sc.view_settings.exposure = self.ex + (.45 if v in ("foot", "pedal") else -.35 if v in ("prism", "chain") else 0)
        x = (t - t0) / (e - t0); self.cam(mix(*CAMS[v], smooth(0, 1, x) if v in ("wide", "cloth") else x)); self.state.update(phase=loom_phase(t), cut=i, pick=n)
