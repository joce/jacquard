"""What one sees through the window: roofs and houses on the slope of the Croix-Rousse, the river, the hill of Fourviere
(before 1872: only its old chapel). Nothing of it lights the room: only the camera, straight or through glass, sees it.

build(collection)   puts it into a scene (0.3 s): "RoomRoofs", real geometry from 10 to 50 m with its light baked into one
                    image, and "RoomSky", a card that shows the rest by direction, so that it stands still like far things do.
make(step, work)    builds the town, lights it once with Cycles and writes loomlib/assets/outside/; see the end.
Sun: dims.SUN_DIR, the same that falls into the room. It stands low, left of the picture: walls that look left (-Y) are lit,
walls that look at us (+X) are in the shade."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from . import dims as D

DIR = Path(__file__).resolve().parent / "assets" / "outside"
EYE = np.array([1.5, -2.5, 2.05])                    # a middle place of the cameras that see the window
EYES = np.array([(2.7, -1.8, 1.7), (2.0, -2.0, 2.15), (.5, -3.25, 2.0), (-.5, -2.9, 1.7), (5.9, -13.0, 2.7), (3.6, -13.2, 2.7)])
AZ, EL = (-2.0, 72.0), (-22.0, 26.0)                 # degrees covered by the far picture: from -X towards +Y, and up
PANO = (3072, 1992)
GLOW = dict(near=1.15, far=1.05)                      # strength of the two pictures


def _u(v):
    v = np.asarray(v, float); return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def polar(az, r, z=0.0):
    a = math.radians(az); return np.array([EYE[0] - r * math.cos(a), EYE[1] + r * math.sin(a), z])


# ---- geometry -----------------------------------------------------------------------------------------------------------
class City:
    """a heap of patches: grids of quads, each with its own place in the baked image."""
    MATS = ("wall", "tile", "stone", "paint", "glass", "leaf", "ground", "water")

    def __init__(self, seed=1, cull=True):
        self.rng = np.random.default_rng(seed); self.cull = cull; self.n = 0; self.nh = 0
        self.P, self.C, self.ST, self.K, self.F, self.M, self.smooth, self.charts = [], [], [], [], [], [], [], []
        self.HP, self.HF = [], []                      # what no camera sees, kept only for its shadow

    def patch(self, P, s, t, mat, col, out=None, keep=None, smooth=False, flat=True, dens=1.0):
        """P [n, m, 3]; s [m] and t [n]: metres along the two sides. out: a direction the face looks to."""
        P = np.asarray(P, float); n, m = P.shape[:2]; i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij")
        f = np.stack([i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j], -1).reshape(-1, 4)
        if keep is not None: f = f[np.asarray(keep).ravel()]
        if not len(f): return
        V = P.reshape(-1, 3); q = V[f]; nn = np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]); N = nn.sum(0)
        if out is not None and N @ np.asarray(out, float) < 0: f, nn, N = f[:, ::-1], -nn, -N
        if self.cull:
            c = q.mean(1); see = np.zeros(len(f), bool)
            for e in EYES: see |= ((e - c) * nn).sum(1) > 0
            if not see.any():
                self.HP.append(V); self.HF.append(f + self.nh); self.nh += len(V); return
        d = np.linalg.norm(V.mean(0) - EYE)
        self.P.append(V); self.C.append(np.broadcast_to(np.asarray(col, float), (n, m, 3)).reshape(-1, 3)); S, T = np.meshgrid(s, t); self.ST.append(np.stack([S, T], -1).reshape(-1, 2) - (np.min(s), np.min(t)))
        self.K.append(np.full(len(V), len(self.charts))); self.charts.append((np.ptp(s), np.ptp(t), dens / d))
        self.F.append(f + self.n); self.M.append(np.full(len(f), self.MATS.index(mat))); self.smooth.append(np.full(len(f), smooth)); self.n += len(V)

    def soup(self, Q, mat, col, out):
        """many loose quads [n, 4, 3] without a place in the image: only for the far picture."""
        Q = np.asarray(Q, float); f = np.arange(len(Q) * 4).reshape(-1, 4)
        if np.cross(Q[0, 1] - Q[0, 0], Q[0, 2] - Q[0, 0]) @ out < 0: f = f[:, ::-1]
        self.P.append(Q.reshape(-1, 3)); self.C.append(np.repeat(np.broadcast_to(col, (len(Q), 3)), 4, 0)); self.ST.append(np.zeros((len(Q) * 4, 2))); self.K.append(np.zeros(len(Q) * 4, int))
        self.F.append(f + self.n); self.M.append(np.full(len(f), self.MATS.index(mat))); self.smooth.append(np.zeros(len(f), bool)); self.n += len(Q) * 4

    def quad(self, p, a, b, mat, col, out, dens=1.0):
        """corner p, sides a and b."""
        p, a, b = (np.asarray(q, float) for q in (p, a, b)); la, lb = np.linalg.norm(a), np.linalg.norm(b)
        self.patch([[p, p + a], [p + b, p + a + b]], [0, la], [0, lb], mat, col, out, dens=dens)

    def box(self, F, lo, hi, mat, col, skip=""):
        """box in the frame F = (origin, x, y, z axes)."""
        o, x, y, z = F; lo, hi = np.asarray(lo, float), np.asarray(hi, float); h = hi - lo; A = (x, y, z); p = o + lo[0] * x + lo[1] * y + lo[2] * z
        for k in range(3):
            a, b = A[(k + 1) % 3] * h[(k + 1) % 3], A[(k + 2) % 3] * h[(k + 2) % 3]
            for s in (0, 1):
                if "xyz"[k] + "-+"[s] in skip: continue
                self.quad(p + A[k] * h[k] * s, a, b, mat, col, A[k] * (2 * s - 1))

    def lathe(self, o, prof, mat, col, seg=12, ax=None, full=2 * math.pi, a0=0.0):
        """profile [(r, z)] turned about the vertical (or ax = (x, y, z) axes) through o."""
        x, y, z = ax if ax is not None else np.eye(3); prof = np.asarray(prof, float); a = a0 + np.linspace(0, full, seg + 1)
        P = o + prof[:, 0, None, None] * (np.cos(a)[None, :, None] * x + np.sin(a)[None, :, None] * y) + prof[:, 1, None, None] * z
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]; r = max(prof[:, 0].max(), .01)
        for k0, k1 in ((0, seg // 2), (seg // 2, seg)):
            mid = a[(k0 + k1) // 2]; self.patch(P[:, k0:k1 + 1], a[k0:k1 + 1] * r, t, mat, col, np.cos(mid) * x + np.sin(mid) * y, smooth=True)

    def wall(self, o, x, z, n, w, h, holes, col, mat="wall"):
        """flat wall from o, w along x and h along z, without the rectangles (x0, x1, z0, z1) in holes."""
        xs = np.unique(np.r_[0, w, [q for r in holes for q in r[:2]]].round(4)); zs = np.unique(np.r_[0, h, [q for r in holes for q in r[2:]]].round(4))
        cx, cz = (xs[1:] + xs[:-1]) / 2, (zs[1:] + zs[:-1]) / 2; keep = np.ones((len(cz), len(cx)), bool)
        for a, b, c, d in holes: keep &= ~((cx[None] > a) & (cx[None] < b) & (cz[:, None] > c) & (cz[:, None] < d))
        self.patch(o + xs[None, :, None] * x + zs[:, None, None] * z, xs, zs, mat, col, n, keep)


TERRA = np.array([srgb(h) for h in ("#B07C5C", "#A66F52", "#BC8A68", "#99654E", "#B28468", "#8D6250", "#C39C7C", "#A67B62", "#80594A", "#B99476")])
UP = np.array([0, 0, 1.0])


def tiles(C, o, x, up, w, L, fine=1, seed_col=1.0, big=1.0):
    """a slope of round tiles: o = lower left corner, x along the eaves, up = the way up the slope. fine 1: near, 0: farther off."""
    n = np.cross(x, up); n = n if n[2] > 0 else -n; rng = C.rng; pitch, row = .215 * big, .345 * big
    nc, nr = max(2, round(w / pitch)), max(2, round(L / row)); pitch, row = w / nc, L / nr
    if fine: s = np.array([0, .165, .17, .25, .37, .5, .63, .75, .83, .835]); h = np.array([.0, .006, .030, .062, .082, .088, .082, .062, .030, .006])
    else: s = np.array([0, .18, .34, .66, .82]); h = np.array([.0, .014, .080, .080, .014])
    k = len(s); cover = h > .02
    dh = rng.normal(0, .0065, (nr, nc)); du = rng.normal(0, .009, (nr, nc)); dv = rng.normal(0, .016, (nr, nc)); sk = rng.normal(0, .007, (nr, nc))
    slip = rng.random((nr, nc)) < .012; dv = dv - slip * rng.uniform(.03, .10, (nr, nc))
    c = TERRA[rng.choice(len(TERRA), (nr, nc), p=[.16, .15, .12, .12, .12, .09, .07, .09, .04, .04])] * rng.uniform(.87, 1.09, (nr, nc, 1)) * seed_col
    U = ((np.arange(nc)[:, None] + s[None]) * pitch).ravel(); U = np.r_[U, w]
    rep = lambda q: np.concatenate([np.repeat(q, k, axis=1), np.repeat(q[:, -1:], 1, axis=1)], 1)
    cv = np.r_[np.tile(cover, nc), False].astype(float); H = np.r_[np.tile(h, nc), 0.0]; mid = np.r_[np.tile(s - .5, nc), .5]
    sag = lambda a, b: .035 * np.sin(a * .9 + o[0]) * np.sin(b * .8 + o[1]) + .018 * np.sin(a * 2.3 + b + o[2] * 3)
    rows, cols, tt = [], [], []; v = 0.0
    for j in range(nr):
        for e, (lift, wide) in enumerate(((.024, 1.0), (.0, .84))):
            a = U + cv * (rep(du)[j] + rep(sk)[j] * (1 - 2 * e) - mid * pitch * (1 - wide)); b = (j + e) * row + (cv * rep(dv)[j] if not e else 0)
            hh = H * (1 if not e else .86) + cv * rep(dh)[j] + (lift if not e else 0) + sag(U, (j + e) * row)
            rows.append(o + a[:, None] * x + np.broadcast_to(b, U.shape)[:, None] * up + hh[:, None] * n)
            cols.append(rep(c)[j] * (.62 + .38 * np.r_[np.tile(np.clip(h / .06, 0, 1), nc), 0][:, None])); tt.append(v); v += row if not e else .05
    s_ = np.r_[0, np.cumsum(np.hypot(np.diff(U), np.diff(H)))]
    C.patch(np.stack(rows), s_, np.array(tt), "tile", np.stack(cols), n, smooth=False, flat=False)


def ridge(C, a, b, r=.12, seg=7):
    """half round tiles along the ridge from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); x = (b - a) / L; y = _u(np.cross(UP, x)); n = max(2, round(L / .38)); an = np.linspace(-.15, math.pi + .15, seg)
    P, t, c, v = [], [], [], 0.0
    for j in range(n):
        q = TERRA[C.rng.integers(len(TERRA))] * C.rng.uniform(.85, 1.15); up = C.rng.normal(0, .006)
        for e, k in enumerate((1.10, .92)):
            P.append(a + x * L * (j + e) / n + np.cos(an)[:, None] * y * r * k + np.sin(an)[:, None] * UP * r * k + UP * (up - .02)); t.append(v); v += L / n if not e else .03; c.append(np.tile(q, (seg, 1)))
    P, c = np.stack(P), np.stack(c); m = seg // 2
    C.patch(P[:, :m + 1], an[:m + 1] * r, np.array(t), "tile", c[:, :m + 1], y + UP * .3, smooth=False); C.patch(P[:, m:], an[m:] * r, np.array(t), "tile", c[:, m:], -y + UP * .3, smooth=False)


STONE, OLDWOOD = srgb("#CFC2A8"), srgb("#8C8378")
SHUT = [srgb(h) for h in ("#8F9A8C", "#A9A595", "#77877F", "#B7AD98", "#8A7F70", "#6F7F86", "#9FA79A")]


def leaf(C, o, x, n, w, h, col, lod):
    """one leaf of a slatted shutter: o = lower corner at the hinge, x away from the hinge, n its face."""
    e, th = .055, .032; F = (o, x, n, UP)
    if lod < 1:
        C.quad(o, x * w, UP * h, "paint", col, n); C.quad(o - n * th, x * w, UP * h, "paint", col * .9, -n); C.quad(o + x * w - n * th, n * th, UP * h, "paint", col, x); return
    for a, b in ((0, e), (w - e, w)): C.box(F, (a, -th, 0), (b, 0, h), "paint", col)
    for a, b in ((0, .09), (h * .46, h * .46 + .07), (h - .07, h)): C.box(F, (e, -th, a), (w - e, 0, b), "paint", col, "x-x+")
    for z0, z1 in ((.09, h * .46), (h * .46 + .07, h - .07)):      # slats: a saw-toothed sheet, falling outwards
        k = max(3, round((z1 - z0) / .058)); z = z0 + (z1 - z0) * np.repeat(np.arange(k + 1), 2)[1:-1] / k; y = np.tile([-.003, -th + .006], k)
        for s in (1, -1):
            yy = y if s > 0 else -th - y; P = o + np.array([e, w - e])[None, :, None] * x + yy[:, None, None] * n + z[:, None, None] * UP
            C.patch(P if s > 0 else P[:, ::-1], [0, w - 2 * e], np.r_[0, np.cumsum(np.hypot(np.diff(z), np.diff(y)))], "paint", col * .95, n * s)


def window(C, o, x, n, w, h, style, col, lod=1, arch=False):
    """reveal, stone surround, casement and shutters of an opening whose lower left corner is o in the wall plane."""
    dp = .20; rng = C.rng; st = STONE * rng.uniform(.9, 1.05); y = -n
    C.quad(o, y * dp, UP * h, "wall", st, x); C.quad(o + x * w, y * dp, UP * h, "wall", st, -x); C.quad(o + UP * h, x * w, y * dp, "wall", st, -UP); C.quad(o, x * w, y * dp, "stone", st, UP)
    F = (o, x, n, UP); b, t = .15, .035
    if lod >= 1:
        for lo, hi in (((-b, 0, -.02), (0, t, h + b)), ((w, 0, -.02), (w + b, t, h + b)), ((0, 0, h), (w, t, h + b))): C.box(F, lo, hi, "stone", st, "y-")
        C.box(F, (-b - .04, -dp, -.13), (w + b + .04, .10, -.02), "stone", st * .97, "y-")
    else:
        for lo, hi in (((-b, 0, 0), (0, t, h + b)), ((w, 0, 0), (w + b, t, h + b)), ((0, 0, h), (w, t, h + b)), ((-b, 0, -.13), (w + b, .08, 0))): C.box(F, lo, hi, "stone", st, "y-z-x-")
    g = o + y * (dp - .03); ajar = style == "open"; fr = srgb("#C9C2B2") * rng.uniform(.75, 1.05); half = w / 2
    def sash(o, x, n, w):
        F = (o, x, n, UP); bar = .042; nz = 4
        lum = rng.uniform(.55, 1.25); curtain = rng.random() < .35
        for k in range(nz):
            z0, z1 = h * k / nz, h * (k + 1) / nz; q = srgb("#4A5054") * lum * rng.uniform(.8, 1.2)
            if curtain and k < 3: q = srgb("#86816F") * rng.uniform(.8, 1)
            C.quad(o + UP * z0, x * w, UP * (z1 - z0), "glass", q, n)
        for a, b_ in ((0, bar), (w - bar, w)): C.box(F, (a, 0, 0), (b_, .03, h), "paint", fr, "y-z-z+")
        for k in range(nz + 1):
            c = min(max(h * k / nz, .03), h - .03); C.box(F, (bar, 0, c - .015 - .015 * (k in (0, nz))), (w - bar, .024, c + .015 + .015 * (k in (0, nz))), "paint", fr, "y-x-x+")
    if ajar:
        C.quad(g - n * .25, x * w, UP * h, "glass", srgb("#1D1A18"), n); a = rng.uniform(.9, 1.4)
        sash(g, x * math.cos(a) - n * math.sin(a), n * math.cos(a) + x * math.sin(a), half); sash(g + x * half, x, n, half)
    else:
        sash(g, x, n, half); sash(g + x * half, x, n, half)
    if style != "bare":
        both = {"wide": (3.05, 3.05), "half": (rng.uniform(1.7, 2.4), 3.0), "ajar": (rng.uniform(.35, .8), rng.uniform(.5, 1.1)), "one": (0.0, 3.05), "shut": (0.03, 0.02), "open": (3.05, 2.6)}[style]
        for s, a in zip((1, -1) if rng.random() < .5 else (-1, 1), both):
            a = a + rng.normal(0, .025) * (a > .1); H = o + (0 if s > 0 else w) * x + n * .05 + UP * .015; d = s * x * math.cos(a) + n * math.sin(a); f = _u(np.cross(d, UP)); f = f if f @ (n if a < 1.57 else -n) > 0 else -f
            leaf(C, H + d * .01, d, f, half - .012, h - .03, col, lod)


def windows_far(C, o, x, n, holes, styles, shut):
    """all windows of a wall that stands far off, a dozen quads each."""
    rng = C.rng; N = len(holes); H = np.array(holes); w, h = H[:, 1] - H[:, 0], H[:, 3] - H[:, 2]
    def q(x0, x1, z0, z1, out):                      # rectangles in the plane `out` metres before the wall
        P = [o + np.asarray(a)[:, None] * x + np.asarray(b)[:, None] * UP + out * n for a, b in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]; return np.stack(P, 1)
    x0, x1, z0, z1 = H.T; st = STONE * rng.uniform(.92, 1.05); b = .15
    C.soup(q(x0, x1, z0, z1, -.17), "glass", srgb("#4A5054") * rng.uniform(.5, 1.5, (N, 1)) * np.where(rng.random(N) < .25, 1.7, 1.0)[:, None], n)
    A, B = q(x0, x1, z0, z1, 0), q(x0, x1, z0, z1, -.17)
    for i, d in ((3, x), (1, -x), (2, -UP)): j = (i + 1) % 4; C.soup(np.stack([A[:, i], A[:, j], B[:, j], B[:, i]], 1), "wall", st, d)
    C.soup(np.concatenate([q(x0 - b, x0, z0, z1 + b, .03), q(x1, x1 + b, z0, z1 + b, .03), q(x0, x1, z1, z1 + b, .03), q(x0 - b, x1 + b, z0 - .14, z0, .08)]), "stone", st, n)
    fr = srgb("#C9C2B2") * .9; m = (x0 + x1) / 2; bars = [q(m - .05, m + .05, z0, z1, -.12), q(x0, x0 + .05, z0, z1, -.12), q(x1 - .05, x1, z0, z1, -.12)] + [q(x0, x1, z0 + h * k - .02, z0 + h * k + .02, -.12) for k in (.25, .5, .75)]; C.soup(np.concatenate(bars), "paint", fr, n)
    kind = rng.choice(styles, N)
    for s, (e, g) in enumerate(((x0, -1), (x1, 1))):
        a = np.where(kind == "bare", np.nan, np.where(kind == "shut", 0, np.where(np.isin(kind, ("half", "ajar", "one")) & (rng.random(N) < .6), rng.uniform(.5, 2.4, N), 3.05)))
        ok = ~np.isnan(a); 
        if not ok.any(): continue
        a, e_, zz0, zz1, hw = a[ok], e[ok], z0[ok], z1[ok], w[ok] / 2; foot = o + e_[:, None] * x + .05 * n; d = (-g * np.cos(a) * hw)[:, None] * x + (np.sin(a) * hw)[:, None] * n
        Q = np.stack([foot + zz0[:, None] * UP, foot + d + zz0[:, None] * UP, foot + d + zz1[:, None] * UP, foot + zz1[:, None] * UP], 1); C.soup(Q, "paint", shut * rng.uniform(.85, 1.1, (len(Q), 1)), n)
        C.soup(Q[:, [1, 0, 3, 2]] - n * .03, "paint", shut * .8, -n)


def chimney(C, o, x, y, n, h, col, w=.46, lod=1):
    """a stack over a party wall, n flues along x, with clay pots."""
    F = (np.asarray(o, float), x, y, UP); L = n * .42 + .16; C.box(F, (0, -w / 2, -1.6), (L, w / 2, h), "wall", col, "z-z+")
    C.box(F, (-.05, -w / 2 - .05, h), (L + .05, w / 2 + .05, h + .09), "stone", STONE * .86); C.box(F, (-.03, -w / 2 - .03, h - .30), (L + .03, w / 2 + .03, h - .24), "stone", STONE * .8)
    for k in range(n):
        q = TERRA[C.rng.integers(len(TERRA))] * C.rng.uniform(.8, 1.1); t = C.rng.uniform(.30, .62); r = C.rng.uniform(.095, .12); p = F[0] + x * (.08 + .42 * (k + .5)) + UP * (h + .09); tilt = _u(UP + x * C.rng.normal(0, .02))
        if C.rng.random() < .15: continue
        if lod < 0: C.lathe(p, [(r * 1.1, 0), (r, t), (.001, t)], "tile", q, 6); continue
        C.lathe(p, [(r * 1.15, 0), (r * 1.15, .06), (r, .09), (r * .90, t - .07), (r * 1.05, t - .05), (r * 1.05, t), (r * .8, t), (r * .75, t - .16)], "tile", q, 12 if lod else 8, (x, y, tilt))
        C.lathe(p + UP * (t - .1), [(r * .8, 0), (0.001, .001)], "glass", srgb("#15100D"), 8)


def dormer(C, o, x, out, w, h, pitch, col, shut, lod=1):
    """a dormer window standing on the slope: o = middle of its foot, out = the way it looks (level)."""
    dp = h / math.tan(pitch); A = o - x * w / 2; ow, oh = w - .36, h - .42; hol = [(.18, .18 + ow, .22, .22 + oh)]
    C.wall(A, x, UP, out, w, h, hol, col); window(C, A + x * .18 + UP * .22, x, out, ow, oh, C.rng.choice(["wide", "bare", "open"]), shut, lod)
    for s in (0, 1):                                 # cheeks: triangles
        P = A + x * w * s; C.patch([[P, P + UP * h], [P, P - out * dp + UP * h]], [0, h], [0, dp], "wall", col * .9, x * (2 * s - 1))
    rise = w * .5 * .42; m = o + UP * (h + rise); back = -(dp + rise / math.tan(pitch))
    C.patch([[A + UP * h, A + x * w + UP * h], [m - x * .001, m + x * .001]], [0, w], [0, rise], "wall", col, out)
    for s in (-1, 1):
        e = o + s * x * (w / 2 + .14) + UP * (h - .14 * .42) + out * .16; u = _u(m - (o + s * x * w / 2 + UP * h)); L = math.hypot(w / 2 + .14, (w / 2 + .14) * .42)
        B = -out if s > 0 else out; a = e if s > 0 else e - out * (dp + .5); tiles(C, a + UP * .03, B if s > 0 else out, u, dp + .5, L, lod)
    ridge(C, m + out * .16 + UP * .10, m + out * back + UP * .10, .10)


def house(C, at, th, w, d, eave, floors=4, pitch=20, col="#D9C29A", along=True, lod=1, base=None, bays=None, side=None, over=.45, chim=2, dorm=0, styles=None, shut=None, fh=3.25, roof=True, zend=None):
    """a plain house of the 18th century. at: middle of the ground plan; th: where its front looks, degrees from +X towards -Y;
    w: along the front, d: deep. along: the ridge runs along the front. bays, side: windows across the front and the side."""
    a = math.radians(th); n = np.array([math.cos(a), -math.sin(a), 0]); x = np.array([math.sin(a), math.cos(a), 0]); rng = C.rng; at = np.array([at[0], at[1], 0.0]); col = srgb(col) if isinstance(col, str) else col
    base = eave - floors * fh - .4 if base is None else base; shut = SHUT[rng.integers(len(SHUT))] if shut is None else srgb(shut); H = eave - base; tan = math.tan(math.radians(pitch)); half = (d if along else w) / 2; top = half * tan
    styles = styles or ["wide"] * 9 + ["half"] * 3 + ["ajar"] * 2 + ["one"] * 2 + ["shut"] * 3 + ["open"] + ["bare"]
    faces = [(at + n * d / 2 - x * w / 2, x, n, w, bays), (at + x * w / 2 + n * d / 2, -n, x, d, side), (at - x * w / 2 - n * d / 2, n, -x, d, side), (at - n * d / 2 + x * w / 2, -x, -n, w, bays)]
    for k, (o, ux, nn, L, nb) in enumerate(faces):
        o = o + UP * base; gable = (k in (1, 2)) == along; holes = []; seen = any((e - (o + ux * L / 2 + UP * H / 2)) @ nn > 0 for e in EYES)
        nb = max(1, round(L / 2.75)) if nb is None else nb; ww, tone = 1.02, col * rng.uniform(.95, 1.03)
        if nb and seen:
            for f in range(floors):
                zt = eave - base - .62 - f * fh; wh = 1.95 - .35 * (f == 0)
                for b in range(nb):
                    if rng.random() < .05 and nb > 2 and gable: continue
                    c_ = L * (b + .5) / nb; holes.append((c_ - ww / 2, c_ + ww / 2, zt - wh, zt))
        C.wall(o, ux, UP, nn, L, H, holes, tone)
        if holes and lod < 0: windows_far(C, o, ux, nn, holes, styles, shut)
        else:
          for h in holes: window(C, o + ux * h[0] + UP * h[2], ux, nn, h[1] - h[0], h[3] - h[2], rng.choice(styles), shut * rng.uniform(.88, 1.1), lod)
        F = (o, ux, nn, UP)
        if seen:
            for f in range(1, floors, 2): C.box(F, (0, 0, H - f * fh - .10), (L, .06, H - f * fh + .06), "stone", STONE * .95, "x-x+y-")
            if lod >= 1 and nb:
                for q in (0, L - .5): C.box(F, (q, 0, 0), (q + .5, .025, H), "stone", STONE, "y-z-z+")
        if gable:
            P0, P1, M = o + UP * H, o + UP * H + ux * L, o + UP * (H + top) + ux * L / 2
            C.patch([[P0, P1], [M - ux * .001, M + ux * .001]], [0, L], [0, top], "wall", tone, nn)
    if not roof: return
    rx, rn, L, W = (x, n, w, d) if along else (-n, x, d, w); g = .22; up_ = lambda s: _u(-s * rn * half + UP * top); SL = math.hypot(half + over, (half + over) * tan); hue = rng.uniform(.88, 1.08)
    for s in (1, -1):
        e = at + s * rn * (half + over) + UP * (eave - over * tan + .10); q = e - rx * (L / 2 + g); tiles(C, q, rx, up_(s), L + 2 * g, SL, 1 if lod >= 1 else 0, hue, 1.0 if np.hypot(*(at - EYE)[:2]) < 190 else 1.6 if np.hypot(*(at - EYE)[:2]) < 500 else 3)
        und = at + s * rn * half + UP * (eave - .02) - rx * (L / 2 + g)
        C.quad(und, rx * (L + 2 * g), s * rn * over - UP * over * tan, "paint", OLDWOOD * .5, -UP); C.quad(q - UP * .16, rx * (L + 2 * g), UP * .20, "paint", OLDWOOD * .7, s * rn)
        if lod >= 1:
            for r in np.arange(-L / 2, L / 2 + .1, .62): C.box((at + s * rn * half + UP * (eave - .03) + rx * r, rx, _u(s * rn - UP * tan), _u(UP + s * rn * tan)), (-.045, 0, -.13), (.045, over / math.cos(math.radians(pitch)) - .02, 0), "paint", OLDWOOD * .55, "y-z+")
        # gutter: a half pipe of tinned iron, and its down pipe
        G = e + s * rn * .07 - UP * .10; an = np.linspace(math.pi, 2 * math.pi, 7); zc = srgb("#8E9190") * rng.uniform(.6, .9)
        P = G + np.array([-1, 1])[:, None, None] * rx * (L / 2 + g) + (np.cos(an)[:, None] * s * rn + np.sin(an)[:, None] * UP) * .085
        C.patch(P, an * .085, [0, L + 2 * g], "stone", zc, s * rn - UP * .3, smooth=True); C.quad(G - rx * (L / 2 + g) - s * rn * .085 - UP * .02, rx * (L + 2 * g), s * rn * .17, "stone", zc * .35, UP)
        if lod >= 1:
            p = at + s * rn * (half + .08) + rx * (L / 2 - .30); C.lathe(p + UP * base, [(.05, 0), (.05, H - .5)], "stone", zc, 8); C.box((p + UP * (eave - .5), s * rn, rx, UP), (-.05, -.05, 0), (over - .05, .05, .10), "stone", zc)
    ridge(C, at + UP * (eave + top + .13) - rx * (L / 2 + g), at + UP * (eave + top + .13) + rx * (L / 2 + g))
    for s in (-1, 1):                                # verge: mortar and board under the last tiles
        for q in (-1, 1):
            p = at + s * rx * (L / 2 + g - .01) + q * rn * (half + over) + UP * (eave - over * tan - .06); C.quad(p, -q * rn * (half + over) + UP * (half + over) * tan, UP * .19, "stone", STONE * .75, s * rx)
    for k in range(chim):
        r = float(np.clip(-.5 + (k + rng.uniform(.0, .10)) / max(1, chim - 1), -.5 + .5 / L, .5 - .5 / L)) * L if chim > 1 else rng.uniform(-.4, .4) * L; s = rng.choice([-1, 1]) * rng.uniform(.12, .5); hh = rng.uniform(.9, 1.7)
        chimney(C, at + rx * r + rn * half * s + UP * (eave + top * (1 - abs(s))), rn, rx, int(rng.integers(2, 6)), hh, col * rng.uniform(.75, .95) if rng.random() < .6 else srgb("#A9694E"), lod=lod)
    for k in range(dorm):
        r = ((k + .5) / dorm - .5) * L * .82; s = next((q for q in (1, -1) if (EYE - at) @ (rn * q) > 0), 1); t_ = .30
        dormer(C, at + rx * r + s * rn * half * (1 - t_) + UP * (eave + top * t_ + .13), rx * s, rn * s, 1.35, 1.75, math.radians(pitch), col * .97, shut, lod)


OCHRE = ("#DDBE8A", "#D8AE7C", "#D9A98C", "#CFB79A", "#C9BEA9", "#E0C9A0", "#CF9C7E", "#D4C6AC", "#BFB5A4", "#E2CFAE")


def near():
    """the houses between 10 and 50 m."""
    C = City(7)
    P = lambda az, r: polar(az, r)
    house(C, P(13, 17.5), 72, 12, 8.6, -2.75, 3, 21, "#D8B584", chim=2, dorm=0)                        # the roof below the window, left
    house(C, P(37, 17.0), 40, 9.5, 8.0, -3.1, 3, 20, "#C9B596", chim=2, dorm=2)                        # and right, with dormers
    house(C, P(25, 27.5), 80, 10, 9.0, -4.0, 4, 20, "#D9C6A2", chim=3, dorm=1)
    house(C, P(45, 31), 86, 11, 11, 3.6, 6, 19, "#D9B07F", chim=3, side=4)                             # the tall house on the right
    house(C, P(6.5, 33), 84, 12, 10, 2.6, 6, 20, "#D9C39C", chim=3, side=4)                            # and on the left
    house(C, P(33.5, 42), 74, 13, 10, -3.2, 5, 20, "#C9BFAA", chim=3)
    house(C, P(16.5, 44), 85, 12, 10, -4.6, 5, 20, "#DBC08E", chim=3, dorm=1)
    house(C, P(24.5, 47), 66, 11, 10, -5.4, 5, 20, "#CF9F80", chim=2)
    house(C, P(60, 24), 76, 10, 8, -1.2, 5, 20, "#D6C4A0", chim=3)
    house(C, P(60, 38), 72, 13, 9, 2.0, 6, 20, "#CFA488", chim=3)
    return C


# ---- far away -----------------------------------------------------------------------------------------------------------
def fall(r):
    """height of the streets below the workshop floor at distance r: steep, then flat to the river, then the other bank."""
    return np.interp(r, [0, 20, 60, 130, 300, 430, 438, 560, 568, 700], [-14, -15, -23, -36, -47, -50, -55, -55, -50, -49])


def crest(az):
    """how high the hill stands behind the river, degrees above the eye."""
    return 2.7 + 1.25 * np.exp(-((az - 20) / 11) ** 2) - .7 * np.exp(-((az - 38) / 7) ** 2) + .35 * np.sin(az * .55) + .12 * np.sin(az * 1.7 + 1) - .02 * az


def hill(az, r):
    k = np.clip((r - 690) / (1250 - 690), 0, 1); top = np.tan(np.radians(crest(az))) * 1250 + EYE[2]; s = k * k * (3 - 2 * k)
    return -49 + (top + 49) * (.75 * s + .25 * k) + 5 * np.sin(az * 1.1 + r * .013) * k * (1 - k) * 4 - np.maximum(0, r - 1250) * .05


def far():
    """everything beyond the near houses, true to size, seen once from the middle place of the cameras."""
    C = City(21, cull=False); rng = np.random.default_rng(33)
    R = lambda az, r, z=0.0: polar(az, r, z)
    # rows of houses along the slope
    r = 58.0
    while r < 425:
        dens = np.degrees(13 / r); az = -6 + rng.uniform(0, dens)
        while az < 76:
            w = rng.uniform(10, 17); step = np.degrees(w / r)
            if rng.random() > (.10 if r < 330 else .30):
                rr = r + rng.uniform(-5, 5); fl = int(rng.integers(3, 6)); z = float(fall(rr)) + fl * 3.2 + rng.uniform(0, 1.6)
                if r > 300: z -= 2.5
                th = 90 - az * .5 - 40 + rng.choice([0, 0, 38, 45]) + rng.normal(0, 5)
                house(C, R(az, rr, 0), th, w * rng.uniform(.9, 1.05), rng.uniform(9, 12), z, fl, rng.uniform(18, 24), OCHRE[rng.integers(len(OCHRE))], along=rng.random() < .7, lod=-1, chim=int(rng.integers(1, 4)), dorm=0)
            az += step * rng.uniform(.95, 1.12)
        r += rng.uniform(15, 20) * (1 + r / 500)
    # the old town on the other bank, tall and narrow, shoulder to shoulder
    for r, k in ((590, 0), (622, 1), (660, 2), (700, 3)):
        az = -4.0
        while az < 74:
            w = rng.uniform(9, 17); fl = int(rng.integers(4, 7)); house(C, R(az, r + rng.uniform(-4, 4), 0), 0 + az + rng.normal(0, 7), w, 11, float(-50 + k * 4 + fl * 3.1), fl, 22, OCHRE[rng.integers(len(OCHRE))], along=rng.random() < .75, lod=-1, chim=2); az += np.degrees(w / r) * (1.0 if rng.random() < .93 else 1.8)
    # convents and garden walls on the hill
    for _ in range(46):
        az, r = rng.uniform(0, 70), rng.uniform(740, 1200); house(C, R(az, r, 0), az + rng.normal(0, 25), rng.uniform(12, 38), 10, float(hill(az, r)) + rng.uniform(5, 11), 3, 22, OCHRE[rng.integers(len(OCHRE))], lod=-1, chim=1)
    # the old chapel of Fourviere with its small bell tower, and the long house beside it
    az = 17.6; z = float(hill(az, 1235)); house(C, R(az, 1225), 30, 34, 13, z + 13, 2, 26, "#DCCFB4", lod=-1, chim=0); tower(C, R(az + 1.05, 1222, z), 30, 6.5, 24, 6, "#D8CCB4", dome=True); house(C, R(az - 1.9, 1228), 18, 48, 12, z + 11, 3, 22, "#D9C6A2", lod=-1, chim=3)
    tower(C, R(14.2, 330, -47), 62, 8.5, 40, 25, "#CDBFA4"); house(C, R(12.6, 338), 62 + 90, 15, 34, -47 + 18, 1, 38, "#C9BCA2", along=False, lod=-1, chim=0, bays=1, side=5)      # the parish church
    tower(C, R(33.0, 640, -48), 40, 9, 33, 20, "#C6B89E")
    ground(C, rng); return C


def tower(C, o, th, w, h, spire, col, dome=False):
    a = math.radians(th); n = np.array([math.cos(a), -math.sin(a), 0]); x = np.array([math.sin(a), math.cos(a), 0]); col = srgb(col); F = (o, x, n, UP); W = w / 2
    C.box(F, (-W, -W, 0), (W, W, h), "wall", col)
    for z, e in ((h * .55, .35), (h * .72, .35), (h, .6)): C.box(F, (-W - e, -W - e, z - .5), (W + e, W + e, z + .3), "stone", col * .92)
    for d, u in ((n, x), (-n, x), (x, n), (-x, n)):      # belfry openings with round heads, and corner pilasters
        for s in (-.24, .24):
            c = o + d * (W + .06) + u * w * s; q = np.linspace(0, math.pi, 9); hw = w * .115; z0, z1 = h * .76, h * .90
            top = np.stack([c + u * hw * math.cos(k) + UP * (z1 + hw * math.sin(k)) for k in q]); bot = np.stack([c + u * hw * math.cos(k) + UP * z0 for k in q]); C.patch([bot, top], np.arange(9.), [0, 1], "glass", srgb("#2C2826"), d)
        c = o + d * (W + .08); C.quad(c - u * .5 + UP * h * .60, u * 1.0, UP * 2.2, "glass", srgb("#2C2826"), d)
    q = np.arange(9) / 8 * 2 * math.pi + math.pi / 8 + a
    if dome:
        C.lathe(o + UP * h, [(W * 1.0, 0), (W * 1.0, .5), (W * .95, 2), (W * .7, 3.6), (W * .35, 4.6), (W * .33, 6.5), (W * .42, 6.7), (W * .2, 8), (.01, 9.5)], "stone", srgb("#7C8288"), 16)
    else:
        P = np.stack([o + UP * (h + .3 + k * spire) + np.stack([np.cos(q), np.sin(q), 0 * q], 1) * W * 1.04 * (1 - k) for k in np.linspace(0, .985, 12)]); C.patch(P, np.arange(9.), np.arange(12.), "stone", srgb("#A79C8A"), None)
        for sx in (-1, 1):
            for sy in (-1, 1): C.lathe(o + x * sx * W * .86 + n * sy * W * .86 + UP * h, [(.62, 0), (.62, 1.6), (.02, 4.8)], "stone", srgb("#A79C8A"), 6)
    t = o + UP * (h + (spire if not dome else 9.5)); C.box((t, x, n, UP), (-.08, -.08, -.3), (.08, .08, 2.6), "paint", srgb("#3A3632")); C.box((t, x, n, UP), (-.7, -.07, 1.5), (.7, .07, 1.7), "paint", srgb("#3A3632"))


def ground(C, rng):
    az = np.linspace(-12, 82, 150); r = np.r_[np.linspace(8, 430, 40), 438, 439]; at = lambda A, R, Z_: np.stack([EYE[0] - R * np.cos(np.radians(A)), EYE[1] + R * np.sin(np.radians(A)), Z_], -1)
    A, R = np.meshgrid(az, r); C.patch(at(A, R, fall(R)), az, r, "ground", srgb("#8E8069"), UP)
    A, R = np.meshgrid(az, [436, 564]); C.patch(at(A, R, 0 * R - 55), az, [0, 1.], "water", srgb("#9FB0B0"), UP)
    A, R = np.meshgrid(az, [562, 562.1, 600, 700]); Z_ = np.array([-56, -50, -50, -49.])[:, None] + 0 * A; C.patch(at(A, R, Z_), az, [0, 1., 2, 3], "ground", srgb("#A4957B"), UP)
    az = np.linspace(-12, 82, 700); r = np.linspace(690, 1500, 90); A, R = np.meshgrid(az, r); Z_ = hill(A, R) + 1.6 * np.sin(A * 9 + R * .05) * np.sin(R * .07); C.patch(at(A, R, Z_), az, r, "leaf", srgb("#5F6A3E"), UP, smooth=True)
    # trees: lumpy balls of leaves on the hill, along both quays and in a few gardens
    u, v = np.meshgrid(np.linspace(0, 2 * math.pi, 11), np.linspace(.08, math.pi - .5, 7)); B = np.stack([np.cos(u) * np.sin(v), np.sin(u) * np.sin(v), np.cos(v)], -1)
    def tree(p, w, h, c):
        q = B * (1 + .22 * np.sin(B @ rng.normal(0, 4, 3) + rng.uniform(0, 6))[..., None] + .10 * rng.normal(0, 1, B.shape[:2])[..., None]); q[:, -1] = q[:, 0]; C.patch(p + UP * h * .55 + q * (w / 2, w / 2, h / 2), np.arange(11.), np.arange(7.), "leaf", c, None, smooth=True)
    G = [srgb(h) for h in ("#5B6638", "#6C7040", "#4E5C36", "#7C7844", "#586B45")]
    for _ in range(7000):
        a, q = rng.uniform(-3, 74), 1500 - 800 * rng.random() ** .8; q = min(q, 1290); s = np.sin(a * 1.9 + q * .021) + np.sin(a * .7 - q * .009)
        if s < -.35 and rng.random() < .85: continue
        h = rng.uniform(6, 13); tree(at(a, q, float(hill(a, q)) - 1), h * rng.uniform(.7, 1.1), h, G[rng.integers(5)] * rng.uniform(.7, 1.15))
    for q, z in ((432, -50), (572, -50)):
        for a in np.arange(-3, 74, .95 if q < 500 else .75):
            if rng.random() < .8: h = rng.uniform(8, 13); tree(at(a + rng.normal(0, .1), q, z), h * .6, h, G[rng.integers(5)] * rng.uniform(.8, 1.1))
    for _ in range(90):
        a, q = rng.uniform(0, 70), rng.uniform(190, 420); h = rng.uniform(6, 11); tree(at(a, q, float(fall(q))), h * .8, h, G[rng.integers(5)])


# ---- making the pictures (Cycles, once) -----------------------------------------------------------------------------------
SUN = -D.SUN_DIR
HAZE = 1500.0                                         # metres in which two thirds of a thing drown in the air


def air(az, el):
    """colour of the hazy sky low over the town: warm towards the sun, cooler away from it. Degrees; numpy."""
    k = np.exp(-np.maximum(0, np.asarray(az, float) + 23) / 42)[..., None]; return srgb("#F2CFA0") * k * 1.75 + srgb("#C9D0D6") * (1 - k) * 1.12


def _materials():
    import bpy
    from .nodes import Tree
    out = {}
    for name in City.MATS:
        m = bpy.data.materials.new("outside " + name); m.use_nodes = True; t = Tree(m.node_tree); P = t.pos(); x, y, z = t.split(P); c = t.attr("col", out="Color"); rough, nrm, glow = .9, None, None
        big = t.noise(P, .35, 5, .6); mid = t.noise(P, 2.2, 6, .65); fine = t.noise(P, 26, 4, .65)
        if name == "wall":
            run = t.noise(t.xyz(t.mul(x, 3.2), t.mul(y, 3.2), t.mul(z, .22)), 1, 5, .62)      # rain has run down the plaster
            c = t.gain(c, t.lerp(big, .80, 1.18)); c = t.mix(t.mul(t.step(run, .50, .74), .34), c, srgb("#7F7565")); c = t.mix(t.mul(t.step(mid, .62, .70), .45), c, srgb("#C7B69A")); c = t.mix(t.mul(t.step(t.noise(P, .9, 6, .7), .63, .67), .5), c, srgb("#A08C72"))
            nrm = t.bump(t.add(t.mul(mid, .7), t.mul(fine, .3)), .35, .03)
        elif name == "tile":
            c = t.gain(c, t.lerp(big, .72, 1.25)); c = t.mix(t.mul(t.step(mid, .56, .74), .55), c, srgb("#8C8168")); c = t.mix(t.mul(t.step(t.noise(P, 9, 4, .7), .62, .70), .5), c, srgb("#C2B48E")); c = t.mix(t.mul(t.step(big, .56, .70), .32), c, srgb("#57503C"))
            nrm = t.bump(fine, .3, .006)
        elif name in ("stone", "paint"):
            c = t.gain(c, t.lerp(mid, .78, 1.16)); c = t.mix(t.mul(t.step(fine, .55, .75), .22), c, srgb("#6E6656"))
        elif name == "glass":                        # old panes show a piece of sky, each a little askew
            glow = t.gain(c, t.lerp(t.noise(P, 1.7, 2), .25, 1.15)); c = t.gain(c, .12)
        elif name == "leaf":
            c = t.gain(c, t.lerp(t.noise(P, .16, 6, .7), .45, 1.5)); c = t.mix(t.step(t.noise(P, .012, 3), .45, .62), c, t.gain(srgb("#8C8450"), t.lerp(mid, .7, 1.2)))
        elif name == "ground": c = t.gain(c, t.lerp(big, .7, 1.2))
        elif name == "water":
            glow = t.gain(srgb("#E9D3AE"), t.lerp(t.noise(t.xyz(t.mul(x, .02), t.mul(y, .11), 0), 1, 6, .7), .25, 1.35)); c = srgb("#50605E")
        b = t.new("ShaderNodeBsdfDiffuse"); t.put(b.inputs[0], c); s = b.outputs[0]
        if nrm is not None: t.put(b.inputs["Normal"], nrm)
        if glow is not None:
            e = t.new("ShaderNodeEmission"); t.put(e.inputs[0], glow); a = t.new("ShaderNodeAddShader"); t.nt.links.new(s, a.inputs[0]); t.nt.links.new(e.outputs[0], a.inputs[1]); s = a.outputs[0]
        d = t.v("SUBTRACT", P, tuple(EYE)); dx, dy, dz = t.split(d); r = t.v("LENGTH", d); az = t.m("ARCTAN2", dy, t.mul(dx, -1))
        k = t.m("EXPONENT", t.mul(t.max(0, t.add(az, math.radians(23))), -1 / math.radians(42))); h = t.new("ShaderNodeEmission")
        t.put(h.inputs[0], t.v("ADD", t.gain(srgb("#F2CFA0") * 1.75, k), t.gain(srgb("#C9D0D6") * 1.12, t.sub(1, k))))
        x_ = t.new("ShaderNodeMixShader"); t.put(x_.inputs[0], t.sub(1, t.m("EXPONENT", t.mul(r, -1 / HAZE)))); t.nt.links.new(s, x_.inputs[1]); t.nt.links.new(h.outputs[0], x_.inputs[2]); t.finish(x_.outputs[0]); out[name] = m
    return [out[n] for n in City.MATS]


def _mesh(C, name, mats, uv=None):
    import bpy
    v, f = np.vstack(C.P), np.vstack(C.F); me = bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32))
    me.polygons.foreach_set("material_index", np.concatenate(C.M).astype(np.int32)); me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.concatenate(C.smooth))
    a = me.attributes.new("col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[np.vstack(C.C), np.ones(len(v))].astype(np.float32).ravel())
    if uv is not None: u = me.uv_layers.new(name="UVMap"); u.uv.foreach_set("vector", uv[f.ravel()].astype(np.float32).ravel())
    for m in mats: me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if C.HP:                                         # unseen sides: they still cast their shadow
        h = bpy.data.meshes.new(name + " back"); h.from_pydata(np.vstack(C.HP).tolist(), [], np.vstack(C.HF).tolist()); o2 = bpy.data.objects.new(h.name, h); o2.visible_camera = False; bpy.context.scene.collection.objects.link(o2); h.materials.append(mats[0])
    return ob


def _daylight():
    """sun and sky of the pictures."""
    import bpy
    from mathutils import Vector
    from . import light
    from .nodes import Tree
    light.clear(); light.lamp("Sun", "SUN", (0, 0, 60), energy=7.0, color=light.kelvin(4300), size=math.radians(.8), direction=tuple(D.SUN_DIR))
    w = bpy.data.worlds.new("Outside"); bpy.context.scene.world = w; w.use_nodes = True; t = Tree(w.node_tree)
    d = t.new("ShaderNodeTexCoord").outputs["Generated"]; x, y, z = t.split(d); s = t.v("DOT_PRODUCT", d, tuple(SUN)); c = t.mix(t.step(z, -.05, .75), srgb("#D9D3C6"), srgb("#8FB0D4")); c = t.mix(t.step(s, .25, 1.0), c, tuple(srgb("#FFD9A0") * 2.2))
    b = t.new("ShaderNodeBackground"); t.put(b.inputs[0], c); b.inputs[1].default_value = 1.9; o = t.new("ShaderNodeOutputWorld"); t.nt.links.new(b.outputs[0], o.inputs[0])


def _pack(C, size=4096, gap=3):
    """a place for every patch in one square image: shelves, tallest first. -> uv per vertex, texels of a patch 1 m wide at 10 m."""
    c = np.array(C.charts); lo, hi = 1.0, 400000.0
    def shelves(k, place=False):
        w = np.maximum(2, np.ceil(c[:, 0] * c[:, 2] * k)).clip(max=size - 2 * gap) + gap; h = np.maximum(2, np.ceil(c[:, 1] * c[:, 2] * k)).clip(max=size - 2 * gap) + gap; o = np.lexsort((-w, -h)); x = y = gap; top = 0; at = np.zeros((len(c), 2))
        for i in o:
            if x + w[i] > size: x, y, top = gap, y + top, 0
            top = max(top, h[i]); at[i] = x, y; x += w[i]
        return (y + top <= size) if not place else (at, w - gap, h - gap)
    for _ in range(22):
        m = (lo + hi) / 2; lo, hi = (m, hi) if shelves(m) else (lo, m)
    at, w, h = shelves(lo, True); k = np.concatenate(C.K); st = np.vstack(C.ST)
    return (at[k] + st / np.maximum(1e-9, c[k, :2]) * np.stack([w, h], 1)[k]) / size, lo / 10


# ---- in the film ----------------------------------------------------------------------------------------------------------
def _save(a, path):
    """[h, w, 3] linear, first row at the bottom -> half float EXR."""
    import bpy
    h, w = a.shape[:2]; im = bpy.data.images.new(path.stem + "_out", w, h, float_buffer=True, is_data=True); px = np.ones((h, w, 4), np.float32); px[..., :3] = a; im.pixels.foreach_set(px.ravel())
    r = bpy.context.scene.render.image_settings; r.file_format = "OPEN_EXR"; r.color_mode = "RGB"; r.color_depth = "16"; r.exr_codec = "DWAA"; im.save_render(str(path), scene=bpy.context.scene)


def _read(path):
    import bpy
    im = bpy.data.images.load(str(path)); im.colorspace_settings.name = "Non-Color"; w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)


def bake_near(C, uv, samples=64, size=4096):
    """lights the near houses once: colour, sun, sky, their own shadows and the haze, all in one image."""
    import bpy
    from . import light
    mats = _materials(); ob = _mesh(C, "near", mats, uv); _daylight(); light.settings("CYCLES", samples); c = bpy.context.scene.cycles; c.use_adaptive_sampling = False; c.max_bounces = 3; c.diffuse_bounces = 2; c.sample_clamp_indirect = 3
    im = bpy.data.images.new("near", size, size, float_buffer=True, is_data=True)
    for m in mats: n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; m.node_tree.nodes.active = n
    bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.bake(type="COMBINED", margin=2, margin_type="EXTEND", use_clear=True)
    a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); _save(a.reshape(size, size, 4)[..., :3], DIR / "near.exr")


def render_far(C, path, samples=48):
    """the far town on a clear ground, by direction; sky() goes behind it."""
    import bpy
    from . import light
    _mesh(C, "far", _materials()); _daylight(); c = light.camera(tuple(EYE), tuple(EYE + (-1, 0, 0)), 50); c.data.clip_end = 9000; c.data.type = "PANO"; c.data.panorama_type = "EQUIRECTANGULAR"; r = math.radians
    c.data.longitude_min, c.data.longitude_max, c.data.latitude_min, c.data.latitude_max = r(AZ[0]), r(AZ[1]), r(EL[0]), r(EL[1])
    light.settings("CYCLES", samples, PANO); sc = bpy.context.scene; sc.cycles.max_bounces = 2; sc.render.film_transparent = True; i = sc.render.image_settings; i.file_format = "OPEN_EXR"; i.color_mode = "RGBA"; i.color_depth = "16"; i.exr_codec = "ZIP"
    sc.render.filepath = str(path); bpy.ops.render.render(write_still=True)


def _fbm(x, y, seed, octaves=7, gain=.52):
    """smooth noise 0..1 on any coordinates."""
    rng = np.random.default_rng(seed); g = rng.random((256, 256)); out, amp, tot = 0, 1.0, 0
    for o in range(octaves):
        i, j = np.floor(x).astype(int), np.floor(y).astype(int); u, v = x - i, y - j; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v); q = lambda a, b: g[a & 255, b & 255]
        out = out + amp * ((q(i, j) * (1 - u) + q(i + 1, j) * u) * (1 - v) + (q(i, j + 1) * (1 - u) + q(i + 1, j + 1) * u) * v); tot += amp; amp *= gain; x, y = x * 2.03 + 17.3, y * 2.03 + 5.1
    return out / tot


def sky(az, el):
    """evening sky with thin cloud, by direction (degrees)."""
    low = air(az, el); k = np.clip(el / 30, 0, 1)[..., None] ** .75; col = low * (1 - k) + srgb("#8FB3D9") * 1.05 * k
    e = np.radians(np.maximum(el, .6) + 2.2); d = 1 / np.tan(e); a = np.radians(az); x, y = d * np.cos(a), d * np.sin(a); s = .8 * x + .6 * y; q = -.6 * x + .8 * y      # a flat layer of cloud seen from below, combed by the wind
    w = _fbm(s * .9 + 3, q * .9, 1, 4); veil = _fbm(s * .75 + w * 1.3 + 20, q * 2.6 + w * 2.2 + 9, 2); puff = _fbm(s * 1.9 + 40, q * 2.3 + w, 3, 8, .56)
    f = np.clip((veil - .47) / .24, 0, 1) * .62 + np.clip((puff - .53) / .20, 0, 1) ** 1.3 * .55; f = np.clip(f, 0, 1) * np.clip((el + .5) / 5, .15, 1); lit = air(az, el) * 1.12 + srgb("#FFE6C8") * .32; shade = np.clip((puff - .60) / .2, 0, 1)[..., None] * np.clip(f, 0, 1)[..., None] * .20
    return col * (1 - f[..., None] * .85) + lit * (1 - shade) * f[..., None] * .85


def compose_far(path):
    a = _read(path); h, w = a.shape[:2]; az, el = np.meshgrid(AZ[0] + (np.arange(w) + .5) / w * (AZ[1] - AZ[0]), EL[0] + (np.arange(h) + .5) / h * (EL[1] - EL[0])); al = np.clip(a[..., 3:], 0, 1)
    _save(np.where(al > 0, a[..., :3], 0) + sky(az, el) * (1 - al), DIR / "far.exr")


def available():
    return all((DIR / n).exists() for n in ("near.npz", "near.exr", "far.exr"))


def build(collection):
    """-> {name: object}. Seen by the camera only; needs the files made by make()."""
    import bpy
    from .nodes import Tree
    if not available(): print("outside: no pictures in", DIR); return {}
    def image(n):
        im = bpy.data.images.load(str(DIR / n), check_existing=True); im.colorspace_settings.name = "Non-Color"; return im
    def material(name, im, k, far):
        m = bpy.data.materials.get(name)
        if m: return m
        m = bpy.data.materials.new(name)
        if m.node_tree is None: m.use_nodes = True
        t = Tree(m.node_tree); q = t.new("ShaderNodeTexImage", image=im, extension="EXTEND", interpolation="Linear")
        if far:                                      # by direction only: far things do not move when the camera does
            x, y, z = t.split(t.new("ShaderNodeNewGeometry").outputs["Incoming"]); az = t.m("ARCTAN2", t.mul(y, -1), x); el = t.m("ARCSINE", t.mul(z, -1)); r = math.radians
            t.put(q.inputs[0], t.xyz(t.step(az, r(AZ[0]), r(AZ[1]), smooth=False), t.step(el, r(EL[0]), r(EL[1]), smooth=False), 0))
        e = t.new("ShaderNodeEmission"); t.put(e.inputs[0], q.outputs[0]); t.put(e.inputs[1], t.value(k, "outside strength")); t.finish(e.outputs[0])
        m.cycles.emission_sampling = "NONE"; return m
    def put(name, v, f, m, uv=None):
        me = bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
        me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32)); me.update(calc_edges=True)
        if uv is not None: me.uv_layers.new(name="UVMap").uv.foreach_set("vector", uv[f.ravel()].astype(np.float32).ravel())
        me.materials.append(m); o = bpy.data.objects.new(name, me); collection.objects.link(o)
        for a in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_volume_scatter"): setattr(o, a, False)
        return o
    d = np.load(DIR / "near.npz"); out = {"RoomRoofs": put("RoomRoofs", d["v"], d["f"], material("outside near", image("near.exr"), GLOW["near"], False), d["uv"])}
    az, el = np.radians(np.linspace(-8, 80, 45)), np.radians(np.linspace(-32, 40, 25)); r = np.interp(np.degrees(az), [48, 54], [56, 47]); A, E_ = np.meshgrid(az, el); R = np.broadcast_to(r, A.shape)
    v = EYE + np.stack([-R * np.cos(E_) * np.cos(A), R * np.cos(E_) * np.sin(A), R * np.sin(E_)], -1).reshape(-1, 3); i, j = np.meshgrid(np.arange(24), np.arange(44), indexing="ij"); f = np.stack([i * 45 + j, i * 45 + j + 1, i * 45 + j + 46, i * 45 + j + 45], -1).reshape(-1, 4)
    out["RoomSky"] = put("RoomSky", v, f, material("outside far", image("far.exr"), GLOW["far"], True))
    return out


# ---- making the files again: blender -b --python-expr "import sys; sys.path.insert(0, FILM); from loomlib import outside; outside.make('near', WORK)"
def make(step, work):
    """shape (no graphics card, 20 s) first, then near (65 s), far (55 s with building) and compose (15 s, no graphics card)."""
    from . import build as B
    B.reset(); work = Path(work); work.mkdir(parents=True, exist_ok=True); DIR.mkdir(parents=True, exist_ok=True)
    if step in ("shape", "near"): C = near(); uv, _ = _pack(C)
    if step == "shape": np.savez(DIR / "near.npz", v=np.vstack(C.P).astype(np.float32), f=np.vstack(C.F).astype(np.int32), uv=uv.astype(np.float32))
    if step == "near": bake_near(C, uv)
    if step == "far": render_far(far(), work / "far_raw.exr", 24)
    if step == "compose": compose_far(work / "far_raw.exr")
