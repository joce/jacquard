"""The plants: a full rose, a tulip from the side, an opening bud, small
blossoms, sprays. All are built from relief.petal3 / leaf3."""
from __future__ import annotations

import numpy as np

from botany import SATIN, smooth, steps, tri
from relief import Relief, facing, leaf3, petal3, petal_weave

D = np.pi / 180


def rose(sh, cx, cy, size, lean=36, towards=112, seed=3, spin=0.0):
    """Garden rose in three-quarter view. size: radius of the open flower."""
    r = np.random.default_rng(seed)
    M = facing(lean * D, towards * D)
    f = Relief(sh.ss)
    j = lambda s: s * r.standard_normal()
    S = size
    # five wide outer petals, spread and bent back at the edge
    for i in range(5):
        f.add(petal3(M, spin + i * 72 * D + j(.05), S * 1.08 * (1 + j(.03)), S * .60, (62, 74, 82, 86), curl=88 + j(14),
                     curl_at=.82, blunt=.30, notch=.05, cup=.35, ruffle=.012, nr=2, seed=r.uniform(0, 6), r0=S * .04, h0=-S * .08, claw=.45),
              petal_weave(9, r.random(), deep=.45, claw=.5))
    # five standing half open
    for i in range(5):
        f.add(petal3(M, spin + (i + .5) * 72 * D + j(.06), S * .93 * (1 + j(.03)), S * .54, (34, 46, 56, 62), curl=96 + j(14),
                     curl_at=.80, blunt=.30, notch=.04, cup=.7, ruffle=.012, nr=2, seed=r.uniform(0, 6), r0=S * .05, claw=.5),
              petal_weave(8, r.random(), deep=.42, claw=.45, levels=(1, 4, 7)))
    # five cupped round the heart, each tucked under the next
    for i in range(5):
        f.add(petal3(M, spin + .4 + i * 72 * D + j(.06), S * .80, S * .42, (16, 26, 30, 30), curl=80 + j(10),
                     curl_at=.82, blunt=.24, notch=.0, cup=1.0, seed=r.uniform(0, 6), r0=S * .14, claw=.6),
              petal_weave(7, r.random(), deep=.45, claw=.5, levels=(1, 4, 7)))
    # heart: a closed spiral, highest in the middle
    for i, (rr, L, w) in enumerate(((.31, .72, .38), (.25, .77, .35), (.185, .81, .30), (.12, .85, .23), (.06, .88, .15))):
        f.add(petal3(M, spin + 1.1 + i * 137 * D, S * L, S * w, (2, 2, 0, -6), curl=34, curl_at=.88, uneven=.1,
                     blunt=.14, notch=0, cup=1.25, seed=r.uniform(0, 6), r0=S * rr, claw=.85),
              petal_weave(4, r.random(), deep=.2, claw=.0, levels=(4, 7), strokes=.25, bias=.05))
    f.put(sh, cx, cy, line=1.45)


def tulip(sh, cx, cy, size, towards=80, lean=70, seed=2, flame=.42, open_=1.0):
    """Flamed tulip from the side. (cx,cy) = where the stem enters; size = height."""
    r = np.random.default_rng(seed)
    M = facing(lean * D, towards * D)
    f = Relief(sh.ss)
    S = size
    for ring, (L, W, psi, curl) in enumerate(((1.02, .33, (88, 34, 2, 2, 6), 30), (.98, .37, (88, 40, 4, 4, 10), 46))):
        for i in range(3):
            f.add(petal3(M, (i * 120 + 60 * ring + 12) * D + .05 * r.standard_normal(), S * L, S * W, psi, curl=open_ * (curl + 8 * r.standard_normal()),
                         curl_at=.72, uneven=.1, blunt=.22, notch=-.05, point=.06, cup=.9, claw=.30, wmax=.42, close=.40, ruffle=.006,
                         seed=r.uniform(0, 6), r0=S * .02),
                  petal_weave(9, r.random(), deep=.10, claw=.25, flame=flame, strokes=.35))
    f.put(sh, cx, cy, line=1.35)


def calyx(f, M, S, L=.5, W=.10, psi=(88, 40, 20, 60), curl=40, r0=.03, h0=-.03, turn=0.0, n=5):
    for i in range(n):
        f.add(petal3(M, (turn + 360 / n * i) * D, S * L * (1 + .12 * (i % 2)), S * W, psi, curl=curl, curl_at=.6, blunt=0, notch=0,
                     cup=.5, claw=.8, wmax=.25, close=.90, r0=S * r0, h0=S * h0, seed=i),
              lambda p: (np.where(p["back"], np.where(p["U"] < 0, 7., 4.), 5.), SATIN))


def hip(sh, cx, cy, r, towards):
    """the green swelling under a rose"""
    a = towards * D
    t = np.linspace(0, 2 * np.pi, 120); q = np.linspace(0, 1, 50)[:, None]
    u, v = r * .82 * q * np.cos(t), r * 1.15 * q * np.sin(t) - r * .55
    X, Y = cx + u * np.sin(a) + v * np.cos(a), cy - u * np.cos(a) + v * np.sin(a)
    sh.splat(X, Y, np.where(X < cx + r * .2 + v * np.cos(a), 7., 5.), halo=1.3)


def bud(sh, cx, cy, size, towards=80, lean=68, seed=4):
    """Rose bud just opening, with its calyx. (cx,cy) = top of the stem."""
    r = np.random.default_rng(seed)
    M = facing(lean * D, towards * D)
    f = Relief(sh.ss)
    S = size
    for i, (rr, L, W, c, cu) in enumerate(((.02, .98, .30, 1.2, 0), (.03, .97, .34, 1.1, 20), (.04, .95, .38, 1.0, 60), (.05, .90, .40, .9, 105))):
        f.add(petal3(M, (185 + i * 128) * D, S * L, S * W, (80, 26, 0, -6, -4), curl=cu, curl_at=.76, blunt=.28, notch=0, cup=c,
                     claw=.4, wmax=.45, close=.25, seed=r.uniform(0, 6), r0=S * rr), petal_weave(7, r.random(), deep=.1, claw=.1, levels=(4, 7), strokes=.3, bias=.05))
    calyx(f, M, S, L=.74, W=.17, psi=(88, 42, 8, 14, 40), curl=30, turn=35)
    f.put(sh, cx, cy, line=1.3)
    hip(sh, cx - .03 * S * np.cos(towards * D), cy - .05 * S * np.sin(towards * D), S * .11, towards)


def side_rose(sh, cx, cy, size, towards=85, lean=78, seed=8):
    """Half-open rose seen from the side, calyx and all. (cx,cy) = top of the stem."""
    r = np.random.default_rng(seed)
    M = facing(lean * D, towards * D)
    f = Relief(sh.ss)
    S = size
    j = lambda s: s * r.standard_normal()
    for i in range(5):
        f.add(petal3(M, (20 + i * 72) * D + j(.05), S * .98, S * .50, (90, 58, 48, 58), curl=62 + j(15), curl_at=.74, blunt=.30, notch=.05,
                     cup=.6, claw=.35, ruffle=.012, nr=2, seed=r.uniform(0, 6), r0=S * .03), petal_weave(9, r.random(), deep=.3, claw=.35))
    for i in range(4):
        f.add(petal3(M, (60 + i * 90) * D + j(.05), S * .98, S * .44, (90, 40, 14, 14), curl=70 + j(15), curl_at=.80, blunt=.28, notch=.03,
                     cup=.9, claw=.4, seed=r.uniform(0, 6), r0=S * .03), petal_weave(8, r.random(), deep=.3, claw=.35))
    for i in range(3):
        f.add(petal3(M, (30 + i * 120) * D, S * 1.0, S * .34, (90, 24, 0, -6), curl=20, curl_at=.86, blunt=.2, notch=0,
                     cup=1.2, claw=.5, seed=r.uniform(0, 6), r0=S * .02), petal_weave(6, r.random(), deep=.3, claw=.35))
    calyx(f, M, S, L=.50, W=.11, psi=(92, 84, 80, 100), curl=50, turn=20)
    f.put(sh, cx, cy, line=1.35)
    hip(sh, cx - .05 * S * np.cos(towards * D), cy - .09 * S * np.sin(towards * D), S * .095, towards)


def blossom(sh, cx, cy, size, lean=25, towards=60, seed=0, n=5, eye=True):
    """Small five-petalled flower."""
    r = np.random.default_rng(seed + 50)
    M = facing(lean * D, towards * D)
    f = Relief(sh.ss)
    S = size
    a0 = r.uniform(0, 6)
    for i in range(n):
        def tone(p, s=r.random()):
            t = np.where(p["V"] < .30 + .24 * tri(p["U"] * 1.0 + .5), 4., 7.)
            return np.where(p["back"], 5., t)
        f.add(petal3(M, a0 + i * 2 * np.pi / n + .05 * r.standard_normal(), S, S * .52, (50, 72, 86, 92), curl=25, curl_at=.85, blunt=.42,
                     notch=.10, cup=.4, claw=.25, seed=r.uniform(0, 6), r0=S * .05), tone)
    f.put(sh, cx, cy, halo=1.3, line=1.25, contour=0)
    if eye:
        t = np.linspace(0, 2 * np.pi, 80); q = np.linspace(0, 1, 40)[:, None]
        R = max(2.2, S * .17)
        off = M @ np.array([0, 0, S * .16])
        sh.splat(cx + off[0] + R * q * np.cos(t), cy + off[1] + R * q * np.sin(t), 7., halo=1.1)


def leaf(sh, pts, width, halo=1.5, **kw):
    fn, tone, c = leaf3(pts, width, **kw)
    f = Relief(sh.ss)
    f.add(fn, tone)
    f.put(sh, halo=halo)
    return c


def leaflet(sh, x, y, ang, L, W, light=True, halo=1.3):
    """plain small leaf for sprays: one half satin, one half lighter weave"""
    a = np.array([np.cos(ang), np.sin(ang)]); n = np.array([-a[1], a[0]])
    p = [np.array([x, y]), np.array([x, y]) + a * L * .5 + n * L * .10, np.array([x, y]) + a * L]
    from botany import bezier
    c = bezier(p, np.linspace(0, 1, 120))
    def tone(U, V, h):
        t = np.where((U > 0) == light, 7., 4.)
        return np.where((np.abs(U) * h < .62) & (V < .85), 1., t)
    sh.ribbon(*c, lambda v: np.maximum(W * np.sin(np.pi * v ** .7) ** .9, .7), tone, halo=halo)


def spray(sh, pts, n=5, size=18, ratio=.36, taper=.75, w=(1.5, 1.1), angle=52, light=True, end=True, start=.22):
    """thin stalk with pairs of leaflets, as on a rose leaf"""
    from botany import spline
    sh.line(pts, w[0], w[1])
    x, y, dx, dy = spline(pts)
    q = np.linspace(start, .93, n)
    for i, v in enumerate(q):
        k = int(v * (len(x) - 1)); a = np.arctan2(dy[k], dx[k]); s = size * (1 - (1 - taper) * v)
        for sd in (1, -1):
            leaflet(sh, x[k] + 1.5 * np.cos(a + sd * 1.2), y[k] + 1.5 * np.sin(a + sd * 1.2), a + sd * angle * D, s, s * ratio, light if sd > 0 else not light)
    if end:
        leaflet(sh, x[-1], y[-1], np.arctan2(dy[-1], dx[-1]), size * 1.05, size * ratio, light)


def tendril(sh, pts, turns=1.6, r=9, sign=1, w=(1.5, 1.0)):
    """thread-thin stalk that ends in a coil"""
    from botany import spline
    x, y, dx, dy = spline(pts)
    a = np.arctan2(dy[-1], dx[-1])
    t = np.linspace(0, 1, 60)
    rr = r * (1 - .80 * t)
    th = a - sign * np.pi / 2 + sign * 2 * np.pi * turns * t
    ox, oy = x[-1] + r * np.cos(a + sign * np.pi / 2), y[-1] + r * np.sin(a + sign * np.pi / 2)
    X = np.concatenate([x, (ox + rr * np.cos(th))[1:]]); Y = np.concatenate([y, (oy + rr * np.sin(th))[1:]])
    sh.ribbon(X, Y, np.gradient(X), np.gradient(Y), lambda v: w[0] + (w[1] - w[0]) * v, lambda U, V, h: np.full(U.shape, 7.), halo=1.2)


def posy(sh, pts, heads, size=14, seed=0, w=(1.7, 1.2), leaves=2):
    """A stalk that divides into small blossoms and round buds.
    heads: (x, y, size, lean, towards) or (x, y, r) for a closed bud."""
    from botany import spline
    x, y, dx, dy = spline(pts)
    n = len(x)
    for i, h in enumerate(heads):
        k = int(n * (.35 + .5 * i / max(1, len(heads))))
        a = np.arctan2(dy[k], dx[k])
        q = np.array([h[0], h[1]]); p0 = np.array([x[k], y[k]])
        mid = p0 + np.array([np.cos(a), np.sin(a)]) * np.hypot(*(q - p0)) * .55
        sh.line([p0, mid, q], w[1], 1.0, through=False)
    sh.line(pts, *w)
    for i in range(leaves):
        k = int(n * (.18 + .22 * i)); a = np.arctan2(dy[k], dx[k])
        leaflet(sh, x[k], y[k], a + (1 if i % 2 else -1) * 50 * D, size * 1.25, size * .36, i % 2 == 0)
    for i, h in enumerate(heads):
        if len(h) == 3:
            t = np.linspace(0, 2 * np.pi, 80); q = np.linspace(0, 1, 40)[:, None]
            X, Y = h[0] + h[2] * q * np.cos(t), h[1] + h[2] * q * np.sin(t)
            sh.splat(X, Y, np.where(X < h[0] + h[2] * .25, 7., 4.), halo=1.2)
        else:
            blossom(sh, h[0], h[1], h[2] * 1.3, h[3], h[4], seed + i)
