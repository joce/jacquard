"""An owl in grey levels, woven like the silk portraits of Lyon: drawn feather by
feather, then turned into shaded satins. Run: uv run python patterns/portrait.py"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, str(Path(__file__).parent))
from binding import shaded  # noqa: E402
from deck import check, write_deck  # noqa: E402

W, H, SS = 400, 496, 3
RNG = np.random.default_rng(12)
S = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
yy, xx = (np.mgrid[0:H * SS, 0:W * SS] + .5) / SS
G = np.zeros((H * SS, W * SS))
EYES = [(149, 296), (251, 296)]


def local(cx, cy, r):
    x0, x1 = max(0, int((cx - r) * SS)), min(W * SS, int((cx + r) * SS))
    y0, y1 = max(0, int((cy - r) * SS)), min(H * SS, int((cy + r) * SS))
    return (slice(y0, y1), slice(x0, x1)) if x1 > x0 and y1 > y0 else None


def feather(x, y, ang, L, w, fn, bend=0.0, shadow=.45, alpha=1.0, pointed=.5):
    """root at (x,y), pointing along ang; fn(u,v,r) -> grey, u across -1..1, v along 0..1"""
    s = local(x + np.cos(ang) * L / 2, y + np.sin(ang) * L / 2, L * .75 + w + 3)
    if s is None:
        return
    X, Y = xx[s] - x, yy[s] - y
    v = (X * np.cos(ang) + Y * np.sin(ang)) / L
    u = (-X * np.sin(ang) + Y * np.cos(ang)) / w - bend * v * v
    prof = np.sqrt(np.clip(1 - np.clip((v - pointed) / (1 - pointed), -1, 1) ** 2, 0, 1)) * S(-.02, .25, v)
    d = 1 - np.abs(u) / np.maximum(prof, 1e-3)
    inside = S(0, .10, d) * (v > 0) * (v < 1)
    if shadow:
        v2 = v - 1.4 / L; u2 = u + 1.2 / w
        p2 = np.sqrt(np.clip(1 - np.clip((v2 / 1.10 - pointed) / (1 - pointed), -1, 1) ** 2, 0, 1)) * S(-.02, .25, v2) * 1.18
        sh = S(-.05, .35, 1 - np.abs(u2) / np.maximum(p2, 1e-3)) * (v2 > 0) * (v2 < 1.10)
        G[s] *= 1 - shadow * sh
    g = fn(np.clip(u / np.maximum(prof, .05), -1, 1), np.clip(v, 0, 1))
    G[s] = G[s] * (1 - inside * alpha) + g * inside * alpha


def scatter(step, jitter=.33):
    """points on a loose hexagonal net"""
    out = []
    for j, y in enumerate(np.arange(-20, H + 40, step * .8)):
        for x in np.arange(-20 + (j % 2) * step / 2, W + 20, step):
            out.append((x + RNG.normal(0, jitter * step * .5), y + RNG.normal(0, jitter * step * .5)))
    return np.array(out)


def light(x, y, cx, cy, rx, ry):
    """soft light from the upper left on a rounded form"""
    nx, ny = (x - cx) / rx, (y - cy) / ry
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0.02, 1))
    return np.clip(.30 + .80 * (-.50 * nx + .42 * ny + .76 * nz), .12, 1.1)


def draw():
    # a grey under-layer, so that no gap between feathers falls to black
    G[:] = .16 * S(1.0, .9, np.hypot((xx - 200) / 168, (yy - 60) / 172)) * light(xx, yy, 200, 90, 205, 190)
    # -- body: broad feathers, dark streak down each, painted from the tail up
    pts = scatter(25, .25); pts = pts[np.argsort(pts[:, 1])]
    for x, y in pts:
        half = 172 * np.sqrt(np.clip(1 - ((y - 60) / 175) ** 2, 0, 1)) if y > 60 else 172
        if y > 225 or abs(x - 200) > half or (y > 165 and abs(x - 200) > 118):
            continue
        L0 = light(x, y, 200, 90, 205, 190)
        wing = S(95, 135, abs(x - 200))
        a = -np.pi / 2 + (x - 200) / 420 + RNG.normal(0, .05)
        q = RNG.uniform(0, 6)
        def f(u, v, L0=L0, wing=wing, q=q):
            barb = .05 * np.sin((np.abs(u) * 2.2 - v * 9) * 5)
            bar = S(.25, .75, .5 + .5 * np.sin(v * 13 + q + 1.6 * np.abs(u)))
            breast = .66 - .50 * np.exp(-(u / .17) ** 2) * S(.10, .30, v) * S(1.0, .8, v) - .20 * bar * S(.30, .6, np.abs(u)) + .20 * S(.80, .95, v)
            back = .34 + .28 * bar * S(.15, .5, np.abs(u)) - .30 * np.exp(-(u / .15) ** 2) + .22 * S(.86, .97, v)
            return np.clip(L0 * ((1 - wing) * breast + wing * back) + barb, .03, 1)
        feather(x, y + 16, a, 52, 16, f, shadow=.42)
    # -- ear tufts
    for sx in (-1, 1):
        for i in range(15):
            t = i / 14
            x, y = 200 + sx * (66 + 34 * t), 374 - 14 * t + RNG.normal(0, 1)
            a = np.pi / 2 - sx * (.42 + .10 * t + RNG.normal(0, .02))
            lum = (.80 if sx < 0 else .62)
            feather(x, y - 6, a, 58 + 46 * (1 - abs(t - .62) / .62) + RNG.normal(0, 3), 6.0,
                    lambda u, v, l=lum: np.clip(l * (.35 + .85 * S(.30, .95, np.abs(u))) * (1 - .3 * v), .04, 1), bend=-sx * .5, shadow=.4, pointed=.2)
    # -- crown and cheeks: small feathers flowing back from the brow
    pts = scatter(15)
    keep = [(x, y) for x, y in pts if ((x - 200) / 138) ** 2 + ((y - 300) / 112) ** 2 < 1 and y > 205]
    keep.sort(key=lambda p: -np.hypot(p[0] - 200, (p[1] - 285) * 1.05))
    for x, y in keep:
        dx, dy = (x - 200) * .9, (y - 262)
        a = np.arctan2(dy, dx) + RNG.normal(0, .07)
        L0 = light(x, y, 200, 292, 152, 132)
        q = RNG.uniform(0, 6)
        def f(u, v, L0=L0, q=q):
            bar = S(.3, .7, .5 + .5 * np.sin(v * 11 + q + 2 * np.abs(u)))
            t = .40 + .22 * bar * S(.12, .4, np.abs(u)) - .26 * np.exp(-(u / .22) ** 2) + .26 * S(.80, .95, v)
            return np.clip(L0 * 1.08 * t, .03, 1)
        feather(x, y, a, 31, 9, f, shadow=.34)
    # -- facial discs: fine hair-like feathers standing out from each eye
    for k, (ex, ey) in enumerate(EYES):
        sx = -1 if k == 0 else 1
        lum = 1.0 if k == 0 else .82
        for ring in range(8, -1, -1):
            r0 = 20 + ring * 5.4
            n = int(26 + ring * 7)
            for i in range(n):
                a = 2 * np.pi * (i + .5 * (ring % 2)) / n + RNG.normal(0, .03)
                c, s = np.cos(a), np.sin(a)
                # the disc is wide outwards, flat at the brow, meets its twin at the beak
                reach = 1.02 + .16 * c * sx - .34 * max(0, s) ** 2 - .26 * max(0, -c * sx) ** 1.5 + .12 * max(0, -s)
                x, y = ex + r0 * reach * c, ey + r0 * reach * s
                edge = ring >= 7
                grey = lum * ((.16 if edge else .92 - .05 * ring + .06 * np.sin(5 * a)) + RNG.normal(0, .045))
                feather(x, y, a + sx * .10, 19 if not edge else 16, 3.3,
                        lambda u, v, g=grey: np.clip(g * (.72 + .36 * v) - .20 * np.exp(-(u / .25) ** 2), .03, 1), shadow=.22, pointed=.3)
    # -- white brows sweeping from the beak over each eye, and the moustache
    for sx, lum in ((-1, 1.0), (1, .9)):
        for i in range(34):
            t = i / 33
            x = 200 + sx * (5 + 74 * t); y = 288 + 44 * t ** .75 + RNG.normal(0, 1.0)
            a = np.pi / 2 - sx * (.35 + .75 * t) + RNG.normal(0, .06)
            feather(x, y, a, 27 + 12 * np.sin(np.pi * t), 3.7, lambda u, v, l=lum: np.clip(l * (1.02 - .28 * v) - .16 * np.exp(-(u / .25) ** 2), .05, 1), bend=-sx * .3, shadow=.4, pointed=.3)
        for i in range(30):
            t = i / 29
            x = 200 + sx * (6 + 21 * np.sin(t * 2.2)); y = 285 - 40 * t
            a = -np.pi / 2 + sx * (1.05 - .75 * t) + RNG.normal(0, .08)
            feather(x, y, a, 25 + 8 * t, 3.2, lambda u, v, l=lum: np.clip(l * (.98 - .18 * v) - .22 * np.exp(-(u / .25) ** 2), .05, 1), bend=sx * .3, shadow=.32, pointed=.3)
    # -- eyes
    for k, (ex, ey) in enumerate(EYES):
        X, Y = xx - ex, yy - ey
        r = np.hypot(X, Y)
        a = np.arctan2(Y, X)
        lid = Y - (17.5 - .021 * (X - (-4 if k == 0 else 4)) ** 2)
        rim = S(30.5, 28.5, r); G[:] = G * (1 - rim) + .02 * rim
        iris = .66 + .20 * S(12, 23, r) * -np.cos(a - 2.3) * -1 + .10 * np.sin(a * 34 + 2 * np.sin(a * 7)) * S(13, 17, r) * S(24, 20, r)
        iris = np.clip(iris + .16 * S(5, 24, -Y) - .30 * S(22, 26, r), 0, 1)
        m = S(25.5, 24.3, r) * S(1, -1, lid); G[:] = G * (1 - m) + iris * m
        m = S(14.0, 12.8, r); G[:] = G * (1 - m) + .0 * m
        m = S(5.0, 4.0, np.hypot(X + 7.5, Y - 7.5)); G[:] = G * (1 - m) + 1.0 * m
        m = S(2.3, 1.5, np.hypot(X - 7, Y + 7)); G[:] = G * (1 - m) + .55 * m
    # -- beak: hooked, lit from the left
    t = np.clip((285 - yy) / 52, 0, 1)
    hw = 11.5 * np.sin(np.pi * np.clip(.16 + .84 * t, 0, 1)) ** .75 * (1 - .25 * t)
    u = (xx - 200) / np.maximum(hw, .3)
    ins = S(1.0, .88, np.abs(u)) * (yy < 285) * (yy > 233)
    halo = S(1.55, 1.0, np.abs(u)) * (yy < 287) * (yy > 230)
    G[:] = G * (1 - .75 * halo)
    beak = np.clip(.22 + .75 * np.exp(-((u + .30) / .20) ** 2) * S(0, .15, t) * S(1, .6, t) + .16 * S(.4, 1, u), 0, 1)
    G[:] = G * (1 - ins) + beak * ins
    g = G.reshape(H, SS, W, SS).mean((1, 3))
    # local contrast, so that the drawing survives eight threads per tie
    g = np.clip(g + .55 * (g - ndi.gaussian_filter(g, 2.2)) + .25 * (g - ndi.gaussian_filter(g, 9)), 0, 1)
    return g


def main():
    g = draw()
    out = Path(__file__).parents[1] / "build" / "patterns"; out.mkdir(parents=True, exist_ok=True)
    Image.fromarray((g[::-1] ** .8 * 255).astype(np.uint8)).resize((800, 992)).save(out / "owl.png")
    holes = shaded(g, levels=13)
    f = write_deck("portrait", "The owl", "Thirteen greys from two threads: each tone is a satin with a little more or a little less warp on top.",
                   holes, repeats=1, warp="#F2EAD8", shuttles=[("Black brown", "#1B1714")])
    print(check(f)[1])


if __name__ == "__main__":
    main()
