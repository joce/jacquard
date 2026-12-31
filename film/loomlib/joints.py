"""Twine, cord and their knots as meshes (centre lines: knots.py). Prototypes for Clouds; millimetres in, metres out.

A joint moves as one stiff piece with the part it holds (mail, weight, hook), so the straight lengths between two joints are
plain tubes. "fine" joints are laid from real plies and have frayed ends; the others have few corners: there are thousands."""
from __future__ import annotations
import math
import numpy as np
import bpy
from . import knots as KN, mesh as MS
from .machine import _m, BEND_WD
from .threads import Tubes

MM = .001
K = None


def lines():
    global K
    if K is None: K = {k: v.astype(float) for k, v in KN.load().items()}
    return K


def _along(P): return np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]


def _at(P, n, bend=0.0):
    """n points on the line; bend > 0 puts more of them where it curves."""
    s = _along(P); g = np.ones(len(P))
    if bend:
        t = np.gradient(P, s, axis=0); k = np.linalg.norm(np.gradient(t, s, axis=0), axis=1); k = np.convolve(k, np.ones(7) / 7, "same"); k[:2] = k[-2:] = 0; g = 1 + bend * np.minimum(k, 2)
    c = np.r_[0, np.cumsum((g[1:] + g[:-1]) / 2 * np.diff(s))]; q = np.interp(np.linspace(0, c[-1], n), c, s)
    return np.stack([np.interp(q, s, P[:, i]) for i in range(3)], 1)


def _smooth(P, times=2):
    for _ in range(times): P = np.vstack([P[:1], P[:-2] * .25 + P[1:-1] * .5 + P[2:] * .25, P[-1:]])
    return P


def _frame(P):
    """normals carried along the line without twist."""
    t = MS.unit(np.gradient(P, axis=0)); a = np.zeros_like(P); s = np.array([1.0, 0, 0]) if abs(t[0, 2]) > .9 else np.array([0, 0, 1.0]); a[0] = MS.unit(np.cross(s, t[0]))
    for i in range(1, len(P)): a[i] = MS.unit(a[i - 1] - t[i] * (a[i - 1] @ t[i]))
    return a, np.cross(t, a)


def ply(P, r, n, plies, period, start=0.0):
    """the strands of a twisted cord with outer radius r. -> list of (points, radius)"""
    P = _at(_smooth(P, 3), n); a, b = _frame(P); s = _along(P); q = r / (1 + 1 / math.sin(math.pi / plies)) if plies > 1 else r; o = r - q
    # neighbouring plies are pressed a little flat against each other: no dark gaps between them
    return [(P + o * (np.cos(w)[:, None] * a + np.sin(w)[:, None] * b), q * (1.10 if plies == 2 else 1.05)) for w in (start + 2 * math.pi * (s / period + k / plies) for k in range(plies))]


def _closed(P, r, first, last):
    """rings of a tube with rounded ends: five more rings' worth of points at closed ends."""
    R = np.full(len(P), float(r)); s = _along(P)
    for on, e, i in ((first, 0, 1), (last, -1, -2)):
        if not on: continue
        d = MS.unit(P[e] - P[i]); j = (0, 1, 2) if e == 0 else (-1, -2, -3); base = P[j[2]].copy()
        P[j[0]], P[j[1]] = base + d * r * .62, base + d * r * .55; R[j[0]], R[j[1]] = r * .02, r * .72
    return P, R


def tuft(P, r, seed, n=5, long=.9):
    """loose fibres at a clipped end (the last point of P). -> list of (points, radius)"""
    g = np.random.default_rng(seed); d = MS.unit(P[-1] - P[-6]); out = []
    for _ in range(n):
        o = g.normal(0, 1, 3); o -= d * (o @ d); o = MS.unit(o); L = long * g.uniform(.45, 1.1); u = np.linspace(0, 1, 7)[:, None]
        out.append((P[-1] - d * .25 + o * r * g.uniform(.2, .75) + d * (L + .25) * u + o * L * g.uniform(.15, .75) * u ** 2 + g.normal(0, .04, 3) * u, r * .13))
    return out


def joint(name, strands, coll, sides=8, k=None, mat="twine", rings=()):
    """strands: (points, radius, closed at the start, closed at the end). rings: closed wires of lead (points, radius)."""
    k = k or max(len(p) for p, *_ in strands); P, R = [], []
    for p, r, a, b in strands:
        p = np.asarray(p, float); p = p.copy() if len(p) == k else _at(p, k); p, q = _closed(p, r, a, b); P.append(p); R.append(q)
    for p, r in rings: P.append(_at(np.vstack([p, p[1:2]]), k)); R.append(np.full(k, float(r)))
    T = Tubes(name, len(P), k, 1.0, sides, mat, coll, seed=len(name)); T.update(np.array(P) * MM, np.array(R) * MM)
    if rings:
        from . import mats
        T.me.materials.append(mats.get("lead")); f = (k - 1) * sides; i = np.zeros(len(P) * f, np.int32); i[-len(rings) * f:] = 1; T.me.polygons.foreach_set("material_index", i)
    return T.ob


def _pair(coll, name):
    o = bpy.data.objects.get(name)
    return o if o is not None and o.name in coll.objects else None


T = KN.TWINE
PERIOD = 1.75                                         # mm: twist of the twine


def _two(coll, name, strands, few, rings=(), sides=4):
    """_0: for the many, seen from afar (few rings per strand); _1: of real plies, for those that fill a picture.
    strands: (line, radius, clipped at its end, plies, period)"""
    if _pair(coll, name + "_0"): return coll
    joint(name + "_0", [(_at(p, few, 6), r, 0, end) for p, r, end, *_ in strands], coll, sides, few, rings=rings)
    n = int(max(_along(p)[-1] / per for p, _, _, _, per in strands) * 8.5); S = []
    for i, (p, r, end, m, per) in enumerate(strands):
        S += [(x, q, 0, end) for x, q in ply(p, r, n, m, per, i)]
        if end: S += [(x, q, 0, 1) for x, q in tuft(p, r, i + 3)]
    joint(name + "_1", S, coll, 7, n, "ply", rings=rings); return coll


def mail_joints(coll):
    """Origin: the middle of the mail."""
    q = lines(); a, b, c = (q["mail_" + x] for x in "abc")
    return _two(coll, "mail_joint", [(a, T, 1, 2, PERIOD), (b, T, 1, 2, PERIOD), (c, T, 0, 2, PERIOD)], 20)


def lead_joints(coll):
    q = lines(); w = np.linspace(0, 2 * math.pi, 40); ring = np.stack([KN.RING * np.cos(w), 0 * w, KN.RING + .1 + KN.RING * np.sin(w)], 1)
    return _two(coll, "lead_joint", [(q["lead_a"], T, 1, 2, PERIOD), (q["lead_b"], T, 1, 2, PERIOD)], 18, [(ring, KN.RING_WIRE)])


def twine_joints(coll):
    q = lines()
    return _two(coll, "twine_joint", [(q["twine_a"], T, 0, 2, PERIOD), (q["twine_b"], KN.HARNESS, 1, 2, 2.1)], 20)


STAND = 0.75                                          # mm: the bend of a hook stands on the loop of its cord, so much above the board
TAIL_Y = -(_m["hookWire"] / 2 + KN.CORD)               # mm: both strands of the tail cord hang straight down from the front of the wire, so much nearer the weaver than its middle
NECK_OUT = 4.2                                        # mm below the knot: here the three harness cords part


def neck_joints(coll):
    """tail cord (two strands from above) and the harness cords of one hook. Origin: the knot."""
    q = lines(); b = q["neck_b"]; b = b[_first(b, NECK_OUT):]
    if not _pair(coll, "neck_joint_0"):
        joint("neck_joint_0", [(_at(q["neck_a"], 26, 5), KN.CORD, 0, 0), (_at(b, 26, 5), .82, 0, 1)], coll, 5, 26, "cord")
        joint("neck_joint_1", [(p, r, 0, 0) for p, r in ply(q["neck_a"], KN.CORD, 130, 3, 3.4)] + [(p, r, 0, 1) for p, r in ply(b, .86, 130, 3, 9.0)], coll, 7, 130, "ply")
    return coll


def _first(b, z):
    return int(np.argmax(b[:, 2] > -z))


def neck_out():
    """where each of the three cords leaves the knot (metres from its origin)."""
    b = lines()["neck_b"]; return np.array([p[0] for p, _ in ply(b[_first(b, NECK_OUT):], .86, 72, 3, 9.0)]) * MM


def hook_loop(coll):
    """tail cord on the hook. Origin: the foot of the hook's shank (hook_path: the bend stands to the left of it), STAND above the board."""
    o = np.array([-BEND_WD / 2, 0, 0])
    return _pair(coll, "hook_loop") or joint("hook_loop", [(_at(lines()["loop"], 40, 5) + o, KN.CORD, 0, 0)], coll, 5, 40, "cord")


def long_loop(coll, down=330):
    """s06: loop on its slightly thicker hooks, both strands hanging `down` mm: each hook brings its own cord. Same origin as hook_loop."""
    p = lines()["loop6"]; end = lambda e: np.array([[e[0], e[1], -down]]); P = np.vstack([end(p[0]), p[p[:, 2] > -40], end(p[-1])])
    m = P[1:-1]; P = np.vstack([P[:1], _at(m, 40, 5), P[-1:]]) + (-BEND_WD / 2, 0, 0)
    return _pair(coll, "long_loop") or joint("long_loop", [(P, KN.CORD, 0, 0)], coll, 6, len(P), "cord")


def teaching_cord(coll, down, period=5.2):
    """s05: the tail cord on the thick hook, one long cord of three plies, both strands run `down` mm below the board."""
    q = lines()["loop5"]; o = np.array([-BEND_WD / 2, 0, 0]); far = lambda e: np.linspace(e * (1, 1, 0) + (0, 0, -down), e, max(2, int((down + e[2]) / .3)), endpoint=False)
    P = np.vstack([far(q[0]), q, far(q[-1])[::-1]]) + o; n = int(_along(P)[-1] / period * 12)
    return joint("teaching_cord", [(p, r, 0, 0) for p, r in ply(P, .95, n, 3, period)], coll, 10, n, "ply")


def teaching_loop(coll):
    """the same with few corners, for the hooks in the background."""
    p = lines()["loop5"]; end = lambda e: np.array([[e[0], e[1], -420.0]]); P = np.vstack([end(p[0]), _at(p[p[:, 2] > -26], 44, 4), end(p[-1])]) + (-BEND_WD / 2, 0, 0); return joint("teaching_loop", [(P, .95, 0, 0)], coll, 6, len(P), "cord")
