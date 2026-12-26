"""Small and middle-sized decks for the app, from plain weave to birds.
Run: uv run python patterns/presets.py [slug ...]"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).parent))
from binding import damask, limit_floats, weave_levels  # noqa: E402
from botany import Sheet, smooth, spline, tri, weave  # noqa: E402
from deck import check, write_deck, write_index  # noqa: E402
from garden import blossom, leaf, leaflet, posy, spray, tendril  # noqa: E402

ORDER = ["flowers-and-leaves", "little-flower", "plain-weave", "twill", "satin", "herringbone", "diamonds",
         "checker-damask", "hearts", "ribbon-stripes", "letters", "birds", "portrait", "long-ribbon"]
P = lambda n: np.arange(n)[:, None]
HK = lambda n: np.arange(n)[None, :]
MADE = {}


def preset(f):
    MADE[f.__name__.replace("_", "-")] = f
    return f


def mask_from_art(art):
    return np.array([[c == "#" for c in l] for l in art.strip().splitlines()])[::-1]


@preset
def plain_weave():
    return write_deck("plain-weave", "Plain weave", "Two cards, over and under: the oldest cloth there is.",
                      (P(2) + HK(8)) % 2, repeats=20, warp="#E9DFC6", shuttles=[("Slate", "#4C6272")])


@preset
def twill():
    return write_deck("twill", "Twill", "Each card moves the same holes one thread to the right, so a diagonal line climbs the cloth.",
                      (HK(8) - P(4)) % 4 < 2, repeats=20, warp="#E9DFC6", shuttles=[("Indigo", "#26355E")])


@preset
def satin():
    return write_deck("satin", "Satin", "One hole in eight, scattered so that no line shows: the long floats make silk shine.",
                      weave_levels(np.ones((8, 8), int)), repeats=20, warp="#E3A93B", shuttles=[("Sea green", "#1F6B63")])


@preset
def herringbone():
    h = HK(16)
    a = (h - P(4)) % 4 < 2
    b = (h + P(4) + 1) % 4 < 2
    return write_deck("herringbone", "Herringbone", "A twill that turns back every eight threads. Still only four cards.",
                      np.where(h < 8, a, b), repeats=12, warp="#D8CDB4", shuttles=[("Walnut", "#4A3426")])


@preset
def diamonds():
    H = 24
    n = 2 * H - 2
    y = np.abs((np.arange(n) - (H - 1)))[:, None]          # 0 on the middle line
    x = (H - 1) - HK(H)                                    # 0 on the turning thread
    d = x + y
    ring = np.isin(d, [0, 1, 5, 6, 7, 8, 9, 13, 14, 18, 19, 20, 21, 22])
    spot = (np.abs(x - (H - 1)) + np.abs(y - (H - 1))) <= 1
    return write_deck("diamonds", "Diamonds", "A point tie: the hooks count up and then back down, so half a diamond on the cards weaves a whole one.",
                      limit_floats(ring | spot, 9, "point"), tie="point", repeats=5, warp="#E8E2D2", shuttles=[("Violet", "#51376F")])


@preset
def checker_damask():
    m = ((P(32) // 16) + (HK(32) // 16)) % 2
    return write_deck("checker-damask", "Checker damask", "The same two threads everywhere. Only the satin turns over; colour and light do the rest.",
                      damask(m, step=5), repeats=8, warp="#EADFC4", shuttles=[("Dove grey", "#8A8779")])


@preset
def hearts():
    def heart(cx, cy, s):
        y, x = np.mgrid[0:48 * 4, 0:40 * 4] / 4 + .125
        out = np.zeros((48, 40), bool)
        for ox in (-40, 0, 40):
            for oy in (-48, 0, 48):
                u, v = (x - cx - ox) / s, (y - cy - oy) / s + .12
                f = (u * u + v * v - 1) ** 3 - u * u * v ** 3 * 1.15 < 0
                out |= f.reshape(48, 4, 40, 4).mean((1, 3)) >= .5
        return out
    a, b = heart(20, 24, 12.5), heart(20, 24, 7.5)
    m = (a & ~ndi.binary_dilation(b, iterations=1)) | ndi.binary_erosion(b)
    m |= heart(0, 0, 5.2)
    return write_deck("hearts", "Hearts", "A drawn shape needs tying down: look for the small stitches inside each heart.",
                      damask(m, step=3), repeats=6, warp="#F0C9C4", shuttles=[("Plum", "#5B2A4E")])


@preset
def ribbon_stripes():
    """bands of different height in four colours, each with its own small motif"""
    H = 48
    shut = [("Ink", "#22304F"), ("Sea green", "#2F7F74"), ("Rose", "#C77C8E"), ("Sky", "#7FA9C9")]
    rows, sh = [], []

    def band(mask, s):
        rows.append(np.asarray(mask, bool)); sh.extend([s] * len(mask))

    def sheet(h, f):
        y, x = np.mgrid[0:h * 4, 0:H * 4] / 4 + .125
        return f(x, y).reshape(h, 4, H, 4).mean((1, 3)) >= .5
    solid = lambda n, v: np.full((n, H), v)
    dist = lambda a, c, per: np.abs((a - c + per / 2) % per - per / 2)

    def daisies(x, y):
        u, v = (x % 24) - 12, y - 14
        r, a = np.hypot(u, v), np.arctan2(v, u)
        fl = (r < 6.6 + 3.6 * np.abs(np.cos(3 * a + np.pi / 2))) & ~((r > 2.3) & (r < 3.6)) & ~((np.abs(np.sin(3 * a)) < .10) & (r > 3))
        dot = np.hypot(dist(x, 0, 24), v) < 2.6
        return fl | dot

    def wave(x, y):
        c = 10 + 5 * np.sin(2 * np.pi * x / 48)
        leafs = np.zeros(x.shape, bool)
        for k in range(8):
            px = 3 + 6 * k; py = 10 + 5 * np.sin(2 * np.pi * px / 48); s = 1 if k % 2 else -1
            u, v = (x - px + 24) % 48 - 24, (y - py) * s
            uu, vv = u * .8 - v * .6 + 0, u * .6 + v * .8
            leafs |= (np.abs(uu) < 1.9 * np.sin(np.pi * np.clip(vv / 7.5, 0, 1))) & (vv > 0) & (vv < 7.5)
        return (np.abs(y - c) < 1.2) | leafs

    pearls = lambda x, y: np.hypot(dist(x, 4, 8), y - 4) < 2.7
    chev = lambda x, y: (np.abs(dist(x, 0, 16) + y) % 8) < 4
    order = [(solid(4, 1), 0), (sheet(8, pearls), 0), (solid(4, 1), 0),
             (sheet(20, wave), 1), (solid(4, 1), 1),
             (sheet(16, chev), 3), (solid(4, 1), 2),
             (sheet(28, daisies), 2), (solid(4, 1), 2),
             (sheet(16, chev)[::-1], 3), (solid(4, 1), 1),
             (sheet(20, wave)[::-1], 1)]
    for m, s in order:
        band(m, s)
    m = np.concatenate(rows)
    pad = -len(m) % 8
    m = np.concatenate([m, np.ones((pad, H), bool)]); sh += [1] * pad
    return write_deck("ribbon-stripes", "Four shuttles", "The cards never change the colour. The weaver does, by picking up another shuttle: here there are four.",
                      damask(m), repeats=6, warp="#F1E6C8", shuttles=shut, shuttle=sh)


# ---------------------------------------------------------------- letters

def glyph(ch, ss=6):
    """Roman capitals from thick and thin strokes, 40 high; returns mask, y up."""
    T, t, HH = 6.4, 2.6, 40
    W = dict(A=34, B=28, C=31, D=32, E=26, F=25, G=33, H=33, I=13, J=19, K=32, L=25, M=39, N=34, O=34, P=27, Q=34, R=31, S=25,
             T=31, U=33, V=33, W=46, X=33, Y=32, Z=28).get(ch, 34)
    im = Image.new("L", (W * ss, HH * ss), 0); d = ImageDraw.Draw(im)
    X = lambda v: v * ss
    Y = lambda v: (HH - v) * ss

    def bar(x0, y0, x1, y1, w):
        """slanted or straight stroke with level ends, w = level width"""
        if y0 == y1:
            d.rectangle([X(x0), Y(y0 + w / 2), X(x1), Y(y0 - w / 2)], fill=255)
        else:
            d.polygon([(X(x0 - w / 2), Y(y0)), (X(x0 + w / 2), Y(y0)), (X(x1 + w / 2), Y(y1)), (X(x1 - w / 2), Y(y1))], fill=255)

    def serif(x, y, w=11):
        y = 1.2 if y == 0 else HH - 1.2
        d.rectangle([X(x - w / 2), Y(y + 1.3), X(x + w / 2), Y(y - 1.3)], fill=255)

    def bowl(cx, cy, rx, ry, a0=0, a1=360, thick=T, thin=t):
        """ring thick at the sides, thin at top and bottom, between angles a0..a1"""
        n = 200
        a = np.radians(np.linspace(a0, a1, n))
        out = [(X(cx + rx * np.cos(q)), Y(cy + ry * np.sin(q))) for q in a]
        inn = [(X(cx + (rx - thick) * np.cos(q)), Y(cy + (ry - thin) * np.sin(q))) for q in a[::-1]]
        d.polygon(out + inn, fill=255)

    L, R, C = 5.5, W - 5.5, W / 2
    if ch == "A":
        bar(4.5, 0, C - 1.5, 40, t); bar(W - 7, 0, C, 40, T); bar(9, 13, W - 10, 13, t); serif(5, 0, 10); serif(W - 6.5, 0, 12)
    elif ch in "BPR":
        bar(L + 1.5, 0, L + 1.5, 40, T); serif(L + 1.5, 0); serif(L + 1.5, 40)
        bx = W - 13 if ch != "B" else W - 12
        bar(L, 38.7, bx, 38.7, t); bar(L, 20, bx, 20, t); bowl(bx, 29.3, 10.5, 10.7, -90, 90)
        if ch == "B": bar(L, 1.3, bx, 1.3, t); bowl(bx - .5, 10.6, 12.5, 10.7, -90, 90)
        if ch == "R": bar(W - 7, 0, bx - 2, 20, T); serif(W - 5.5, 0, 9)
    elif ch in "CG":
        bowl(C + 1, 20, C - 1, 20, 42, 318); bar(W - 3.6, 28, W - 3.6, 39, t)
        if ch == "C": bar(W - 3.6, 4, W - 3.6, 12, t)
        else: bar(W - 6.5, 1.5, W - 6.5, 17, T); serif_y = 17; d.rectangle([X(W - 13), Y(18.3), X(W - .5), Y(15.7)], fill=255)
    elif ch == "D":
        bar(L + 1.5, 0, L + 1.5, 40, T); serif(L + 1.5, 0); serif(L + 1.5, 40)
        bar(L, 38.7, 13, 38.7, t); bar(L, 1.3, 13, 1.3, t); bowl(12, 20, W - 12.5, 20, -90, 90)
    elif ch in "EF":
        bar(L + 1.5, 0, L + 1.5, 40, T); serif(L + 1.5, 0); serif(L + 1.5, 40)
        bar(L, 38.7, W - 1.5, 38.7, t); bar(W - 2.8, 31, W - 2.8, 40, t); bar(L, 21, W - 8, 21, t); bar(W - 8.5, 16.5, W - 8.5, 25.5, t)
        if ch == "E": bar(L, 1.3, W - .5, 1.3, t); bar(W - 1.8, 0, W - 1.8, 10, t)
    elif ch == "H":
        for x in (L + 1.5, R - 1.5): bar(x, 0, x, 40, T); serif(x, 0); serif(x, 40)
        bar(L, 20.5, R, 20.5, t)
    elif ch == "I":
        bar(C, 0, C, 40, T); serif(C, 0, 12); serif(C, 40, 12)
    elif ch == "J":
        bar(W - 6.5, 9, W - 6.5, 40, T); serif(W - 6.5, 40, 12); bowl(W - 12.3, 9, 9, 9, 180, 360, T, t); d.ellipse([X(1.5), Y(14), X(8), Y(7.5)], fill=255)
    elif ch == "K":
        bar(L + 1.5, 0, L + 1.5, 40, T); serif(L + 1.5, 0); serif(L + 1.5, 40)
        bar(L + 3, 15, W - 7, 40, t); bar(W - 6.5, 0, L + 9, 22, T); serif(W - 7, 40, 11); serif(W - 6, 0, 12)
    elif ch == "L":
        bar(L + 1.5, 0, L + 1.5, 40, T); serif(L + 1.5, 0); serif(L + 1.5, 40); bar(L, 1.3, W - .5, 1.3, t); bar(W - 1.8, 0, W - 1.8, 11, t)
    elif ch == "M":
        bar(5, 0, 5, 40, t); bar(W - 6.5, 0, W - 6.5, 40, T); bar(C - .5, 1, 7, 40, T); bar(C - .5, 1, W - 8, 40, t)
        serif(5, 0, 9); serif(W - 6.5, 0, 12); serif(5, 40, 9); serif(W - 6, 40, 11)
    elif ch == "N":
        bar(5, 0, 5, 40, t); bar(W - 5, 0, W - 5, 40, t); bar(W - 7, 0, 7.5, 40, T); serif(5, 0, 9); serif(W - 5, 40, 9); serif(5, 40, 9)
    elif ch in "OQ":
        bowl(C, 20, C - .5, 20)
        if ch == "Q": bar(W - 3, 0, C - 1, 12, T)
    elif ch == "S":
        bowl(C, 29.6, 10.8, 10.4, 40, 270, T, t); bowl(C, 10.4, 11.5, 10.4, -140, 90, T, t)
        bar(C - 6, 23, C + 6, 17, T); bar(W - 3, 29, W - 3, 39, t); bar(3, 1, 3, 11, t)
    elif ch == "T":
        bar(C, 0, C, 40, T); serif(C, 0, 13); bar(1, 38.7, W - 1, 38.7, t); bar(2, 30, 2, 40, t); bar(W - 2, 30, W - 2, 40, t)
    elif ch == "U":
        bar(L + 1, 12, L + 1, 40, T); bar(W - 5, 12, W - 5, 40, t); serif(L + 1, 40, 11); serif(W - 5, 40, 9)
        bowl((L - 2.2 + W - 3.7) / 2, 12, (W - 3.7 - L + 2.2) / 2, 12, 180, 360, 4.5, t)
    elif ch == "V":
        bar(C, 0, 6, 40, T); bar(C + .5, 0, W - 5, 40, t); serif(6.5, 40, 12); serif(W - 5, 40, 9)
    elif ch == "W":
        a = W / 4
        bar(a + 2, 0, 6, 40, T); bar(a + 2.5, 0, C, 40, t); bar(3 * a + 1.5, 0, C, 40, T); bar(3 * a + 2, 0, W - 4.5, 40, t); serif(6.5, 40, 12); serif(W - 4.5, 40, 8); serif(C, 40, 9)
    elif ch == "X":
        bar(W - 7, 0, 7, 40, T); bar(5, 0, W - 5, 40, t); serif(5, 0, 9); serif(W - 6.5, 0, 12); serif(7, 40, 12); serif(W - 5, 40, 9)
    elif ch == "Y":
        bar(C, 19, 6, 40, T); bar(C + 1, 19, W - 5, 40, t); bar(C, 0, C, 20, T); serif(C, 0, 12); serif(6.5, 40, 12); serif(W - 5, 40, 9)
    elif ch == "Z":
        bar(5.5, 1, W - 5.5, 39, T); bar(2, 38.7, W - 2, 38.7, t); bar(1.5, 1.3, W - 1, 1.3, t); bar(3, 30, 3, 40, t); bar(W - 2.2, 0, W - 2.2, 10, t)
    a = np.asarray(im)[::-1] > 127
    return a.reshape(HH, ss, W, ss).mean((1, 3)) >= .5


@preset
def letters():
    H = 240
    rows = ["ABCDE", "FGHIJK", "LMNOP", "QRSTU", "VWXYZ"]
    gap, margin = 5, 16
    line = 40 + 16
    n = len(rows) * line + 2 * 24
    n += -n % 8
    m = np.zeros((n, H), bool)
    y = n - 24 - 8 - 40
    for r in rows:
        g = [glyph(c) for c in r]
        w = sum(a.shape[1] for a in g)
        sp = (H - 2 * margin - w) / (len(g) - 1)
        x = float(margin)
        for a in g:
            m[y:y + 40, int(x):int(x) + a.shape[1]] |= a; x += a.shape[1] + sp
        y -= line
    # border as on a sampler: leaves on a running stem, joining across the loop
    for y0 in (0, n - 20):
        yy, xx = np.mgrid[0:20 * 4, 0:H * 4] / 4 + .125
        c = 10 + 4.5 * np.sin(2 * np.pi * xx / 48)
        b = np.abs(yy - c) < 1.15
        for k in range(20):
            px = 12 * k + 6; py = 10 + 4.5 * np.sin(2 * np.pi * px / 48); s = 1 if k % 2 else -1
            u, v = (xx - px + H / 2) % H - H / 2, (yy - py) * s
            uu, vv = u * .75 - v * .66, u * .66 + v * .75
            b |= (np.abs(uu) < 2.6 * np.sin(np.pi * np.clip(vv / 11, 0, 1))) & (vv > 0) & (vv < 11)
        m[y0:y0 + 20] |= b.reshape(20, 4, H, 4).mean((1, 3)) >= .5
    return write_deck("letters", "Alphabet", "Twenty-six capitals on 328 cards. Change the cards and you change the words.",
                      damask(m), repeats=2, warp="#F0E4C4", shuttles=[("Bottle green", "#1F4A3A")])


# ---------------------------------------------------------------- birds

def fill(sh, pts, tone, halo=1.5, contour=1.3):
    """closed smooth outline through points, filled; tone(x, y) in threads"""
    ss = sh.ss
    p = np.array(list(pts) + [pts[0]], float)
    from scipy.interpolate import CubicSpline
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T) ** .6)])
    c = CubicSpline(s, p, bc_type="periodic")(np.linspace(0, s[-1], 500))
    x0, y0 = np.floor(c.min(0)) - 4; x1, y1 = np.ceil(c.max(0)) + 4
    w, h = int((x1 - x0) * ss), int((y1 - y0) * ss)
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).polygon([((a - x0) * ss, (b - y0) * ss) for a, b in c], fill=255)
    m = np.asarray(im) > 0
    yy, xx = np.nonzero(m)
    X, Y = x0 + (xx + .5) / ss, y0 + (yy + .5) / ss
    t = np.broadcast_to(tone(X, Y), X.shape).astype(float)
    if contour:
        t = np.where(ndi.distance_transform_edt(m)[yy, xx] < contour * ss, 7., t)
    sh.splat(X, Y, t, halo=halo)


def feather(sh, pts, w, tone=(7, 5), halo=1.2, barbs=9, quill=True, fat=.55, root=0.0):
    """long feather on a curved quill"""
    x, y, dx, dy = spline(pts)
    L = np.hypot(np.diff(x), np.diff(y)).sum()

    def f(U, V, h):
        q = ((V - .22 * np.abs(U) * w / L * 4) * barbs) % 1
        t = np.where(U > 0, tone[0], tone[1]).astype(float)
        t = np.where((q < .22) & (np.abs(U) > .35), np.maximum(t - 3, 1), t)
        return np.where((np.abs(U) * h < .6) & (V < .9), 1., t) if quill else t
    sh.ribbon(x, y, dx, dy, lambda v: np.maximum(w * root * (1 - v), w * np.sin(np.pi * np.clip(v, 0, 1) ** (1 / fat) * .5 + .0) ** .6 * np.sqrt(np.clip(1.0001 - v ** 6, 0, 1))).clip(.8), f, halo=halo)


def bird(sh, ox=0.0, oy=0.0, k=1.0):
    """Bird of paradise on a branch, looking right. (ox,oy) = its feet."""
    q = lambda pts: [(ox + k * a, oy + k * b) for a, b in pts]
    # tail: long plumes falling behind the branch
    for i, (e, w) in enumerate((([(-20, 14), (-44, 2), (-62, -26), (-62, -62)], 5.4), ([(-18, 10), (-34, -10), (-42, -38), (-34, -70)], 5.4))):
        feather(sh, q(e), w * k, (7, 4), barbs=11, root=.75, halo=1.5)
        x, y = q(e)[-1]
        t = np.linspace(0, 2 * np.pi, 90); r = np.linspace(0, 1, 40)[:, None]
        for rad, tn, hl in ((6.2, 7., 1.2), (3.9, 1., 0), (2.3, 7., 0)):
            sh.splat(x + rad * k * r * np.cos(t), y + rad * k * r * np.sin(t), tn, halo=hl)
    # legs
    for a in (-2, 7):
        sh.line(q([(a - 1, 14), (a, 6), (a + 1, -1)]), 1.4, 1.3)
    # body and head
    def plumage(x, y):
        u, v = (x - ox) / k, (y - oy) / k
        # scales on the breast in rows
        a, b = (u * .8 + v * .6) / 5.2, (-u * .6 + v * .8) / 5.2
        row = np.floor(b); fx = (a + .5 * (row % 2)) % 1 - .5; fy = b % 1
        edge = np.abs(np.hypot(fx * 1.05, fy * .95) - .52) < .10
        breast = smooth(16, 24, u + .25 * v)
        t = np.where(edge, 3., 7.)
        t = np.where(u < 2, 5., t)
        return np.where(v > 45, 7., t)
    fill(sh, q([(-28, 10), (-14, 6), (4, 7), (18, 15), (26, 28), (27, 42), (33, 50), (35, 59), (29, 67), (19, 68), (12, 61), (9, 50), (0, 40), (-12, 28), (-24, 18)]), plumage)
    # wing: coverts over long flight feathers
    for i in range(6):
        a = i / 5
        feather(sh, q([(6 - 3 * i, 38 - 3.5 * i), (-14 - 2 * i, 28 - 3.2 * i), (-38 + 3.5 * i, 14 - 2.2 * i)]), 3.9 * k, (7, 5), barbs=7)
    for i in range(5):
        feather(sh, q([(13 - 2 * i, 40 - 4 * i), (2 - 2 * i, 36 - 4 * i), (-10 - 1 * i, 29 - 3.6 * i)]), 3.7 * k, (7, 4), barbs=4)
    fill(sh, q([(16, 44), (18, 34), (12, 25), (5, 24), (3, 32), (7, 41)]), lambda x, y: np.where((np.floor(x / 2.6) + np.floor(y / 2.6)) % 2 == 0, 7., 4.), halo=1.2)
    # crest
    for a, b, c in ((8, 86, 0), (15, 90, 1), (22, 89, 2)):
        sh.line(q([(20 + c, 66), (a + 6 + c, 76), (a, b)]), 1.2, 1.0)
        t = np.linspace(0, 2 * np.pi, 60); r = np.linspace(0, 1, 30)[:, None]
        sh.splat(ox + k * (a + 2.7 * r * np.cos(t)), oy + k * (b + 2.7 * r * np.sin(t)), 7., halo=1.1)
    # beak, eye
    fill(sh, q([(33, 63), (41, 60), (48, 54), (40, 55), (33.5, 56)]), lambda x, y: np.where(y - oy < k * (57 + (x - ox) / k * .02), 4., 7.), halo=1.2, contour=1.0)
    t = np.linspace(0, 2 * np.pi, 60); r = np.linspace(0, 1, 30)[:, None]
    for rad, tn in ((3.6, 1.), (1.6, 7.)):
        sh.splat(ox + k * (26.5 + rad * r * np.cos(t)), oy + k * (60 + rad * r * np.sin(t)), tn, halo=0)


@preset
def birds():
    W, H = 160, 256
    sh = Sheet(W, H, 4, wrap=(False, True))
    ax = W - 1 + .5
    # the middle stem grows straight up the turning thread and loops into itself
    sh.stem([(ax, -10), (ax, 80), (ax, 160), (ax, 270)], 3.0, 3.0)
    # branch for the bird, sweeping out and curling
    sh.stem([(ax, 52), (128, 66), (100, 84), (66, 82), (36, 92), (18, 112)], 3.0, 1.6)
    tendril(sh, [(40, 91), (30, 80), (18, 78)], r=8, sign=-1)
    sh.stem([(ax, 176), (136, 192), (116, 214), (92, 222)], 2.4, 1.5)
    spray(sh, [(112, 216), (88, 232), (56, 232), (26, 222)], 5, 19)
    posy(sh, [(130, 65), (112, 52), (96, 42), (84, 26)], [(86, 18, 13, 30, 220), (116, 32, 13, 30, 250), (72, 44, 12, 35, 180), (104, 8, 4.5)], seed=4)
    leaf(sh, [(124, 70), (132, 88), (128, 108), (138, 128)], 15, seed=.2)
    leaf(sh, [(ax, 20), (140, 16), (128, -2), (112, -8)], 14, seed=.5)
    leaf(sh, [(136, 192), (146, 204), (142, 222), (150, 238)], 12, seed=.7)
    leaf(sh, [(ax, 128), (150, 144), (148, 160), (138, 172)], 11, seed=.9)
    leaf(sh, [(30, 98), (12, 100), (4, 120), (10, 140)], 12, seed=.3)
    blossom(sh, 90, 222, 19, 25, 200, seed=6)
    blossom(sh, 18, 194, 13, 30, 30, seed=8)
    leaflet(sh, 18, 183, -1.9, 16, 5.5); leaflet(sh, 26, 184, -1.1, 15, 5.5, False)
    bird(sh, 84, 84, 1.16)
    # a large flower on the turning line
    lv, kd, fg = sh.point_paper()
    holes = weave(lv, kd, tie="point")
    global LAST
    LAST = sh
    return write_deck("birds", "Two birds", "Only one bird is on the cards. The point tie weaves its twin, looking back at it.",
                      holes, tie="point", repeats=3, warp="#F0DDB0", shuttles=[("Teal", "#14555C")])


def main(names):
    for n in names or MADE:
        print(check(MADE[n]())[1])
    write_index(ORDER)


if __name__ == "__main__":
    main(sys.argv[1:])
