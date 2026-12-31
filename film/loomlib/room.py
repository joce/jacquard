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


WAY = [((1.9, -3.7), (1.0, -2.2)), ((1.0, -2.2), (0.0, -.75)), ((0.0, -.75), (-1.5, -.55)), ((-1.5, -.55), (-1.55, .75)), ((.9, -1.5), (1.15, .6)), ((1.15, .6), (1.35, 2.5))]      # from the door to the loom, to the table, round to the warp beam and the shelves


def tread(x, y):
    """how much a place of the floor has been walked on, 0..1: most where the weaver stands before the pedal, day after day."""
    x, y = np.asarray(x, float), np.asarray(y, float); out = np.zeros(np.broadcast(x, y).shape)
    for (ax, ay), (bx, by) in WAY:
        dx, dy = bx - ax, by - ay; t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1); d = np.hypot(x - ax - t * dx, y - ay - t * dy) + .05 * np.sin(3.1 * x + 1.7 * y) + .03 * np.sin(8.3 * y - 5 * x)
        out = np.maximum(out, .55 * np.exp(-(d / .26) ** 2))
    for cx, cy, rx, ry, k in FEET: out = np.maximum(out, k * np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)))
    return out


FEET = ((-.05, -.54, .36, .30, .85), (-.30, -.42, .11, .18, 1.0), (.20, -.44, .12, .20, .92))      # the place before the pedal; the standing foot; the heel of the working one


def old_floor(seed=11):
    """boards of a workshop floor after sixty years: broad and narrow ones sawn by hand, no two at one height, hollowed, their edges
    worn round and broken, gaps packed with dust, held by forged nails over the joists. No groove, no even joint."""
    (x0, x1), (y0, y1) = D.ROOM_X, D.ROOM_Y; f = Geo(202); rng = np.random.default_rng(seed); joists = np.arange(y0 + .22, y1 + .3, .58)
    waves = lambda t, amp, *scale: sum(amp / (i + 1) * np.sin(t * s * 6.283 + rng.uniform(0, 6.283)) for i, s in enumerate(scale))
    x = x0 - .09
    while x < x1 + .03:
        w = rng.choice((.155, .185, .21, .24, .275)) + rng.uniform(-.012, .012); gap = rng.uniform(.0015, .0055); ends = [y0 - .06]; k = int(rng.integers(2, 6))
        while k < len(joists) - 1: ends.append(joists[k] + rng.uniform(-.006, .006)); k += int(rng.integers(4, 8))
        ends.append(y1 + .06)
        lean, side = rng.uniform(-.0012, .0012), x + w / 2
        for a, b in zip(ends[:-1], ends[1:]):
            g0, g1 = rng.uniform(.0006, .0030, 2); a_, b_ = a + g0, b - g1; n = max(8, int((b_ - a_) / .035)); s = np.linspace(a_, b_, n)
            u = np.array([-1, -.985, -.955, -.90, -.70, -.35, 0, .35, .70, .90, .955, .985, 1.0]); m = len(u); half = w / 2 - gap / 2
            top, cup, tilt = rng.uniform(-.0022, .0004), rng.uniform(-.0006, .0020), rng.uniform(-.0010, .0010)      # some hollow, a few crowned
            el, er = (np.clip(waves(s, .0011, 1.3, 4.1, 11.0) + rng.normal(0, .00035, n), -.004, .0008) for _ in range(2)); worn = [np.clip(.0022 + waves(s, .0013, .8, 2.7, 7.0) + rng.normal(0, .0003, n), .0007, .0058) for _ in range(2)]
            for q_ in (el, er):                          # chips broken out of the edge, now worn smooth
                for _ in range(int(rng.poisson(1.1 * (b_ - a_)))): q_ -= rng.uniform(.002, .0075) * np.exp(-np.abs((s - rng.uniform(a_, b_)) / rng.uniform(.010, .040)) ** 3)
            X_ = side + half * u[None] + np.where(u[None] < 0, -el[:, None], er[:, None]) * np.abs(u[None]) ** 9 + waves(s, .0016, .21, .5)[:, None]
            edge = np.clip((np.abs(u) - .88) / .12, 0, 1) ** 2.2; Z_ = top + cup * (u[None] ** 2 - .4) + tilt * u[None] + lean * u[None] - np.where(u[None] < 0, worn[0][:, None], worn[1][:, None]) * edge[None] + waves(s, .0006, .4, 1.1)[:, None]
            near = np.minimum(s - a_, b_ - s); Z_ -= (np.clip(1 - near / .030, 0, 1) ** 2 * rng.uniform(.0008, .0028))[:, None]      # worn at the ends too
            T_ = tread(X_, s[:, None]); Z_ = Z_ - .0078 * T_ ** 1.7 - .0030 * T_ * edge[None]      # hollowed by the clogs
            P = np.stack([X_, np.broadcast_to(s[:, None], X_.shape), Z_], 2); low = P[:, [0, -1]].copy(); low[..., 2] = -.028
            V = np.concatenate([low[:, :1], P, low[:, 1:]], 1); M_ = m + 2; du = np.gradient(V, axis=1); dv = np.gradient(V, axis=0); N = np.cross(du, dv); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
            i, j = np.meshgrid(np.arange(n - 1), np.arange(M_ - 1), indexing="ij"); q = (i * M_ + j).ravel(); F = np.stack([q, q + 1, q + 1 + M_, q + M_], 1)
            G = np.stack([V[..., 0] - side, V[..., 2] + rng.uniform(-.02, .02), V[..., 1] - (a + b) / 2], 2); W = np.zeros((n, M_)); W[:, 1:-1] = np.maximum(edge[None], np.clip(1 - near / .05, 0, 1)[:, None] ** 2); W[:, [0, -1]] = 1
            f.add(V.reshape(-1, 3), N.reshape(-1, 3), [F], "floor", grain=G.reshape(-1, 3), wear=W.ravel()); f.p[-1] = np.pad(T_, ((0, 0), (1, 1)), "edge").ravel()
            for e in (0, n - 1): f.add(V[e], np.tile((0, -1.0 if e == 0 else 1.0, 0), (M_, 1)), [np.arange(M_)[None] if e == 0 else np.arange(M_)[::-1][None]], "floor", grain=G[e], wear=np.ones(M_))
            for J in [t for t in joists if a_ + .02 < t < b_ - .02] + [a_ + .028, b_ - .028]:
                for q_ in ((-.72, .72) if w < .23 else (-.78, .02, .78)):
                    if rng.random() < .06: continue
                    nx, ny = side + half * q_ + rng.normal(0, .006), J + rng.normal(0, .006); zn = float(np.interp(nx, X_[min(n - 1, int(np.searchsorted(s, ny)))], Z_[min(n - 1, int(np.searchsorted(s, ny)))]))
                    zn += .0009 * float(tread(nx, ny)); r = rng.uniform(.0030, .0046); t_ = rng.uniform(0, 6.28); f.lathe([(r * 1.45, 0), (r * 1.25, .00012), (0, .00016)], frame((nx, ny, zn)), 14, "dirt")
                    f.lathe([(r, .00005), (r * .82, .00055), (0, .0007)], frame((nx, ny, zn), (math.cos(t_), math.sin(t_), 0), (-math.sin(t_), math.cos(t_), 0), Z), 7, "iron", 60)
        x += w + gap
    f.box((x1 - x0 + .6, y1 - y0 + .4, .02), frame(((x0 + x1) / 2, (y0 + y1) / 2, -.0195)), .001, "dirt")      # dust and lint pressed into the gaps
    # the clog of the standing foot is modelled on z = 0: lift the floor until the boards touch it there (weaver_geo.LEFT)
    top = max(float(v[k, 2].max()) for v in f.v if (k := (abs(v[:, 0] + .300) < .045) & (abs(v[:, 1] + .355) < .05) & (v[:, 2] > -.027)).any())
    for v in f.v: v[:, 2] -= top
    return f


def room(front=True, old=False):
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
    out["RoomFloor"] = old_floor() if old else f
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
    # the reveal is splayed: 30 mm inside the opening it is wider than the frame. Laths against the wall close the gap all round
    q = .030
    for y in (wy0 - q / 2 + .004, wy1 + q / 2 - .004): w.beam((xw - .012, y, wz0 - q), (xw - .012, y, wz1 + q), q, .024, up=Y, bevel=.002, mat="walnut")
    for z in (wz0 - q / 2 + .004, wz1 + q / 2 - .004): w.beam((xw - .012, wy0 - q, z), (xw - .012, wy1 + q, z), .024, q, bevel=.002)
    out["RoomWindow"] = w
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
