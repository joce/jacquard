"""The joints of the harness: how the glass mail hangs in its twine, how that twine is tied to the harness cord, how the harness
cords are tied to the tail cord, and how the tail cord is looped on the hook. See docs/MECHANISM.md, 1d.

The centre lines are not drawn by hand: each knot is laid out loosely with the right crossings and then pulled tight by
solve() (curves shorten, keep their thickness, stay out of glass, wire and lead). The result is stored in assets/knots.npz.
    uv run python -m loomlib.knots          solves all of them again (about two minutes)
Millimetres, x across, y towards the back of the loom, z up. Pure numpy; the solver needs scipy."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np

FILE = Path(__file__).parent / "assets" / "knots.npz"
TWINE, CORD, HARNESS = .34, .60, .42                  # radii: twine of the mail (sleeper, hanger), tail cord on the hook, harness cord

# -- the glass mail: a plate with an even round edge ----------------------------------------------------------------
MAIL_HALF, MAIL_ROUND = .75, .45                      # half its thickness; radius of all its polished edges
SMALL_Z, SMALL = 9.8, (.70, 1.10)                     # the two small holes: distance from the middle, half axes
EYE = (.85, 2.10)


def mail_loops(n=96):
    """outline and the three holes as closed polygons (x, z); the first runs anticlockwise round the glass, the holes too."""
    a = np.arange(n) / n * 2 * math.pi; b = np.arange(n // 2) / (n // 2) * 2 * math.pi
    f = lambda q, p: np.sign(q) * np.abs(q) ** p
    out = np.stack([2.3 * f(np.cos(a), .75), 13.5 * f(np.sin(a), .90)], 1)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([out, out[:1]]), axis=0), axis=1))]      # even spacing, a little closer at the tips
    out = np.stack([np.interp(np.linspace(0, s[-1], n, False), s, np.r_[out[:, i], out[0, i]]) for i in (0, 1)], 1)
    hole = lambda z, h: np.stack([h[0] * np.cos(b), z + h[1] * np.sin(b)], 1)
    return [out, hole(0, EYE), hole(SMALL_Z, SMALL), hole(-SMALL_Z, SMALL)]


# -- hook ---------------------------------------------------------------------------------------------------------
BEND_R, BEND_Z = 5.0, 6.1                             # the lower bend of the hook: its centre line, middle of the arc at (0, 0, BEND_Z)


def load():
    return dict(np.load(FILE))


# ================================================================ solver
def _resample(P, n):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, P[:, i]) for i in range(3)], 1)


def _spline(P, n):
    from scipy.interpolate import CubicSpline, PchipInterpolator
    P = np.asarray(P, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** .5)]
    return _resample(CubicSpline(s, P)(np.linspace(0, s[-1], 4000)), n)


def solve(curves, radii, solid=None, h=.16, steps=6000, pull=.35, note="", hold=None):
    """curves: lists of points; both ends of each stay where they are. solid(points) -> distance to glass, wire or lead.
    hold(X): puts loaded lengths on their straight lines, every step: a cord that carries a weight is straight between its supports."""
    from scipy.spatial import cKDTree
    X = [np.array(c, float) if len(c) > 60 else _spline(c, max(12, int(np.linalg.norm(np.diff(_spline(c, 2000), axis=0), axis=1).sum() / h))) for c in curves]
    for it in range(steps):
        k = pull * (1 if it < steps * .7 else max(.04, 1 - (it - steps * .7) / (steps * .3)))
        for x in X:
            m = (x[2:] + x[:-2]) / 2 - x[1:-1]
            x[1:-1] += k * m
        for _ in range(3):
            P = np.vstack(X); R = np.concatenate([np.full(len(x), r) for x, r in zip(X, radii)])
            C = np.concatenate([np.full(len(x), i) for i, x in enumerate(X)]); J = np.concatenate([np.arange(len(x)) for x in X])
            H = np.concatenate([np.full(len(x), np.linalg.norm(x[1] - x[0])) for x in X])
            pr = cKDTree(P).query_pairs(2 * max(radii), output_type="ndarray"); i, j = pr[:, 0], pr[:, 1]
            keep = (C[i] != C[j]) | (np.abs(J[i] - J[j]) * H[i] > 3.0 * R[i]); i, j = i[keep], j[keep]
            d = P[i] - P[j]; L = np.linalg.norm(d, axis=1); o = R[i] + R[j] - L; q = o > 0; i, j, d, L, o = i[q], j[q], d[q], L[q], o[q]
            D = np.zeros_like(P); W = np.zeros(len(P)); u = d / np.maximum(L, 1e-9)[:, None] * (o / 2)[:, None]
            np.add.at(D, i, u); np.add.at(D, j, -u); np.add.at(W, i, 1); np.add.at(W, j, 1)
            P = P + D / np.maximum(W, 1)[:, None] * 1.3
            if solid is not None:
                s = solid(P); q = np.flatnonzero(s < R)
                if len(q):
                    e = 1e-3; g = np.stack([solid(P[q] + e * a) - solid(P[q] - e * a) for a in np.eye(3)], 1) / (2 * e); g /= np.maximum(np.linalg.norm(g, axis=1), 1e-6)[:, None]
                    P[q] += g * (R[q] - s[q])[:, None]
            a = 0
            for x in X: x[1:-1] = P[a + 1:a + len(x) - 1]; a += len(x)
            if hold: hold(X)
        if it % 10 == 9:
            X = [_resample(x, max(12, int(np.linalg.norm(np.diff(x, axis=0), axis=1).sum() / h))) for x in X]
    if hold: hold(X)
    print(f"{note:14s} " + report(X, radii, solid)); return X


def report(X, radii, solid=None):
    """smallest gaps, mm: between two strands (surface to surface) and between a strand and the solid."""
    from scipy.spatial import cKDTree
    gap = 9.0
    for a in range(len(X)):
        for b in range(a, len(X)):
            d = np.linalg.norm(X[a][:, None] - X[b][None], axis=2)
            if a == b:
                hh = np.linalg.norm(X[a][1] - X[a][0]); d[np.abs(np.subtract.outer(np.arange(len(X[a])), np.arange(len(X[a])))) * hh <= 3.2 * radii[a]] = 9
            gap = min(gap, d.min() - radii[a] - radii[b])
    s = min((solid(x) - r).min() for x, r in zip(X, radii)) if solid else float("nan")
    return f"strand to strand {gap:+.3f}  strand to solid {s:+.3f}  lengths " + " ".join(f"{np.linalg.norm(np.diff(x, axis=0), axis=1).sum():.1f}" for x in X)


def in_line(X, radii, solid, hold, h=.16):
    """The clipped ends of the solution pull as hard as the load and draw the knot aside; real ones pull on nothing. Moves the knot back on to
    the line of its load and lets it settle there."""
    for _ in range(2): hold(X, True); X = solve(X, radii, solid, h, steps=160, pull=.06, note="  in line", hold=hold)
    return X


def taut(line, first=None, second=None, below=7.2, above=1.6):
    """keeps the loaded legs of a weaver's knot on their straight lines; the clipped ends and the knot itself stay free.
    line(z, side) -> x, y of the leg; A = X[0], B = X[1]. first: the leg of A before its bend, second: the one after it (None: a clipped end)."""
    def hold(X, shift=False):
        A, B = X; r = TWINE * SCALE[0]; z = A[:, 2] * SCALE[1]; i0 = int(np.argmin(z)) if first == "hole" else 0; top = i0 + int(np.argmax(z[i0:])); zt = z[top]; i = np.arange(len(A))
        if first == "hole":
            q = (i < i0) & (z > SCALE[2]); A[q, :2] = np.stack(line(z[q], +1), 1); free = i > top
            q = (i > i0) & (i < top) & (z > SCALE[2]) & (z < zt - below * r); A[q, :2] = np.stack(line(z[q], -1), 1)
        else:
            q = (i < top) & (z < zt - below * r); A[q, :2] = np.stack(line(z[q], -1), 1); free = np.zeros(len(A), bool)
            q = (i > top) & (z < zt - below * r); A[q, :2] = np.stack(line(z[q], +1), 1)
        zb = B[:, 2] * SCALE[1]; k = int(np.argmax(zb < zt + above * r))
        if shift:                                     # the whole knot with its clipped ends, back on to the line of its load
            b = np.arange(k, len(B) - int(5 * r / np.linalg.norm(B[1] - B[0]))); a = np.abs(i - top) * np.linalg.norm(A[1] - A[0]) < 5 * r; c = np.vstack([A[a], B[b]]); off = (c[:, :2].max(0) + c[:, :2].min(0)) / 2 - np.stack(line(np.array(c[:, 2].mean() * SCALE[1]), -1 if first == "hole" else 0))
            m = free | (z > zt - below * r) & (i > i0) & ~((i < i0) if first == "hole" else np.zeros(len(A), bool)); A[m, :2] -= off; B[k:, :2] -= off
        B[:k, :2] = np.stack(line(zb[:k], -1 if first == "hole" else 0), 1)
    return hold


SCALE = [1.0, 1.0, 0.0]                               # of the knot being solved: size, up or down, height above which a leg is free of glass or lead


def mail_solid():
    """distance to the glass of the mail."""
    from scipy.interpolate import RegularGridInterpolator
    from scipy.spatial import cKDTree
    L = mail_loops(384); den = np.vstack([_resample(np.column_stack([np.vstack([p, p[:1]]), np.zeros(len(p) + 1)]), 3000)[:, :2] for p in L]); tr = cKDTree(den)
    gx, gz = np.arange(-6, 6.01, .04), np.arange(-20, 20.01, .04); G = np.stack(np.meshgrid(gx, gz, indexing="ij"), -1).reshape(-1, 2); d = tr.query(G)[0]
    def inside(p, q):
        x, y = p[:, 0], p[:, 1]; r = np.zeros(len(p), bool); a = q; b = np.roll(q, -1, 0)
        for (x0, y0), (x1, y1) in zip(a, b):
            c = (y0 > y) != (y1 > y)
            if y1 != y0: r ^= c & (x < (x1 - x0) * (y - y0) / (y1 - y0) + x0)
        return r
    ins = inside(G, L[0]) & ~inside(G, L[1]) & ~inside(G, L[2]) & ~inside(G, L[3])
    f = RegularGridInterpolator((gx, gz), np.where(ins, -d, d).reshape(len(gx), len(gz)), bounds_error=False, fill_value=5.0); r, h = MAIL_ROUND, MAIL_HALF
    def sd(P):
        a = f(P[:, [0, 2]]) + r; b = np.abs(P[:, 1]) - (h - r)
        return np.minimum(np.maximum(a, b), 0) + np.hypot(np.maximum(a, 0), np.maximum(b, 0)) - r
    return sd


RING, RING_WIRE = 1.25, .38                           # the eye of the lead weight: a ring in the plane y = 0, its middle at z = RING + .1


def ring_solid(P):
    q = np.hypot(np.hypot(P[:, 0], P[:, 2] - RING - .1) - RING, P[:, 1]) - RING_WIRE
    return np.minimum(q, np.maximum(P[:, 2] + .1, np.hypot(P[:, 0], P[:, 1]) - 1.5))      # the lead below it


def hook_solid(rw):
    def sd(P):
        x, y, z = P[:, 0], P[:, 1], P[:, 2] - BEND_Z
        arc = np.where(z < 0, np.hypot(np.hypot(x, z) - BEND_R, y), np.hypot(np.abs(x) - BEND_R, y))
        return arc - rw
    return sd


def weavers_knot(c, u, low, high, tail_a, tail_b, a2=None, back=.55):
    """loose weaver's knot (sheet bend) round the point c; u: size. A comes from below, turns over in a bend; B comes from above through
    the bend, round behind both legs of A and under itself. low: points of A before the knot; high: points of B before it.
    tail_a, tail_b: the clipped ends (a2: instead of an end the other leg of A goes on down through these points)."""
    q = lambda *p: tuple(np.asarray(c) + u * np.asarray(p, float))
    A = [*low, q(-1, 0, -1.6), q(-1, 0, .3), q(-.75, 0, 1.3), q(0, 0, 1.8), q(.75, 0, 1.3), q(1, 0, .3), q(1, 0, -1.3), *(a2 or [tail_a])]
    B = [*high, q(0, 1.0, 2.6), q(0, .9, 1.7), q(0, -.6, 1.15), q(.1, -1.9, .75), q(1.1, -1.5, -.15), q(2.0, -.5, -.45), q(1.9, .8, -.55), q(0, 1.2, -.6), q(-1.9, .8, -.45), q(-2.0, -.4, -.05), q(-1.1, -1.05, .45), q(0, -.95, .65), q(1.1, -1.1, .75), tail_b]
    return A, B


def lark(rw, rc):
    """lark's head of a cord (radius rc) on the bend of a hook (wire radius rw), its crossing on the side of the weaver (-y).
    Both strands hang straight down from the front of the wire: the hole in the board is under them, not under the wire."""
    r1, r3 = rw + rc * 1.12, rw + rc * 3.3; a0 = math.degrees(math.asin(rc * 1.05 / BEND_R)); inner = math.degrees(math.asin(min(.9, rc * 1.12 / (BEND_R - r1)))); out = math.degrees(math.asin(min(.95, rc * 3.3 / BEND_R)))
    def at(al, ph, r):
        al, ph = math.radians(al), math.radians(ph); d = BEND_R + r * math.cos(ph)
        return np.array([d * math.sin(al), r * math.sin(ph), BEND_Z - d * math.cos(al)])
    x, y = -rc * 1.05, -(rw + rc)
    half = [np.array([x, y, -45.0]), np.array([x, y, -20.0]), np.array([x, y, -4.0]), np.array([x, y, 0.0]), at(-a0, -95, r1), at(-(a0 + inner) / 2, -135, r1), at(-inner, -180, r1), at(-inner, -225, r1), at(-(inner * .4 + out * .5), -270, r1),
            at(-out * .8, -315, r1), at(-out * .85, -360, r1), at(-out, -400, r1 + rc * .7), at(-out * .8, -428, r3)]
    def hold(X):
        P = X[0]; n = len(P) // 2; z = BEND_Z - BEND_R + .1; i = np.arange(len(P)); a = int(np.argmax(P[:, 2] > z)); b = len(P) - int(np.argmax(P[::-1, 2] > z))
        P[:a, 0] = x; P[:a, 1] = y; P[b:, 0] = -x; P[b:, 1] = y
    return half + [at(0, -432, r3 + .1)] + [p * (-1, 1, 1) for p in half[::-1]], hold


# the straight lines of the twine: from the edge of the glass to the two sides of the hole in the comber board, and from the other
# end of the mail to the ring of the lead
EDGE = MAIL_HALF + TWINE                              # a strand on the face of the mail
BOARD_UP, BOARD_OFF = 225.2, .36                      # comber board above the middle of the mail (thread down); half the distance of the two strands in its hole
RING_OFF = RING_WIRE + TWINE; RING_TOP = 2 * RING + .1; LEAD_DOWN = 197.3      # ring top under the middle of the mail


def up_line(z, side): return 0 * z, side * (EDGE + (BOARD_OFF - EDGE) * (z - 12.9) / (BOARD_UP - 12.9))
def down_line(z, side): return 0 * z, side * (EDGE + (RING_OFF - EDGE) * (-z - 12.9) / (LEAD_DOWN - 12.9))      # z under the mail
def lead_line(z, side): return 0 * z, side * (RING_OFF + (EDGE - RING_OFF) * (z - RING_TOP) / (LEAD_DOWN - 12.9))


def loose_end(X, radii, solid, to, stay=1.6, h=.16):
    """the clipped end of B carries nothing: from `stay` mm before its end it springs away to the point `to`, pointing up along the cord,
    clear of the knots beside it."""
    B = X[1]; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(B, axis=0), axis=1))]; k = int(np.argmax(s > s[-1] - stay)); d = B[k] - B[k - 3]; d /= np.linalg.norm(d); to = np.asarray(to, float); u = np.linspace(0, 1, 60)[1:, None]
    a, b, c, e = B[k], B[k] + d * .9, to - (.25, -.1, .8), to; tail = (1 - u) ** 3 * a + 3 * u * (1 - u) ** 2 * b + 3 * u * u * (1 - u) * c + u ** 3 * e
    n = max(6, int(np.linalg.norm(np.diff(np.vstack([a, tail]), axis=0), axis=1).sum() / h)); X = [X[0], np.vstack([B[:k], _resample(np.vstack([a, tail]), n)])]; print("  clipped end  " + report(X, radii, solid)); return X


def solve_all():
    out = {}; t = TWINE; glass = mail_solid()
    top = 27.0; at = lambda f, z, s: (*[float(q) for q in f(np.array(float(z)), s)], z)
    # 1. mail, upper hole: strand 1 comes down behind the mail, through the hole to the front, up into the knot
    low = [at(up_line, top, 1), at(up_line, 20, 1), at(up_line, 14, 1), (0, 1.2, 12), (0, .8, 10.35), (0, 0, 10.2), (0, -.9, 10.4), (0, -1.2, 12.2), (-.3, -1.15, 13.9)]
    A, B = weavers_knot((0, -EDGE, 16.6), .95, low, [at(up_line, top, -1), at(up_line, 21, -1)], (1.5, -1.9, 12.9), (1.75, -3.6, 19.0))
    SCALE[:] = 1.0, 1.0, 13.1; H = taut(up_line, "hole"); out["mail_a"], out["mail_b"] = in_line(solve([A, B], [t, t], glass, note="mail, sleeper", hold=H), [t, t], glass, H)
    def hang(X):
        for s in (-1, 1): q = (X[0][:, 2] < -13.1) & (X[0][:, 1] * s > 0); X[0][q, :2] = np.stack(down_line(X[0][q, 2], s), 1)
    low = [at(down_line, -top, 1), at(down_line, -14, 1), (0, .9, -10.4), (0, 0, -10.2), (0, -.9, -10.4), at(down_line, -14, -1), at(down_line, -top, -1)]
    out["mail_c"], = solve([low], [t], glass, steps=2500, note="mail, hanger", hold=hang)
    # 2. lead weight: the same way through its eye
    low = [at(lead_line, 18, 1), at(lead_line, 9, 1), at(lead_line, 4, 1), (0, .8, 2.6), (0, .5, 1.6), (0, 0, 1.4), (0, -.6, 1.6), (0, -.85, 3.0), (-.3, -.8, 4.6)]
    A, B = weavers_knot((0, -RING_OFF, 7.3), .95, low, [at(lead_line, 18, -1), at(lead_line, 12, -1)], (1.5, -1.6, 3.6), (1.75, -3.1, 9.7))
    SCALE[:] = 1.0, 1.0, RING_TOP + .1; H = taut(lead_line, "hole"); out["lead_a"], out["lead_b"] = in_line(solve([A, B], [t, t], ring_solid, note="lead weight", hold=H), [t, t], ring_solid, H)
    # 3. the doubled twine of the mail on the harness cord
    two = lambda off: lambda z, side: (0 * z + side * off, 0 * z)
    A, B = weavers_knot((0, 0, 0), 1.0, [(-BOARD_OFF, 0, -12), (-BOARD_OFF, 0, -5)], [(0, 0, 11), (0, 0, 5)], None, (1.9, -3.0, 2.7), [(BOARD_OFF, 0, -5), (BOARD_OFF, 0, -12)])
    SCALE[:] = 1.1, 1.0, 0; H = taut(two(BOARD_OFF)); out["twine_a"], out["twine_b"] = in_line(solve([A, B], [t, HARNESS], note="harness cord", hold=H), [t, HARNESS], None, H)
    for n, r, so, to in (("mail", (t, t), glass, (1.2, -2.2, 20.1)), ("lead", (t, t), ring_solid, (1.2, -1.6, 10.8)), ("twine", (t, HARNESS), None, (1.6, -1.9, 3.8))): out[n + "_a"], out[n + "_b"] = loose_end([out[n + "_a"], out[n + "_b"]], r, so, to)
    # 4. the harness cords of one hook (as one bundle) on the tail cord: the same knot upside down
    A, B = weavers_knot((0, 0, 0), 1.75, [(-CORD * 1.05, 0, -18), (-CORD * 1.05, 0, -8)], [(0, 0, 14), (0, 0, 8)], None, (6.4, -1.6, 2.6), [(CORD * 1.05, 0, -8), (CORD * 1.05, 0, -18)])
    SCALE[:] = 2.1, 1.0, 0; f = np.array([1, 1, -1.0]); H = taut(two(CORD * 1.05)); a, b = in_line(solve([A, B], [CORD, .86], h=.25, note="tail cord", hold=H), [CORD, .86], None, H, .25); out["neck_a"], out["neck_b"] = a * f, b * f
    # 5. the tail cord on the hook: of the machine, of the slightly thicker hooks in s06, and of the thick teaching hook in s05
    for k, rw, rc, h in (("loop", 1.1, CORD, .2), ("loop6", 1.6, CORD, .2), ("loop5", 2.3, .95, .3)):
        P, hold = lark(rw, rc); out[k], = solve([P], [rc], hook_solid(rw), h=h, note=k, hold=hold)
    return out


if __name__ == "__main__":
    K = solve_all(); np.savez_compressed(FILE, **{k: v.astype(np.float32) for k, v in K.items()}); print({k: len(v) for k, v in K.items()})
