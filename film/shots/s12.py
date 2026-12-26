"""Names and dates over the resting loom; the finished silk on a table by the window; then it is turned over."""
from .base import *
c = Clock("s12"); w = c.w
TABLE = w(3, "one") - 1.1                            # cut: the finished length on the table
FILL = w(3, "all") - .45                             # cut: the silk fills the picture
CLOTH = TABLE                                        # (name used by the overlay)
TURN = w(3, "back", end=True) + .30, w(4, "front", end=True) + .30
TITLE = c.dur - 10.5
K = Cam.key
CAM = Flow((0, K((-.1, .30, 1.72), 50, 6, 3.5, 21)), (w(1, "together"), K((-.08, .30, 1.85), 26, 6, 3.0, 21)), (w(1, "dependable", end=True) + .6, K((-.10, .32, 2.2), 8, 6, 2.4, 24)), (w(2, "engine"), K((-.18, .32, 2.75), -16, 9, 1.30, 34)), (w(2, "weaves"), K((-.14, .25, 2.2), -20, 14, 1.5, 32)), (w(2, "leaves", end=True) + .3, K((0, -.12, 1.02), -14, 42, .56, 42)), (TABLE, K((0, -.13, 1.0), -13, 44, .54, 42)), ends=(0, 0))
TT = np.array([-1.30, -.34, .80])                    # middle of the table top
CT = Flow((TABLE, K(TT + (-.10, .0, .06), 22, 26, 1.05, 44)), (FILL, K(TT + (-.02, -.02, .02), 16, 36, .74, 48)), ends=(None, None))
CS = Flow((FILL, K((0, .02, 0), -5, 58, .385, 60)), (TURN[0], K((0, .01, 0), -3, 57, .375, 60)), (TURN[1] + 1.8, K((0, 0, .01), 2, 55, .370, 60)), (TURN[1] + 4.2, K((.02, .0, .01), 3, 54, .355, 60)),
          (TURN[1] + 7.6, K((.090, .012, .012), 8, 62, .056, 70)), (TURN[1] + 9.6, K((.100, .020, .012), 10, 60, .054, 70)), (TITLE + .8, K((.01, 0, .01), 4, 55, .340, 60)), (c.dur, K((0, 0, .01), 1, 56, .365, 60)))


def loom_phase(t):
    return 469 + min(1.0, .52 + t * .19)             # the last pick is just finished; then the loom rests


class SHOT(Shot):
    def which(self, t):
        return "silk" if t >= FILL else "loom"

    def engine_of(self, name):
        return "CYCLES" if name == "silk" else None

    def build(self):
        from loomlib import cloth as CL
        self.d = d = deck("flowers-and-leaves")
        if self.set == "loom":
            self.L = build.build_loom(deck=d); self.day(lamp_power=1.6, exposure=.45)
            self.area("TableSun", (-2.45, -.95, 1.62), tuple(TT), 16, .5, (.96, .97, 1))
            g = Geo(77); g.box((.86, 1.62, .035), frame(TT - (0, 0, .0185)), .004, "walnut", 1)
            for sx in (-1, 1):
                for sy in (-1, 1): g.beam(TT + (sx * .38, sy * .74, -.036), TT + (sx * .38, sy * .74, -.80), .055, .055, up=Y)
            for sy in (-1, 1): g.beam(TT + (-.38, sy * .74, -.09), TT + (.38, sy * .74, -.09), .03, .08)
            g.object("SilkTable", collection=self.sc.collection)
            o = CL.panel(d, 2300, grid=(60, 120)); n = len(o.data.vertices); v = np.empty(n * 3); o.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3); v[:, 2] = .0025 + .0035 * (1 + np.sin(v[:, 0] * 21 + v[:, 1] * 4)) * (.5 + .5 * np.sin(v[:, 1] * 9 + 1))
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
        if self.set == "loom":
            self.pose(loom_phase(t)); self.fade(0 if t >= TABLE or t > w(2, "algebraical") + .2 and False else 1, "Bench")
            self.fade(1 if t < w(2, "weaves") - .1 or t >= TABLE else 0, "LoomFrame") ; self.cam(CT(t) if t >= TABLE else CAM(t)); self.state["phase"] = loom_phase(t); return
        pr = clamp((t - TURN[0]) / (TURN[1] - TURN[0])); bpy.data.lights["Front"].energy = 9 + 30 * math.sin(math.pi * pr) ** 1.5       # soft light enters behind the fold, so that its shadow never swallows the gold
        self.silk.data.vertices.foreach_set("co", self.drape(t).astype(np.float32).ravel()); self.silk.data.update()
        self.cam(CS(t), fstop=11 if t > TURN[1] + 5 and t < TITLE else None)
