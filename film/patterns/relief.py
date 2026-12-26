"""Flowers and leaves modelled as curved sheets in space, seen from the front,
then translated to weaves. This is what gives true three-quarter views,
overlaps and turned-over edges. x right, y up, z towards the viewer; threads.

Light comes from the LEFT and hardly from above. Turning the cloth over swaps
light and dark AND mirrors left and right, so a side light falls from the same
side on both faces of the silk.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from botany import SATIN, TWILL_S, TWILL_Z, bezier, smooth, spline, steps, tri

LIGHT = np.array([-0.78, 0.20, 0.60]); LIGHT /= np.linalg.norm(LIGHT)


def rot(axis, a):
    c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]),
            "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def facing(lean, towards):
    """Rotation taking +z to the direction a flower looks: `towards` radians in
    the picture plane, `lean` radians away from the viewer (0 = full face)."""
    return rot("z", towards) @ rot("y", lean) @ rot("z", -towards)


class Relief:
    """A few curved sheets sharing one depth order."""

    def __init__(self, ss=4):
        self.ss, self.parts = ss, []

    def add(self, fn, tone, nid=None):
        """fn(U,V)->X,Y,Z with U in -1..1, V in 0..1.
        tone(a) gets dict U,V,lam,back,X,Y,Z and returns (level, kind) or level."""
        U, V = np.meshgrid(np.linspace(-1, 1, 70), np.linspace(0, 1, 70))
        X, Y, _ = fn(U, V)
        su = np.percentile(np.hypot(np.diff(X, axis=1), np.diff(Y, axis=1)), 99.5)
        sv = np.percentile(np.hypot(np.diff(X, axis=0), np.diff(Y, axis=0)), 99.5)
        k = self.ss / 0.62
        nu, nv = int(min(1400, max(24, 69 * su * k))), int(min(1800, max(24, 69 * sv * k)))
        U, V = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv))
        X, Y, Z = fn(U, V)
        d = lambda A, ax: np.gradient(A, axis=ax)
        sm = fn.plain(U, V) if hasattr(fn, "plain") else (X, Y, Z)       # light falls on the leaf, not on its teeth
        a = [d(A, 1) for A in sm]; b = [d(A, 0) for A in sm]
        n = np.stack([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])
        n /= np.linalg.norm(n, axis=0) + 1e-12
        back = n[2] < 0
        n = np.where(back, -n, n)
        lam = np.tensordot(LIGHT, n, 1)
        self.parts.append(dict(X=X, Y=Y, Z=Z, U=U, V=V, lam=lam, back=back, tone=tone, nz=n[2],
                               id=len(self.parts) if nid is None else nid))

    def bounds(self):
        return (min(p["X"].min() for p in self.parts), min(p["Y"].min() for p in self.parts),
                max(p["X"].max() for p in self.parts), max(p["Y"].max() for p in self.parts))

    def put(self, sh, cx=0.0, cy=0.0, halo=1.5, line=1.15, eps=0.35, only=None, crumbs=14, contour=1.3, fill=True):
        ss = self.ss
        x0, y0, x1, y1 = self.bounds()
        pad = int((halo + 2) * ss) + 2
        ox, oy = int(np.floor((x0 + cx) * ss)) - pad, int(np.floor((y0 + cy) * ss)) - pad
        w, h = int((x1 - x0) * ss) + 2 * pad + 3, int((y1 - y0) * ss) + 2 * pad + 3
        flat = lambda k: np.concatenate([p[k].ravel() for p in self.parts])
        X, Y, Z = flat("X"), flat("Y"), flat("Z")
        px = np.floor((Y + cy) * ss).astype(int) - oy
        px = px * w + np.floor((X + cx) * ss).astype(int) - ox
        order = np.argsort(Z, kind="stable")
        win = np.full(w * h, -1, np.int64)
        win[px[order]] = order
        win = win.reshape(h, w)
        got = win >= 0
        solid = ndi.binary_closing(got, iterations=2)
        _, (iy, ix) = ndi.distance_transform_edt(~got, return_indices=True)
        win = win[iy, ix]
        # tones, part by part
        lev = np.concatenate([np.zeros(0)]); kinds = []
        L, K, I = [], [], []
        for p in self.parts:
            r = p["tone"](p)
            t, kd = r if isinstance(r, tuple) else (r, SATIN)
            L.append(np.broadcast_to(t, p["X"].shape).ravel()); K.append(np.broadcast_to(kd, p["X"].shape).ravel())
            I.append((p["id"] * 2 + p["back"]).ravel())
        lev = np.concatenate(L)[win].astype(np.float32); kd = np.concatenate(K)[win].astype(np.uint8)
        lab = np.concatenate(I)[win]; z = Z[win]
        lab = np.where(solid, lab, -1); z = np.where(solid, z, -1e6)
        lab = np.where(solid, ndi.median_filter(lab, 3), -1)
        # a ground line on the farther side of every overlap
        ln = np.zeros((h, w), bool)
        for rad in (line * ss, line * ss * 0.55):
            for a in np.linspace(0, 2 * np.pi, 20, endpoint=False):
                dy, dx = int(round(rad * np.sin(a))), int(round(rad * np.cos(a)))
                q, zq = np.roll(lab, (dy, dx), (0, 1)), np.roll(z, (dy, dx), (0, 1))
                ln |= (q != lab) & (q >= 0) & (zq > z + eps)
        lev[ln & solid] = 1; kd[ln & solid] = SATIN
        # crumbs too small to weave go back to ground
        cl, nc = ndi.label((lev > 1) & solid)
        area = np.bincount(cl.ravel())
        crumb = (area < crumbs * ss * ss)[cl] & (cl > 0)
        lev[crumb] = 1; kd[crumb] = SATIN
        touching = ndi.binary_opening(solid & ~crumb, iterations=ss // 2)
        solid = ndi.binary_dilation(touching, iterations=ss // 2) & solid
        solid = ndi.binary_fill_holes(solid) if fill else solid
        if contour:                                     # a firm outline holds pale and shaded parts
            rim = solid & (ndi.distance_transform_edt(solid) <= contour * ss)
            lev[rim] = 7; kd[rim] = SATIN
        ring = ndi.distance_transform_edt(~solid) <= halo * ss
        Yi, Xi, ky, kx = sh._idx(ox, oy, h, w)
        ok = ky[:, None] & kx[None, :]
        if only is not None:
            ok &= only[np.ix_(Yi, Xi)]
        yy, xx = np.nonzero(ring & ~solid & ok)
        sh.tone[Yi[yy], Xi[xx]] = 1; sh.kind[Yi[yy], Xi[xx]] = SATIN; sh.fig[Yi[yy], Xi[xx]] = False
        yy, xx = np.nonzero(solid & ok)
        sh.tone[Yi[yy], Xi[xx]] = lev[yy, xx]; sh.kind[Yi[yy], Xi[xx]] = kd[yy, xx]; sh.fig[Yi[yy], Xi[xx]] = True


# ------------------------------------------------------------------ petals

def petal3(M, az, L, Wd, psi, claw=0.35, blunt=0.35, notch=0.05, cup=0.0, ruffle=0.0, nr=3, curl=0.0,
           curl_at=0.8, uneven=0.25, seed=0.0, r0=0.0, point=0.0, h0=0.0, wmax=0.65, close=0.0, side_curl=0.0, fringe=0.0):
    """One petal of a flower whose axis is +z before the rotation M.
    psi: angles (degrees) of the petal against the axis, from claw to edge: 0 = upright,
         90 = spread flat, more = bent back.
    curl: extra bend (degrees) of the outermost part = turned-over edge.
    cup: curvature across, 1 = wraps a circle as wide as the petal."""
    kn = np.linspace(0, 1, len(psi)); psi = np.asarray(psi, float)
    ca, sa = np.cos(az), np.sin(az)

    def fn(U, V):
        A = np.abs(U)
        at = curl_at + uneven * 0.3 * np.sin(2.3 * U + seed) + 0.10 * uneven * np.sin(5 * U + 2 * seed)
        ang = np.interp(V, kn, psi) + curl * smooth(at, at + 0.22, V)
        ang = np.radians(ang)
        E = 1 - blunt * A ** 2.4 - notch * np.exp(-(U / 0.15) ** 2) + point * (1 - A) ** 1.5 \
            + 0.022 * np.sin(4 * U + 3 * seed) + fringe * np.abs(((U * 7 + seed) % 1) - 0.5)
        dv = np.gradient(V, axis=0) * L * E
        rho = r0 + np.cumsum(np.sin(ang) * dv, axis=0)
        z = h0 + np.cumsum(np.cos(ang) * dv, axis=0)
        w = Wd * (claw + (1 - claw) * np.sin(np.pi / 2 * np.clip(V / wmax, 0, 1))) * (1 - close * smooth(wmax, 1, V))
        s = -U * w                                   # so that the front is the side facing the axis
        if cup > 0:
            k = cup / Wd
            t = np.sin(s * k) / k; back = (1 - np.cos(s * k)) / k
        else:
            t, back = s, 0
        rho = rho - back * np.cos(ang * 0.6) ; z = z + back * np.sin(ang) * 0.35
        rf = ruffle * L * np.sin(nr * np.pi * U + 2 * seed) * V ** 3
        rho = rho + rf * np.cos(ang); z = z + rf * np.sin(ang) + side_curl * L * A ** 4 * V
        P = np.stack([ca * rho - sa * t, sa * rho + ca * t, z])
        return tuple(np.tensordot(M, P, 1))
    return fn


def petal_weave(n=8, seed=0.0, deep=0.30, gain=1.15, levels=(1, 3, 5, 7), back_level=7, strokes=0.40, flame=0.0,
                floor=1.6, bias=0.0, claw=0.55, veins=0.0):
    """light -> weave, with bercles running along the petal.
    claw: how far the shadow of the throat climbs; veins: fine ground lines."""
    def f(p):
        U, V, lam = p["U"], p["V"], p["lam"]
        # strokes narrower than the petal is wide, no two alike
        ph = U * n / 2 + 0.16 * np.sin(7 * U + seed * 6) + seed
        s = tri(ph)
        own = 0.5 + 0.5 * np.sin(np.floor(ph) * 2.4 + seed * 9)       # each stroke has its own length
        x = gain * (lam - 0.50) + 0.60 + bias
        throat = claw * (1 - smooth(0.0, deep + 0.30 + 0.28 * (own - 0.5), V + 0.35 * (s - 0.5)))
        x = x - throat + strokes * (s - 0.5) * (0.35 + 0.65 * smooth(1.0, 0.70, V))
        t = steps(floor + (7.4 - floor) * np.clip(x, 0, 1), levels)
        if veins:
            t = np.where((s < 0.10) & (V > 0.12) & (V < veins * (0.65 + 0.45 * own)) & (np.abs(U) < 0.92), 1, t)
        if flame:
            c = flame * (0.55 + 0.45 * tri(V * 4.5 - np.abs(U) * 2.2)) * smooth(1.0, 0.60, V)
            t = np.where(np.abs(U) < c * (0.55 + 0.5 * tri(V * 7 - np.abs(U) * 5)), np.minimum(t, 3), t)
        y = lam + 0.30 * (s - 0.5)
        tb = np.where(y > 0.45, back_level, np.where(y > 0.12, back_level - 2, back_level - 4))
        return np.where(p["back"], tb, t)
    return f


# ------------------------------------------------------------------ leaves

def leaf3(pts, width, fold=(25, 25), turn=None, teeth=8, depth=0.34, veins=7, seed=0.0, through=True,
          fat=0.62, arch=0.35, wave=0.05, lit=None, contrast=1.0, stalk=0.0):
    """Leaf as a folded, twisting sheet on a curved midrib.
    fold: how far each half (left, right of the rib, looking to the tip) rises out
    of the picture, in degrees. turn: list of (side, centre, spread, degrees): over
    that stretch the half rolls over and shows its back."""
    c = spline(pts) if through else bezier(pts, np.linspace(0, 1, 500))
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(c[0]), np.diff(c[1])))]); length = s[-1]; s /= length
    r = np.random.default_rng(int(seed * 1000) + 5)
    tq = np.sort(np.linspace(0, 1, teeth + 1)[1:-1] + 0.25 / teeth * r.uniform(-1, 1, teeth - 1))
    tq = np.concatenate([[0], tq, [1]])
    big = r.uniform(0.6, 1.25, teeth)
    k = 0.80 * width / length

    def tooth(V, A):
        q = np.clip(V - k * A, 0, 0.99999)
        i = np.clip(np.searchsorted(tq, q, side="right") - 1, 0, teeth - 1)
        f = (q - tq[i]) / (tq[i + 1] - tq[i])
        return i, f

    def shape(U, V, depth):
        A = np.abs(U); sd = (U > 0).astype(int)
        x, y, dx, dy = (np.interp(V, s, a) for a in c)
        n = np.hypot(dx, dy) + 1e-9
        vv = np.clip((V - stalk) / (1 - stalk), 0, 1)
        prof = np.sin(np.pi * vv ** fat) ** 0.85 * (1 - 0.18 * vv) / 0.9
        i, f = tooth(V, np.ones_like(A))
        # teeth: rounded back, short front, unequal; they cut the margin only
        cut = depth * big[i] * (1 - np.sqrt(np.clip(1 - (1 - f) ** 2, 0, 1))) * smooth(0.02, 0.15, V) * smooth(1, 0.94, V)
        off = np.maximum(width * prof, 0.8) * A * (1 - cut * A ** 3)
        a = np.radians(np.where(sd, fold[1], fold[0])) * np.ones_like(V)
        for side, cen, spr, deg in (turn or []):
            a = a + np.where(sd == side, np.radians(deg) * np.exp(-((V - cen) / spr) ** 2), 0)
        bend = arch * A                              # the half curls more towards its edge
        a = a * (0.55 + 0.75 * A ** 1.2) + bend * 0.4
        sgn = np.where(sd, 1, -1)
        lean = 0.42 * off
        X = x + sgn * dy / n * off * np.cos(a) + dx / n * lean * smooth(1, 0.8, V)
        Y = y - sgn * dx / n * off * np.cos(a) + dy / n * lean * smooth(1, 0.8, V)
        Z = off * np.sin(a) + wave * width * np.sin(9 * V + seed) * A
        return X, Y, Z

    fn = lambda U, V: shape(U, V, depth)
    fn.plain = lambda U, V: shape(U, V, 0.0)

    def tone(p):
        U, V, lam = p["U"], p["V"], p["lam"]
        A = np.abs(U)
        q = (V - k * A * 0.8) * veins
        f = q % 1.0
        dist = np.minimum(f, 1 - f) / veins * length * 0.85
        # which half is lit: the one whose slope looks left
        if lit is None:
            fr = ~p["back"]
            m = [lam[(U > 0) & fr].mean() if ((U > 0) & fr).any() else 0, lam[(U < 0) & fr].mean() if ((U < 0) & fr).any() else 0]
            hi = (U > 0) == (m[0] >= m[1])
        else:
            hi = (U > 0) == bool(lit)
        x = np.where(hi, 1.0, 0.0)
        shade = A < 0.72 * (1 - f) ** 1.3 + 0.05          # bercle beside each vein
        t = np.where(hi, np.where(shade, 5, 7), np.where(shade, 3, 5))
        v = (dist < 0.62 * (1.2 - 0.6 * A)) & (A < 0.86) & (V > 0.05) & (V < 0.95)
        t = np.where(v, np.where(hi, 1, 1), t)
        rib = np.abs(U) * width < (0.95 * (1 - V) + 0.5)
        t = np.where(rib & (V < 0.97), np.where(hi, 1, 1), t)
        kd = np.zeros(U.shape, np.uint8)
        b = p["back"]
        vb = (dist < 0.55) & (A < 0.9)
        t = np.where(b, np.where(vb, 7, 4), t); kd = np.where(b, TWILL_S, kd)
        return t, kd
    return fn, tone, c
