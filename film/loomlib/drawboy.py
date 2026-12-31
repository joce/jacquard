"""The simple of a drawloom, for the third line of s03. The helper (tireuse, drawboy) stands outside the picture.

Drawn after the plate "Soierie, Lacqs. Lacq a l'angloise, lacqs du sample, gavassine et formation d'un lacq" of the
Encyclopedie (about 1770), with its articles GAVASSINE, GAVASSINIERE, GANSE, LAC and VELOURS; compared with Hooper 1910, fig. 105,
and Barlow 1878, figs. 115 and 120:
- the cords of the simple hang upright side by side and are looped over a round wooden bar at the bottom; pulling one raises its
  warp threads;
- for every line of the pattern there is one LAC: a single thread laid in loops, one loop round each cord that this line needs;
  its loops are gathered in one knot;
- beside the simple stand two thick ropes, tied to the same bar, and a thin cord next to the outer one: the GAVASSINIERE;
- a GAVASSINE is a string with a loop in its middle, closed with a knot round the outer rope and the thin cord; its two ends carry
  two lacs, one above the other; handfuls of them were tied together, so that they did not fall on the helper's hand;
- the helper faces the simple and draws a lac towards herself, and with it come all the cords that it holds; she draws them down.
One liberty: the long string that runs from the lac to the helper. She took the lac itself in her hand; she is not in the picture.
Units: metres. The simple stands in the plane y = Y0; the helper stands at smaller y."""
from __future__ import annotations
import math
import numpy as np
from .threads import Tubes
from . import barknots

Y0, TOP = .30, 2.42
N, PITCH, X0 = 64, .0078, -.420                       # cords of the simple, from left to right
BAR_R = .024; BAR = (Y0 + .025785, .455)                        # the bar at the bottom: (y, z) of its axis, under the cords; the knots on it: barknots.py
ROPES, ROPE_R, RY = (.135, .250), .0062, .240         # the two thick ropes, right of the simple
THIN, THIN_R = .2640, .0022                           # the thin cord beside the outer rope
KX, KY = .020, .225                                   # where the knots of the lacs wait
MX = .205                                             # the knot that closes the loop of a gavassine, between the ropes
STEP, NL, Z0 = .046, 34, .62                          # lacs: distance, number, height of the first; two and two hang on one string
OUT, DOWN = .112, .048                                # the way of a knot: towards the helper, then down
FOOT_UP = .0090                                       # the cords leave their knot this far above the axis of the bar
LONG = .640                                           # from the knot of the lac to the helper's hand
S_R = .0018                                           # radius of a gavassine

smooth = lambda a, b, t: (lambda q: q * q * (3 - 2 * q))(min(1.0, max(0.0, (t - a) / (b - a))))


def rope_y(z):
    """the ropes stand a little before the simple and run back to the bar at the bottom."""
    q = np.clip((.92 - np.asarray(z, float)) / .36, 0, 1); return RY + (BAR[0] - BAR_R - ROPE_R * 1.02 - RY) * q * q * (3 - 2 * q)


def lines():
    """which cords each line of the pattern needs: three small groups that wander from line to line, as in a leaf or a petal."""
    out = []
    for k in range(NL):
        s = set()
        for j, (c0, sp, ph) in enumerate(((17, 6, 0.4), (36, 5, 2.1), (54, 4, 4.0))):
            c = c0 + sp * math.sin(ph + .33 * k); n = 3 + round(1.2 * math.sin(1.3 * ph + .41 * k + j)); s |= {min(N - 1, max(0, int(round(c)) + 2 * q)) for q in range(-(n // 2), n - n // 2)}
        out.append(np.array(sorted(s)))
    return out


def hang(A, B, L, m):
    """strings of length L between points A and B (n, 3): straight when taut, sagging when there is slack, always as long as
    they are. -> (n, m, 3)"""
    q = np.linspace(0, 1, m)[None, :, None]; base = A[:, None] * (1 - q) + B[:, None] * q; h = 4 * q * (1 - q); L = np.broadcast_to(L, len(A)).astype(float)
    dv = np.diff(base, axis=1); dh = np.diff(np.broadcast_to(h, (1, m, 1)), axis=1)[..., 0]; flat = (dv[..., :2] ** 2).sum(-1); dz = dv[..., 2]
    lo, hi = np.zeros(len(A)), L.copy()
    for _ in range(22):
        s = (lo + hi) / 2; short = np.sqrt(flat + (dz - s[:, None] * dh) ** 2).sum(1) < L; lo = np.where(short, s, lo); hi = np.where(short, hi, s)
    return base - np.array([0, 0, 1.0]) * lo[:, None, None] * h


def curve(P, n):
    """a smooth curve through the points P, n points of it (Catmull-Rom)."""
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); u = np.linspace(0, len(P) - 1 - 1e-9, n); i = u.astype(int); f = (u - i)[:, None]
    a, b, c, d = Q[i], Q[i + 1], Q[i + 2], Q[i + 3]; return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


HEMP = np.array([.205, .135, .068])                   # linear colour of the ropes


def laid(P, r, step=.0022, lay=5.6):
    """three strands twisted round the line P: a rope of radius r. lay: length of one turn in rope diameters. -> (3, n, 3)"""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = int(s[-1] / step); u = np.linspace(0, s[-1], n); P = np.stack([np.interp(u, s, P[:, i]) for i in range(3)], 1)
    for _ in range(3): P[1:-1] = (P[:-2] + 2 * P[1:-1] + P[2:]) / 4
    t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; a = np.zeros_like(P); a[0] = np.cross(t[0], (1.0, 0, 0)); a[0] /= np.linalg.norm(a[0])
    for i in range(1, n): c = a[i - 1] - t[i] * (a[i - 1] @ t[i]); a[i] = c / np.linalg.norm(c)
    b = np.cross(t, a); w = 2 * math.pi * u / (lay * 2 * r); off = r * .455
    return np.stack([P + off * (np.cos(w + j * 2.0944)[:, None] * a + np.sin(w + j * 2.0944)[:, None] * b) for j in range(3)])


class Simple:
    def __init__(self, coll):
        self.dx = np.where(np.arange(N) % 2 == 0, 1, -1) * (PITCH / 2 - barknots.IN * .001)      # the two cords of a pair draw together towards their knot
        self.L = lines(); self.x = X0 + np.arange(N) * PITCH; self.zl = Z0 + STEP * np.arange(NL); ng = NL // 2
        self.li = np.concatenate([np.full(len(c), k) for k, c in enumerate(self.L)]); self.ci = np.concatenate(self.L); n = len(self.ci)
        rng = np.random.default_rng(2); self.jz = rng.normal(0, .0022, n); self.jl = rng.uniform(.002, .010, n); self.kx = KX + rng.normal(0, .005, NL); self.gl = rng.uniform(.000, .010, NL)
        T = lambda name, *a, **k: Tubes("Draw" + name, *a, coll, **k)
        self.cords = T("Cords", N, 60, .0017, 8, "linen"); self.loops = T("Lacs", n, 41, .00105, 6, "linen"); self.knots = T("Knots", NL, 65, .0017, 6, "linen")
        self.gav = T("Gavassines", NL, 20, S_R, 8, "linen"); self.ring = T("GavLoops", ng, 48, S_R, 8, "linen"); self.ties = T("GavKnots", ng, 65, .0017, 6, "linen"); self.pull = T("Pulls", 2, 73, S_R, 8, "linen")
        # the two ropes and the thin cord
        kn = barknots.load(); o = np.array([0, BAR[0], BAR[1]]); R = kn["rope"] * .001 + o; top = R[0, 2]; z = np.linspace(TOP, top, 90)[:-1]; m = len(z) + len(R)
        P = np.stack([np.vstack([np.stack([0 * z, rope_y(z), z], 1), R]) + (x, 0, 0) for x in ROPES]); P[:, :len(z), 1] += (R[0, 1] - rope_y(top)) * np.linspace(0, 1, len(z)) ** 3
        S = np.concatenate([laid(p, ROPE_R) for p in P]); k = S.shape[1]; r = np.full(k, ROPE_R * .545); r[-1] = .0004; r[-2] = ROPE_R * .40      # one rope of three strands from the top to its cut end
        self.guide = T("Ropes", 6, k, ROPE_R * .545, 9, "linen"); self.guide.update(S, r); self.guide.tint(np.tile(HEMP, (6, 1)) * rng.uniform(.88, 1.10, (6, 1)))
        d = R[-1] - R[-6]; d /= np.linalg.norm(d); e1 = np.cross(d, (0, 0, 1.0)); e1 /= np.linalg.norm(e1); e2 = np.cross(d, e1); q = np.linspace(0, 1, 120)[:, None]; w = R[-1] - d * (.004 + .009 * q) + (ROPE_R + .0004) * (np.cos(2 * math.pi * 9 * q) * e1 + np.sin(2 * math.pi * 9 * q) * e2)
        self.whip = T("Whipping", 2, 120, .00055, 6, "linen"); self.whip.update(np.stack([w + (x, 0, 0) for x in ROPES]))      # the cut end is bound with thread
        z = np.r_[np.linspace(TOP, .600, 58), .5992, .5988]; self.thin = T("ThinCord", 1, 60, THIN_R, 8, "linen"); r = np.full(60, THIN_R); r[-2:] = THIN_R * .8, .0002; self.thin.update(np.stack([0 * z + THIN, rope_y(np.maximum(z, .64)), z], 1)[None], r)
        # at the bottom two neighbours are one long cord, folded over the bar in a lark's head
        c = kn["cords"]; i = np.arange(len(c)); q = np.flatnonzero(c[:, 2] < FOOT_UP * 1000 + .4); q = q[(q > 60) | (c[q, 2] < FOOT_UP * 1000 + .4)]; c = c[q[0]:q[-1] + 1] * .001 + o; self.feet = T("Feet", N // 2, len(c), .0017, 8, "linen"); self.feet.update(np.stack([c + (X0 + (2 * i + .5) * PITCH, 0, 0) for i in range(N // 2)]))

    def pose(self, t, pulls):
        """pulls: (moment at which it begins, number of the lac, how long it is held), at most two in one view."""
        zl = self.zl; a, b, held = np.zeros(NL), np.zeros(NL), []
        for t0, k, back in pulls:
            s = t - t0; r = 1 - smooth(back, back + .55, s); a[k] = max(a[k], smooth(0, .80, s) * r); b[k] = max(b[k], smooth(.62, 1.15, s) * r); held.append(k)
        rest = np.stack([self.kx, np.full(NL, KY), zl - .026], 1); tight = np.minimum(1, a / .34)[:, None]; go = np.maximum(0, (a - .34) / .66)
        taut = np.stack([self.kx, np.full(NL, KY - .008), zl - .003], 1); d = np.stack([0 * go, -OUT * go, -DOWN * b], 1); K = rest + (taut - rest) * tight + d
        # cords: straight from above to the loop and on to the bar, for every lac that is drawn
        FOOT = BAR[1] + FOOT_UP; z = np.sort(np.r_[np.linspace(TOP, FOOT, 59), zl[int(np.argmax(a))]])[::-1]
        near_ = lambda q: ((TOP - q) / (TOP - FOOT)) ** 1.0; C = np.stack([self.x[:, None] + self.dx[:, None] * near_(z)[None], np.full((N, len(z)), Y0), np.repeat(z[None], N, 0)], 2)
        at = lambda c, zz: np.stack([self.x[c] + self.dx[c] * near_(zz), np.full(len(c), Y0), zz], 1); E0 = at(self.ci, zl[self.li] + self.jz); E = E0.copy(); lit = np.zeros(N)
        for k in np.flatnonzero(a > .34):
            bend = lambda q: np.where(q > zl[k], (TOP - q) / (TOP - zl[k]), (q - FOOT) / (zl[k] - FOOT)); c = self.L[k]
            C[c] += bend(z)[None, :, None] * d[k]; m = np.isin(self.ci, c) & (self.li != k); E[m] += bend(E[m, 2])[:, None] * d[k]; E[self.li == k] += d[k]; lit[c] = np.maximum(lit[c], go[k])
        # one loop: from the knot along one side of the cord, round behind it, and back
        kn = K[self.li]; full = np.linalg.norm(taut[self.li] - E0, axis=1) + .0008 + self.jl; near = go[self.li] > 0
        full = np.where(near, np.linalg.norm(kn - E, axis=1) + .0004 + self.jl * (1 - np.minimum(1, go[self.li] * 4)), full)
        r = .0017 + .0012; q = np.linspace(0, math.pi, 9); side = lambda s: E + np.array([s * r, 0, 0])
        o = np.stack([np.cos(q) * r, np.sin(q) * r, 0 * q], 1)[None] + E[:, None]; off = np.array([.0012, 0, 0])
        A = hang(kn + off, side(1), full, 16); B = hang(kn - off, side(-1), full, 16)[:, ::-1]; self.loops.update(np.concatenate([A, o, B], 1))
        # the gavassine: a loop round the outer rope and the thin cord, closed with a knot; from there one end to each of its two lacs
        zm = (zl[0::2] + zl[1::2]) / 2 + .010; ym = rope_y(zm) - ROPE_R - S_R - .0004; M = np.stack([np.full(len(zm), MX), ym, zm], 1); mk = np.repeat(M, 2, 0); mk[:, 2] += np.tile([-.0014, .0014], len(zm)); mk[:, 0] -= .004
        reach = np.linalg.norm(taut - mk, axis=1) + .004 + self.gl
        for k in held: reach[k] = max(reach[k], np.linalg.norm(taut[k] + (0, -OUT, -DOWN) - mk[k]) + .001, np.linalg.norm(taut[k] + (0, -OUT, 0) - mk[k]) + .001)
        self.gav.update(hang(K + (.003, 0, 0), mk, np.maximum(reach, np.linalg.norm(K + (.003, 0, 0) - mk, axis=1) + .0002), 20))
        X, ro, e = ROPES[1], ROPE_R + S_R + .0004, .006; loop = [(MX + .002, 0, 0), (X - .016, -.0002, .0010), (X - .001, -.0007, .0030), (THIN + .001, ro - THIN_R - S_R - .0008, .0046), (THIN + THIN_R + S_R + .0006, ro, .0050), (THIN + .001, ro + THIN_R + S_R + .0010, .0046), (X, 2 * ro + .0008, .0028), (X - ro - .0022, 1.45 * ro, .0004), (X - .022, .45 * ro, -.0016), (MX + .002, .0006, -.0024)]
        c = curve(loop, 48); self.ring.update(c[None] + np.stack([0 * zm, ym, zm], 1)[:, None])
        coil = lambda P, u, turns, ln, rr, up: (lambda v, w, q: P[:, None] + u * ((q - .5) * ln) + rr * (1 + .5 * np.sin(math.pi * q)) * (np.cos(2 * math.pi * turns * q) * v + np.sin(2 * math.pi * turns * q) * w))(*(lambda v: (v, np.cross(u, v)))(np.cross(u, up) / np.linalg.norm(np.cross(u, up))), np.linspace(0, 1, 65)[None, :, None])
        self.ties.update(coil(M, np.array([1.0, 0, .05]), 3.2, .0125, .0031, (0, 0, 1.0))); self.knots.update(coil(K, np.array([.97, -.15, .10]), 4.2, .0130, .0034, (0, 0, 1.0)))
        # the long strings to the helper
        P = []; q = np.linspace(0, 1, 34)[:, None]; hold = np.array([.060, -.55, -.060]); w = np.array([.0022, 0, .0004])
        for k in (held + held)[:2]:
            Hk = rest[k] + (0, 0, .03) + hold / np.linalg.norm(hold) * (LONG - .045) + (K[k] - rest[k]) * tight[k, 0]; ln = np.linalg.norm(Hk - K[k]) + .0004 + .045 * (1 - tight[k, 0])
            c = hang(K[k][None], Hk[None], np.array([ln]), 34)[0]; wide = np.clip(q / .05, .3, 1); s1, s2 = c + w * wide, c - w * wide
            an = np.linspace(0, math.pi, 7)[1:-1, None]; along = c[-1] - c[-2]; along /= np.linalg.norm(along); P.append(np.concatenate([s1, c[-1] + w * np.cos(an) + along * .0022 * np.sin(an), s2[::-1]]))
        self.pull.update(np.array(P))
        self.cords.update(C); self.cords.values(glow=lit * .15); self.loops.values(glow=go[self.li] * .05); self.state = dict(K=K, E=E, a=a, b=b, M=M)
        return K
