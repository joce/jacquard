"""One ribbon, 3200 cards, from the sea floor to the stars, never repeating.
Run: uv run python patterns/long_ribbon.py"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).parent))
from botany import Sheet, smooth, spline, tri, weave  # noqa: E402
from deck import check, write_deck  # noqa: E402
from garden import blossom, leaf, leaflet, posy, rose, spray, tulip  # noqa: E402
from presets import fill  # noqa: E402

W, H = 240, 3200
R = np.random.default_rng(1804)
pi = np.pi


def poly(sh, pts, tone=7., halo=1.4, contour=0.0):
    """straight-edged shape; tone number or f(x,y)"""
    ss = sh.ss
    p = np.array(pts, float)
    x0, y0 = np.floor(p.min(0)) - 3; x1, y1 = np.ceil(p.max(0)) + 3
    w, h = int((x1 - x0) * ss), int((y1 - y0) * ss)
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon([((a - x0) * ss, (b - y0) * ss) for a, b in p], fill=255)
    m = np.asarray(im) > 0
    yy, xx = np.nonzero(m)
    X, Y = x0 + (xx + .5) / ss, y0 + (yy + .5) / ss
    t = np.broadcast_to(tone(X, Y) if callable(tone) else tone, X.shape).astype(float)
    if contour:
        t = np.where(ndi.distance_transform_edt(m)[yy, xx] < contour * ss, 7., t)
    sh.splat(X, Y, t, halo=halo)


def disc(sh, x, y, r, tone=7., halo=1.3):
    t = np.linspace(0, 2 * pi, max(40, int(r * 6 * sh.ss * 1.7))); q = np.linspace(0, 1, max(12, int(r * sh.ss * 1.7)))[:, None]
    X, Y = x + r * q * np.cos(t), y + r * q * np.sin(t)
    sh.splat(X, Y, tone(X, Y) if callable(tone) else tone, halo=halo)


def polar(sh, x, y, f, tone=7., halo=1.3, rmax=None):
    """star-like shape: radius f(angle)"""
    t = np.linspace(0, 2 * pi, 900); r = f(t)
    q = np.linspace(0, 1, int(r.max() * sh.ss * 1.7) + 8)[:, None]
    X, Y = x + r * q * np.cos(t), y + r * q * np.sin(t)
    sh.splat(X, Y, tone(q * np.ones_like(t), t * np.ones_like(q)) if callable(tone) else tone, halo=halo)


def line(sh, pts, w=1.3, tone=7., halo=1.0, w1=None):
    sh.line(pts, w, w if w1 is None else w1, tone, halo)


# ------------------------------------------------------------------ the sea

def fish(sh, x, y, L, d=1, kind=0):
    T = lambda pts: [(x + d * a * L, y + b * L) for a, b in pts]
    fat = (.24, .34, .17)[kind % 3]
    fin = lambda X, Y: np.where(((X * .5 + Y) % 4) < 1.2, 3., 7.)
    fill(sh, T([(-.36, .0), (-.52, .10), (-.66, .24), (-.60, .02), (-.66, -.22), (-.52, -.09)]), fin, halo=1.2, contour=1)
    fill(sh, T([(-.12, fat * .7), (.0, fat * 1.45), (.20, fat * 1.35), (.24, fat * .7)]), fin, halo=1.2, contour=1)
    fill(sh, T([(-.05, -fat * .7), (-.10, -fat * 1.4), (.06, -fat * 1.2), (.12, -fat * .7)]), fin, halo=1.2, contour=1)

    def tone(X, Y):
        u, v = d * (X - x) / L, (Y - y) / L
        if kind % 3 == 0:
            a, b = u * L / 5, v * L / 4.2; row = np.floor(b); fx = (a + .5 * (row % 2)) % 1 - .5; fy = b % 1 - .5
            t = np.where(np.abs(np.hypot(fx + .45, fy) - .55) < .12, 3., 7.)
        elif kind % 3 == 1:
            t = np.where(np.abs(np.sin(u * 13)) < .42, 3., 7.)
        else:
            t = np.where(np.abs(v) < .035, 1., np.where(v > 0, 7., 5.))
        t = np.where(u > .27, 7., t)
        return np.where(np.abs(u - .25 + 1.6 * v * v) < .018, 1., t)
    fill(sh, T([(.5, 0), (.34, fat * .72), (.08, fat), (-.18, fat * .66), (-.40, .045), (-.40, -.045), (-.18, -fat * .66), (.08, -fat), (.34, -fat * .72)]), tone)
    disc(sh, x + d * .37 * L, y + .05 * L, max(1.7, .048 * L), 1., 0); disc(sh, x + d * .37 * L, y + .05 * L, max(.8, .02 * L), 7., 0)


def jelly(sh, x, y, r):
    for i in range(7):
        a = -.75 + 1.5 * i / 6
        ph = R.uniform(0, 6)
        q = np.linspace(0, 1, 6)
        line(sh, [(x + a * r * (1 - .25 * k) + 3.2 * np.sin(5 * k + ph) * k, y - 1 - k * r * (1.7 + .5 * np.cos(i * 2.2))) for k in q], 1.2, w1=.9)
    th = np.linspace(0, pi, 14)
    dome = [(x + r * np.cos(t), y + r * .95 * np.sin(t)) for t in th] + [(x - r * .66, y - 3), (x - r * .33, y + 1), (x, y - 3), (x + r * .33, y + 1), (x + r * .66, y - 3)]
    fill(sh, dome, lambda X, Y: np.where(np.abs(np.sin(np.arctan2(X - x, Y - y + r * .5) * 9)) < .22, 1., np.where(X < x, 7., 5.)))


def coral(sh, x, y, L, a=pi / 2, w=2.6, n=4):
    if n == 0 or L < 5:
        disc(sh, x, y, w + .9, 7., 0); return
    x1, y1 = x + L * np.cos(a), y + L * np.sin(a)
    for s in (-1, 1):
        coral(sh, x1, y1, L * R.uniform(.62, .82), a + s * R.uniform(.28, .55), max(1.2, w * .8), n - 1)
    sh.line([(x, y), ((x + x1) / 2 + R.normal(0, 1), (y + y1) / 2), (x1, y1)], w, w * .8, 7., 0)


def weed(sh, x, y, h, s=1, w=5):
    n = 7
    pts = [(x + s * 7 * np.sin(k * 1.35) * k / n, y + h * k / n) for k in range(n + 1)]
    xs, ys, dx, dy = spline(pts)
    for i, v in enumerate(np.linspace(.1, .96, int(h / 9))):
        k = int(v * (len(xs) - 1)); a = np.arctan2(dy[k], dx[k])
        leaflet(sh, xs[k], ys[k], a + (.7 if i % 2 else -.7), w * 2.9 * (1.1 - .5 * v), w * .72, i % 2 == 0)
    sh.line(pts, 1.6, 1.0)


def whale(sh, x, y, L):
    T = lambda pts: [(x + a * L, y + b * L) for a, b in pts]
    dark = lambda X, Y: np.where(Y - y > (-.055 + .10 * np.sin((X - x) / L * 3.2 + .3)) * L, np.where(((X - x) * .25 + (Y - y)) % 6 < 1.1, 4., 5.), 7.)

    def body(X, Y):
        u, v = (X - x) / L, (Y - y) / L
        belly = v < -.045 + .09 * u
        t = np.where(belly & (u > -.12), np.where((v * L * 1.0 + 3 * u * u * 8) % 5 < 1.3, 1., 7.), 5.)
        t = np.where(~belly & (((X * .35 + Y) % 8) < 1.6), 7., t)
        return np.where(np.abs(v + .045 - .09 * u) < .008, 1., t)
    fill(sh, T([(-.47, .10), (-.54, .20), (-.64, .27), (-.60, .17), (-.70, .13), (-.58, .09), (-.49, .05)]), lambda X, Y: np.where((X + Y) % 5 < 1.3, 3., 7.))
    fill(sh, T([(.50, .02), (.47, .12), (.33, .18), (.10, .19), (-.12, .14), (-.32, .09), (-.49, .10), (-.50, .06), (-.34, .0), (-.16, -.09), (.08, -.155), (.30, -.145), (.45, -.08)]), body)
    fill(sh, T([(.10, -.09), (.02, -.16), (-.07, -.28), (-.10, -.30), (-.02, -.15), (-.0, -.08)]), lambda X, Y: np.where((X - Y) % 5 < 1.3, 3., 7.))
    disc(sh, x + .345 * L, y + .035 * L, 2.6, 1., 0); disc(sh, x + .35 * L, y + .04 * L, 1.1, 7., 0)


def shell(sh, x, y, r):
    polar(sh, x, y, lambda t: r * np.where((t > .35) & (t < pi - .35), 1 + .05 * np.cos(18 * t), .28),
          lambda q, t: np.where(np.abs(np.sin(9 * t)) < .32, 1., np.where(np.abs(q - .7) < .05, 3., 7.)))


def bubbles(sh, x, y, n):
    for i in range(n):
        r = R.uniform(1.8, 4.2)
        X, Y = x + R.normal(0, 5), y + i * R.uniform(9, 13)
        disc(sh, X, Y, r); disc(sh, X, Y, max(0, r - 1.3), 1., 0)


def waves(sh, y0, rows, amp=6, per=48):
    for j in range(rows):
        y = y0 + j * 13
        ph = R.uniform(0, 2 * pi); p2 = R.uniform(0, 2 * pi)
        X = np.linspace(-6, W + 6, 700)
        Y = y + amp * np.sin(2 * pi * X / (per + 7 * j) + ph) + 2.0 * np.sin(2 * pi * X / 31 + p2)
        sh.ribbon(X, Y, np.gradient(X), np.gradient(Y), lambda v, k=j: 1.3 + 2.6 * (.5 + .5 * np.sin(v * W / (per + 7 * k) * 2 * pi + ph + 1.2)) ** 2, lambda U, V, h: np.where(U > .2, 5., 7.), halo=1.3)


def ship(sh, x, y, s):
    T = lambda pts: [(x + a * s, y + b * s) for a, b in pts]
    for mx, top in ((-26, 92), (2, 108), (28, 88)):
        line(sh, T([(mx, 10), (mx, top / 2), (mx, top)]), 1.4)
    line(sh, T([(40, 18), (52, 25), (66, 33)]), 1.3)
    line(sh, T([(66, 33), (48, 56), (28, 84)]), .8, halo=0)
    def sail(cx, y0, w0, w1, h):
        b = 5
        pts = [(cx - w0, y0), (cx - w0 * .4, y0 + 2.4), (cx + w0 * .5, y0 + 2.4), (cx + w0, y0), (cx + w1 + b * .9, y0 + h * .5), (cx + w1, y0 + h), (cx, y0 + h + .6), (cx - w1, y0 + h), (cx - w0 + b * .8, y0 + h * .5)]
        fill(sh, T(pts), lambda X, Y: np.where(X - x > (cx + w1 * .35 + 2 * np.sin((Y - y) * .4)) * s, 4., np.where(np.abs((X - x - cx * s) % (6 * s) - 3 * s) < .5, 5., 7.)), halo=1.3)
    for cx, k in ((-26, .92), (2, 1.08), (28, .84)):
        sail(cx, 24, 13 * k, 11.5 * k, 21 * k); sail(cx, 24 + 25 * k, 11 * k, 9.5 * k, 19 * k); sail(cx, 24 + 47 * k, 8.5 * k, 7 * k, 14 * k)
    poly(sh, T([(66, 32), (43, 24), (40, 48)]), 5., contour=1)
    for mx, top in ((-26, 92), (2, 108), (28, 88)):
        fill(sh, T([(mx, top), (mx - 7, top + 1.5), (mx - 15, top - 1), (mx - 9, top - 3.5), (mx, top - 4.5)]), 7. if False else (lambda X, Y: np.full(X.shape, 7.)), halo=1)
    def hull(X, Y):
        v = (Y - y) / s; u = (X - x) / s
        t = np.where(np.abs(v - 9) < 2.0, 1., 7.)
        t = np.where((np.abs(v - 9) < 1.6) & (((u + 60) % 9) < 4.6), 7., t)
        return np.where(v < 3, np.where(((X + 2 * Y) % 6) < 2, 3., 5.), t)
    fill(sh, T([(-46, 21), (-44, 12), (-38, 2), (-26, -5), (22, -5), (36, 2), (46, 16), (49, 22), (36, 18), (0, 15), (-32, 17)]), hull)


# ------------------------------------------------------------------ the land

def hill(sh, y0, amp, seed, tone, depth=70):
    """one rolling ground line, filled downwards over what lies behind"""
    r = np.random.default_rng(seed); a, b, c = r.uniform(0, 6, 3)
    f = lambda X: y0 + amp * np.sin(X / W * 2 * pi * .8 + a) + amp * .4 * np.sin(X / W * 2 * pi * 1.9 + b)
    X = np.linspace(-4, W + 4, 160)
    poly(sh, [(-4, y0 - depth)] + list(zip(X, f(X))) + [(W + 4, y0 - depth)], lambda x, y: tone(x, f(x) - y))
    return f


grass = lambda x, d: np.where(d < 1.5, 7., np.where((np.abs(((x + 4 * np.sin(d / 9)) % 7) - 3.5) < 1.1 * np.clip(1 - (d % 16) / 13, 0, 1)), 7., 1.))
furrow = lambda x, d: np.where(d < 1.5, 7., np.where((d + 3 * np.sin(x / 21)) % 10 < 3.6, 5., 1.))


def tree(sh, x, y, h, kind=0):
    line(sh, [(x, y), (x + .4, y + h * .3), (x, y + h * .5)], 1.9, w1=1.3)
    if kind == 0:                              # round crown of leaf clusters
        c = [(x + h * .27 * np.cos(a) * q, y + h * .62 + h * .30 * np.sin(a) * q) for q, a in zip(np.sqrt(R.random(26)), R.random(26) * 2 * pi)]
        for a, b in sorted(c, key=lambda p: -p[1]):
            r = h * .105
            polar(sh, a, b, lambda t: r * (1 + .16 * np.abs(np.sin(2.5 * t))), lambda q, t: np.where((np.cos(t - 2.5) * q > -.25), 7., 4.), halo=1.1)
    elif kind == 1:                            # poplar
        leafy = lambda X, Y: np.where(((Y * .9 + np.abs(X - x) * 1.3) % 7) < 1.6, 1., np.where(X < x, 7., 4.))
        fill(sh, [(x, y + h * .12), (x + h * .13, y + h * .35), (x + h * .11, y + h * .7), (x, y + h), (x - h * .11, y + h * .7), (x - h * .13, y + h * .35)], leafy)
    else:                                      # fir
        n = max(4, int(h / 11))
        for i in range(n):
            t = i / n; b = y + h * (.14 + .80 * t); w = h * .25 * (1 - t * .86); k = h * .30 * (1 - .4 * t)
            pts = [(x, b + k)] + [(x + w, b - 2)] + [(x + w * (1 - j / 3), b + (2.6 if j % 2 else -.5)) for j in range(1, 6)] + [(x - w, b - 2)]
            poly(sh, pts, lambda X, Y: np.where(X < x + .3, np.where((X - x + Y * .5) % 6 < 1.3, 4., 7.), np.where((x - X + Y * .5) % 6 < 1.5, 1., 4.)), halo=1.1)


def house(sh, x, y, w, h, roof=.8, church=False):
    poly(sh, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], lambda X, Y: np.where(X < x + w * .66, 7., 4.))
    if not church:
        poly(sh, [(x - 2, y + h), (x + w + 2, y + h), (x + w * .84, y + h + w * roof * .5), (x + w * .16, y + h + w * roof * .5)], lambda X, Y: np.where((Y - y) % 4 < 1.4, 1., np.where(((X + 3 * np.floor((Y - y) / 4)) % 6) < 1, 1., 5.)), contour=.9)
        poly(sh, [(x + w * .70, y + h + 3), (x + w * .82, y + h + 3), (x + w * .82, y + h + w * roof * .5 + 5), (x + w * .70, y + h + w * roof * .5 + 5)])
        for k in range(8):
            q = k / 7
            if k % 2 == 0: disc(sh, x + w * .76 + 5 * np.sin(q * 4), y + h + w * roof * .5 + 10 + 17 * q, 1.7 + 2.2 * q, 5., .8)
    else:
        poly(sh, [(x - 1.5, y + h), (x + w + 1.5, y + h), (x + w / 2, y + h + w * 2.4)], lambda X, Y: np.where(X < x + w / 2, 5., np.where((Y - y) % 4 < 1.5, 1., 4.)), contour=.9)
        q = y + h + w * 2.4
        line(sh, [(x + w / 2, q - 1), (x + w / 2, q + 4), (x + w / 2, q + 9)], 1.0); line(sh, [(x + w / 2 - 3, q + 5), (x + w / 2, q + 5), (x + w / 2 + 3, q + 5)], 1.0, halo=0)
    nx = max(1, int(w / 11)); ny = max(1, int(h / 14))
    for i in range(nx):
        for j in range(ny):
            cx, cy = x + w * (i + .5) / nx, y + h * (j + .55) / ny
            door = j == 0 and i == nx // 2
            a, b0, b1 = (2.6, y, cy + 3) if door else (2.1, cy - 3, cy + 3)
            poly(sh, [(cx - a, b0), (cx + a, b0), (cx + a, b1), (cx - a, b1)], 1., 0)


def windmill(sh, x, y, s):
    T = lambda pts: [(x + a * s, y + b * s) for a, b in pts]
    poly(sh, T([(-15, 0), (15, 0), (9, 46), (-9, 46)]), lambda X, Y: np.where(X < x + 3 * s, np.where((Y - y) % 8 < 1.4, 4., 7.), np.where((Y - y) % 8 < 1.4, 1., 4.)), contour=.9)
    fill(sh, T([(-10, 46), (10, 46), (7, 54), (0, 58), (-7, 54)]), lambda X, Y: np.where(X < x, 7., 5.))
    poly(sh, T([(-3, 0), (3, 0), (3, 10), (-3, 10)]), 1., 0); poly(sh, T([(-2, 25), (2, 25), (2, 31), (-2, 31)]), 1., 0)
    for k in range(4):
        a = .42 + k * pi / 2; c, z = np.cos(a), np.sin(a)
        P = lambda u, v: (x + s * (u * c - v * z), y + s * (48 + u * z + v * c))
        poly(sh, [P(9, 1), P(44, 1), P(44, 11), P(9, 9)], lambda X, Y: np.where((((X - x) * c + (Y - y - 48 * s) * z) % (6 * s) < 1.5) | (np.abs(-(X - x) * z + (Y - y - 48 * s) * c - 5.5 * s) < .8), 7., 1.), contour=1.1, halo=1.2)
        line(sh, [P(0, 0), P(22, 0), P(46, 0)], 1.4)
    disc(sh, x, y + 48 * s, 3.0)


def lighthouse(sh, x, y, s):
    T = lambda pts: [(x + a * s, y + b * s) for a, b in pts]
    for a in (-.32, 0, .32):
        for d in (-1, 1):
            t = a + (0 if d > 0 else pi)
            poly(sh, [(x + 12 * np.cos(t), y + 91 * s + 12 * np.sin(t)), (x + 62 * np.cos(t - .07), y + 91 * s + 62 * np.sin(t - .07)), (x + 62 * np.cos(t + .07), y + 91 * s + 62 * np.sin(t + .07))], 4.)
    poly(sh, T([(-12, 0), (12, 0), (7.5, 80), (-7.5, 80)]), lambda X, Y: np.where(((Y - y) / s / 14).astype(int) % 2 == 0, np.where(X < x + 3, 7., 5.), np.where(X < x + 3, 3., 1.)), contour=1.1)
    poly(sh, T([(-11, 80), (11, 80), (11, 84), (-11, 84)])); poly(sh, T([(-6, 84), (6, 84), (6, 98), (-6, 98)]), lambda X, Y: np.where((X - x) % 4 < 1.1, 1., 7.))
    fill(sh, T([(-9, 98), (9, 98), (5, 105), (0, 109), (-5, 105)]), lambda X, Y: np.where(X < x, 7., 4.))


def mountain(sh, x, y, w, h, seed):
    r = np.random.default_rng(seed)
    n = 9
    lx = [(x - w * (1 - i / n) + r.normal(0, w * .018), y + h * (i / n) ** 1.12 + r.normal(0, h * .02)) for i in range(n)]
    rx = [(x + w * (1 - i / n) * r.uniform(.9, 1.05), y + h * (i / n) ** 1.05 + r.normal(0, h * .02)) for i in range(n)][::-1]
    ridge = [(x + w * .30 * np.sin(3.1 * q + seed) * q, y + h * (1 - q)) for q in np.linspace(0, 1, 12)]
    rxf = lambda Y: np.interp(-Y, [-b for a, b in ridge], [a for a, b in ridge])
    snow = lambda X, Y: Y > y + h * (.60 + .07 * np.sin(X * .42) + .05 * np.sin(X * .9 + 1))

    def tone(X, Y):
        lit = X < rxf(Y)
        s1 = tri((X * .55 + Y * .8) / 13 + .3 * np.sin(Y / 17)); q = (y + h - Y) / h
        rock = np.where(lit, np.where(s1 < .22 + .25 * q, 3., 5.), np.where(s1 < .45, 1., 3.))
        return np.where(snow(X, Y), np.where(lit, 7., np.where(s1 < .3, 3., 5.)), rock)
    poly(sh, lx + [(x, y + h)] + rx, tone, contour=1.2)


# ------------------------------------------------------------------ the sky

def cloud(sh, x, y, s, seed):
    r = np.random.default_rng(seed)
    n = r.integers(4, 7)
    c = [(x + s * (i - (n - 1) / 2) * .62 + r.normal(0, s * .05), y + s * r.uniform(-.05, .28) * (1 if 0 < i < n - 1 else 0), s * r.uniform(.38, .60) * (1 if 0 < i < n - 1 else .72)) for i in range(n)]
    for a, b, q in sorted(c, key=lambda t: -t[1]):
        def tn(k, t):
            sp = (k * 2.1 - t / (2 * pi)) % 1
            return np.where((sp < .17) & (k > .18) & (k < .86), 1., np.where(np.sin(t) * k < -.45, 5., 7.))
        polar(sh, a, b, lambda t: np.full(t.shape, q), tn, halo=1.4)
    for j in range(3):
        w = s * (1.5 - .35 * j); X = x + r.normal(0, s * .2)
        line(sh, [(X - w, y - s * .52 - 6 * j), (X, y - s * .56 - 6 * j), (X + w, y - s * .52 - 6 * j)], 1.5, w1=1.0)


def swallow(sh, x, y, s, a=0.0, d=1):
    c, z = np.cos(a), np.sin(a)
    T = lambda pts: [(x + s * d * (u * c - v * z), y + s * (u * z + v * c)) for u, v in pts]
    tn = lambda X, Y: np.full(X.shape, 7.)
    fill(sh, T([(1.5, .1), (.4, .5), (-.6, 1.5), (-1.9, 2.3), (-1.0, .9), (-.5, .1)]), lambda X, Y: np.where((X + Y) % 4 < 1.2, 4., 7.), contour=1)
    fill(sh, T([(1.2, -.1), (.8, -.8), (.1, -1.7), (-1.0, -2.4), (-.4, -1.0), (-.3, -.1)]), lambda X, Y: np.where((X - Y) % 4 < 1.2, 4., 7.), contour=1)
    fill(sh, T([(2.5, .12), (1.9, .34), (.7, .36), (-.9, .16), (-2.7, .62), (-1.6, .02), (-2.8, -.42), (-.9, -.16), (.7, -.30), (1.9, -.16)]), tn)


def balloon(sh, x, y, r):
    """a Montgolfier: envelope in gores, festoons, gallery"""
    f = lambda v: r * np.sqrt(np.clip(1 - ((v - .58) / np.where(v > .58, .42, .62)) ** 2, 0, 1))      # half width at height v
    h = 2.35 * r
    for u in (-.55, -.2, .2, .55):
        line(sh, [(x + u * r * .72, y + .02 * h), (x + u * r * .5, y - .10 * h), (x + u * r * .36, y - .19 * h)], .9, halo=.8)
    poly(sh, [(x - r * .27, y - .19 * h), (x + r * .27, y - .19 * h), (x + r * .22, y - .29 * h), (x - r * .22, y - .29 * h)], lambda X, Y: np.where(((X + Y) % 5 < 1.5) | ((X - Y) % 5 < 1.5), 3., 7.), contour=1)
    v = np.linspace(0, 1, 60)

    def tone(X, Y):
        q = (Y - y) / h; u = np.clip((X - x) / np.maximum(f(q), 1), -1, 1)
        g = np.arcsin(u) / pi * 7
        k = np.floor(g + .5); fr = np.abs(g + .5 - k - .5) * 2
        t = np.where(k % 2 == 0, 7., 4.); t = np.where(fr > .90, 1., t)
        band = np.abs(q - .56) < .10
        t = np.where(band, np.where(np.abs(np.abs(q - .56) - .10) < .013, 1., 7.), t)
        su = (g * 1.0) % 1 - .5; sv = (q - .56) / .10
        t = np.where(band & (np.hypot(su * 2.0, sv) < .55), 1., t); t = np.where(band & (np.hypot(su * 2.0, sv) < .27), 7., t)
        fest = q - (.40 - .055 * np.sin(pi * ((g * .5 + .25) % 1)))
        t = np.where(np.abs(fest) < .014, 1., np.where((fest > 0) & (q < .46), 7., t))
        return np.where((u > .72) & (t > 5), 5., t)
    poly(sh, [(x - f(a), y + a * h) for a in v] + [(x + f(a), y + a * h) for a in v[::-1]], tone, contour=1.2)


def star(sh, x, y, r, n=8):
    p = lambda t: r * (.30 + .70 * np.abs(np.cos(n * t / 2)) ** 5)
    polar(sh, x, y, p, 7., halo=1.0)


def sun(sh, x, y, r):
    for i in range(24):
        a = 2 * pi * i / 24; L = r * (1.62 if i % 2 else 1.95)
        if i % 2:
            pts = [(x + np.cos(a) * r * q + 3.0 * np.sin(q * 9) * -np.sin(a), y + np.sin(a) * r * q + 3.0 * np.sin(q * 9) * np.cos(a)) for q in np.linspace(1.1, L / r, 6)]
            line(sh, pts, 2.2, w1=.9)
        else:
            poly(sh, [(x + 1.12 * r * np.cos(a - .10), y + 1.12 * r * np.sin(a - .10)), (x + L * np.cos(a), y + L * np.sin(a)), (x + 1.12 * r * np.cos(a + .10), y + 1.12 * r * np.sin(a + .10))], 7.)
    disc(sh, x, y, r, lambda X, Y: np.where(np.abs(np.hypot(X - x, Y - y) - r * .88) < .8, 1., np.where((X - x) * .8 - (Y - y) * .5 > r * (.42 + .10 * np.sin(np.arctan2(Y - y, X - x) * 22)), 5., 7.)))
    face(sh, x, y, r)


def face(sh, x, y, r):
    for s in (-1, 1):
        fill(sh, [(x + s * r * .15, y + r * .17), (x + s * r * .33, y + r * .27), (x + s * r * .52, y + r * .17), (x + s * r * .33, y + r * .09)], lambda X, Y: np.where(np.hypot(X - x - s * r * .33, Y - y - r * .18) < r * .085, 1., 7.), halo=1.2, contour=0)
        line(sh, [(x + s * r * .12, y + r * .34), (x + s * r * .34, y + r * .43), (x + s * r * .56, y + r * .33)], 1.2, 1., 0)
        disc(sh, x + s * r * .50, y - r * .16, r * .11, 4., 0)
    line(sh, [(x + r * .03, y + r * .22), (x - r * .05, y - r * .10), (x + r * .09, y - r * .13)], 1.0, 1., 0)
    line(sh, [(x - r * .28, y - r * .34), (x, y - r * .44), (x + r * .28, y - r * .34)], 1.4, 1., 0)
    line(sh, [(x - r * .12, y - r * .54), (x, y - r * .57), (x + r * .12, y - r * .54)], .9, 1., 0)


def moon(sh, x, y, r):
    t = np.linspace(-1.25, 1.25, 40)
    out = [(x - r * np.cos(a) * 1.0, y + r * np.sin(a)) for a in t]
    inn = [(x - r * .98 * np.cos(1.25) - r * .42 * (np.cos(a / 1.25 * pi / 2)) + 0, y + r * np.sin(1.25) * (a / 1.25)) for a in t[::-1]]
    poly(sh, out + inn, lambda X, Y: np.where(((X - x) * .5 + (Y - y)) % 9 < 1.6, 4., 7.), contour=1.3)


def comet(sh, x, y, L):
    for i in range(7):
        a = -2.55 + (i - 3) * .075; q = L * (1 - .10 * abs(i - 3))
        line(sh, [(x, y), (x + q * .5 * np.cos(a + .05), y + q * .5 * np.sin(a + .05)), (x + q * np.cos(a), y + q * np.sin(a))], 2.0, w1=.8)
    star(sh, x, y, 13, 8); disc(sh, x, y, 5.5)


def planet(sh, x, y, r):
    t = np.linspace(0, 2 * pi, 700)
    def ring(part):
        for q, w in ((1.75, 1.5), (2.1, 1.1)):
            m = part(t)
            X, Y = q * r * np.cos(t[m]), q * r * .30 * np.sin(t[m]); c, s = np.cos(.35), np.sin(.35)
            X, Y = x + c * X - s * Y, y + s * X * 1 + c * Y
            sh.ribbon(X, Y, np.gradient(X), np.gradient(Y), lambda v: np.full(v.shape, w), lambda U, V, h: np.full(U.shape, 7.), halo=1.1)
    ring(lambda t: (t > 0) & (t < pi))
    disc(sh, x, y, r, lambda X, Y: np.where(((Y - y) - .37 * (X - x)) % 9 < 2.6, 3., np.where(X < x + r * .35, 7., 5.)))
    ring(lambda t: (t > pi) & (t < 2 * pi))


def constellation(sh, pts, links):
    for a, b in links:
        p, q = np.array(pts[a][:2], float), np.array(pts[b][:2], float)
        line(sh, [p, (p + q) / 2, q], .9, 5., .8)
    for x, y, r in pts:
        star(sh, x, y, r, 8 if r > 6 else 5)


# ------------------------------------------------------------------ the journey

def draw(ss=3):
    sh = Sheet(W, H, ss, wrap=(False, True))
    # sea floor
    for x, h, s in ((18, 118, 1), (34, 84, -1), (216, 132, -1), (198, 92, 1), (118, 66, 1)):
        weed(sh, x, 30, h, s)
    coral(sh, 74, 34, 19, pi / 2 + .1, 3.0, 5); coral(sh, 158, 34, 21, pi / 2 - .1, 3.0, 5)
    hill(sh, 40, 5, 1, lambda x, d: np.where(d < 1.5, 7., np.where((d + 2.6 * np.sin(x / 13) + 1.5 * np.sin(x / 5.1)) % 9 < 2.4, 5., 1.)), 46)
    polar(sh, 112, 22, lambda t: 13 * (.42 + .58 * np.abs(np.cos(2.5 * t)) ** 1.6), lambda q, t: np.where((np.abs(np.sin(2.5 * t)) < .10) & (q < .85), 1., 7.))
    shell(sh, 44, 14, 14); shell(sh, 182, 12, 17); shell(sh, 222, 20, 10)
    for x, y, L, d, k in ((58, 186, 46, 1, 0), (176, 170, 38, -1, 1), (128, 214, 28, 1, 2), (98, 232, 28, 1, 2), (140, 243, 28, 1, 2), (112, 262, 28, 1, 2), (194, 262, 62, -1, 0), (44, 292, 52, 1, 1),
                          (52, 432, 34, 1, 2), (24, 452, 34, 1, 2), (64, 470, 34, 1, 2), (188, 470, 56, -1, 1)):
        fish(sh, x, y, L, d, k)
    jelly(sh, 160, 372, 27); jelly(sh, 78, 392, 18); jelly(sh, 206, 402, 15)
    whale(sh, 122, 590, 178)
    bubbles(sh, 206, 612, 7); bubbles(sh, 20, 500, 5); bubbles(sh, 98, 296, 5)
    fish(sh, 54, 694, 40, 1, 0); fish(sh, 178, 700, 48, -1, 2); fish(sh, 112, 722, 30, 1, 1); fish(sh, 214, 520, 34, -1, 0)
    # surface and ship
    ship(sh, 112, 846, 1.28)
    waves(sh, 762, 7)
    for x, y, s in ((204, 968, 8), (26, 960, 6.5), (214, 930, 5)):
        swallow(sh, x, y, s, .25, -1 if x > 100 else 1)
    waves(sh, 1006, 3, 5)
    # shore, village
    lighthouse(sh, 196, 1074, .84)
    hill(sh, 1088, 9, 3, lambda x, d: np.where(d < 1.5, 7., np.where(((x * .9 + 2 * d) % 17 < 3) | ((x * .7 - d) % 23 < 2.6), 4., 1.)), 44)
    house(sh, 22, 1094, 40, 26); house(sh, 74, 1096, 30, 38); tree(sh, 122, 1094, 56, 0); tree(sh, 146, 1092, 38, 0)
    hill(sh, 1180, 9, 7, furrow, 24)
    house(sh, 104, 1186, 20, 50, church=True); house(sh, 128, 1186, 42, 24); house(sh, 50, 1182, 44, 28); tree(sh, 28, 1176, 74, 1); tree(sh, 12, 1174, 58, 1); tree(sh, 196, 1182, 66, 0); tree(sh, 224, 1184, 46, 0)
    # windmill hill and meadow
    hill(sh, 1318, 10, 9, furrow, 22)
    windmill(sh, 72, 1322, 1.35); tree(sh, 168, 1322, 60, 1); tree(sh, 186, 1322, 78, 1); tree(sh, 204, 1322, 64, 1); tree(sh, 142, 1322, 40, 0)
    hill(sh, 1462, 6, 11, grass, 26)
    for x, y, h in ((36, 1452, 84), (206, 1450, 92), (122, 1452, 66)):
        sh.stem([(x, y), (x + 4, y + h * .5), (x, y + h)], 2.2, 1.7)
        leaf(sh, [(x + 2, y + 12), (x + 20, y + 26), (x + 30, y + 54)], 9, seed=x / 100); leaf(sh, [(x + 2, y + 20), (x - 16, y + 34), (x - 24, y + 58)], 9, seed=x / 77)
    tulip(sh, 36, 1534, 66, towards=88, seed=2); rose(sh, 206, 1562, 40, seed=5); tulip(sh, 122, 1516, 56, towards=95, seed=6)
    posy(sh, [(80, 1456), (82, 1490), (76, 1520), (80, 1566)], [(80, 1572, 13, 25, 90), (62, 1540, 11, 30, 150), (98, 1548, 11, 30, 20), (66, 1562, 4)], seed=31)
    posy(sh, [(164, 1454), (162, 1486), (168, 1510), (162, 1548)], [(162, 1556, 12, 25, 90), (148, 1528, 10, 30, 150), (178, 1522, 10, 30, 20)], seed=41)
    for x, y, a in ((126, 1610, .5), (54, 1632, 2.4)):         # butterflies
        for s in (-1, 1):
            leaflet(sh, x, y, a + s * 1.0, 21, 7.5, s > 0); leaflet(sh, x, y, a + s * 2.0, 15, 5.5, s > 0)
        line(sh, [(x - 7 * np.cos(a), y - 7 * np.sin(a)), (x, y), (x + 9 * np.cos(a), y + 9 * np.sin(a))], 1.5)
    # forest
    for k, (y, n, lo, hi) in enumerate(((1800, 6, 60, 84), (1750, 6, 74, 100), (1690, 5, 92, 124))):
        for i in R.permutation(n):
            tree(sh, (i + .5 + R.uniform(-.2, .2)) * W / n, y + R.uniform(-5, 5), R.uniform(lo, hi), 2)
    hill(sh, 1694, 6, 13, grass, 22)
    # mountains stand behind, so they are drawn on what is still ground
    back = Sheet(W, H, ss, wrap=(False, True))
    mountain(back, 176, 1850, 130, 250, 5); mountain(back, 56, 1840, 118, 190, 2); mountain(back, 226, 1836, 96, 130, 4); mountain(back, 122, 1830, 92, 104, 3)
    free = ~ndi.binary_dilation(sh.fig, iterations=4); free[:, :] &= (np.arange(H * ss)[:, None] > 1700 * ss)
    m = back.fig & free; sh.tone[m] = back.tone[m]; sh.fig |= m
    # sky
    for i, (x, y, s) in enumerate(((58, 2098, 30), (196, 2150, 26), (118, 2210, 24), (40, 2420, 28), (204, 2392, 30), (150, 2580, 26), (34, 2560, 20))):
        cloud(sh, x, y, s, 60 + i)
    for x, y, s, a, d in ((40, 2180, 8, .3, 1), (66, 2262, 7, .2, 1), (26, 2226, 6.5, .4, 1), (212, 2226, 7, .3, -1), (64, 2496, 7, .1, 1), (100, 2516, 6, .3, 1), (206, 2480, 7.5, .5, -1)):
        swallow(sh, x, y, s, a, d)
    balloon(sh, 122, 2310, 48)
    sun(sh, 120, 2704, 37)
    # night
    moon(sh, 92, 2866, 38)
    planet(sh, 176, 2944, 15); comet(sh, 176, 3088, 118)
    constellation(sh, [(24, 3010, 6), (48, 3030, 7), (70, 3024, 6), (92, 3012, 6), (102, 2990, 7), (134, 2996, 6), (140, 3024, 7)], [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 3)])
    constellation(sh, [(40, 3128, 7), (66, 3110, 6), (88, 3132, 8), (112, 3116, 6), (132, 3140, 7)], [(0, 1), (1, 2), (2, 3), (3, 4)])
    taken = ndi.binary_dilation(sh.fig, iterations=8 * ss)
    n = 0
    while n < 62:
        x, y = R.uniform(8, W - 8), 2770 + 420 * R.random() ** .8
        r = R.choice([2.2, 3.2, 4.6, 6.6], p=[.42, .32, .18, .08])
        yy, xx = int(y * ss), int(x * ss)
        if taken[yy, xx]:
            continue
        star(sh, x, y, r, R.choice([4, 5, 8])) if r > 3 else disc(sh, x, y, r * .75)
        q = int((r + 7) * ss); taken[max(0, yy - q):yy + q, max(0, xx - q):xx + q] = True; n += 1
    return sh


SHUTTLES = [("Deep sea", "#10233F"), ("Sea", "#1C6474"), ("Meadow", "#4C6B45"), ("Sky", "#6E9FBC"), ("Evening", "#B07A86"), ("Night", "#1B1D44")]
# (card, shuttle): from here on this colour; between two of them the picks alternate
SCHEDULE = [(0, 0), (330, 1), (1010, 2), (1830, 3), (2600, 4), (2800, 5), (3170, 0)]


def shuttles():
    out = np.zeros(H, int); mix = 72
    bay = np.array([0, 4, 2, 6, 1, 5, 3, 7])
    for (a, s0), (b, s1) in zip([(0, 0)] + SCHEDULE, SCHEDULE):
        p = np.arange(H); f = (p - (b - mix / 2)) / mix
        out = np.where(p >= b - mix / 2, np.where(f * 8 > bay[p % 8] + .5, s1, out), out)
    return out


def main():
    sh = draw()
    lv, kd, fg = sh.point_paper()
    out = Path(__file__).parents[1] / "build" / "patterns"
    np.save(out / "ribbon_levels.npy", lv)
    holes = weave(lv, kd)
    f = write_deck("long-ribbon", "From the sea floor to the stars", "3,200 cards, one journey, no repeat. The loom sets a limit to the width of a picture, never to its length.",
                   holes, repeats=1, warp="#F3E3B8", shuttles=SHUTTLES, shuttle=shuttles())
    print(check(f)[1])


if __name__ == "__main__":
    main()
