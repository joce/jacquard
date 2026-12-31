"""The endless chain of cards: exact statics of a chain of rigid cards. Pure numpy, no bpy.

chain(N, pick, phase) -> joints, array [N, 2] of (x, z) in metres. Joint k is the lacing between card k-1 and card k
(indices modulo N), so card k lies between joint k and joint k+1. The curve is the OUTER (numbered, needle-side)
surface of the cards. On the prism the joints sit on the corners of the 62 mm square.

Long chains (N >= 38): prism -> front bar -> folds hanging from wires on two rails -> straight up over the
high bar -> prism.
Short chains hang as one free loop. Every free piece is solved as a hanging chain of rigid links (a convex problem
with one solution), so the picture depends only on (N, pick, phase) and moves without jumps.
"""
from __future__ import annotations
import math
import numpy as np
from . import cycle, dims as D, linkage as K

L = D.CARD_PITCH * D.MM
BAR_R = 0.012
TIP = 1.45                     # a card on the front bar tips over when about so much of it is past the bar (after the first whole card)
NEAR = 8                       # joints on either side of a bar that give way when a joint passes over it
G1 = np.array([D.RAIL_X0, D.RAIL_Z])
HIGH_Z = 2.900                 # the high bar stands straight above the end of the folds
A1 = 8.5                       # cards between the prism's lower inner corner and the front bar
SLACK = 1.018                  # length of chain between prism and high bar against the straight line
LONG = 38
LEAN_X, LEAN_Z = 0.075, 2.60   # short loops lean outwards on a bar so that they clear the harness


_warm = {}


def hang(P, Q, m, tidy=True):
    """joints of m rigid links hanging from P to Q, and the pull on P and on Q. Slightly elastic, so always solvable."""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    if m <= 0:
        return np.array([P]), np.zeros(2), np.zeros(2)
    d0, d1 = (Q - P) / L
    k = np.arange(m) - (m - 1) / 2.0            # weight of the links below, in card weights
    c, e2 = 1.0 / 4000.0, 1e-10                 # compliance, rounding
    H, V = d0 / m * max(1.0, m / 3), d1 * 0.1

    def val(H, V):
        T2 = H * H + (V + k) ** 2 + e2
        return np.sqrt(T2).sum() + c * T2.sum() / 2 - H * d0 - V * d1

    f = val(H, V)
    if m in _warm:                              # start from the last answer for as many links; the solution is unique
        f2 = val(*_warm[m])
        if f2 < f:
            (H, V), f = _warm[m], f2
    for _ in range(120):
        v = V + k
        iT = 1 / np.sqrt(H * H + v * v + e2)
        g0 = H * iT.sum() + c * m * H - d0
        g1 = (v * iT).sum() + c * v.sum() - d1
        if abs(g0) + abs(g1) < 1e-7:
            break
        i3 = iT ** 3
        a = ((v * v + e2) * i3).sum() + c * m
        b = -H * (v * i3).sum()
        e = (H * H + e2) * i3.sum() + c * m
        det = a * e - b * b
        sH, sV = -(e * g0 - b * g1) / det, -(a * g1 - b * g0) / det
        t, slope, fn = 1.0, g0 * sH + g1 * sV, f
        while t > 1e-5:
            fn = val(H + t * sH, V + t * sV)
            if fn <= f + 1e-4 * t * slope + 1e-13:
                break
            t *= .5
        H, V, f = H + t * sH, V + t * sV, fn
    _warm[m] = H, V
    v = V + k
    iT = 1 / np.sqrt(H * H + v * v + e2)
    step = np.stack([H * iT + c * H, v * iT + c * v], 1) * L
    pts = np.vstack([P, P + np.cumsum(step, 0)])
    pts += np.linspace(0, 1, m + 1)[:, None] * (Q - pts[-1])
    if tidy and d0 * d0 + d1 * d1 < (m - .02) ** 2:        # a card that hangs level at the bottom carries no pull: fix its length
        for _ in range(60):
            e = pts[1:] - pts[:-1]
            q = np.sqrt((e * e).sum(1))
            if np.abs(q - L).max() < 2e-4:
                break
            for j in (0, 1):
                e = pts[1 + j::2] - pts[j:-1:2][: len(pts[1 + j::2])]
                q = np.sqrt((e * e).sum(1))
                corr = (e / np.maximum(q, 1e-9)[:, None]) * ((q - L) / 2)[:, None]
                pts[j:-1:2][: len(corr)] += corr
                pts[1 + j::2] -= corr
            pts[0], pts[-1] = P, Q
    return pts, np.array([H, V + k[0] - .5]), -np.array([H, V + k[-1] + .5])   # pull of the chain on its two ends


def _unit(v):
    n = math.hypot(v[0], v[1])
    return v / n if n > 1e-12 else np.array([0.0, -1.0])


def _seesaw(G, side, f, solve_in, solve_out, lo, hi):
    """Card lying across a bar at G: its joints a (incoming side, share f of the card) and b (outgoing side).

    Balance of torque about the bar decides its slope; lo..hi (degrees) brackets the direction a -> b.
    side = +1/-1 chooses the normal of a->b that points away from the bar."""
    def place(x):
        d = np.array([math.cos(x), math.sin(x)])
        C = G + BAR_R * np.array([-d[1], d[0]]) * side
        return C - f * L * d, C + (1 - f) * L * d

    def err(x):
        a, b = place(x)
        w = (1 - f) * solve_out(b) - f * solve_in(a)
        return w[1] * math.cos(x) - w[0] * math.sin(x)       # torque: positive turns the card to a larger angle

    lo, hi = math.radians(lo), math.radians(hi)
    a, b = err(lo), err(hi)                       # a > 0 > b in the normal case
    for i in range(24):
        mid = (lo + hi) / 2
        if i > 3 and a > 0 > b:                   # after a few halvings: false position (Illinois)
            mid = min(max(hi - b * (hi - lo) / (b - a), lo + 1e-7), hi - 1e-7)
        e = err(mid)
        if e > 0:
            lo, a, b = mid, e, b / 2 if i > 3 else b
        else:
            hi, b, a = mid, e, a / 2 if i > 3 else a
        if hi - lo < 4e-6 or abs(e) < 1e-6:
            break
    return place(mid)


def _corners(p):
    c = K.bars(p)                                # 0 upper outer, 1 upper inner, 2 lower inner, 3 lower outer
    return np.stack([D.OX + c[:, 0] * D.MM, D.OZ + c[:, 1] * D.MM], 1)


def _exit_support(cor, first):
    """walk round the prism from corner 1 downwards until the chain leaves it without cutting the wood."""
    for s, nxt in ((1, 2), (2, 3)):
        r, face = first(s) - cor[s], cor[nxt] - cor[s]
        if face[0] * r[1] - face[1] * r[0] >= 0:
            return s
    return 3


def _entry_support(cor, first):
    for s, nxt in ((0, 3), (3, 2)):
        r, face = first(s) - cor[s], cor[nxt] - cor[s]
        if face[0] * r[1] - face[1] * r[0] <= 0:
            return s
    return 2


# joint number (relative to the pressed card n) that sits on each corner
_EXIT_JOINT = {1: 1, 2: 0, 3: -1}
_ENTRY_JOINT = {0: 2, 3: 3, 2: 4}


def layout(N):
    """constants of the cradle for a chain of N cards."""
    m, drop = 40, (HIGH_Z - D.rail_z(D.RAIL_X1)) / L + .3      # the way round the bar takes a little more than the height
    for _ in range(8):                            # cards in the cradle and place of the high bar depend on each other
        width = min(abs(D.RAIL_X1 - D.RAIL_X0), TIP * L + 0.03 + m * 0.005)
        high = np.array([D.RAIL_X0 - width, HIGH_Z])
        A2 = np.hypot(*(np.array([-0.2025, 2.950]) - high)) * SLACK / L
        m = N - 2 - A1 - A2 - 1 - drop            # cards between the first and the last place on the rails
    return dict(high=high, A2=A2, sp=(width - TIP * L) / m, drop=drop)


def fold_of(N):
    """cards per fold: a wire is tied in at every such joint."""
    return D.FOLD if N >= 64 else 6


def _along(t, sp):
    """way of a wire from the front bar along the rails, t cards after it passed the bar: pushed by the stiff cards, then packed."""
    return t * L if t < TIP else TIP * L + (t - TIP) * sp


def _over(t, sp):
    """1 < t < 2: one card between the wire R and the card that lies on the front bar. The two lie flat and push the wire along, until
    the card on the bar tips over by its own weight and the joint b between them drops into the cradle. -> R, a, b"""
    r = (t - 1) * L; rho = math.hypot(r, BAR_R); reach = math.acos(BAR_R / rho)
    flat = math.pi / 2 + reach
    u = min(1.0, max(0.0, (t - TIP + .05) / .24)); u = u * u * (3 - 2 * u)
    x = D.RAIL_X0 - _along(t, sp); R = np.array([x, D.rail_z(x) + BAR_R]); dx, dz = R - G1; q = math.hypot(dx, dz)
    low = math.atan2(dz, dx) % (2 * math.pi) + math.acos(min(1.0, max(-1.0, (rho * rho + q * q - L * L) / (2 * rho * q))))
    w = flat + (low - flat) * u
    b = G1 + rho * np.array([math.cos(w), math.sin(w)])
    if u < 1:                                     # the wire gives way to the card
        for _ in range(4):
            R[0] = b[0] - math.sqrt(L * L - (b[1] - R[1]) ** 2); R[1] = D.rail_z(R[0]) + BAR_R
    C = G1 + BAR_R * np.array([math.cos(w - reach), math.sin(w - reach)])
    return R, b + (C - b) * (L / max(r, 1e-9)), b


def _clear(out, G, k, side, R, wires, prism, out_to, lift=()):
    """keep the cards round joint k out of the bar at G. The statics above balance ONE card on the bar; when a joint passes, its
    neighbour has to rest on the wood too: the joint then rides a little above the bar, with both cards touching it.
    side = +1: the bar lies on the outer side of the cards. R: radius of the bar, with the card's thickness where its inner face touches.
    out_to: how far the chain gives way on the side of the cradle. prism: the joint that sits on the prism, it and all beyond it stay. lift: a wire that the chain is just taking off the rails, it may rise a little. Cards keep their length; the joints NEAR on either side move, the rest of the chain stays."""
    N = len(out); back = max(3, k - prism) if side < 0 else max(NEAR, k - out_to); on = NEAR if side > 0 else max(NEAR, out_to - k)      # as far as the next wire
    idx = [(k + i) % N for i in range(-back, on + 1)]
    P = [[float(out[q][0]), float(out[q][1])] for q in idx]; m = len(P); gx, gz = float(G[0]), float(G[1])
    held = [i for i in range(m) if (k + i - back - prism) * side >= 0]
    w = [0.0 if i in (0, m - 1) or i in held else .1 if q in lift else 0.0 if (q in wires and math.hypot(P[i][0] - gx, P[i][1] - gz) > 1.2 * L) else 1.0 for i, q in enumerate(idx)]
    lo, hi = back - (6 if side > 0 else 3), back + 3
    for it in range(400):
        worst = 0.0
        for i in range(lo, hi):
            a, b = P[i], P[i + 1]
            dx, dz = b[0] - a[0], b[1] - a[1]; q = math.hypot(dx, dz); dx /= q; dz /= q
            t = ((gx - a[0]) * dx + (gz - a[1]) * dz) / q
            if not 0 < t < 1:
                continue
            nx, nz = dz * side, -dx * side                         # towards the bar
            if side > 0 and i < back - 1 and nx < 0:               # a fold that swings under the front bar: back into the cradle
                nx, nz = -nx, -nz
            cut = R - ((gx - a[0]) * nx + (gz - a[1]) * nz)
            if cut > 0:
                worst = max(worst, cut); s = w[i] * (1 - t) ** 2 + w[i + 1] * t * t
                if s > 0:
                    ea, eb = cut * w[i] * (1 - t) / s, cut * w[i + 1] * t / s
                    a[0] -= nx * ea; a[1] -= nz * ea; b[0] -= nx * eb; b[1] -= nz * eb
        for i in range(lo, hi + 1):
            x, z = P[i][0] - gx, P[i][1] - gz; q = math.hypot(x, z)
            if q < R and w[i]:
                worst = max(worst, R - q); P[i] = [gx + x / q * R, gz + z / q * R]
        if it == 0 and worst < 1e-6:
            return
        for i in range(m - 1):
            a, b = P[i], P[i + 1]; dx, dz = b[0] - a[0], b[1] - a[1]; q = math.hypot(dx, dz); s = w[i] + w[i + 1]
            if s:
                worst = max(worst, abs(q - L) * .2)
                e = (q - L) / q / s; a[0] += dx * e * w[i]; a[1] += dz * e * w[i]; b[0] -= dx * e * w[i + 1]; b[1] -= dz * e * w[i + 1]
        if worst < 2e-5:
            break
    for i, q in enumerate(idx):
        out[q] = P[i]


def chain(N, pick, phase):
    cor = _corners(phase)
    n = int(pick)
    out = np.full((N, 2), np.nan)

    def put(k, pts):
        out[np.arange(k, k + len(pts)) % N] = pts

    def corners_to(table, s):
        order = list(table)
        for q in order[: order.index(s) + 1]:
            out[(n + table[q]) % N] = cor[q]

    if N < LONG:
        def free(se, si):
            je, ji = n + _EXIT_JOINT[se], n + _ENTRY_JOINT[si] - N     # the chain runs from ji up to je
            return ji, hang(cor[si], cor[se], je - ji)[0]
        se, si = 2, 0
        for _ in range(3):
            se = _exit_support(cor, lambda s: free(s, si)[1][-2])
            si = _entry_support(cor, lambda s: free(se, s)[1][1])
        ji, pts = free(se, si)
        low = pts[:, 1].min()
        if low < LEAN_Z:
            t = np.clip((2.88 - pts[:, 1]) / (2.88 - LEAN_Z), 0, 1)
            pts[:, 0] -= LEAN_X * min(1.0, (LEAN_Z - low) / .12) * t * t * (3 - 2 * t)
        put(ji, pts)
        corners_to(_EXIT_JOINT, se)
        corners_to(_ENTRY_JOINT, si)
        return out, []

    lay = layout(N)
    H = lay["high"]
    t = n + (1.0 if phase >= .5 else cycle.cylinder_angle(phase) / 90.0)
    k1 = t - A1                                   # material number at the front bar
    ki = t + 2 - N + lay["A2"]                    # ... at the high bar
    a1 = math.ceil(k1 - 1e-9); f1 = a1 - k1       # joint a1 on the prism side of the front bar, a1-1 beyond it
    ai = math.floor(ki + 1e-9); fi = ki - ai      # joint ai on the prism side of the high bar, ai+1 below it

    fold = fold_of(N)

    def is_rod(k):
        q = k % N
        return q % fold == 0 and (q == 0 or N - q >= fold // 2)

    pos = {}
    for k in range(ai + 1, a1):
        if is_rod(k) and k > ki + lay["drop"]:
            if 1 < k1 - k < 2 and k == a1 - 2:
                pos[k] = _over(k1 - k, lay["sp"])[0]; continue
            x = D.RAIL_X0 - _along(k1 - k, lay["sp"])
            pos[k] = np.array([x, D.rail_z(x) + BAR_R])
    rk = sorted(pos)
    r0, r1 = rk[0], rk[-1]

    memo = {}

    def front(s):
        if s in memo:
            return memo[s]
        J = n + _EXIT_JOINT[s]
        m_in, m_out, R = J - a1, a1 - 1 - r1, pos[r1]
        if m_out == 0:                            # the wire itself has just come over the bar on to the rails
            b = R
            a = b + np.array([L, 0.0])
        elif m_out == 1:
            a, b = _over(max(k1 - r1, 1 + 1e-6), lay["sp"])[1:]
        else:
            a, b = _seesaw(G1, -1, f1, lambda a: hang(a, cor[s], m_in, False)[1], lambda b: hang(b, R, m_out, False)[1], 100, 300)
        memo[s] = hang(a, cor[s], m_in)[0], hang(R, b, m_out)[0]
        return memo[s]

    se = _exit_support(cor, lambda s: front(s)[0][-2])
    pin, pout = front(se)
    put(a1, pin)
    put(r1, pout)
    corners_to(_EXIT_JOINT, se)

    same = {}                                     # folds of equal length and width hang alike
    for lo, hi in zip(rk[:-1], rk[1:]):
        key = hi - lo, round(float(pos[hi][0] - pos[lo][0]), 9), round(float(pos[hi][1] - pos[lo][1]), 9)
        if key not in same:
            same[key] = hang(pos[lo], pos[hi], hi - lo)[0] - pos[lo]
        put(lo, same[key] + pos[lo])

    memo2 = {}

    def back(s):
        if s in memo2:
            return memo2[s]
        Ji, R = n + _ENTRY_JOINT[s] - N, pos[r0]
        m_low, m_top = r0 - (ai + 1), ai - Ji
        i1, i0 = _seesaw(H, 1, 1 - fi, lambda a: hang(a, R, m_low, False)[1], lambda b: hang(b, cor[s], m_top, False)[1], -80, 130)
        memo2[s] = (Ji, hang(cor[s], i0, m_top)[0]), (ai + 1, hang(i1, R, m_low)[0])
        return memo2[s]

    si = _entry_support(cor, lambda s: back(s)[0][1][1])
    for k, pts in back(si):
        put(k, pts)
    corners_to(_ENTRY_JOINT, si)
    wires = {k % N for k in pos}
    _clear(out, G1, a1 if f1 < .5 else a1 - 1, 1, BAR_R, wires, n + _EXIT_JOINT[se], r1 - 1)
    _clear(out, H, ai if fi < .5 else ai + 1, -1, BAR_R + D.CARD_T * D.MM, wires, n + _ENTRY_JOINT[si] - N, r0 + 1, {r0 % N})
    return out, [(k % N, out[k % N]) for k in range(ai - 1, a1 + 1) if is_rod(k)]


def cards(joints):
    """centres [N,2] and unit directions [N,2] (towards row 1) of the cards; outer normal = (dz, -dx)."""
    nx = np.roll(joints, -1, 0)
    d = nx - joints
    return (joints + nx) / 2, d / np.maximum(1e-9, np.linalg.norm(d, axis=1))[:, None]
