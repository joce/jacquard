"""Running: every pick lies on a bar of the score (audio/music.json), cuts on the bar; at the end each beat stands for
many picks and the cloth grows until the flowers are whole."""
from .base import *
c = Clock("s11"); w = c.w
K = Cam.key
_m = json.loads((FILM / "audio" / "music.json").read_text("utf-8"))["bars"] if (FILM / "audio" / "music.json").exists() else []
BARS = [round(b["t"] - c.f0 / FPS, 3) for b in _m if b["shot"] == "s11" and b["what"] in ("pick", "stop")] or [8.96 + 1.31 * i for i in range(17)]
F, SH, RE, CA = w(2, "foot"), w(2, "shuttle"), w(2, "reed"), w(2, "card")
PH = Flow((0, -.9), (1.6, -.62), (F - .8, .0), (F - .05, 0.0), (F + .55, .34), (SH - .05, .375), (SH + .55, .56), (RE - .25, .64), (RE + .05, .75), (CA - .1, .80), (CA + .25, .84), (BARS[0], 1.0))
FIRST = 247                                         # pick on the loom when the words "foot, shuttle" are said
LAPSE = 9                                           # bar at which the time lapse starts
STEP = 100                                          # picks that one beat stands for in the time lapse
HEAD = 760                                          # picks of plain blue before the flowers


def loom_phase(t):
    if t < BARS[0]: return PH(t)
    i = max(k for k, b in enumerate(BARS) if t >= b)
    if i >= len(BARS) - 1: return float(len(BARS))
    x = (t - BARS[i]) / (BARS[i + 1] - BARS[i]); return i + 1 + x


CAMS = {  # from bar -> camera at the start and at the end of the cut
    "wide": (K((.0, .20, 1.45), 46, 8, 2.7, 22), K((0, .10, 1.32), 36, 10, 2.2, 22)), "foot": (K((.14, -.22, .25), -20, 15, .74, 32), K((.14, -.22, .25), -20, 15, .72, 32)),
    "shuttle": (K((0, .12, 1.0), -24, 22, .56, 40), K((0, .12, 1.0), -22, 22, .54, 40)), "reed": (K((.02, .07, 1.0), -56, 17, .30, 50), K((.02, .05, 1.0), -56, 17, .27, 50)),
    "card": (K(uvw(-50, 292, -120), -40, 16, .36, 60), K(uvw(-50, 292, -120), -38, 16, .33, 60)), "hooks": (K(uvw(110, 330, -60), 24, 24, .42, 60), K(uvw(110, 330, -40), 18, 26, .40, 60)),
    "field": (K(uvw(170, 335, 40), 58, 24, .34, 60), K(uvw(170, 335, -20), 50, 26, .32, 60)), "chain": (K((-.62, .34, 2.74), -50, 13, 1.25, 38), K((-.60, .34, 2.74), -46, 12, 1.15, 38)), "needles": (K(uvw(40, 290, -100), 34, 22, .30, 60), K(uvw(40, 290, -60), 30, 22, .28, 60)),
    "prism": (K(uvw(-50, 300, -190), -26, 10, .40, 60), K(uvw(-50, 300, -190), -22, 9, .38, 60)), "harness": (K((0, .33, 1.45), 14, 10, 1.1, 36), K((0, .33, 1.5), 8, 8, 1.1, 36)), "cloth": (K((0, -.07, 1.0), -14, 44, .52, 45), K((0, -.17, 1.0), 0, 54, .46, 45))}
CUTS = [(0, "wide"), (F - .30, "foot"), (SH - .10, "shuttle"), (RE - .22, "reed"), (CA - .12, "card"), (BARS[0], "hooks"), (BARS[1], "shuttle"), (BARS[2], "prism"), (BARS[3], "chain"), (BARS[5], "needles"), (BARS[6], "field"), (BARS[7], "harness"), (BARS[8], "reed"), (BARS[LAPSE], "cloth")]
W2, W3, W4, B = CUTS[2][0], CUTS[3][0], CUTS[4][0], CUTS[5][0]


def cut_at(t):
    return max(i for i, q in enumerate(CUTS) if t >= q[0])


def on_loom(t):
    """pick number and phase the loom is set to: the time lapse adds many picks at every beat while the shed is closed."""
    n, p = split(loom_phase(t))
    if n <= LAPSE: return FIRST + n, p
    e = heavy(.72, 1.0, p); q = HEAD + 10 + (n - LAPSE - 1 + e) * STEP
    return int(q), p


class SHOT(Shot):
    def which(self, t):
        return "lapse" if t >= BARS[LAPSE] else "loom"

    def build(self):
        if self.set == "lapse":                         # a plain blue heading first, so that one sees the flowers arrive
            f = deck("flowers-and-leaves"); i, j = np.mgrid[0:HEAD, 0:400]; head = ((3 * i + j) % 8 == 0).reshape(HEAD, 50, 8)
            self.L = build.build_loom(deck=DK.Deck(np.concatenate([head, f.holes, f.holes]), warp=f.warp, shuttles=f.shuttles, repeats=f.repeats), parts=("room", "loom", "harness", "warp", "cloth", "props")); self.day(); return
        self.L = build.build_loom(deck=deck("flowers-and-leaves")); self.day(sun=24); self.foot_light()

    def at(self, t, f):
        if self.set == "lapse":
            n, p = on_loom(t); PO.pose(self.L, p, n); self.fade(0, "LoomFrame", "Bench"); x = clamp((t - BARS[LAPSE]) / (c.dur - BARS[LAPSE])); self.cam(mix(*CAMS["cloth"], smooth(0, 1, x))); self.state.update(phase=loom_phase(t), cut=len(CUTS) - 1, pick=n); return
        i = cut_at(t); t0, v = CUTS[i]; e = CUTS[i + 1][0] if i + 1 < len(CUTS) else c.dur
        n, p = on_loom(t); PO.pose(self.L, p, n)
        self.seen(top=v in ("wide", "card", "hooks", "chain", "needles", "prism", "field"), low=v in ("wide", "shuttle", "reed", "harness", "cloth"), harness=v != "foot")
        self.fade(0 if v in ("card", "hooks", "needles", "prism", "chain", "field") else 1, "MachineFrameFront", "LoomFrameStandFront"); self.fade(0 if v in ("hooks", "needles", "field") else 1, "GriffeFront", "CardBattenFront")
        self.L.cloud["Rope"].ob.hide_render = v == "field"; self.fade(0 if v == "foot" else 1, "Bench"); self.fade(0 if v in ("harness", "cloth") else 1, "LoomFrame"); self.fade(0 if v == "harness" else 1, "Sley", "Shuttle")
        x = (t - t0) / (e - t0); self.cam(mix(*CAMS[v], smooth(0, 1, x) if v in ("wide", "cloth") else x)); self.state.update(phase=loom_phase(t), cut=i, pick=n)
