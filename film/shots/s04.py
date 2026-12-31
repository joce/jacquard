"""One thread: to its glass eye, down to the weight, up the cord, through the board, to its hook.
The camera turns from the side view of the thread to the front view of the machine without a cut."""
from .base import *
c = Clock("s04"); w = c.w
ROW = 3; END = ROW - 1                              # warp end 3 from the left hangs on hook 3: column 1, row 3
X0 = -.36 + (END + .5) * .0006
YM = .35 + (END % 8 - 3.5) * .009                  # its mail stands in this row
ZM = .9575                                         # middle of the mail with its knot, thread down
P = Flow((0, 0), (w(4, "lift") - .1, 0), (w(4, "hook") + .6, .20), (w(4, "thread", end=True), .38), (w(4, "comes"), .47), (w(4, "question"), .60), (w(4, "which") + .2, 1.0), (c.dur, 1.03))


def loom_phase(t):
    return 7 + P(t)


K = Cam.key
CUTT = w(3, "machine") - .10
CAM = Flow(
    (0, K((X0, .10, 1.0), -60, 16, .58, 50)), (w(1, "thread"), K((X0, .13, .99), -58, 14, .46, 50)), (w(2, "passes"), K((X0, .33, .96), -54, 8, .20, 55)), (w(2, "eye"), K((X0, YM, ZM), -29, 13, .052, 65)), (w(2, "mail", end=True) + .2, K((X0, YM, ZM), -25, 12, .046, 65)),
    (w(2, "hangs"), K((X0, .35, .74), -54, 3, .46, 50)), (w(2, "down", end=True) - .2, K((X0, .35, .66), -55, 3, .52, 50)), (w(2, "cord"), K((X0, .35, 1.03), -52, 6, .32, 50)), (w(2, "up", end=True), K((X0, .35, 1.08), -50, 6, .34, 50)),
    (w(3, "drilled"), K((X0 + .005, .345, 1.19), -46, 12, .26, 50)), (w(3, "board", end=True) + .2, K((X0 + .01, .34, 1.20), -45, 12, .26, 50)), (w(3, "order", end=True), K((X0 + .035, .338, 1.42), -20, 7, .42, 38)), (CUTT, K((X0 + .095, .325, 1.72), -5, 0, .44, 35)), ends=(0, None))
# cut on the climb: from inside the loom, already turned to the front, to the machine above
CAM2 = Flow((CUTT, K((-.13, .27, 2.24), -5, 3, .66, 45)),
    (w(3, "hook") - .3, K(uvw(100, 150, -175), 0, 3, .46, 60)), (w(4, "lift"), K(uvw(104, 170, -175), 0, 3, .46, 60)), (w(4, "thread", end=True) + .3, K(uvw(104, 190, -175), 0, 3, .50, 60)), (w(4, "which"), K(uvw(140, 215, -120), 14, 10, .62, 60)), (c.dur, K(uvw(140, 220, -100), 18, 12, .64, 60)))


class SHOT(Shot):
    def build(self):
        d = deck("flowers-and-leaves"); d.holes = d.holes.copy(); d.holes[7, 0, ROW - 1] = True; self.d = d
        self.L = build.build_loom(deck=d); self.day(sun=16); self.ex = self.sc.view_settings.exposure; mats.set_glow(1.2); self.alone(); self.area("MailGlint", (-.62, .62, 1.05), (X0, YM, .955), 1.6, .08 if self.sc.render.engine != "CYCLES" else .30, (.86, .94, 1))      # in true light a larger window-like glint: a tiny one breaks up into sparks

    def alone(self):
        """Beside our thread only its own row is shown, one in eight: every glass eye in sight has its own thread and no other crosses it.
        Further back, where nothing can be told apart any more, the other rows come in one after the other."""
        L = self.L; e = np.arange(len(L.end_x)); L.bare = (e % 8 != END) & (e < 84 + 10 * (e * 5 % 8)); L.near_mails(range(END, 76, 8)); L.mail_yaw[END] = 0
        S = L.edge; S.bare = S.end_no < 0      # the edge threads on this side are left out: they would stand before our mail and cross our thread
        if self.sc.render.engine == "CYCLES": self.sc.cycles.max_bounces = 12; self.sc.cycles.transmission_bounces = 12      # light goes through several mails one behind the other

    def on_view(self, v):
        inset = v == "thread"; self.sc.view_settings.exposure = self.ex - (.7 if inset else 0)
        PO.dim_except(self.L, ends=[END], amount=.95 if inset else self.dark)      # in the inset hardly anything is lit but our thread
        for n in ("LoomFrame", "LoomFrameStand", "ComberBoard"): self.L.ob[n].hide_render = inset

    def at(self, t, f):
        if self.sc.render.engine == "CYCLES": self.sc.cycles.samples = self.qv["samples"] * (3 if 4.0 < t < 10.5 else 1)      # blurred glints in the glass eyes
        g = smooth(w(1, "one") - .2, w(1, "thread", end=True), t); L = self.L
        up = smooth(w(3, "climbs"), w(3, "order"), t); out = smooth(w(4, "question"), w(4, "which"), t)
        self.pose(loom_phase(t), glow_ends={END: g})
        one = np.zeros(len(L.lift)); one[END] = g * up; L.cloud["Hooks"].set(glow=one); PO.by_neck(L, glow=one)       # only our own thread, not its two sisters
        m = np.zeros(len(L.end_x)); m[END] = 1; L.cloud["Mails"].set(glow=m * 0); L.cloud["Lingoes"].set(glow=m * .8 * window(w(2, "below") + .3, w(2, "above") + .4, t, .5))
        self.seen(top=t >= CUTT, low=t < CUTT or t > w(4, "lift") - 1.1)
        for n in ("LoomFrameStandFront", "MachineFrameFront", "GriffeFront", "CardBattenFront", "Sley", "Shuttle"): L.ob[n].hide_render = t >= CUTT
        self.dark = .80 * smooth(w(1, "one"), w(1, "orders"), t) * (1 - .75 * smooth(w(3, "ends"), w(3, "hook", end=True), t)); PO.dim_except(L, ends=[END], amount=self.dark)
        q = 1 - .85 * smooth(w(1, "one") - .2, w(1, "orders"), t) * (1 - .55 * smooth(w(3, "top"), w(3, "ends"), t)); self.dim(.60 + .40 * q, q * (1 - .55 * smooth(w(1, "one"), w(1, "orders"), t)))
        # the focus pulls to the glass eye and then opens up over a second and a half: never from one picture to the next
        stop = 3.5 * (9 / 3.5) ** smooth(w(2, "passes") - 1.0, w(2, "through"), t); stop *= (64 / stop) ** smooth(w(2, "below") - .1, w(2, "below") + 1.4, t);      # at the eye a little more in focus: glass, thread and knot
        loc, own = Cam.solve(CAM(t)); far = mix(own, math.dist(loc, (X0, YM, .955)), smooth(w(2, "passes") - 1.6, w(2, "passes") - .4, t))
        near = t < CUTT                                  # changes at the cut only: a switch on the way is seen as a jump
        if near != getattr(self, "near", None): self.near = near; mats.clear_glass(near)
        self.cam(CAM(t) if t < CUTT else CAM2(t), fstop=stop if stop < 60 else None, focus=far)
        z = float(L.end_lift[END]); zm = D.MAIL_REST + z; hk = lambda v: uvw(100, v + float(L.lift[L.end_hook[END]]), -174.8 - 2.2)
        self.mark("thread", (X0, .06, .995)); self.mark("fell", (X0, 0, D.CLOTH_Z)); self.mark("lease", (X0, D.LEASE[0][0], D.LEASE[0][1] - D.LEASE[0][2])); self.mark("cord1", (X0, YM, D.COMBER_Z)); self.mark("mail", (X0, YM, zm)); self.mark("weight", (X0, YM, D.LINGO_TOP + z - .12)); self.mark("cord", (X0, YM, 1.09)); self.mark("board", (X0 + .035, .345, D.COMBER_Z + .006)); self.mark("hook", hk(170)); self.mark("crook", hk(348)); self.mark("foot", hk(2))
        self.state["phase"] = loom_phase(t)
        tv = smooth(w(4, "lift") - 1.0, w(4, "lift") - .2, t) * (1 - out); self.state["inset"] = tv
        if tv > .01:
            W, H = self.qv["size"]; self.cam(K((X0, .30, .985), -80, 4, .235, 50), "thread", size=(int(W * .30), int(H * .42)))
