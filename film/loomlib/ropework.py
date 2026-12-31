"""The working ropes of the loom: from the big wheel on top down to the treadle, and the ropes that brake the warp beam.

Each rope is one line from cut end to cut end, laid of three strands: nothing is joined on. Its knots are laid out loosely and
pulled tight by knots.solve(), like those of barknots.py (stored in assets/ropework.npz):
    uv run python -m loomlib.ropework       solves them again (a few seconds) and measures the rope over a whole pick; with the word measure: only that
- tie:  round turn and two half hitches on an iron eye. Millimetres, origin in the middle of the eye, x across its wire, z up the rope;
- stop: overhand knot behind the rim of the wheel; the rope comes through a hole in the rim. Origin on the inner face of the rim, z outwards.
What is taken from sources and what is our choice: docs/MECHANISM.md, 1a and 1d. Pure numpy; the solver needs scipy."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from . import cycle, dims as D, knots as KN

FILE = Path(__file__).parent / "assets" / "ropework.npz"
R = 6.5                                               # mm: radius of the rope
EYE, WIRE, NECK = 20.0, 4.8, 31.0                      # the eye: radius of its middle line, of its iron, height of its middle above the wood
OFF, SIDE = (WIRE + R * 1.02), -6.7                   # the loaded rope runs down past the iron: x and y of its line in the frame of the eye
LAY, STRAND, OUT = 5.6, .545, .455                    # as in drawboy.laid: length of one turn in rope diameters; strand radius and offset in rope radii
RIM_IN = 120.0                                        # inner radius of the rim of the wheel
WRAP = D.PULLEY_R - .003                              # radius of the middle of the rope on the wheel: it lies in a deep groove. So the rope keeps its length to half a millimetre while wheel and treadle each follow cycle.py
ANCHOR = math.radians(36.5)                           # where the rope leaves its groove, foot up: angle from +y. It goes through the rim half way between two spokes
BEND = 14.0                                           # radius of its bend into the hole
EYE_X = D.PULLEY_X - OFF * D.MM                       # so the rope hangs plumb under the wheel, seen from the weaver


def load(): return {k: v.astype(float) for k, v in np.load(FILE).items()}


# ================================================================ the knots
def eye_solid(P):
    """distance to the iron eye with its neck, and to the wood under it."""
    ring = np.hypot(np.hypot(P[:, 1], P[:, 2]) - EYE, P[:, 0]) - WIRE
    neck = np.maximum(np.hypot(P[:, 0], P[:, 1]) - 8.0, P[:, 2] + EYE)
    return np.minimum(np.minimum(ring, neck), P[:, 2] + NECK - 3.0)


def tie():
    r = R; w = r * 2.06; wr = WIRE + r * 1.03
    on = lambda a, y: np.array([wr * math.cos(math.radians(a)), y, math.sqrt(max(0, EYE ** 2 - min(abs(y), 15) ** 2)) + wr * math.sin(math.radians(a))])
    by = lambda al, q, z: np.array([OFF + q * math.cos(math.radians(al + 135)), SIDE + q * math.sin(math.radians(al + 135)), z])
    P = [np.array([OFF, SIDE, z]) for z in (230.0, 180.0, 130.0, 95.0, 65.0, 40.0)]
    P += [on(-a, SIDE + 13.6 * max(0, (a - 60)) / 330) for a in (0, 45, 90, 135, 180, 225, 270, 315, 360, 405, 450, 495, 530)]
    P += [np.array([-wr * .95, 8.5, 34.0]), np.array([-wr * .8, 9.0, 44.0])]
    P += [by(0, w * 1.25, 55), by(-45, w, 58), by(-90, w, 59), by(-135, w, 58), by(-180, w, 56), by(-225, w, 54), by(-270, w, 53), by(-315, w, 52), by(-360, w * 1.10, 50)]
    P += [by(-405, w * 1.62, 53), by(-450, w * 2.02, 64), by(-495, w * 1.62, 75), by(-540, w * 1.06, 79), by(-585, w, 79), by(-630, w, 79), by(-675, w, 78), by(-720, w * 1.05, 76), by(-765, w, 73), by(-810, w, 72), by(-855, w * 1.10, 71), by(-890, w * 1.9, 70), by(-898, w * 3.0, 66), by(-902, w * 4.0, 60)]

    def hold(X):
        Q = X[0]; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; m = s < 196; Q[m, 0] = OFF; Q[m, 1] = SIDE      # it carries the load: straight
    return KN.solve([P], [r], eye_solid, h=2.0, steps=1800, pull=.16, note="rope on eye", hold=hold)[0]


def stop():
    """overhand knot, drawn tight along the line of its load; the short end is left hanging."""
    t = np.linspace(2.12, -2.12, 27); q = np.stack([(t ** 3 - 3 * t) * 13, (t ** 4 - 4 * t ** 2 + 2) * 13, (t ** 5 - 10 * t) * 3.2], 1)      # Shastri's trefoil: a knot in an open line
    P = [np.array([0, 0, z]) for z in (190.0, 160.0, 125.0)] + list(q) + [np.array([0, 0, z]) for z in (-125.0, -160.0, -190.0)]

    def hold(X):
        Q = X[0]; top = np.maximum.accumulate(Q[::-1, 2])[::-1]; n = len(Q); free = np.r_[top[14:], np.full(14, 1e9)]; m = np.cumprod(Q[:, 2] > free + 2).astype(bool); Q[m, :2] = 0      # it carries the load: straight down to the knot
    X = KN.solve([P], [R], None, h=2.0, steps=2600, pull=.2, note="stopper knot", hold=hold)[0]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]; d = np.linalg.norm(X[:, None] - X[None], axis=2); d[np.abs(s[:, None] - s[None]) < 3.2 * R] = 99; m = np.flatnonzero(d.min(1) < 2 * R + .3)
    X = X[(s > s[m[0]] - 70) & (s < s[m[-1]] + 34)]                                     # the knot, 70 mm of the loaded end, 34 mm of the short one
    k = np.clip((np.arange(len(X)) - (len(X) - 16)) / 15, 0, 1); X[:, 0] += 7 * k ** 2; return X      # which is not drawn straight by anything


def seat(X, turn=math.pi):
    """turns the short end of the stopper towards the angle `turn` (from x) and moves the knot up until it touches the inner face of the rim."""
    g = turn - math.atan2(X[-1, 1], X[-1, 0]); X = X @ np.array([[math.cos(g), math.sin(g), 0], [-math.sin(g), math.cos(g), 0], [0, 0, 1]])
    free = np.hypot(X[:, 0], X[:, 1]) > R * 1.2; k = int(np.argmax(free)); near = np.arange(len(X)) > k
    y0 = lambda z: RIM_IN - np.hypot(X[near, 1], RIM_IN + z)      # clearance from the rim's inner cylinder once the origin is on it
    lo, hi = -X[near, 2].max() - 60, -X[near, 2].max() + 20
    for _ in range(60):
        m = (lo + hi) / 2; ok = (y0(X[near, 2] + m) - R).min() > .05; lo, hi = (m, hi) if ok else (lo, m)
    X = X + (0, 0, lo); return X


# ================================================================ three strands round a line
def even(P, step):
    """points at even distances along the line P, its small corners rounded."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = max(2, int(round(s[-1] / step)) + 1); u = np.linspace(0, s[-1], n); Q = np.stack([np.interp(u, s, P[:, i]) for i in range(3)], 1)
    for _ in range(2): Q[1:-1] = (Q[:-2] + 2 * Q[1:-1] + Q[2:]) / 4
    return Q


def frames(P, a0, back=False):
    """axes a, b across the line at every point, carried along without turning; a0: a at the first point (back: at the last)."""
    t = np.gradient(P, axis=0); t[0], t[-1] = P[1] - P[0], P[-1] - P[-2]; t /= np.linalg.norm(t, axis=1)[:, None]; a = np.empty_like(P); o = range(len(P)); o = list(o)[::-1] if back else o; c = np.asarray(a0, float)
    for i in o: c = c - t[i] * (c @ t[i]); c = c / np.linalg.norm(c); a[i] = c
    return a, np.cross(t, a)


def lay(P, a, b, u, r=R * D.MM):
    """[3, n, 3]: the strands of a rope of radius r round P; u: metres of rope from a fixed point of it. Right-handed."""
    w = 2 * math.pi * u / (LAY * 2 * r); return np.stack([P + OUT * r * (np.cos(w + j * 2 * math.pi / 3)[:, None] * a + np.sin(w + j * 2 * math.pi / 3)[:, None] * b) for j in range(3)])


def cut(P, u, first, last):
    """two points more at a cut end: the strands end in a flat face, not in a point. -> points, u, radii (parts of the strand's radius)."""
    k = np.ones(len(P))
    for on, i, j in ((first, 0, 1), (last, -1, -2)):
        if on:
            d = P[i] - P[j]; d /= np.linalg.norm(d); s = np.sign(u[i] - u[j]); add = np.array([P[i] + d * .0005, P[i] + d * .0006]); du = u[i] + s * np.array([.0005, .0006]); kk = np.array([.80, .03])
            P, u, k = (np.vstack([add[::-1], P]), np.r_[du[::-1], u], np.r_[kk[::-1], k]) if i == 0 else (np.vstack([P, add]), np.r_[u, du], np.r_[k, kk])
    return P, u, k


def whipping(P, a, b, n, r=R * D.MM, at=.0045, long=.011, turns=10, thread=.00055):
    """thread wound tightly round the rope near its FIRST point: n points."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; q = np.linspace(0, 1, n); x = at + long * q; f = lambda A: np.stack([np.interp(x, s, A[:, i]) for i in range(3)], 1); w = (2 * math.pi * turns * q)[:, None]
    return f(P) + (r + thread * .7) * (np.cos(w) * f(a) + np.sin(w) * f(b))


# ================================================================ the rope of the treadle
class TreadleRope:
    """one rope from its cut end at the treadle to its cut end behind the wheel. at(wheel angle, treadle angle) -> lines and radii
    for threads.Tubes: three strands and the two whippings. Every point is a fixed place of the rope: it moves with the rope,
    so the twist does not wander. The knot keeps its shape; it turns in the eye with the pull (the iron is round, so it touches it
    in the same way at every angle)."""
    JOIN = .125                                       # above the middle of the eye: from here to the wheel the rope is straight

    def __init__(self, step=.0031):
        K = load(); mm = D.MM; T = K["tie"][::-1] * mm; T = T[: len(T) - int(np.argmax(T[::-1, 2] < self.JOIN)) + 1]; T = T[11:]      # from the cut end up; 22 mm of the end cut off
        T = np.vstack([T[:-2], [OFF * mm, SIDE * mm, self.JOIN]]); T = even(T, .0022)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(T, axis=0), axis=1))]; u = s - s[-1]; T, u, k0 = cut(T, u, True, False); a, b = frames(T, (1, 0, 0), True)
        self.tie, self.tie_line, self.tie_ab = lay(T, a, b, u), T, (a, b)      # in the frame of the eye
        # behind the rim, in the frame of the wheel (ANCHOR at +y): bend into the hole, hole, stopper
        r, q = WRAP, BEND * mm; c = np.array([r - q, 0]); f = lambda be: c + q * np.array([math.cos(be), -math.sin(be)]); d = lambda be: np.array([-math.sin(be), -math.cos(be)])
        lo, hi = math.pi / 2, math.pi / 2 + .5
        for _ in range(50): m = (lo + hi) / 2; p, v = f(m), d(m); lo, hi = (m, hi) if p[0] * v[1] - p[1] * v[0] < 0 else (lo, m)
        p = f(lo); n = p / np.linalg.norm(p); N = np.array([0, *n]); M = np.stack([[1.0, 0, 0], np.cross(N, (1.0, 0, 0)), N], 1); S = seat(K["stop"][:-6]) * mm; top = np.linalg.norm(p) - RIM_IN * mm; S = S[S[:, 2] < top - .001]
        self.hole = n; W = np.vstack([[(0, *f(be)) for be in np.linspace(0, lo, 14)], S @ M.T + N * RIM_IN * mm]); W = even(W, .0022); a, b = frames(W, (1, 0, 0)); sw = np.r_[0, np.cumsum(np.linalg.norm(np.diff(W, axis=0), axis=1))]
        # length of the rope between the two, foot up
        F, th = self.free(D.treadle_angle(0))[1:]; self.U = F + r * (th + math.pi - ANCHOR) ; W, u, k2 = cut(W, sw + self.U, False, True); a, b = frames(W, (1, 0, 0)); self.end, self.end_line, self.end_ab = lay(W, a, b, u), W, (a, b)
        m = int(round(self.U / step)); self.u = np.linspace(0, self.U, m + 1)[1:-1]; w = 2 * math.pi * self.u / (LAY * 2 * R * mm); self.cs = [(OUT * R * mm * np.cos(w + j * 2 * math.pi / 3), OUT * R * mm * np.sin(w + j * 2 * math.pi / 3)) for j in range(3)]
        self.n = len(T) + len(self.u) + len(W); g = STRAND * R * mm; self.r = np.vstack([np.tile(np.r_[k0, np.ones(len(self.u)), k2] * g, (3, 1)), np.full((2, self.n), .00055)])
        self.whip0 = whipping(T, *self.tie_ab, self.n); self.whip1 = whipping(W[::-1], a[::-1], b[::-1], self.n)

    @staticmethod
    def eye(ta):
        """middle of the iron eye in the world, treadle turned by ta."""
        y, z = -D.TREADLE_L + .035, .021 + NECK * D.MM; c, s = math.cos(ta), math.sin(ta); return np.array([EYE_X, D.TREADLE_PIVOT[1] + y * c - z * s, D.TREADLE_PIVOT[2] + y * s + z * c])

    def free(self, ta):
        """eye, length of the straight part, its lean (rotation about +x)."""
        C = self.eye(ta); v = np.array([D.SHAFT_Y, D.SHAFT_Z]) - C[1:]; e = SIDE * D.MM + WRAP; th = math.atan2(v[1], v[0]) - math.acos(e / math.hypot(*v)); return C, -v[0] * math.sin(th) + v[1] * math.cos(th) - self.JOIN, th

    def at(self, a, ta):
        C, F, th = self.free(ta); c, s = math.cos(th), math.sin(th); Rx = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]); O = np.array([0, D.SHAFT_Y, D.SHAFT_Z]); low = lambda P: P @ Rx.T + C
        on = WRAP * (th + math.pi - ANCHOR - a); Fm = self.U - on; self.slack = F - Fm; J = low(np.array([OFF * D.MM, SIDE * D.MM, self.JOIN])); u = self.u; st = u < Fm      # Fm: rope that is not on the wheel; differs from F by less than half a millimetre
        P = np.empty((len(u), 3)); B = np.empty_like(P); P[:, 0] = J[0]; B[:, 0] = 0; v = Rx[:, 2]; P[st] = J + v * (u[st] * F / Fm)[:, None]; B[st] = np.cross(v, (1.0, 0, 0))
        k = th + math.pi - (u[~st] - Fm) / WRAP; P[~st, 1] = O[1] + WRAP * np.cos(k); P[~st, 2] = O[2] + WRAP * np.sin(k); B[~st, 1] = -np.cos(k); B[~st, 2] = -np.sin(k)      # t x (1, 0, 0), t = (0, sin k, -cos k)
        q = ANCHOR + a; c, s = math.cos(q), math.sin(q); Rw = np.array([[1, 0, 0], [0, c, -s], [0, s, c]]); O[0] = D.PULLEY_X; high = lambda P: P @ Rw.T + O; self.line = np.vstack([low(self.tie_line), P, high(self.end_line)]); X = np.array([1.0, 0, 0])
        S = [np.vstack([low(self.tie[j]), P + self.cs[j][0][:, None] * X + self.cs[j][1][:, None] * B, high(self.end[j])]) for j in range(3)]
        return np.array(S + [low(self.whip0), high(self.whip1)]), self.r


# ================================================================ the brake of the warp beam
BR = 5.5                                              # mm: radius of its ropes
BSCALE = BR / R
BTURNS = 2.5


def brake(s, y, z, rb, x, stone, iron):
    """rope on one end of the warp beam (s: side; rb: radius of the wood). It goes up from the stone at the back, 2.5 times round, and down in
    front to a small iron. stone, iron: heights of the middles of their eyes. -> strands and whippings [5, n, 3], radii, places of the two eyes."""
    mm = D.MM; r = rb + BR * mm * 1.01; T = load()["tie"] * BSCALE * mm; T = T[:-9]; T = T[T[:, 2] < .100]; lift = T[0, 2]; d = np.array([OFF, SIDE, 0]) * BSCALE * mm; px = 2.12 * BR * mm; out = []
    X = lambda q: x + s * px * q / (2 * math.pi)
    def low(at, h, sg):                               # knot with its loaded line through `at` (x, y); sg: mirrored, so that the ends are not all alike
        g = np.array([sg, 1, 1]); e = np.array([*at, h]) - d * g; return T * g + e, e
    K0, e0 = low((X(0), y + r), stone, -s); K1, e1 = low((X(2 * math.pi * BTURNS), y - r), iron, s)
    q = np.linspace(0, 2 * math.pi * BTURNS, 420); H = np.stack([X(q), y + r * np.cos(q), z + r * np.sin(q)], 1)
    up = lambda p, q_: p + (q_ - p) * np.linspace(0, 1, 40)[1:-1, None]; P = np.vstack([K0[::-1], up(K0[0], H[0]), H, up(H[-1], K1[0]), K1]); P = even(P, .0022)
    u = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; P, u, k = cut(P, u, True, True); a, b = frames(P, np.array([0, 1.0, .3])); S = lay(P, a, b, u, BR * mm); n = len(P); w = dict(n=n, r=BR * mm)
    return np.array([*S, whipping(P, a, b, **w), whipping(P[::-1], a[::-1], b[::-1], **w)]), np.vstack([np.tile(k * STRAND * BR * mm, (3, 1)), np.full((2, n), .0005)]), (e0, e1), P


# ================================================================ measuring
def gaps(P, r):
    """smallest distance between two places of the rope that do not follow each other, surface to surface."""
    from scipy.spatial import cKDTree
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; pr = cKDTree(P).query_pairs(2.6 * r, output_type="ndarray"); q = pr[np.abs(s[pr[:, 0]] - s[pr[:, 1]]) > 3.15 * r]
    return (np.linalg.norm(P[q[:, 0]] - P[q[:, 1]], axis=1).min() if len(q) else 2.6 * r) - 2 * r


def measure(n=200, say=print):
    """the rope of the treadle over a whole pick: does it keep length and thickness, does it stay out of iron, wood and floor?"""
    W = TreadleRope(); low = {}; L = []; big = 0; keep = None

    def need(k, v): low[k] = min(low.get(k, 1e9), float(v))
    for i in range(n + 1):
        f = cycle.frame(i / n); a, ta = math.radians(f["topShaftDeg"]), D.treadle_angle(f["treadle"]); S, r = W.at(a, ta); P = W.line; big = max(big, abs(W.slack)); L.append([np.linalg.norm(np.diff(x, axis=0), axis=1).sum() for x in S[:3]])
        k = P[:, 2] < 1.0; c, s = math.cos(-ta), math.sin(-ta); q = P[k] - (0, *D.TREADLE_PIVOT[1:]); q = np.stack([q[:, 0], q[:, 1] * c - q[:, 2] * s, q[:, 1] * s + q[:, 2] * c], 1)      # in the frame of the treadle
        e = (q - (EYE_X, -D.TREADLE_L + .035, .021 + NECK * D.MM)) * 1000; ring = np.hypot(np.hypot(e[:, 1], e[:, 2]) - EYE, e[:, 0]) - WIRE; need("rope to iron eye", ring.min() - R); need("rope to the wood of the treadle", (e[:, 2] + NECK).min() - R)
        need("rope to itself", gaps(P, R * D.MM) * 1000 if i % 10 == 0 else 1e9); need("rope to the floor", P[:, 2].min() * 1000 - R)
        q = (P[~k] - (D.PULLEY_X, D.SHAFT_Y, D.SHAFT_Z)) * 1000; rad = np.hypot(q[:, 1], q[:, 2]); e = W.end_line * 1000; out = np.hypot(e[:, 0], e[:, 1] * W.hole[1] - e[:, 2] * W.hole[0]) > 1.2 * R; first = len(e) - int(np.argmax(out & (np.hypot(e[:, 1], e[:, 2]) < RIM_IN))); m = np.arange(len(q)) >= len(q) - first      # the stopper: all that is past the hole
        need("stopper to the rim", (RIM_IN - rad[m]).min() - R)
        an = np.arctan2(q[:, 2], q[:, 1]) - a; sp = np.min([np.abs(rad * np.sin(an - j * math.pi / 3)) + 1e3 * (np.cos(an - j * math.pi / 3) < 0) for j in range(6)], 0); need("stopper to the spokes", np.hypot(np.maximum(sp[m] - 11, 0), np.maximum(np.abs(q[m, 0]) - 9, 0)).min() - R); need("stopper to the hub", rad.min() - 30 - R)
        d = np.linalg.norm(S[:3] - P[None], axis=2)[:, 4:-4] * 1000; need("strands: distance from the middle of the rope, least", d.min()); need("strands: the same, greatest (minus)", -d.max())
    L = np.array(L) * 1000; say(f"rope: {W.n} points, {L.mean():.0f} mm of each strand, changes by {np.ptp(L, axis=0).max():.2f} mm over the pick; wheel and treadle differ by at most {big * 1000:.2f} mm")
    for k, v in low.items(): say(f"  {k:55s} {v:8.2f} mm")
    for s in (-1, 1):
        y, z, rb = D.WARP_BEAM; S, r, e, P = brake(s, y, z, rb - .012, s * .440, .5172, .5192); say(f"  brake rope, side {s:+d}: to itself {gaps(P, BR * D.MM) * 1000:.2f} mm, eyes at {np.round(e, 4).tolist()}")
    return low


if __name__ == "__main__":
    import sys
    if "measure" not in sys.argv:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(2) as ex: a, b = ex.submit(tie), ex.submit(stop); a, b = a.result(), b.result()
        np.savez_compressed(FILE, tie=a.astype(np.float32), stop=b.astype(np.float32)); print(len(a), len(b), "saved")
    measure()
