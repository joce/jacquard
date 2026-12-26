"""Drawing kit of the dessinateur: petals, leaves and stems as curved patches,
drawn several times finer than the point paper on a sheet that closes on itself
left-right and top-bottom, then put on point paper as weave levels.

y runs UP (row 0 = first pick). Units are threads. Tone is counted in eighths of
warp on top: 1 = ground weave, 7 = full warp satin.

Shading is done as the Lyon designers did it on paper, with *bercles*: the edge
between two weaves is drawn out into tapering strokes that follow the petal.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

SATIN, TWILL_S, TWILL_Z = 0, 1, 2


def bezier(pts, t):
    """Any-degree Bezier through control points; returns x, y, dx, dy."""
    pts = np.asarray(pts, float)
    t = np.asarray(t, float)

    def cast(p, t):
        p = [np.multiply.outer(np.ones_like(t), q) for q in p]
        while len(p) > 1:
            p = [a + (b - a) * t[..., None] for a, b in zip(p, p[1:])]
        return p[0]
    v = cast(list(pts), t)
    d = cast(list(np.diff(pts, axis=0) * (len(pts) - 1)), t)
    return v[..., 0], v[..., 1], d[..., 0], d[..., 1]


def spline(pts, n=400):
    """Smooth curve through points (Catmull-Rom, centripetal enough for us)."""
    from scipy.interpolate import CubicSpline
    pts = np.asarray(pts, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T) ** 0.7)])
    cs = CubicSpline(s, pts)
    t = np.linspace(0, s[-1], n)
    p, d = cs(t), cs(t, 1)
    return p[:, 0], p[:, 1], d[:, 0], d[:, 1]


def tri(s):
    """0..1..0 wave of period 1, sharpened so strokes taper"""
    f = np.abs(((s % 1.0) - 0.5) * 2)
    return f


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def steps(t, levels=(1, 3, 5, 7)):
    """nearest of a few weaves: a figure uses few weaves, clearly apart"""
    lv = np.asarray(levels, float)
    return lv[np.abs(np.asarray(t)[..., None] - lv).argmin(-1)]


class Sheet:
    def __init__(self, hooks, picks, ss=4, wrap=(True, True), base=1.0):
        self.W, self.H, self.ss, self.wrap = hooks, picks, ss, wrap
        self.tone = np.full((picks * ss, hooks * ss), float(base), np.float32)
        self.kind = np.zeros((picks * ss, hooks * ss), np.uint8)
        self.fig = np.zeros((picks * ss, hooks * ss), bool)
        self.colour = np.zeros((picks * ss, hooks * ss), np.uint8)

    # -- compositing ----------------------------------------------------
    def _idx(self, x0, y0, h, w):
        Y = np.arange(y0, y0 + h); X = np.arange(x0, x0 + w)
        H, W = self.tone.shape
        ky = np.ones(h, bool) if self.wrap[1] else (Y >= 0) & (Y < H)
        kx = np.ones(w, bool) if self.wrap[0] else (X >= 0) & (X < W)
        return Y % H, X % W, ky, kx

    def splat(self, x, y, tone, kind=SATIN, halo=1.4, halo_tone=1.0, only=None):
        """x, y, tone: arrays over a dense (v,u) grid, in threads."""
        ss = self.ss
        X = np.floor(x * ss).astype(int).ravel(); Y = np.floor(y * ss).astype(int).ravel()
        if self.wrap[0] is False and (X.max() < 0 or X.min() >= self.W * ss):
            return
        pad = int(np.ceil((halo + 1) * ss)) + 2
        x0, y0 = X.min() - pad, Y.min() - pad
        w, h = X.max() - x0 + pad + 1, Y.max() - y0 + pad + 1
        lay = np.full((h, w), np.nan, np.float32)
        t = np.broadcast_to(tone, x.shape).astype(np.float32).ravel()
        lay[Y - y0, X - x0] = t
        got = ~np.isnan(lay)
        solid = ndi.binary_closing(got, iterations=2)
        d, (iy, ix) = ndi.distance_transform_edt(~got, return_indices=True)
        lay = lay[iy, ix]
        Yi, Xi, ky, kx = self._idx(x0, y0, h, w)
        if halo > 0:
            ring = ndi.distance_transform_edt(~solid) <= halo * ss
        else:
            ring = solid
        if only is not None:
            allow = only[np.ix_(Yi, Xi)]
            ring &= allow; solid &= allow
        ok = ky[:, None] & kx[None, :]
        ring &= ok; solid &= ok
        yy, xx = np.nonzero(ring & ~solid)
        self.tone[Yi[yy], Xi[xx]] = halo_tone
        self.kind[Yi[yy], Xi[xx]] = SATIN
        self.fig[Yi[yy], Xi[xx]] = False
        yy, xx = np.nonzero(solid)
        self.tone[Yi[yy], Xi[xx]] = lay[yy, xx]
        self.kind[Yi[yy], Xi[xx]] = kind
        self.fig[Yi[yy], Xi[xx]] = True

    def grid(self, across, along, over=1.7):
        nu = max(8, int(across * self.ss * over)); nv = max(8, int(along * self.ss * over))
        return np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv))

    # -- shapes ---------------------------------------------------------
    def ribbon(self, xs, ys, dxs, dys, width, tone, kind=SATIN, halo=1.4, only=None):
        """band along a curve. width(v) half width in threads, tone(u, v, half width)."""
        length = np.hypot(np.diff(xs), np.diff(ys)).sum()
        vv = np.linspace(0, 1, len(xs))
        wmax = float(np.max(width(vv)))
        U, V = self.grid(2 * wmax * 1.2 + 2, length * 1.5)
        v = V[:, 0]
        # equal steps of length, not of parameter
        s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))]); s /= s[-1]
        x, y, dx, dy = (np.interp(v, s, a) for a in (xs, ys, dxs, dys))
        n = np.hypot(dx, dy) + 1e-9
        hw = width(v)
        if hw.ndim == 1:
            hw = np.repeat(hw[:, None], U.shape[1], 1)
        X = x[:, None] + (dy / n)[:, None] * U * hw
        Y = y[:, None] - (dx / n)[:, None] * U * hw
        self.splat(X, Y, tone(U, V, hw), kind, halo, only=only)
        return length

    def line(self, pts, w0=1.6, w1=1.0, tone=7.0, halo=1.2, through=True, only=None):
        c = spline(pts) if through else bezier(pts, np.linspace(0, 1, 300))
        self.ribbon(*c, lambda v: w0 + (w1 - w0) * v, lambda U, V, h: np.full(U.shape, tone), halo=halo, only=only)

    def stem(self, pts, w0=2.6, w1=2.0, halo=1.4, through=True):
        c = spline(pts) if through else bezier(pts, np.linspace(0, 1, 400))
        self.ribbon(*c, lambda v: w0 + (w1 - w0) * v,
                    lambda U, V, h: np.where(U * h > h - 1.7, 4.0, 7.0), halo=halo)

    # -- to point paper --------------------------------------------------
    def point_paper(self):
        """weave level 1..7 and weave family per crossing: the value that covers
        the middle of the square's area (median), then lone squares removed."""
        ss = self.ss
        t = self.tone.reshape(self.H, ss, self.W, ss).transpose(0, 2, 1, 3).reshape(self.H, self.W, -1)
        lv = np.rint(np.sort(t, -1)[..., ss * ss // 2]).astype(np.uint8)
        kd = self.kind[ss // 2::ss, ss // 2::ss].copy()
        fg = self.fig.reshape(self.H, ss, self.W, ss).mean((1, 3)) >= 0.5
        mode = "wrap"
        for _ in range(2):                          # a square unlike all 4 neighbours goes
            n4 = np.stack([np.roll(lv, s, a) for a in (0, 1) for s in (1, -1)])
            lone = (n4 != lv).all(0)
            lv = np.where(lone, np.sort(n4, 0)[1], lv).astype(np.uint8)
        return lv, kd, fg

    def picture(self):
        """quick look, no weave"""
        t = (self.tone - 1) / 6
        a, b = np.array([29, 62, 115.]), np.array([227, 169, 59.])
        return (a + (b - a) * t[..., None])[::-1].astype(np.uint8)


# ---------------------------------------------------------------- flowers

def petal(sh, cx, cy, R, phi, half, tone, r0=0.0, squash=1.0, tilt=0.0, notch=0.05, ruffle=0.03,
          nr=3, blunt=0.35, seed=0.0, waist=0.55, bend=0.0, halo=1.3, kind=SATIN, only=None):
    """Fan-shaped petal with its claw at (cx,cy). phi: direction (radians, 0=right).
    half: half angle at the widest. squash/tilt: the flower's disc seen aslant."""
    U, V = sh.grid(2 * R * np.sin(min(half, 1.4)) * 1.35 + 4, R * 1.3)
    a = np.abs(U)
    edge = 1 - blunt * a ** 2.6 - notch * np.exp(-(U / 0.16) ** 2) \
        + ruffle * np.sin(nr * np.pi * U + seed) * (0.3 + 0.7 * a) * (1 - a ** 6)
    r = R * (r0 + (1 - r0) * V) * (V * edge + (1 - V) * 1.0)
    spread = waist + (1 - waist) * np.sin(np.pi / 2 * np.clip(V / 0.75, 0, 1))
    ang = phi + U * half * spread + bend * V * V
    X, Y = r * np.cos(ang), r * np.sin(ang)
    X, Y = _aslant(X, Y, squash, tilt)
    sh.splat(cx + X, cy + Y, tone(U, V), kind, halo, only=only)


def _aslant(X, Y, squash, tilt):
    c, s = np.cos(tilt), np.sin(tilt)
    p, q = c * X + s * Y, (-s * X + c * Y) * squash
    return c * p - s * q, s * p + c * q


def petal_tone(n=9, dark=0.35, light=0.8, rim=0.0, seed=0.0, levels=(1, 3, 5, 7), vein=0.0, lo=1.5, hi=7.0):
    """dark at the claw, light at the edge, joined by bercles along the petal"""
    def f(U, V):
        s = tri(U * n / 2 + seed)
        s2 = tri(U * n / 2 * 1.0 + seed + 0.5)
        t = lo + (hi - lo) * smooth(dark - 0.05, light, V + 0.30 * (s - 0.5) + 0.06 * np.sin(U * 5 + seed * 9))
        t = steps(t, levels)
        if vein:
            t = np.where((s2 < 0.13) & (V < vein + 0.12 * np.cos(U * 11 + seed)) & (V > 0.12), np.minimum(t, 1.0), t)
        if rim:
            t = np.where(np.abs(V - (1 - rim)) < 0.022, 1.0, np.where(V > 1 - rim, 7.0, t))
        return t
    return f


# ---------------------------------------------------------------- leaves

def leaf(sh, pts, width, teeth=9, depth=0.16, veins=7, light=(7, 4), side=1, tipw=0.0, halo=1.4,
         through=False, kind=(SATIN, SATIN), fat=0.62, vein_w=0.55, only=None, bercle=True, stalk=0.0):
    """Leaf on a curved midrib. light = (lit side, shaded side) in eighths;
    side = which side is lit. teeth point to the tip; side veins run to the teeth."""
    c = spline(pts) if through else bezier(pts, np.linspace(0, 1, 500))
    length = np.hypot(np.diff(c[0]), np.diff(c[1])).sum()

    def half(v):
        w = np.sin(np.pi * np.clip(v, 0, 1) ** fat) ** 0.9 * (1 - 0.25 * v) / 0.86
        if stalk:
            w = np.where(v < stalk, 0, np.sin(np.pi * np.clip((v - stalk) / (1 - stalk), 0, 1) ** fat) ** 0.9)
        return width * w

    vv = np.linspace(0, 1, max(60, int(length * sh.ss * 1.7)))
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(c[0]), np.diff(c[1])))]); s /= s[-1]
    x, y, dx, dy = (np.interp(vv, s, a) for a in c)
    n = np.hypot(dx, dy) + 1e-9
    nu = max(20, int(2.6 * width * sh.ss * 1.7))
    U, V = np.meshgrid(np.linspace(-1, 1, nu), vv)
    A = np.abs(U)
    k = 0.85 * width / length                     # slant of side veins, so they lean forward
    q = (V - k * A * 1.1) * teeth                 # tooth phase, follows the vein that feeds it
    saw = (q % 1.0)
    tooth = 1 - depth * (saw ** 1.0) * smooth(0.02, 0.10, V) * smooth(1.0, 0.93, V)
    hw = np.maximum(half(V) * tooth, 0.9)
    off = U * hw
    lean = A * hw * 0.55                          # edges reach forward along the rib
    xi = np.interp(np.clip(V + 0 * lean, 0, 1), vv, x); yi = np.interp(np.clip(V, 0, 1), vv, y)
    nx, ny = dy / n, -dx / n
    X = xi + nx[:, None] * off + (dx / n)[:, None] * lean * smooth(1, 0.8, V) * smooth(0, .2, V)
    Y = yi + ny[:, None] * off + (dy / n)[:, None] * lean * smooth(1, 0.8, V) * smooth(0, .2, V)
    lit = (U * side > 0)
    hi, lo = light
    tone = np.where(lit, hi, lo).astype(float)
    qv = (V - k * A * 0.9) * veins
    fr = np.abs((qv % 1.0) - 0.5) * 2             # 1 on a vein, 0 between
    dist = (1 - fr) / 2 / veins * length          # threads from the vein
    if bercle:                                     # shadow between veins, growing from the rib
        shade = (A < 0.62 * (1 - (qv % 1.0)) + 0.08) & (dist > 0.9)
        tone = np.where(shade & lit, hi - 2, tone)
        tone = np.where(shade & ~lit, max(lo - 2, 1), tone)
    onvein = (dist < vein_w * (1.25 - 0.5 * A)) & (A < 0.88) & (V > 0.06) & (V < 0.93)
    tone = np.where(onvein, np.where(lit, 1, 7 if lo <= 3 else 1), tone)
    rib = np.abs(off) < (0.85 * (1 - V) + 0.55)
    tone = np.where(rib & (V < 0.97), 1, tone)
    kd = SATIN
    sh.splat(X, Y, tone, kd, halo, only=only)
    return c


def weave(lv, kd, fg=None, clean=True, max_float=9, tie="straight"):
    """point paper -> holes"""
    from binding import clean_edges, limit_floats, rank_map
    P, H = lv.shape
    p = np.arange(P)[:, None]; h = np.arange(H)[None, :]
    holes = rank_map(P, H) < np.clip(lv, 1, 7)
    for kind, sg in ((TWILL_S, 1), (TWILL_Z, -1)):
        m = kd == kind
        if m.any():
            # 2 up 2 down twill for the middle tone, 8-end twill for the others
            holes = np.where(m, np.where(lv == 4, ((h + sg * p) % 4) < 2, ((h + sg * p) % 8) < lv), holes)
    holes = holes.astype(np.uint8)
    if clean:
        holes = clean_edges(holes, lv >= 4, max_float, tie)
    return limit_floats(holes, max_float, tie)
