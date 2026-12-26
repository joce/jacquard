"""One thread: to its glass eye, down to the weight, up the cord, through the board, to its hook.
The camera turns from the side view of the thread to the front view of the machine without a cut."""
from .base import *
c = Clock("s04"); w = c.w
ROW = 3; END = ROW - 1                              # warp end 3 from the left hangs on hook 3: column 1, row 3
X0 = -.36 + (END + .5) * .0006
YM = .35 + (END % 8 - 3.5) * .009                  # its mail stands in this row
P = Flow((0, 0), (w(4, "lift") - .1, 0), (w(4, "hook") + .6, .20), (w(4, "thread", end=True), .38), (w(4, "comes"), .47), (w(4, "question"), .60), (w(4, "which") + .2, 1.0), (c.dur, 1.03))


def loom_phase(t):
    return 7 + P(t)


K = Cam.key
CAM = Flow(
    (0, K((X0, .10, 1.0), -60, 16, .58, 50)), (w(1, "thread"), K((X0, .13, .99), -58, 14, .46, 50)), (w(2, "passes"), K((X0, .33, .96), -54, 8, .20, 55)), (w(2, "eye"), K((X0, YM, .956), -27, 15, .054, 65)), (w(2, "mail", end=True) + .2, K((X0, YM, .956), -25, 14, .048, 65)),
    (w(2, "hangs"), K((X0, .35, .74), -54, 3, .46, 50)), (w(2, "down", end=True) - .2, K((X0, .35, .66), -55, 3, .52, 50)), (w(2, "cord"), K((X0, .35, 1.03), -52, 6, .32, 50)), (w(2, "up", end=True), K((X0, .35, 1.08), -50, 6, .34, 50)),
    (w(3, "drilled"), K((X0 + .005, .345, 1.19), -46, 12, .26, 50)), (w(3, "board", end=True) + .2, K((X0 + .01, .34, 1.20), -45, 12, .26, 50)), (w(3, "order"), K((X0 + .06, .32, 1.42), -42, 6, .62, 45)), (w(3, "machine"), K((-.14, .26, 2.15), -26, 2, .90, 42)), (w(3, "loom"), K((-.04, .20, 2.62), -8, 2, .62, 48)),
    (w(3, "hook") - .3, K(uvw(100, 150, -175), 0, 3, .46, 60)), (w(4, "lift"), K(uvw(104, 170, -175), 0, 3, .46, 60)), (w(4, "thread", end=True) + .3, K(uvw(104, 190, -175), 0, 3, .50, 60)), (w(4, "which"), K(uvw(140, 215, -120), 14, 10, .62, 60)), (c.dur, K(uvw(140, 220, -100), 18, 12, .64, 60)))


class SHOT(Shot):
    def build(self):
        d = deck("flowers-and-leaves"); d.holes = d.holes.copy(); d.holes[7, 0, ROW - 1] = True; self.d = d
        self.L = build.build_loom(deck=d); self.day(); mats.set_glow(1.2); self.area("MailGlint", (-.62, .62, 1.05), (X0, YM, .955), 1.6, .08, (.86, .94, 1))

    def at(self, t, f):
        g = smooth(w(1, "one") - .2, w(1, "thread", end=True), t); L = self.L
        up = smooth(w(3, "climbs"), w(3, "order"), t); out = smooth(w(4, "question"), w(4, "which"), t)
        self.pose(loom_phase(t), glow_ends={END: g})
        one = np.zeros(len(L.lift)); one[END] = g * up; L.cloud["Hooks"].set(glow=one); L.cloud["NeckCords"].values(glow=one[L.neck_hook])       # only our own thread, not its two sisters
        m = np.zeros(len(L.end_x)); m[END] = 1; L.cloud["Mails"].set(glow=m * 0); L.cloud["Lingoes"].set(glow=m * .8 * window(w(2, "below") + .3, w(2, "above") + .4, t, .5))
        self.seen(top=t > w(3, "order") - .5, low=t < w(3, "top") or t > w(4, "lift") - 1.1)
        a = 1 - .999 * smooth(w(3, "order") - .5, w(3, "machine") - .3, t)
        self.fade(a, "LoomFrame", "Sley", "Shuttle", "LoomFrameStandFront", "MachineFrameFront", "GriffeFront", "CardBattenFront")
        if hasattr(PO, "dim_except"): PO.dim_except(L, ends=[END], amount=.80 * smooth(w(1, "one"), w(1, "orders"), t) * (1 - .75 * smooth(w(3, "ends"), w(3, "hook", end=True), t)))
        q = 1 - .85 * smooth(w(1, "one") - .2, w(1, "orders"), t) * (1 - .55 * smooth(w(3, "top"), w(3, "ends"), t)); self.dim(.60 + .40 * q, q * (1 - .55 * smooth(w(1, "one"), w(1, "orders"), t)))
        near = w(2, "passes") < t < w(2, "below")
        if near != getattr(self, "near", None): self.near = near; mats.clear_glass(near)
        self.cam(CAM(t), fstop=3.5 if t < w(2, "below") else None, focus=(X0, YM, .955) if t > w(2, "passes") - 1 else None)
        z = float(L.end_lift[END]); zm = D.MAIL_REST + z; hk = lambda v: uvw(100, v + z * 1000, -174.8 - 2.2)
        self.mark("thread", (X0, .06, .995)); self.mark("mail", (X0, YM, zm)); self.mark("weight", (X0, YM, D.LINGO_TOP + z - .12)); self.mark("cord", (X0, YM, 1.09)); self.mark("board", (X0 + .035, .345, D.COMBER_Z + .006)); self.mark("hook", hk(170)); self.mark("crook", hk(348)); self.mark("foot", hk(2))
        self.state["phase"] = loom_phase(t)
        tv = smooth(w(4, "lift") - 1.0, w(4, "lift") - .2, t) * (1 - out); self.state["inset"] = tv
        if tv > .01:
            W, H = self.qv["size"]; self.cam(K((X0, .33, .99), -58, 7, .30, 50), "thread", size=(int(W * .30), int(H * .42)))
