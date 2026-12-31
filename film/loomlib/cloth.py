"""Woven cloth, computed from the deck: hole = warp on the upper side."""
from __future__ import annotations
import math
import numpy as np
import bpy
from . import cycle, dims as D, mats
from .threads import Tubes, Cloud, quat_y, proto_collection

BEAT = .75
WARP_AMP, WEFT_AMP = .34, .26            # crimp, in units of the thread spacing
FLAT = .60                               # yarns are pressed flat: height / width


def last_pick(phase, pick):
    """number of the last weft that lies at the fell."""
    if HOLD is not None:
        return HOLD
    return pick if beaten(phase) else pick - 1


HOLD = None                                          # see pose.shutter()


def beaten(phase):
    return phase >= BEAT - 1e-6                      # a phase that rests at the beat must not flicker by rounding


def fell_side(L, phase, pick, deck):
    k = last_pick(phase, pick)
    up = plain(L.end_no, k) if getattr(L, "is_edge", False) else deck.row(k)[deck.end_hook()[L.end_no]]
    return np.where(up, 1.0, -1.0)


# -- the selvage: at both edges a few warp threads of their own that weave plain whatever the pattern does. The weft turns after
# every line; the outermost thread is up in one line and down in the next, so every turn closes round it and is held.
def plain(e, k):
    """is edge thread number e (counted on from the pattern: -1, -2 .. on the left, E, E + 1 .. on the right) up in line k?"""
    return (np.asarray(k) + np.asarray(e)) % 2 == 0


def ways(L, deck, k):
    """True = up, for every warp thread from edge to edge in line k."""
    r = deck.row(k)[deck.end_hook()]; m = L.selv
    return np.r_[plain(np.arange(-m, 0), k), r, plain(np.arange(len(r), len(r) + m), k)] if m else r


BULGE, RINGS = .8, 24                                # how far a turn stands out from the edge, in line spacings; its rings


def turn(high, bulge, end=math.pi, n=RINGS):
    """a turn of the weft: (outwards, towards the next line, share of the way in height) at n places after the edge."""
    a = np.linspace(0, end, n + 1)[1:]
    return bulge * np.sin(a), (1 - np.cos(a)) / 2 * high, _ease(a / end)


def round_to(E, rho, n, m):
    """a thread that arrives along (1, 0) at the origin bends with radius rho until it points to E, then runs straight there.
    -> n + m points, angle of the bend."""
    sg = 1.0 if E[1] >= 0 else -1.0; ey = abs(E[1]); rho = min(rho, .45 * math.hypot(E[0], ey) + 1e-9); R = math.hypot(E[0], ey - rho)
    a = max(0.0, math.atan2(ey - rho, E[0]) + math.asin(min(1.0, rho / R))); t = np.linspace(0, a, n + 1)[1:]
    P = np.stack([rho * np.sin(t), sg * rho * (1 - np.cos(t))], 1); k = np.linspace(0, 1, m + 1)[1:, None]
    return np.vstack([P, P[-1] + (np.asarray(E) - P[-1]) * k]), a


def _fillet(A, B, C, r, n):
    """the corner B of the way A -> B -> C, rounded with radius r as far as both sides leave room."""
    u, v = A - B, C - B; lu, lv = np.linalg.norm(u), np.linalg.norm(v)
    if lu < 1e-7 or lv < 1e-7: return np.repeat(B[None], n, 0)
    u, v = u / lu, v / lv; half = math.acos(max(-1.0, min(1.0, float(u @ v)))) / 2
    if half > math.pi / 2 - 1e-4: return np.repeat(B[None], n, 0)
    t = min(r / math.tan(max(half, 1e-3)), .48 * lu, .92 * lv); r = t * math.tan(half); m = u + v; m = m / max(np.linalg.norm(m), 1e-9); c = B + m * (r / max(math.sin(half), 1e-6))
    a0 = B + u * t - c; a1 = B + v * t - c; w = math.pi - 2 * half; q = np.linspace(0, 1, n)[:, None]
    return c + (a0 * np.sin((1 - q) * w) + a1 * np.sin(q * w)) / max(math.sin(w), 1e-6) if w < math.pi - .02 else c + a0 * np.cos(q * w) + (a1 - a0 * math.cos(w)) / max(math.sin(w), 1e-6) * np.sin(q * w)


FOLD, SAG = .009, .022                               # radius of the fold behind the shuttle; how deep the slack thread sinks at most


def slack(E, E0, rho, rw=.001):
    """The thread between the edge and the eye of the shuttle has a length. While the shuttle comes nearer it cannot get shorter: it
    trails in a fold behind the eye. When the shuttle has passed the edge the fold is drawn out, at last down to the open bow at the
    edge; only then the shuttle pays out new thread.
    E: the eye now, E0: the eye at rest, both (outwards, towards the next line) from the point where the last line leaves the cloth.
    rw: radius of the thread.
    -> None if the thread is tight, else points [m, 2] from the edge to the eye, number of the point where the fold turns, depth of the sag."""
    E, E0 = np.asarray(E, float), np.asarray(E0, float); O = np.zeros(2); ln = lambda P: float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    tight = lambda e: ln(np.vstack([O, round_to(e, rho, 24, 1)[0]]))
    full, now = tight(E0), tight(E); loose = full - now
    if loose < 2e-5: return None
    sag = min(SAG * float(_ease(min(1.0, loose / .05))), 2 / math.pi * math.sqrt(.3 * loose * max(now, .02))); eat = min((sag * math.pi / 2) ** 2 / max(now, .02), .5 * loose)
    a = round_to(E, rho, 24, 1)[1]; c = max(rho * math.tan(min(a, 2.9) / 2), 1e-5); low = max(c, rho)             # corner of the bow that is left when the thread is tight
    side = max(.004, rw + .0015); bend_ = max(FOLD, 1.6 * rw); top = E[1] - side; first = max(E[0], low)
    def way(b):                                              # b > 0: fold this far outside; b < 0: it stands at the edge and is drawn down to the bow
        if b >= 0: B = np.array([first + b, E[1] - side * min(1.0, (first + b - E[0]) / .02)]); R = bend_ + .015 * float(_ease(min(1.0, b / .07)))
        else: B = np.array([low + (c - low) * -b, top * (1 + b)]); R = rho + (bend_ - rho) * float(_ease(np.clip(B[1] / .05, 0, 1)))
        t = B - O; g = math.atan2(t[1], t[0]); C = np.array([min(rho * math.tan(min(max(g, 0), 2.6) / 2), .45 * max(B[0], 1e-6)), 0.0])
        F1 = _fillet(O, C, B, rho, 20); F2 = _fillet(C, B, E, R, 28); i = 20 + 24 + 14
        return np.vstack([O, F1, F1[-1] + (F2[0] - F1[-1]) * np.linspace(0, 1, 26)[1:-1, None], F2, F2[-1] + (E - F2[-1]) * np.linspace(0, 1, 26)[1:, None]]), i + 1
    at = None
    for _ in range(4):                                       # the sag takes some of the length, the shorter the piece that hangs the more
        want = full - eat; lo, hi = (-1.0 if E[0] < low else 0.0), .5
        if ln(way(lo)[0]) >= want:
            if ln(way(lo)[0]) >= full: return None
            hi = lo
        for _ in range(0 if hi == lo else 32):
            mid = (lo + hi) / 2
            if ln(way(mid)[0]) < want: lo = mid
            else: hi = mid
        P, at = way((lo + hi) / 2); hang = max(ln(P[:at + 1]), 1e-4); sag = min(sag, .10 * hang, 2 / math.pi * math.sqrt(max(full - ln(P), 0) * hang) if hi == lo else 1); eat = (sag * math.pi / 2) ** 2 / hang
    return P, at, sag


def spread(P, n, bend=.7):
    """n points along the way P, closer together where it bends. The first and the last stay."""
    v = np.diff(P[:, :2], axis=0); l = np.linalg.norm(np.diff(P, axis=0), axis=1); ok = np.linalg.norm(v, axis=1) > 1e-9; a = np.zeros(len(v)); g = np.unwrap(np.arctan2(v[ok, 1], v[ok, 0]))
    if len(g) > 1: a[np.flatnonzero(ok)[1:]] = np.abs(np.diff(g))
    bend = bend * min(1.0, a.sum() / .5)                     # hardly a bend: evenly
    s_ = np.r_[0, np.cumsum(l / max(l.sum(), 1e-9) + bend * a / max(a.sum(), 1e-9) + 1e-9)]; u = np.linspace(0, s_[-1], n); return np.stack([np.interp(u, s_, P[:, i]) for i in range(P.shape[1])], 1)


def open_bow(E, rho, front, p, bulge=BULGE):
    """the weft at the edge while the next line lies in the open shed: a bow of radius rho from the last line towards the eye E.
    front: height over the last line that the reed has left; from the bow's own height down it is drawn in, at front = p to a turn.
    All in (outwards, towards the next line) from the point where the last line leaves the cloth. -> turn(), end of the bow as laid, its angle."""
    B, a = round_to(E, rho, RINGS, 1); T = B[RINGS - 1]; g = float(_ease(np.clip((T[1] - front) / max(T[1] - p, 1e-9), 0, 1)))
    end = a + (math.pi - a) * g; return turn(2 * rho if front >= T[1] else 2 * front / (1 - math.cos(end)), rho + (bulge * p - rho) * g, end), T, a


_TONE = np.random.default_rng(22).random(4096)


def tone(a):
    """the weft is one thread: it gets lighter and darker slowly along its length, not from line to line."""
    q = np.asarray(a, float) / .11; i = np.floor(q).astype(int); f = _ease(q - i)
    return .86 + .26 * (_TONE[i % 4096] * (1 - f) + _TONE[(i + 1) % 4096] * f)


def dress(T, P, r, along, rgb, flat, shape=None):
    """moves tubes and gives every ring its place on the thread (metres), its colour and its flatness. shape: function that presses the
    vertices [n, k, sides, 3] into their final form (coarse cloth)."""
    n, k, c = T.n, T.k, T.sides; T.flat = np.broadcast_to(np.asarray(flat, float), (n, k))[:, :, None, None]; T._along = True; T.path = P
    if callable(shape): T.put(shape(body(P, r, np.asarray(r) * T.flat[:, :, 0, 0], c)))
    else: T.update(P, r)
    a = np.empty((n, k, c, 3), np.float32); a[..., 0] = np.broadcast_to(along, (n, k))[:, :, None]; a[..., 1] = np.arange(c) / c; a[..., 2] = 0
    T.me.attributes["along"].data.foreach_set("vector", a.ravel())
    q = np.empty((n, k, c, 3), np.float32); q[:] = np.broadcast_to(rgb, (n, k, 3))[:, :, None]; T.me.attributes["tint"].data.foreach_set("vector", q.ravel())


# In the closed shed weft and warp share the bending: the loose weft lies almost straight, in a shallow wave, and the warp threads,
# which are thin and loosely stretched there, give way over it or under it.
WAVE = .09                                           # height of the wave of the loose weft, in thread spacings
GIVE_N = 10, 11                                      # rings of a warp thread in its bend: behind the weft, before it


def between(low, gap, over, half, h, wave):
    """height of the weft between two sheets of warp. low: the lower sheet, gap: way up to the upper one, over: where it would lie
    with nothing above it, half: least distance to a warp thread, h: 1 where the warp thread is up, wave: height of the wave."""
    k = np.clip(gap / (2 * half), 0, 1)
    return np.where(gap >= 2 * half, np.minimum(over, low + gap - half), low + gap / 2) - (2 * h - 1) * wave * (1 - _ease(k))


def give_way(y0, z0, Y, zm, yw, zw, up, half, c, on, reach, p):
    """warp threads from the mail (Y, zm) to the fell (y0, z0), all straight but for the place where the weft (yw, zw) crosses: there
    they pass it at the distance `half`, with a soft bend `reach` metres long on either side. c: 0 .. 1, how far the reed has pressed the
    line home: at 1 the thread runs from the weft straight to its mail, as it does after the beat.
    on: 0 .. 1, whether the weft has come to this thread. p: line spacing; out of the cloth a thread leaves level and turns up or down
    within half of it, so that cloth and shed are one thread. -> y, z [n, sum(GIVE_N) + 1], from the mail's side to the fell."""
    y0, z0, Y, zm, yw, zw, half, c = (np.broadcast_to(np.asarray(a, float), np.shape(zm))[:, None] for a in (y0, z0, Y, zm, yw, zw, half, c)); up = np.asarray(up)[:, None]
    def line(y, a, za):                                  # from (a, za) to the mail
        u, w = y - a, .5 * p; U = Y - a; return za + (zm - za) / U * np.where(u < w, u * u / (2 * w), u - w / 2 + w / 2 * (u - w) / (U - w))
    s = lambda y: line(y, y0, z0)
    t = np.where(up, zw + half, zw - half); z = np.where(up, np.maximum(s(yw), t), np.minimum(s(yw), t)) * (1 - c) + t * c; d = (z - s(yw)) * np.asarray(on)[:, None]
    a = np.linspace(1, 0, GIVE_N[0])[None]; T = yw - y0; A = np.minimum(p, T / 3); B = np.maximum(A, T - reach); m = GIVE_N[1] - 3
    ya = yw + np.minimum(reach, .9 * (Y - yw)) * a; yb = y0 + np.c_[T - (T - B) * np.arange(1, m + 1)[None] / m, A * np.array([[.6, .25, .02]])]
    za = (1 - c) * (s(ya) + d * (1 - _ease(a))) + c * line(ya, yw, s(yw) + d); zb = s(yb) + d * (1 - _ease(np.clip((yw - yb) / np.minimum(reach, T), 0, 1)))
    return np.c_[ya, yb, y0], np.c_[za, zb, z0]


def warp_gives(L, S, P, phase, pick, f, deck):
    """coarse cloth: puts the bends round the loose weft into the warp threads P [n, 9, 3] of S (the pattern's or the selvage's)."""
    n = len(P); y0, z0, Y, zm = P[:, 8, 1], P[:, 8, 2], P[:, 6, 1], P[:, 6, 2]; w = weft_thread(L, phase, pick, f, deck, True); up = plain(S.end_no, pick) if getattr(S, "is_edge", False) else deck.row(pick)[deck.end_hook()[S.end_no]]; p = L.pitch
    if w is None: y, z = give_way(y0, z0, Y, zm, y0 + 3 * p, 0 * zm, up, 0.0, 0.0, 0 * zm, 2 * p, p)
    else:
        d, reach, q, yq, zq, cq, half = w; e = d * S.end_x; at = lambda a: np.interp(e, q, a); c = at(cq)
        y, z = give_way(y0, z0, Y, zm, at(yq), D.CLOTH_Z + at(zq), up, half * (1 - c) + (WARP_AMP + WEFT_AMP) * p * c, c, _ease(np.clip((reach - e) / .02, 0, 1)), 2.1 * p, p)
    return np.concatenate([P[:, :7], np.stack([np.repeat(P[:, 8:, 0], y.shape[1], 1), y, z], 2)], 1), w


# -- coarse cloth, seen from near: warp and weft press on each other. A thread is drawn with upright cross sections (lateral half width
# r, half height h), so its upper and lower side are simple heights over the cloth. The cloth falls into cells, one for every
# crossing; in a cell only one warp and one weft thread can meet. Where the lower side of the upper thread would lie below the upper side
# of the lower one, both give way to the middle: they touch, and neither cuts into the other.
YARN = .485                                          # half width of a woven thread, in line spacings
SLIM = .15                                           # where a warp thread goes down between two wefts they squeeze it so much narrower
LAY = 1.1                                            # length of a warp thread in one line, in line spacings


def body(P, r, h, sides):
    """threads with upright cross sections. P [n, k, 3]; r, h: half width and half height [n, k] or a number. -> [n, k, sides, 3]"""
    P = np.asarray(P, float); u = lambda v: v / np.maximum(np.linalg.norm(v, axis=2), 1e-12)[..., None]; d = u(np.diff(P, axis=1)); t = u(np.concatenate([d[:, :1], d[:, 1:] + d[:, :-1], d[:, -1:]], 1)); a = u(np.stack([-t[..., 1], t[..., 0], 0 * t[..., 0]], 2))
    q = np.arange(sides) / sides * 2 * math.pi; r, h = (np.broadcast_to(np.asarray(v, float), P.shape[:2])[:, :, None] for v in (r, h))
    V = P[:, :, None] + (r * np.cos(q))[..., None] * a[:, :, None]; V[..., 2] += h * np.sin(q); return V


_lens = lambda u: np.sqrt(np.clip(1 - u * u, 0, 1))
_soft = lambda u: 1 - _ease(np.clip((np.abs(u) - .85) / .15, 0, 1))      # the contact fades out at the rim of a thread


SHADE = .85                                          # what lies under another thread is in its shade: else bright slivers of it flash up in the crevices


def under(s):
    """shade on a thread; s: -1 where it lies under the other one, 1 where it lies over it."""
    return SHADE * _ease(np.clip((.12 - s) / .95, 0, 1))


def meet(z, warp, up, zw, hw, uw, zf, hf, uf, tiny, w=1.0):
    """new heights z of the vertices of a warp thread (warp = True) or of a weft. zw, zf: middle of warp and weft at the vertex, hw, hf: their
    half heights, uw, uf: how far the vertex is from their middle lines (-1 .. 1 across the thread)."""
    A, B = zw - hw * _lens(uw), zw + hw * _lens(uw); C, D_ = zf - hf * _lens(uf), zf + hf * _lens(uf); over, under = np.where(up, A, C), np.where(up, D_, B)
    cut = np.clip(under - over, 0, None) * _soft(uw) * _soft(uf) * w; a, b = np.where(up, _lens(uw), _lens(uf)), np.where(up, _lens(uf), _lens(uw)); a = a / (a + b + 1e-6); e = np.minimum(tiny, cut / 4)      # the thicker one gives way more: at its rim a thread keeps its place
    return np.where(cut <= 0, z, np.where(up == warp, np.maximum(z, over + cut * a + e), np.minimum(z, under - cut * (1 - a) - e)))


def press_line(L, V, zf, k, y, c=1.0, deck=None):
    """one woven line k at y (vertices V [rings, sides, 3], zf: height of its middle at each ring) against the warp. c: how far the warp
    before it already dips to the next line (0 while the shed stands straight in front of it)."""
    p = L.pitch; S = lambda q: np.where(ways(L, deck, q), 1.0, -1.0); r = YARN * p; x = V[..., 0]; e = np.clip(np.rint((x + L.edge_w) / p - .5), 0, L.n_ends_total + 2 * L.selv - 1).astype(int); xe = (e + .5) * p - L.edge_w
    g = (V[..., 1] - y) / p; s0 = S(k)[e]; n_ = np.where(g > 0, S(k + 1)[e], S(k - 1)[e]); zw = WARP_AMP * p * (s0 + (n_ - s0) * _ease(np.clip(np.abs(g), 0, 1)) * np.where(g > 0, c, 1.0)); rw = r * (1 - SLIM * np.abs(n_ - s0) / 2 * np.sin(math.pi * np.clip(np.abs(g), 0, 1)) ** 2 * np.where(g > 0, c, 1.0))
    V[..., 2] = D.CLOTH_Z + meet(V[..., 2] - D.CLOTH_Z, False, s0 > 0, zw, r * FLAT, (x - xe) / rw, np.asarray(zf)[:, None], r * FLAT, g * p / r, .004 * p, np.abs(x) < L.edge_w); return V


def draw_warp(L, S, P, phase, pick, f, deck):
    """coarse cloth: the warp threads of S (the pattern's or the selvage's) from the beam to the fell. Near the fell they take the width that
    they have in the cloth, so that shed and cloth show one thread; they give way round the loose weft and lie on the last line."""
    T = S.cloud["Warp"]; P, w = warp_gives(L, S, P, phase, pick, f, deck); p = L.pitch; n = len(P); yf = P[:, -1:, 1]; last = last_pick(phase, pick); r_, q_ = YARN * p, L.yarn_r
    c = np.zeros((n, 1)) if w is None else np.interp(w[0] * S.end_x, w[2], w[5])[:, None]; near = _ease(np.clip(1 - (P[:, :, 1] - yf - p * c) / (3 * p), 0, 1)); r = q_ + (r_ - q_) * near; way = lambda k: (plain(S.end_no, k) if getattr(S, "is_edge", False) else deck.row(k)[deck.end_hook()[S.end_no]])[:, None, None]
    if w is not None: yw = np.interp(w[0] * S.end_x, w[2], w[3])[:, None]; r = r * (1 - SLIM * c * (way(last) != way(pick))[:, 0] * np.sin(math.pi * np.clip((P[:, :, 1] - yf) / np.maximum(yw - yf, 1e-6), 0, 1)) ** 2)
    h = .7 * q_ + (r_ * FLAT - .7 * q_) * near
    V = body(P, r, h, T.sides); m = 7; X, Y, Z = V[:, m:, :, 0], V[:, m:, :, 1], V[:, m:, :, 2] - D.CLOTH_Z; zw, hw = P[:, m:, None, 2] - D.CLOTH_Z, h[:, m:, None]; uw = (X - S.end_x[:, None, None]) / r[:, m:, None]
    Z = meet(Z, True, way(last), zw, hw, uw, line_z(L, ways(L, deck, last), X), r_ * FLAT, (Y - yf[:, None]) / r_, .004 * p)
    if w is not None:
        d, reach, q, yq, zq, cq, _ = w; e = d * X; at = lambda a: np.interp(e, q, a); lean = np.interp(e, q, np.gradient(yq, q + np.arange(len(q)) * 1e-9)); hf = r_ * (FLAT + (LOOSE - FLAT) * (1 - at(cq)))
        Z = meet(Z, True, way(pick), zw, hw, uw, at(zq), hf, (Y - at(yq)) / np.sqrt(1 + np.clip(lean, -3, 3) ** 2) / r_, .004 * p, _ease(np.clip((reach - e) / .02, 0, 1)))
    s0, y_ = np.where(way(last), 1.0, -1.0)[:, 0], P[:, :, 1] - yf; out = lambda y: 1 - _ease(np.clip(y / (.5 * p), 0, 1)); dim = under(s0) * out(y_)
    if w is not None: s1, g_ = np.where(way(pick), 1.0, -1.0)[:, 0], yw - yf; dim = dim * (1 - c) + c * np.where(y_ < g_, under(s0 + (s1 - s0) * _ease(np.clip(y_ / g_, 0, 1))), under(s1) * out(y_ - g_))
    T.values(dim=dim); V[:, m:, :, 2] = Z + D.CLOTH_Z; l = np.cumsum(np.linalg.norm(np.diff(P[:, ::-1], axis=1), axis=2), 1)[:, ::-1]; a = np.empty((n, T.k, T.sides, 3), np.float32); a[..., 0] = (last * LAY * p + np.c_[l, 0 * l[:, :1]])[:, :, None]; a[..., 1] = np.arange(T.sides) / T.sides; a[..., 2] = 0
    T.me.attributes["along"].data.foreach_set("vector", a.ravel()); T._along = True; T.path = P; S.warp_line = P[:, m:, 1], P[:, m:, 2] - D.CLOTH_Z, r[:, m:], h[:, m:]; T.put(V)


def press_loose(L, V, zf, hf, yq, lean, up):
    """the part of the running weft that lies between the warp threads: V [rings, sides, 3], zf, hf, yq, lean: height, half height, y and
    slope in the plane of its middle at each ring."""
    p = L.pitch; x = V[:, 0, 0]; r = YARN * p; e = np.clip(np.rint((V[..., 0] + L.edge_w) / p - .5), 0, len(up) - 1).astype(int); m = L.selv; ln = [np.r_[b[:m], a, b[m:]] for a, b in zip(L.warp_line, L.edge.warp_line)]
    far = np.arange(len(up))[:, None] * 10.0; y_ = (ln[0][:, ::-1] + far).ravel(); at = lambda a: np.interp(V[..., 1] + 10.0 * e, y_, a[:, ::-1].ravel()); g = lambda a: np.asarray(a)[:, None]      # all threads in one table, ten metres apart
    V[..., 2] = D.CLOTH_Z + meet(V[..., 2] - D.CLOTH_Z, False, np.asarray(up)[e], at(ln[1]), at(ln[3]), (V[..., 0] - (e + .5) * p + L.edge_w) / at(ln[2]), g(zf), g(hf), (V[..., 1] - g(yq) - g(lean) * (V[..., 0] - g(x))) / np.sqrt(1 + g(lean) ** 2) / r, .004 * p)
    return V


def line_z(L, up, x):
    """height of a woven line over the cloth line at the places x; up: ways() of that line."""
    e = np.clip((np.asarray(x, float) + L.edge_w) / L.pitch - .5, 0, len(up) - 1); i = np.floor(e).astype(int); j = np.minimum(i + 1, len(up) - 1); h = up.astype(float)
    return -(2 * (h[i] + (h[j] - h[i]) * _ease(e - i)) - 1) * WEFT_AMP * L.pitch


def line_length(L):
    """length of thread in one line with its turn: place k * line_length + (way from the edge) runs through the whole cloth."""
    return 2 * L.edge_w + 2.1 * L.pitch


WEFT_R = .485                                        # radius of a woven yarn, in thread spacings


def fell_offset(L, phase, pick):
    """y of the last weft: 0 when it has just been beaten in, one spacing nearer the weaver after the take-up."""
    return -L.pitch * (pick - last_pick(phase, pick) + cycle.takeup(phase) - 1) + getattr(L, "slide", 0.0)      # slide: s03, time lapse


def cloth_line():
    """(y, z) of the cloth from the fell over the breast beam and round the cloth beam, and the length along it."""
    (y1, z1, r1), (y2, z2, r2) = D.BREAST, D.CLOTH_BEAM
    dy, dz = y2 - y1, z2 - z1; d = math.hypot(dy, dz); base = math.atan2(dz, dy)
    a = base - math.acos((r1 - r2) / d)                 # outer tangent on the weaver's side: same normal on both circles
    if math.cos(a) > 0:
        a = base + math.acos((r1 - r2) / d)
    a %= 2 * math.pi
    p = [(y, D.CLOTH_Z) for y in np.linspace(0, y1, 40)]
    p += [(y1 + r1 * math.cos(q), z1 + r1 * math.sin(q)) for q in np.linspace(math.pi / 2, a, 18)[1:]]
    e = (y2 + r2 * math.cos(a), z2 + r2 * math.sin(a))
    s = p[-1]
    p += [(s[0] + (e[0] - s[0]) * k, s[1] + (e[1] - s[1]) * k) for k in np.linspace(0, 1, 10)[1:]]
    p += [(y2 + r2 * math.cos(q), z2 + r2 * math.sin(q)) for q in np.linspace(a, a + 1.7 * math.pi, 70)[1:]]
    p = np.array(p)
    return p, np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


def hole_image(L, deck):
    """image: one pixel per crossing, warp end across, card upwards. White = warp on the upper side."""
    eh = deck.end_hook(); a = deck.holes.reshape(deck.n, -1)[:, eh].astype(np.float32)
    im = bpy.data.images.new("cloth_holes", a.shape[1], a.shape[0], alpha=False, float_buffer=False, is_data=True)
    px = np.ones((*a.shape, 4), np.float32); px[..., :3] = a[..., None]
    im.pixels.foreach_set(px.ravel()); im.update(); im.pack()
    return im


def build(L, coll, yarn=None):
    p, s = cloth_line(); L.cloth_s = s
    n, m = len(p), 25
    S_ = L.selv; W_ = L.edge_w; x = np.linspace(-W_, W_, m)
    v = np.stack([np.tile(x, n), np.repeat(p[:, 0], m), np.repeat(p[:, 1], m)], 1)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); o = (i * m + j).ravel()
    f = np.stack([o, o + m, o + m + 1, o + 1], 1)
    me = bpy.data.meshes.new("Cloth"); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    nz = np.array([q.normal[:] for q in me.polygons]).mean(0)
    if np.array(me.polygons[0].normal)[2] < 0:
        me.flip_normals()
    uv = me.uv_layers.new(name="weave")                 # u: warp ends, v: picks behind the fell
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
    uvv = np.stack([np.tile(x / L.cloth_w + .5, n), np.repeat(s / L.pitch, m)], 1)
    uv.data.foreach_set("uv", uvv[vi].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    ob = bpy.data.objects.new("Cloth", me); coll.objects.link(ob); L.ob["Cloth"] = ob
    L.hole_image = hole_image(L, L.deck)
    L.cloth_mat = mats.cloth(L.hole_image, L.deck, L.n_ends_total, selvage=S_ > 0)
    nd = L.cloth_mat.node_tree.nodes
    L.cloth_pick = nd["pick"]; nd["pitch"].outputs[0].default_value = L.pitch
    me.materials.append(L.cloth_mat)
    mats.set_colour("weft", L.deck.shuttles[0]["color"])
    E = L.n_ends_total
    if yarn is None and E <= 120:
        yarn = (E, 60)
    L.yarn = None
    x = np.linspace(-W_, W_, 65); p_ = L.pitch
    if yarn:
        n, picks = min(int(yarn[0]), E), int(yarn[1]); mid = yarn[2] if len(yarn) > 2 else 0.0
        e0 = int(np.clip(round((mid + L.cloth_w / 2) / L.pitch - n / 2), 0, E - n)); whole = n == E; q = n + 2 * S_ if whole else n      # with the edge threads when it is as wide as the cloth
        L.yarn = (e0, n, picks); L.yarn_key = None
        sides = 12 if n <= 260 else 8
        F_ = L.fine = 8 if L.gives else 4; sides = 16 if L.gives else sides      # rings for one crossing
        L.cloud["YarnWarp"] = Tubes("YarnWarp", q, picks * F_ + 1 + L.gives, L.pitch * .485, sides, "warp", coll, up=(0, 0, 1), flat=FLAT, seed=21)
        L.cloud["YarnWeft"] = Tubes("YarnWeft", picks, q * F_ + 1 + RINGS, L.pitch * .485, sides, "weft", coll, up=(0, 0, 1), flat=FLAT, seed=22)
        rnd = np.random.default_rng(10).random(E)[e0:e0 + n]; L.cloud["YarnWarp"].values(rnd=np.r_[.3 * np.ones(S_), rnd, .6 * np.ones(S_)] if whole else rnd); L.cloud["YarnWeft"].values(rnd=np.full(picks, .5))
        x = -W_ + np.arange(q * F_ + 1) / F_ * p_ if whole else np.r_[x, L.end_all_x[e0] + (np.arange(n * 4) / 4 - .5) * p_]
        me.vertices.foreach_get("co", (co := np.empty(len(me.vertices) * 3, np.float32)))
        co = co.reshape(-1, 3); co[np.arange(len(co)) // m < 40, 2] -= .45 * L.pitch      # the drawn cloth lies just under the yarn
        me.vertices.foreach_set("co", co.ravel()); me.update()
        if n == E:                                          # nothing but yarn as far as it reaches
            L.cloth_mat.node_tree.nodes["skip"].outputs[0].default_value = picks - 1.0
    if S_ and not (L.yarn and L.yarn[1] == E):              # fine cloth: the running thread is drawn finely at the edges; the turns are real thread
        q = np.arange(S_ * 4 + 1) / 4 * p_; x = np.r_[x, -W_ + q, W_ - q]
        L.cloud["EdgeTurns"] = Tubes("EdgeTurns", TURNS, 3 + 8, p_ * WEFT_R, 6, "weft", coll, up=(0, 0, 1), flat=FLAT); L.cloud["EdgeTurns"].values(rnd=np.full(TURNS, .5)); L.turns_key = None
    L.weft_x = x = np.unique(np.round(x, 7))
    L.weft_own = np.array(mats.silk(L.deck.shuttles[0]["color"])[:3]); L.weft_mark = None      # weft_mark: colour of its own for the loose thread, away from the edge
    L.bow = max(1.5 * p_, .0040)                            # radius of the open bow at the edge
    L.cloud["Weft"] = Tubes("Weft", 1, STUB + RINGS + len(x) + RINGS + 6, L.pitch * .485, 16 if L.gives else 12 if E <= 400 else 8, "weft", coll, up=(0, 0, 1), flat=.8); L.cloud["Weft"].values(rnd=np.full(1, .5))
    if L.gives:                                              # the sheen of a thread has a direction, which Blender takes from the box round the object: one box for all, so that it does not change at the fell
        for T in (L.cloud["Warp"], L.edge.cloud["Warp"], L.cloud["YarnWarp"], L.cloud["YarnWeft"], L.cloud["Weft"]): T.me.use_auto_texspace = False; T.me.texspace_location = (0, .9, 1.0); T.me.texspace_size = (1, 1, 1)
    L.weft_r0 = L.pitch * WEFT_R
    xn = np.unique(np.round(np.r_[np.linspace(-W_, W_, min(4 * E, 2400)), x], 7)); N_ = L.cloud["Newest"] = Tubes("Newest", 1, STUB + RINGS + len(xn), L.weft_r0, 8, "weft", coll, up=(0, 0, 1), flat=.8); N_.x0 = xn; N_.ob.hide_render = True; N_.values(rnd=np.full(1, .5)); L.newest = 0.0


STUB = 13                                            # rings of the running thread that still lie in the last woven line
TURNS = 640                                          # so many turns behind the fell are drawn as thread on the fine cloth
LOOSE = .8                                           # height / width of the loose weft; woven it is FLAT


def panel(deck, picks, width=None, name="ClothPanel", grid=(48, 96), collection=None, first=0, selvage=0):
    """a free piece of woven cloth in the plane z = 0: x across, y along the picks, `first` = its first pick.
    selvage: so many plain threads more at each edge.

    Upper side up (+Z): holes show warp. Its lower side is the other face of the silk: colours change places and the
    picture is mirrored. Bend or turn it as you like (vertices, modifiers, object rotation). Returns the object."""
    ends = len(deck.end_hook()); w = width or min(D.CLOTH_W, ends * .006); p = w / ends; n, m = grid[1] + 1, grid[0] + 1
    W_ = w / 2 + selvage * p; x, k = np.linspace(-W_, W_, m), np.linspace(0, picks, n)
    v = np.stack([np.tile(x, n), np.repeat(k * p - picks * p / 2, m), np.zeros(n * m)], 1)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); o = (i * m + j).ravel()
    me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], np.stack([o, o + 1, o + m + 1, o + m], 1).tolist()); me.update()
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); uv = me.uv_layers.new(name="weave")
    uv.data.foreach_set("uv", np.stack([np.tile(x / w + .5, n), np.repeat(-k, m)], 1)[vi].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))

    class _L:
        pass
    _L.deck = deck
    mt = mats.cloth(hole_image(_L, deck), deck, ends, name, selvage=selvage > 0); nd = mt.node_tree.nodes
    nd["pick"].outputs[0].default_value = first % deck.n; nd["pitch"].outputs[0].default_value = p
    nd["fell"].outputs[0].default_value = nd["skip"].outputs[0].default_value = -1e6
    me.materials.append(mt); ob = bpy.data.objects.new(name, me); (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


_REST = {}


def fold_over(ob, t, radius=.045, angle=0.0, wave=.006):
    """turns a cloth.panel over by rolling it across a moving fold. t = 0: flat, upper side up; t = 1: flat, other side up.

    radius: of the fold (metres). angle: direction of the fold in degrees (0 = across the cloth, 30 = from a corner).
    wave: height of the soft unevenness while it moves. The cloth stays in its own plane z >= 0 and lies on the table."""
    me = ob.data; key = me.name; n = len(me.vertices)
    if key not in _REST or len(_REST[key]) != n:
        c = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c); _REST[key] = c.reshape(-1, 3).astype(float)
    P = _REST[key]; a = math.radians(angle); d = np.array([math.sin(a), math.cos(a)]); q = P[:, :2] @ d; lo, hi = q.min(), q.max(); r = radius
    t = float(np.clip(t, 0, 1)); f = hi + 1e-6 - _ease(t) * (hi - lo + math.pi * r + 2e-6)          # where the cloth leaves the table
    k = q - f; phi = np.clip(k / r, 0, math.pi); on = k > 0
    along = np.where(on, np.where(k < math.pi * r, r * np.sin(phi), -(k - math.pi * r)), k) + f
    z = np.where(on, r * (1 - np.cos(phi)), 0.0)
    over = np.clip((k - math.pi * r) / (4 * r), 0, 1)                                              # the free part sinks down on the rest
    z = z - over * (2 * r - .0012) * np.clip((k - math.pi * r) / max(hi - f - math.pi * r, 1e-6), 0, 1) ** .7
    if t >= 1 - 1e-9:
        z = np.zeros(n)
    side = P[:, :2] @ np.array([d[1], -d[0]]); w = math.sin(math.pi * t) * wave
    z = np.maximum(z + w * np.where(on, 1, 0) * (np.sin(side * 19 + k * 7) + .5 * np.sin(side * 41 - k * 13)) * over, z * 0)
    out = P.copy(); out[:, :2] += (along - q)[:, None] * d; out[:, 2] = z
    me.vertices.foreach_set("co", out.astype(np.float32).ravel()); me.update()
    return ob


def hero(ob, shine=.55, roughness=.27):
    """more gloss for a silk that fills the frame. ob: the object, or anything with the cloth material."""
    for m in ob.data.materials:
        nd = m.node_tree.nodes; nd["silk shine"].outputs[0].default_value = shine; nd["silk roughness"].outputs[0].default_value = roughness


def _ease(t):
    return t * t * (3 - 2 * t)


def _yarn_patch(L, deck, last):
    """interlaced centre lines behind the weft number `last`, which lies at y = 0."""
    e0, n, picks = L.yarn; p = L.pitch; whole = n == L.n_ends_total; m_ = L.selv if whole else 0
    ks = last - np.arange(picks + 2)                        # weft numbers from the fell towards the weaver
    H = np.stack([ways(L, deck, k) for k in ks]); H = H if whole else H[:, L.selv + e0:L.selv + e0 + n]
    S = np.where(H, 1.0, -1.0)                              # +1: warp above
    n += 2 * m_; x = L.end_all_x[e0] + (np.arange(n) - m_) * p
    # warp: four points per crossing (eight in the coarse cloth), easing from one side to the other between crossings
    F_ = L.fine; j = np.r_[0, .15, np.arange(1, picks * F_ + 1)] if L.gives else np.arange(picks * F_ + 1); i, f = (j // F_).astype(int), _ease((j % F_) / F_)      # .15: the first ring faces straight up like the end of the thread in the shed, no seam between them
    z = S[i] * (1 - f[:, None]) + S[i + 1] * f[:, None]
    P = np.empty((n, len(j), 3)); P[:, :, 0] = x[:, None]; P[:, :, 1] = -j / F_ * p; P[:, :, 2] = D.CLOTH_Z + z.T * WARP_AMP * p
    dive = lambda t: 1.1 * p * _ease(np.clip(t, 0, 1))     # the patch dips under the drawn sheet at its borders
    sink = dive((j / F_ - picks + 7) / 6); P[:, :, 2] -= sink
    if not whole:
        ce = np.minimum(np.arange(n), n - 1 - np.arange(n)); P[:, :, 2] -= dive((6 - ce) / 6)[:, None]
    if L.gives:                                              # every warp thread lies on the wefts under it and is pressed down by those over it
        T = L.cloud["YarnWarp"]; r = YARN * p; P[:, :, 2] += sink; g_ = (j % F_) / F_; slim = 1 - SLIM * np.abs(S[i + 1] - S[i]).T / 2 * np.sin(math.pi * g_) ** 2; V = body(P, r * slim, r * FLAT, T.sides); dx = V[..., 0] - x[:, None, None]; u = dx / (r * slim[..., None]); m = np.rint(j / F_).astype(int); e = np.arange(n)[:, None, None]; e1 = np.clip(e + np.sign(u).astype(int), 0, n - 1); mm = m[None, :, None]
        s0 = S[mm, e]; zf = -(s0 + (S[mm, e1] - s0) * _ease(np.abs(dx) / p)) * WEFT_AMP * p; V[..., 2] = D.CLOTH_Z + meet(V[..., 2] - D.CLOTH_Z, True, s0 > 0, P[:, :, None, 2] - D.CLOTH_Z, r * FLAT, u, zf, r * FLAT, ((m - j / F_) * p / r)[None, :, None], .004 * p) - sink[None, :, None]
        T.values(dim=under(z.T)); T.path = P; T.put(V); a = np.empty((T.n, T.k, T.sides, 3), np.float32); a[..., 0] = ((last - j / F_) * LAY * p)[None, :, None]; a[..., 1] = np.arange(T.sides) / T.sides; a[..., 2] = 0; T.me.attributes["along"].data.foreach_set("vector", a.ravel()); T._along = True
    else: L.cloud["YarnWarp"].update(P)
    # weft: one thread. Every line runs the way the shuttle went and ends with the turn into the next one; the last line ends at
    # the edge, there the running thread takes over (weft_thread).
    j = np.arange(n * F_ + 1); c = np.clip(j / F_ - .5, 0, n - 1); i = np.floor(c).astype(int); f = _ease(c - i); i1 = np.minimum(i + 1, n - 1)
    z = -(S[:picks][:, i] * (1 - f) + S[:picks][:, i1] * f) * WEFT_AMP * p; xx = x[0] + (j / F_ - .5) * p; J = len(j); half = n * p / 2; mid = (x[0] + x[-1]) / 2
    Q = np.empty((picks, J + RINGS, 3)); A = np.empty((picks, J + RINGS)); o, y_, k_ = turn(p, BULGE * p); LL = line_length(L)
    for m, k in enumerate(ks[:picks]):
        d = 1 if k % 2 == 0 else -1; zz = z[m] if d > 0 else z[m][::-1]
        Q[m, :J, 0] = xx if d > 0 else xx[::-1]; Q[m, :J, 1] = -m * p; Q[m, :J, 2] = zz; A[m, :J] = k * LL + j / F_ * p; end = Q[m, J - 1]
        if whole and m > 0:
            to = z[m - 1][-1 if d > 0 else 0]; Q[m, J:] = np.stack([end[0] + d * o, end[1] + y_, end[2] + (to - end[2]) * k_], 1); A[m, J:] = k * LL + 2 * half + (LL - 2 * half) * np.arange(1, RINGS + 1) / RINGS
        else:
            Q[m, J:] = end + np.outer(np.arange(1, RINGS + 1) * 1e-4 * p, [d, 0, 0]); A[m, J:] = A[m, J - 1]
    Z_ = Q[:, :, 2].copy(); sink = dive((np.arange(picks) - picks + 7) / 6); Q[:, :, 2] += D.CLOTH_Z - (0 if L.gives else sink[:, None])
    if not whole:
        Q[:, :, 2] -= dive((6 - (half - .5 * p - np.abs(Q[:, :, 0] - mid)) / p) / 6)
    c = np.array([mats.silk(s["color"])[:3] for s in deck.shuttles])[deck.shuttle[ks[:picks] % deck.n]] if len(deck.shuttles) > 1 else L.weft_own[None]
    def pressed(V):
        L.yarn_free = V[0].copy(), Z_[0]
        for m, k in enumerate(ks[:picks]): press_line(L, V[m], Z_[m], k, -m * p, 1.0 if m else 0.0, deck=deck); V[m, ..., 2] -= sink[m]
        L.yarn_v = V.astype(np.float32); L.yarn_c = 0.0; return V
    if L.gives: L.cloud["YarnWeft"].values(dim=under(Z_ / (WEFT_AMP * p)) * (np.abs(Q[:, :, 0]) < L.edge_w - .4 * p))
    dress(L.cloud["YarnWeft"], Q, L.pitch * .485, A, c[:, None] * tone(A)[..., None], FLAT, pressed if L.gives else None)


def press_last(L, last, c, deck):
    """the last woven line follows the warp in front of it, which begins to dip to the next line as the reed presses that home (c: 0 .. 1)."""
    c = round(float(c), 3)
    if c == L.yarn_c or getattr(L, "_held", None) is not None: return      # not while the shutter is open: half a millimetre, and the whole cloth would be sent again for every moment of the blur
    V, z = L.yarn_free; L.yarn_c = c; L.yarn_v[0] = press_line(L, V.copy(), z, last, 0.0, c, deck=deck); L.cloud["YarnWeft"].put(L.yarn_v)


def place_turns(L, v, last=None):
    """fine cloth: the turns at both edges, real thread. v: number of the line that would lie at the beat line, with fractions."""
    T = L.cloud.get("EdgeTurns")
    if T is None: return
    last = int(math.floor(v + 1e-6)) if last is None else last; p = L.pitch
    if L.turns_key != last % 2:                             # plain weave repeats after two lines
        L.turns_key = last % 2; m = np.arange(1, T.n + 1); k = last % 2 - m; d = np.where(k % 2 == 0, 1.0, -1.0); e = np.where(d > 0, L.n_ends_total + L.selv - 1, -L.selv)
        z0 = -np.where(plain(e, k), 1, -1) * WEFT_AMP * p; o, y, h = turn(p, BULGE * p, n=8); P = np.empty((T.n, 11, 3)); w = L.edge_w
        P[:, :3, 0] = d[:, None] * (w - np.array([.7, .35, 0]) * p); P[:, :3, 1] = -m[:, None] * p; P[:, :3, 2] = z0[:, None]
        P[:, 3:, 0] = d[:, None] * (w + o); P[:, 3:, 1] = -m[:, None] * p + y; P[:, 3:, 2] = z0[:, None] * (1 - 2 * h); P[:, :, 2] += D.CLOTH_Z
        A = (k[:, None] + 1) * line_length(L) + np.arange(11) * .2 * p; dress(T, P, L.weft_r0, A, (L.weft_own * tone(A)[..., None]), FLAT)
    T.ob.location.y = -(v - last) * p


def pose(L, phase, pick, deck, f, end_glow=None):
    # pick index at distance s from the fell: pick - 1 + takeup - s / pitch
    L.cloth_pick.outputs[0].default_value = ((pick - 1 + f["takeup"]) % deck.n) + .5
    k = L.cloth_mat.node_tree.nodes["fell"]; k.outputs[0].default_value = f["takeup"] - 1 + pick - last_pick(phase, pick)
    if len(deck.shuttles) > 1: L.weft_own = np.array(mats.silk(deck.shuttles[deck.shuttle[pick % deck.n]]["color"])[:3])
    place_turns(L, last_pick(phase, pick) - fell_offset(L, phase, pick) / L.pitch, last_pick(phase, pick))
    if L.yarn:
        last = last_pick(phase, pick)
        if L.yarn_key != (id(deck), last):
            _yarn_patch(L, deck, last); L.yarn_key = (id(deck), last)
        y = fell_offset(L, phase, pick)
        L.cloud["YarnWarp"].ob.location.y = L.cloud["YarnWeft"].ob.location.y = y; m = L.selv if L.yarn[1] == L.n_ends_total else 0
        if end_glow is not None and len(end_glow) == L.n_ends_total:
            e0, n, _ = L.yarn; g = np.r_[np.zeros(m), end_glow[e0:e0 + n], np.zeros(m)]
            if g.any() or getattr(L, "_glowing", True):
                fade = np.exp(-np.arange(L.cloud["YarnWarp"].k) / 24.0)     # a lit thread cools down inside the cloth
                L.cloud["YarnWarp"].values(glow=g[:, None] * fade); L._glowing = bool(g.any())
    draw_weft(L, phase, pick, f, deck)


def _eye(reed_m, weft_r, up=0.0):
    """(y, z) of the shuttle's eye with the reed at reed_m: a hole in the middle of its front side (loom.shuttle), always the same place."""
    a = D.sley_angle(reed_m, weft_r); y0, z0 = D.SLEY_PIVOT[1:]; (ey, ez), c, s = D.SHUTTLE_EYE, math.cos(D.RACE_TILT), math.sin(D.RACE_TILT); ly, lz = D.SHUTTLE_LY + ey * c - ez * s, -(D.SLEY_R + D.RACE_DROP) + ey * s + ez * c + up
    return np.array([y0 + ly * math.cos(a) - lz * math.sin(a), z0 + ly * math.sin(a) + lz * math.cos(a)])


def weft_thread(L, phase, pick, f, deck, crossing=False):
    """see _weft_thread; the same moment is asked for several times in one pose and worked out once."""
    key = phase, pick, last_pick(phase, pick), f["reed"], f["shuttle"], f["griffe"], f["takeup"], getattr(L, "slide", 0.0), getattr(L, "weft_to", None), id(deck)
    if getattr(L, "_weft_key", None) != key: L._weft_key, L._weft_got = key, {}
    if crossing not in L._weft_got: L._weft_got[crossing] = _weft_thread(L, phase, pick, f, deck, crossing)
    return L._weft_got[crossing]


def _weft_thread(L, phase, pick, f, deck, crossing=False):
    """The weft is one thread. It begins in the last woven line, leaves the cloth at the edge where that line ended, bends round
    the outermost warp thread and goes on to the eye of the shuttle.
    Shuttle at rest: from the edge in a soft bend straight to the eye. While the shuttle comes nearer the thread is slack and trails
    in a fold behind the eye, until the way is long enough again: see slack(). Shuttle under way: back across the open shed, laid
    straight; at the edge it lies in an open bow. When the shed closes, the threads that were lifted come down over it and hold
    it: from then on it lies still, whatever the shuttle does in its box, until the front of the reed reaches it and pushes it
    home; that draws the bow in to a turn like the older ones. When the reed beats, line, turn and thread to the shuttle are
    exactly the curves of the new last line, its turn and the next running thread.
    -> points [k, 3] and per point: place on the thread, distance from the nearest edge of the cloth, looseness 0..1.
    crossing: only what the warp threads must know (see warp_gives), or None when no weft lies between them."""
    n = len(L.weft_x); k = n + RINGS + 6; d = 1 if pick % 2 == 0 else -1; w = L.edge_w; p = L.pitch; rw = WEFT_R * p; last = last_pick(phase, pick); dl = 1 if last % 2 == 0 else -1
    lift = getattr(L, "glide", .0014) - getattr(L, "sink", 0.0) - .0014; ey = _eye(f["reed"] * D.MM, rw, lift); yf = fell_offset(L, phase, pick); LL = line_length(L); rho = L.bow
    ex = d * (2 * f["shuttle"] - 1) * D.SHUTTLE_PARK
    if getattr(L, "weft_to", None) and f["shuttle"] <= 0: ex *= L.weft_to              # the shuttle is not shown (s02): the thread runs out of the picture
    reach = d * ex; flying = phase >= .38 and last < pick
    up0 = ways(L, deck, last); q0 = w - np.arange(STUB - 1, -1, -1) / 8 * p; z0 = line_z(L, up0, dl * q0); stub = np.stack([dl * q0, np.full(STUB, yf), z0], 1); a0 = last * LL + q0 + w; z0 = z0[-1]
    zero = np.zeros(STUB); far = lambda x: _ease(np.clip(x / (5 * p), 0, 1))
    def straight():                                          # from the edge to an eye outside the cloth
        P, _ = round_to((dl * ex - w, ey[0] - yf), rho, RINGS, k); l = np.cumsum(np.linalg.norm(np.diff(np.vstack([[0, 0], P]), axis=0), axis=1))
        return np.stack([dl * (w + P[:, 0]), yf + P[:, 1], z0 + (ey[1] - D.CLOTH_Z - z0) * l / l[-1]], 1), l
    fold = slack((-reach - w, ey[0] - yf), (D.SHUTTLE_PARK - w, ey[0] - yf), rho, rw) if flying and f["shuttle"] > 0 else None
    if fold is not None:                                     # heights: down to the race at the fold, up to the eye; it hangs through on its way there, but lies on the race and over the wall of the box
        F, turn_, sag = fold; l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(F, axis=0), axis=1))]; race = lambda y: -D.SHED * y - .0009 - getattr(L, "sink", 0.0) + rw; eye_ = ey[1] - D.CLOTH_Z; Yw = yf + F[:, 1]; deep = float(_ease(min(1.0, sag / SAG))); 
        box = _ease(np.clip((np.abs(w + F[:, 0]) - .325) / .07, 0, 1)); on = _ease(np.clip((Yw - (ey[0] - .024)) / .006, 0, 1)); u = np.clip(l / max(l[turn_], 1e-9), 0, 1); v = _ease(np.clip((l - l[turn_]) / max(min(l[-1] - l[turn_], .05), 1e-9) - max((l[-1] - l[turn_]) / .05 - 1, 0), 0, 1))
        zt = eye_ + (race(Yw[turn_]) + .0004 - eye_) * deep; Z = np.where(l <= l[turn_], z0 + (zt - z0) * u, zt + (eye_ - zt) * v) - sag * np.sin(math.pi * u) * (l <= l[turn_]) * (1 - on)
        Z = Z + (np.maximum(Z, race(Yw)) - Z) * on; Z = Z + (np.maximum(Z, eye_ - .0015) - Z) * box; F = np.column_stack([F, Z])
    if not flying or reach <= -w:
        if crossing: return None
        if fold is not None:
            Q = spread(F, RINGS + k + 1)[1:]; l = np.cumsum(np.linalg.norm(np.diff(np.vstack([[0, 0, z0], Q]), axis=0), axis=1)); P = np.stack([dl * (w + Q[:, 0]), yf + Q[:, 1], Q[:, 2]], 1)
        else: P, l = straight()
        P = np.vstack([stub, P]); P[:, 2] += D.CLOTH_Z
        return P, np.r_[a0, last * LL + 2 * w + l], np.r_[zero, l], np.r_[zero, far(l)]
    x = L.weft_x if d > 0 else L.weft_x[::-1]; q = np.minimum(d * x, min(reach, w))      # across the cloth, counted from the side the thread comes from
    el = _eye(D.REED_BACK, rw, lift)                         # the shuttle flies with the reed drawn back: there the thread is laid
    front = D.reed_front(f["reed"] * D.MM, rw) - rw; up = ways(L, deck, pick)
    # the bow as it was laid: outwards o = -q - w, height over the last line
    (o, yb, zb), (To, Ty), aT = open_bow((-reach - w, el[0] - yf), rho, front - yf, p)
    s = (q + w + To) / (reach + w + To)                      # share of the way from the bow to the eye
    laid = lambda s: yf + Ty + (el[0] - yf - Ty) * s
    if fold is not None:                                     # the thread comes to the edge from the fold, not from the bow
        g = np.flatnonzero((F[1:, 0] <= 0) & (np.arange(1, len(F)) > turn_))[0] + 1; t = F[g - 1, 0] / max(F[g - 1, 0] - F[g, 0], 1e-9); at = F[g - 1] + (F[g] - F[g - 1]) * t; Fb = spread(np.vstack([F[:g], at]), RINGS + 1)[1:]
        To, Ty = 0.0, float(at[1]); s = (q + w) / max(reach + w, 1e-9)
    y = np.minimum(laid(s), front)
    # between the two sheets of warp: over the threads that stayed down, under those that were lifted
    low = -np.maximum(y, 0) * D.SHED; gap = max(0.0, f["griffe"] - cycle.IDLE) * D.MM * np.maximum(y, 0) / D.MAIL_Y; rs = .7 * L.yarn_r + LOOSE * rw + .0001      # half the heights: both threads are a little flat
    e = np.clip((d * q + w) / p - .5, 0, len(up) - 1); hole = up.astype(float); i0 = np.floor(e).astype(int); i1 = np.minimum(i0 + 1, len(up) - 1); h = hole[i0] + (hole[i1] - hole[i0]) * _ease(e - i0)
    if L.n_ends_total > 120 and not L.yarn:                  # one sample spans several threads: the share of lifted ones, but not at the edges
        m = max(1, int(round(len(up) / 65))); soft = np.convolve(np.pad(hole, m, "edge"), np.ones(2 * m + 1) / (2 * m + 1), "valid"); h = np.where(np.abs(q) > w - L.selv * p, h, soft[i0] + (soft[i1] - soft[i0]) * _ease(e - i0))
    eye_z = el[1] - D.CLOTH_Z
    over = np.maximum(low + rs, low + (eye_z - low) * s ** 2 * (gap > 2 * rs))       # resting on the lower sheet, rising to the eye
    if L.gives:
        z = between(low, gap, over, rs, h, WAVE * p); c = _ease(np.clip(1 - np.maximum(y, min(front, .05)) / (3 * p), 0, 1))      # takes the crimp of the cloth when the reed presses it home
    else:
        under = np.minimum(over, low + gap - rs); z = over * (1 - h) + under * h; c = np.clip(1 - y / (9 * p + .004), 0, 1) ** 2
    z = z * (1 - c) - (2 * h - 1) * WEFT_AMP * p * c
    zb = z0 + (z[0] - z0) * zb
    m = float(_ease(np.clip((reach + w) / .05, 0, 1)))       # the shuttle has only just entered: the thread still comes straight from the edge
    if m < 1:
        lb = rho * aT if fold is None else 1e-6; ls = math.hypot(reach + w + To, el[0] - yf - Ty); r_ = np.arange(1, RINGS + 1) / RINGS * lb / (lb + ls); zb = zb * m + (z0 + (eye_z - z0) * r_) * (1 - m); z = z * m + (z0 + (eye_z - z0) * (lb + ls * s) / (lb + ls)) * (1 - m)
    if fold is not None: zc = float(at[2]); z = z * m + np.maximum(zc + (eye_z - zc) * s, low + rs * float(_ease(np.clip((reach + w) / .006, 0, 1)))) * (1 - m); o, yb, zb = Fb[:, 0], Fb[:, 1], Fb[:, 2] + (z[0] - Fb[-1, 2]) * (np.arange(1, RINGS + 1) / RINGS) ** 4
    if crossing: return d, reach, q + np.arange(n) * 1e-12, y, z, c, rs
    bow = np.stack([-d * (w + o), yf + yb, zb], 1); mid = np.stack([d * q, y, z], 1); far_y = float(laid((2 * w + To) / (reach + w + To)))
    if reach > w:                                            # from the far edge to the eye: bends where the reed has pushed the line and the shuttle has gone with it
        t = math.atan2(el[0] - yf - Ty, reach + w + To) * (1 - float(_ease(np.clip((far_y - front) / .012, 0, 1)))); C, S = math.cos(t), math.sin(t); v = np.array([reach - w, ey[0] - y[-1]])
        T, _ = round_to((v[0] * C + v[1] * S, v[1] * C - v[0] * S), rho, RINGS, 6); T = np.stack([T[:, 0] * C - T[:, 1] * S, T[:, 0] * S + T[:, 1] * C], 1); T = spread(np.vstack([[0, 0], T]), RINGS + 7)[1:]
    else:
        T = np.array([reach - q[-1], ey[0] - y[-1]]) * np.linspace(0, 1, RINGS + 7)[1:, None]
    l = np.cumsum(np.linalg.norm(np.diff(np.vstack([[0, 0], T]), axis=0), axis=1)); tail = np.stack([d * (q[-1] + T[:, 0]), y[-1] + T[:, 1], z[-1] + (ey[1] - D.CLOTH_Z - z[-1]) * (l / l[-1] if l[-1] > 1e-9 else np.linspace(0, 1, len(l)))], 1)
    P = np.vstack([stub, bow, mid, tail]); P[:, 2] += D.CLOTH_Z; b_ = np.arange(1, RINGS + 1) / RINGS
    if fold is not None:
        g = np.cumsum(np.linalg.norm(np.diff(np.vstack([[0, 0, z0], Fb]), axis=0), axis=1)); G = max(LL - 2 * w, g[-1])
        return (P, np.r_[a0, last * LL + 2 * w + g * G / g[-1], last * LL + 2 * w + G + q + w, last * LL + 2 * w + G + q[-1] + w + l],
                np.r_[zero, np.minimum(g, g[-1] - g), np.minimum(q + w, w - q), (w - q[-1]) + l if reach > w else np.full(len(l), max(0.0, w - q[-1]))], np.r_[zero, far(np.minimum(g, G)), 1 - c, np.maximum(1 - c[-1], far(l))])
    return (P, np.r_[a0, last * LL + 2 * w + (LL - 2 * w) * b_, pick * LL + q + w, pick * LL + q[-1] + w + l],
            np.r_[zero, 0 * b_, np.minimum(q + w, w - q), (w - q[-1]) + l if reach > w else np.full(len(l), max(0.0, w - q[-1]))],
            np.r_[zero, b_ * (1 - c[0]), 1 - c, np.maximum(1 - c[-1], far(l))])


def weft_path(L, phase, pick, f, deck):
    """the part of the running thread from the edge (where it crosses) to the eye: first one point for every L.weft_x."""
    return weft_thread(L, phase, pick, f, deck)[0][STUB + RINGS:]


MARKED = .035                                        # metres from the edge over which the loose weft of the fine cloth grows to its drawn thickness


def draw_weft(L, phase, pick, f, deck):
    """Fine weft is drawn thicker while it is loose, so that one can follow it (cloud["Weft"].r set by a scene, colour
    L.weft_mark). At the edges it always has its true thickness and colour: there it is the thread that lies in the cloth. The
    extra width goes as the reed presses it home; scenes may keep the newest line marked for a moment (L.newest, 1 = as thick
    as before)."""
    c = L.cloud["Weft"]; k = c.r / L.weft_r0; r = max(0.0, D.reed_front(f["reed"] * D.MM, WEFT_R * L.pitch)); wide = max(float(_ease(np.clip(r / .05, 0, 1))), .9)
    own = L.weft_own; shape = None
    if L.gives:
        last = last_pick(phase, pick); w = weft_thread(L, phase, pick, f, deck, True); cp = 0.0 if w is None else float(w[5].max()); press_last(L, last, cp, deck); y0 = fell_offset(L, phase, pick)
        P_, _, dist, loose = weft_thread(L, phase, pick, f, deck); q = under((P_[:, 2] - D.CLOTH_Z) / (WEFT_AMP * L.pitch)) * (np.abs(P_[:, 0]) < L.edge_w - .4 * L.pitch); q[STUB:] *= cp; c.values(dim=q[None])
        def shape(V):
            v = V[0]; P = c.path[0]; z = P[:, 2] - D.CLOTH_Z; press_line(L, v[:STUB], z[:STUB], last, y0, cp, deck=deck)
            if w is not None:
                i = slice(STUB + RINGS, STUB + RINGS + len(L.weft_x)); lean = np.gradient(P[i, 1]) / np.where(np.abs(g := np.gradient(P[i, 0])) < 1e-7, np.inf, g); press_loose(L, v[i], z[i], L.weft_r0 * c.flat[0, i, 0, 0], P[i, 1], lean, ways(L, deck, pick))
            return V
    def put(T, P, a, dist, loose, v):
        """v: how much of the marking is left"""
        t = _ease(np.clip(dist / MARKED, 0, 1)) * v * (k > 1.001); rr = L.weft_r0 * (1 + (k - 1) * t); P = P.copy(); P[:, 2] += (rr - L.weft_r0) * .8      # drawn thicker than it is, it rests on the threads instead of sinking in
        t = t[:, None]; col = own * tone(a)[:, None]; mark = col if L.weft_mark is None else np.asarray(L.weft_mark, float)[None, :3]
        dress(T, P[None], rr[None], a[None], (col * (1 - t) + mark * t)[None], (FLAT + (LOOSE - FLAT) * np.maximum(loose, t[:, 0]))[None], shape if T is c else None)
    put(c, *weft_thread(L, phase, pick, f, deck), wide)
    N = L.cloud["Newest"]; v = float(getattr(L, "newest", 0.0)); last = last_pick(phase, pick); on = v > .001 and (last >= pick or phase < .38); N.ob.hide_render = not on
    if on:                                                   # the line just beaten in, with the turn it came from
        d = 1 if last % 2 == 0 else -1; w, p, LL = L.edge_w, L.pitch, line_length(L); y0 = fell_offset(L, phase, pick); up0, up = ways(L, deck, last - 1), ways(L, deck, last)
        q0 = w - np.arange(STUB - 1, -1, -1) / 8 * p; z0 = line_z(L, up0, -d * q0); q = N.x0 if d > 0 else -N.x0[::-1]; z = line_z(L, up, d * q); o, y, h = turn(p, BULGE * p); b = np.arange(1, RINGS + 1) / RINGS
        P = np.vstack([np.stack([-d * q0, 0 * q0 + y0 - p, z0], 1), np.stack([-d * (w + o), y0 - p + y, z0[-1] + (z[0] - z0[-1]) * h], 1), np.stack([d * q, 0 * q + y0, z], 1)]); P[:, 2] += D.CLOTH_Z
        put(N, P, np.r_[(last - 1) * LL + q0 + w, (last - 1) * LL + 2 * w + (LL - 2 * w) * b, last * LL + q + w], np.r_[0 * q0, 0 * b, np.minimum(q + w, w - q)], np.zeros(N.k), .9 * v)


def build_section_cards(L, coll):
    """short pieces of card for section views: a strip as wide as the columns shown, on the prism only."""
    from . import machine as MC
    cc = proto_collection("LoomSectionCards")
    for o in list(cc.objects):
        bpy.data.objects.remove(o)
    for i in range(L.deck.n):
        MC.card_section(L.deck.full(i).reshape(50, 8), D.col_w(L.columns), L.rows, 24).object(f"scard_{i:05d}", collection=cc)
    L.section_n = 5                                      # cards pick-2 .. pick+2
    L.cloud["SectionCards"] = Cloud("SectionCards", cc, L.section_n, coll)


def pose_section_cards(L, phase, pick, deck):
    from . import chain as CH
    N = max(8, deck.physical)
    J, _ = CH.chain(12, 6, phase)                        # a short free loop: only the cards near the prism are shown
    c, d = CH.cards(J)
    k = np.arange(-2, 3)
    pos = np.stack([c[(6 + k) % 12, 0], np.full(5, D.OY), c[(6 + k) % 12, 1]], 1); dd = d[(6 + k) % 12]
    L.cloud["SectionCards"].set(pos, rot=quat_y(np.arctan2(dd[:, 0], dd[:, 1])), idx=(pick + k) % deck.n)
