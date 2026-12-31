"""Secondary linkages derived from cycle.py: swan-neck groove, catch. Pure Python/numpy, millimetres (u, v)."""
from __future__ import annotations
import math
from functools import lru_cache
import numpy as np
from . import cycle, dims as D

P = np.array([D.CYL_U, D.CYL_V + D.PIVOT_UP])  # batten pivot


def batten_rad(h):
    return math.asin(cycle.cylinder_travel(h) / D.PIVOT_UP)


def to_batten(uv, th):
    """world (u,v) -> coordinates in the unswung batten (u,v relative to the pivot)."""
    d = np.asarray(uv, float) - P
    c, s = math.cos(th), math.sin(th)
    return np.array([d[0] * c - d[1] * s, d[0] * s + d[1] * c])


def from_batten(q, th):
    """inverse: Blender rotation about +Y by th."""
    c, s = math.cos(th), math.sin(th)
    return P + np.array([q[0] * c + q[1] * s, -q[0] * s + q[1] * c])


def groove(n=90, extra=14.0):
    """centre line of the swan-neck groove in batten coordinates (relative to the pivot), bottom to top."""
    hs = np.concatenate([[-extra], np.linspace(0, cycle.STROKE, n), [cycle.STROKE + extra]])
    return np.array([to_batten((D.ROLLER_U, D.ROLLER_V + h), batten_rad(min(max(h, 0), cycle.STROKE))) for h in hs])


BAR = D.HALF_CARD                                 # lantern bars sit on the corners of a 62 square
BAR_R = 4.0
CATCH_U = D.CYL_U - BAR - cycle.CATCH_AT          # -80: where the held bar stops
CATCH_PIVOT = (34.0, 352.0)
CATCH_DEPTH = 8.0                                 # how far the nose hangs below the bar tops


def bars(p):
    """world (u,v) of the four lantern bars, 0 = upper outer at rest, going clockwise seen from the weaver."""
    f = cycle.frame(p)
    th = math.radians(f["battenDeg"])
    out = []
    for k in range(4):
        a = math.radians(135 - 90 * k - f["cylAngle"])
        q = np.array([BAR * math.sqrt(2) * math.cos(a), -D.PIVOT_UP + BAR * math.sqrt(2) * math.sin(a)])
        out.append(from_batten(q, th))
    return np.array(out)


def _flow(P, n):
    """a smooth curve through points (Catmull-Rom)."""
    P = [np.asarray(p, float) for p in P]; Q = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; out = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]):
        for u in np.arange(n) / n: out.append(tuple(.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)))
    return out + [tuple(P[-1])]


@lru_cache(None)
def catch_outline():
    """the catch in machine (u, v), mm: a forged arm with a round eye on its pin, two flowing edges and a rounded back to the
    nose; the face that holds the bar stays flat. Used by machine.catch and by the large one of shot s07."""
    pu, pv = CATCH_PIVOT; top = D.CYL_V + BAR + BAR_R; x = CATCH_U - BAR_R * .4
    eye = [(pu + 12 * math.cos(a), pv + 12 * math.sin(a)) for a in np.linspace(math.radians(-140), math.radians(118), 40)]
    back = _flow([eye[-1], (-6, top + 41), (-34, top + 24), (-66, top + 13.5), (x - 9, top + 10)], 10)
    nose = [(x - 9 + 6.5 * math.cos(b), top + 3.5 + 6.5 * math.sin(b)) for b in np.linspace(math.radians(90), math.radians(205), 14)]
    tip = _flow([nose[-1], (x - 9, top - 4.6), (x - 2.6, top - CATCH_DEPTH)], 6)
    belly = _flow([(x + .5, top + .4), (-60, top + 1.6), (-42, top + 4.5), (-14, top + 15.5), eye[0]], 10)
    return np.array(eye + back[1:] + nose[1:] + tip[1:] + [(x - 1, top - CATCH_DEPTH), (x, top - CATCH_DEPTH + 1)] + belly[:-1])


def catch_gap(t, B):
    """mm between the catch, turned up by t radians, and the nearest of the bars B; negative = it cuts into one."""
    d = catch_outline() - CATCH_PIVOT; c, s = math.cos(t), math.sin(t)
    a = np.stack([d[:, 0] * c + d[:, 1] * s, -d[:, 0] * s + d[:, 1] * c], 1) + CATCH_PIVOT; b = np.roll(a, -1, 0); e = b - a; out = []
    for q in B:
        k = np.clip(((q - a) * e).sum(1) / np.maximum(1e-12, (e * e).sum(1)), 0, 1); r = np.linalg.norm(a + e * k[:, None] - q, axis=1).min()
        x = (a[:, 1] > q[1]) != (b[:, 1] > q[1]); inside = (q[0] < e[x, 0] * (q[1] - a[x, 1]) / e[x, 1] + a[x, 0]).sum() % 2
        out.append((-r if inside else r) - BAR_R)
    return min(out)


@lru_cache(4096)
def catch_angle(p):
    """radians about +Y at CATCH_PIVOT; positive lifts the nose, which points to -X. The catch falls by its own weight until
    it lies on a bar or on its stop: the smallest angle at which it cuts into none of the bars."""
    B = bars(p); step = .01; t = 0.0
    if catch_gap(0.0, B) >= .02:
        return 0.0
    while catch_gap(t, B) < .02 and t < .5: t += step
    lo, hi = t - step, t
    for _ in range(10):
        m = (lo + hi) / 2; lo, hi = (lo, m) if catch_gap(m, B) >= .02 else (m, hi)
    return hi


def swan_neck(wide, rr=8.3, n=60):
    """the grooved iron of the batten in machine (u, v), mm, batten plumb: outline of the bar (half width `wide`), the slot cut
    through it (half width rr, its round ends where the roller stops), and the middle line of the groove."""
    c = groove(n) + P; t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; m = np.stack([-t[:, 1], t[:, 0]], 1)
    fine = np.concatenate([a + (b - a) * np.linspace(0, 1, 12, endpoint=False)[:, None] for a, b in zip(c[:-1], c[1:])] + [c[-1:]])

    def side(s, w, sel):                          # a parallel curve; where the groove bends sharply its points would cross: left out
        q = c[sel] + s * w * m[sel]; keep = np.linalg.norm(q[:, None] - fine[None], axis=2).min(1) > w - .04; keep[[0, -1]] = True
        return q[keep]

    def end(i, s):
        a = math.atan2(s * m[i, 1], s * m[i, 0]) - np.linspace(0, math.pi, 13)[1:-1]
        return c[i] + rr * np.stack([np.cos(a), np.sin(a)], 1)
    e, k = slice(None), slice(1, -1)
    return np.vstack([side(1, wide, e), side(-1, wide, e)[::-1]]), np.vstack([side(1, rr, k), end(-2, 1), side(-1, rr, k)[::-1], end(1, -1)]), c
