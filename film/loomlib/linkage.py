"""Secondary linkages derived from cycle.py: swan-neck groove, catch. Pure Python/numpy, millimetres (u, v)."""
from __future__ import annotations
import math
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


def catch_lift(p):
    """height (mm) of the catch nose above its rest. It rides on whichever bar is under it."""
    if p < .5:
        if cycle.cylinder_travel(cycle.griffe(p)) > cycle.CATCH_AT:   # it holds bar 0, whose height changes
            return max(0.0, bars(p)[0][1] - (D.CYL_V + BAR))
        return 0.0
    lift = 0.0
    for u, v in bars(p):                          # coming in: the sloping nose is lifted by each passing bar
        x, top = u - CATCH_U, v - (D.CYL_V + BAR)
        if top < -20 or x < -17:
            continue
        if x < 0:
            lift = max(lift, top + CATCH_DEPTH * min(1.0, (x + 17) / 9.0))
        elif x < 2.2:                             # drops off the inside face
            lift = max(lift, top + CATCH_DEPTH * (1 - x / 2.2))
        else:
            lift = max(lift, top)
    return max(0.0, lift)


def catch_angle(p):
    """radians about +Y at CATCH_PIVOT; positive lifts the nose, which points to -X."""
    return math.asin(min(.9, catch_lift(p) / (CATCH_PIVOT[0] - CATCH_U)))
