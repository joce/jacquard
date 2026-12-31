"""Centre lines shared by the model and the collision check. No bpy."""
from __future__ import annotations
import numpy as np
from . import cycle

_m = cycle.LOOM["machine"]


def arc(cx, cy, r, a0, a1, n):
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)


def hook_path(n=9, stand=0.0):
    """wire of one hook in (u, v) mm, foot centre line at the origin, crook to -u. stand: the lower bend so much higher (it has a cord under it)."""
    r = _m["hookWire"] / 2; reach = _m["crookReach"]; H = _m["hookHeight"]; wd = _m["lowerBendWidth"]; leg = _m["lowerBendLeg"]
    R = reach / 2
    top = arc(-R, H + r - R, R, 0, 180, n)
    low = arc(-wd / 2, wd / 2 + r + stand, wd / 2, 0, -180, n)
    # the tip opens like the slope of the knife
    p = ([(-reach - 1.9, H - 7.2), (-reach - .9, H - 4.6)] + top[::-1].tolist()
         + [(0, H - 40), (0, H - 120), (0, 130), (0, 60)] + low.tolist() + [(-wd, 60), (-wd + .3, leg - 6), (-wd + 1.0, leg)])
    return np.array(p)
