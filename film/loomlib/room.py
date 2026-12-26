"""The workshop: plank floor, plaster walls, beamed ceiling, tall window, a few props. Metres."""
from __future__ import annotations
import math
import numpy as np
from . import dims as D
from .mesh import Geo, X, Y, Z, frame, unit, along


def wall(g, p0, ux, w, h, mat="plaster", hole=None, n=None):
    """rectangle from p0 along ux (width) and up; optional rectangular opening (a0, a1, z0, z1)."""
    p0, ux = np.asarray(p0, float), np.asarray(ux, float); n = np.cross(ux, Z) if n is None else np.asarray(n, float)
    rects = [(0, w, 0, h)] if hole is None else [(0, hole[0], 0, h), (hole[1], w, 0, h), (hole[0], hole[1], 0, hole[2]), (hole[0], hole[1], hole[3], h)]
    for a0, a1, z0, z1 in rects:
        a0, a1 = (-.12 if a0 == 0 else a0), (w + .12 if a1 == w else a1)      # past the corners: no light leaks in
        v = np.array([p0 + ux * a + Z * (z if z > 0 else -.06) for a, z in ((a0, z0), (a1, z0), (a1, z1), (a0, z1))])
        o = [0, 1, 2, 3] if np.cross(v[1] - v[0], v[2] - v[0]) @ n > 0 else [3, 2, 1, 0]
        g.add(v, np.tile(n, (4, 1)), [np.array([o])], mat)


def room(front=True):
    out = {}
    (x0, x1), (y0, y1), h = D.ROOM_X, D.ROOM_Y, D.ROOM_Z + .14
    g = Geo(201)
    wy0, wy1 = D.WINDOW_Y; wz0, wz1 = D.WINDOW_Z; t = .38
    wall(g, (x0, y0, 0), Y, y1 - y0, h, hole=(wy0 - y0, wy1 - y0, wz0, wz1), n=X)
    wall(g, (x0, y1, 0), X, x1 - x0, h, n=-Y)
    wall(g, (x1, y0, 0), Y, y1 - y0, h, n=-X)
    if front:
        wall(g, (x0, y0, 0), X, x1 - x0, h, n=Y)
    # splayed reveal of the window
    a = [(x0, wy0, wz0), (x0, wy1, wz0), (x0, wy1, wz1), (x0, wy0, wz1)]
    b = [(x0 - t, wy0 + .10, wz0 + .04), (x0 - t, wy1 - .10, wz0 + .04), (x0 - t, wy1 - .10, wz1 - .06), (x0 - t, wy0 + .10, wz1 - .06)]
    mid = np.array([x0 - t / 2, (wy0 + wy1) / 2, (wz0 + wz1) / 2])
    for i in range(4):
        j = (i + 1) % 4; q = np.array([a[i], a[j], b[j], b[i]]); n = unit(np.cross(q[1] - q[0], q[2] - q[0]))
        o = [0, 1, 2, 3]
        if n @ (mid - q.mean(0)) < 0: n, o = -n, o[::-1]
        g.add(q, np.tile(n, (4, 1)), [np.array([o])], "plaster")
    out["RoomWalls"] = g
    f = Geo(202); rng = np.random.default_rng(5)       # planks run along Y
    x = x0
    x -= .05
    while x < x1 + .02:
        w = rng.uniform(.17, .25); y = y0 - rng.uniform(0, 2)
        while y < y1 + .05:
            L = rng.uniform(2.2, 3.6); a0, a1 = max(y, y0 - .05), min(y + L, y1 + .05)
            if a1 - a0 > .02:
                f.box((w - .004, a1 - a0 - .003, .03), frame((x + w / 2, (a0 + a1) / 2, -.015 - rng.uniform(0, .0015))), .002, "floor", 1)
            y += L
        x += w
    f.box((x1 - x0 + .6, y1 - y0 + .4, .02), frame(((x0 + x1) / 2, (y0 + y1) / 2, -.045)), .001, "dark")
    out["RoomFloor"] = f
    h = D.ROOM_Z
    c = Geo(203)                                      # French ceiling: two main beams and many joists
    for y in (-1.75, 1.05):
        c.beam((x0 - .05, y, h - .15), (x1 + .05, y, h - .15), .24, .30, bevel=.012)
    for i, xx in enumerate(np.arange(x0 + .18, x1, .42)):
        c.beam((xx, y0 - .05, h + .055), (xx, y1 + .05, h + .055), .10, .13, bevel=.008)
    c.box((x1 - x0 + .9, y1 - y0 + .9, .02), frame(((x0 + x1) / 2, (y0 + y1) / 2, h + .13)), .001, "wood_light", 1)
    out["RoomCeiling"] = c
    w = Geo(204); xw = x0 - t + .03                   # window: two casements and a fixed light above
    wy0 += .10; wy1 -= .10; wz0 += .04; wz1 -= .06
    s = .055
    for y in (wy0 + s / 2, (wy0 + wy1) / 2, wy1 - s / 2):
        w.beam((xw, y, wz0), (xw, y, wz1), s, s, up=Y, bevel=.004, mat="walnut")
    tz = wz1 - .72
    for z in (wz0 + s / 2, tz, wz1 - s / 2):
        w.beam((xw, wy0, z), (xw, wy1, z), s, s, bevel=.004)
    for k in range(2):
        ya, yb = (wy0, (wy0 + wy1) / 2) if k == 0 else ((wy0 + wy1) / 2, wy1)
        w.beam((xw, (ya + yb) / 2, wz0), (xw, (ya + yb) / 2, wz1), .022, .032, up=Y, bevel=.003)
        for z in np.linspace(wz0, tz, 6)[1:-1].tolist() + [(tz + wz1) / 2]:
            w.beam((xw, ya, z), (xw, yb, z), .032, .022, bevel=.003)
    w.box((.30, wy1 - wy0 + .26, .035), frame((x0 - .02, (wy0 + wy1) / 2, wz0 - .055)), .006, "walnut", 1)
    out["RoomWindow"] = w
    k = Geo(205)                                      # what is seen outside
    k.add([(-7, 9, -2), (-7, -11, -2), (-7, -11, 9), (-7, 9, 9)], np.tile(X, (4, 1)), [np.arange(4)[None]], "sky")
    rf = Geo(206); r2 = np.random.default_rng(12); y = -9.0
    while y < 8:
        w2 = r2.uniform(1.2, 2.6); hh = r2.uniform(.9, 1.7); xx = -6.4 + r2.uniform(0, .5)
        pts = [(y, -2), (y + w2, -2), (y + w2, hh), (y + w2 / 2, hh + r2.uniform(.25, .5)), (y, hh)]
        rf.plate(pts, .1, frame((xx, 0, 0), Y, Z, X), .01, "roofs")
        cy = y + w2 * r2.uniform(.2, .8); rf.box((.2, .22, .7), frame((xx, cy, hh + .35)), .01, "roofs")
        y += w2 + r2.uniform(-.1, .3)
    out["RoomSky"] = k; out["RoomRoofs"] = rf
    return out


def shell(front=True):
    """black boards outside the walls, open at the window: no sun creeps round the corners. Not seen by the camera."""
    (x0, x1), (y0, y1), z1 = D.ROOM_X, D.ROOM_Y, D.ROOM_Z + .30; d = .135; g = Geo(1); (a, b), (c, e) = D.WINDOW_Y, D.WINDOW_Z
    def board(lo, hi):
        lo, hi = np.array(lo, float), np.array(hi, float); g.slab(hi - lo, frame((lo + hi) / 2), "dark")
    X0, X1, Y0, Y1 = x0 - d, x1 + d, y0 - d, y1 + d; t = .01
    board((X1, Y0, -.2), (X1 + t, Y1, z1)); board((X0, Y1, -.2), (X1, Y1 + t, z1)); board((X0, Y0, z1), (X1, Y1, z1 + t)); board((X0, Y0, -.2 - t), (X1, Y1, -.2))
    if front:
        board((X0, Y0 - t, -.2), (X1, Y0, z1))
    for lo, hi in (((Y0, -.2), (a, z1)), ((b, -.2), (Y1, z1)), ((a, -.2), (b, c)), ((a, e), (b, z1))):
        board((X0 - t, *lo), (X0, *hi))
    return g
