"""The hand loom: frame, beams, sley with reed and race, shuttle, treadle, comber board. Metres, world axes."""
from __future__ import annotations
import math
import numpy as np
from . import cycle, dims as D
from .mesh import Geo, X, Y, Z, arc, frame, unit, along
from .machine import bolt

PX = .595                                            # |x| of posts and estases
POST_Y = (-.565, 1.925)


def loom_frame(right=True):
    g = Geo(101)
    for sx in (-1, 1):
        x = sx * PX
        for y in POST_Y:
            g.beam((x, y, 0), (x, y, 1.85), .11, .11, up=Y, bevel=.006)
            bolt(g, (x + sx * .055, y, .22), X * sx, .013, square=True)
            bolt(g, (x + sx * .055, y, 1.70), X * sx, .013, square=True)
            g.beam((x, y + (.2 if y < 0 else -.2), 1.852), (x, y + (.03 if y < 0 else -.03), 1.56), .055, .07, bevel=.004)
        g.beam((x, -.66, 1.925), (x, 2.02, 1.925), .11, .15, bevel=.007)             # estase
        g.beam((x, POST_Y[0] + .05, .22), (x, POST_Y[1] - .05, .22), .075, .11, bevel=.005)
        for y, d in ((-.50, 1), (1.62, -1))[sx < 0:]:                                # struts to the ceiling
            g.beam((x, y, 1.99), (x + sx * .10, y - d * .28, D.ROOM_Z + .02), .075, .075, bevel=.004)
        # bearings of the beams
        for (y, z, r), w in ((D.CLOTH_BEAM, .05), (D.BREAST, .04), (D.WARP_BEAM, .06)):
            yy = POST_Y[0] + .05 if y < 0 else POST_Y[1] - .05
            g.beam((x - sx * .01, yy, z - r * .0 - .035), (x - sx * .01, y + (.045 if y < 0 else -.055), z - .035), .05, w + .03, bevel=.004)
    for y in POST_Y:                                                                 # clefs
        g.beam((-PX, y, 1.70), (PX, y, 1.70), .075, .13, bevel=.006)
    g.beam((-PX, POST_Y[1], .22), (PX, POST_Y[1], .22), .075, .11, bevel=.005)
    # bearing blocks of the sley's rocking bar, on the inner sides of the estases
    for sx in (-1, 1):
        g.box((.03, .10, .06), frame((sx * .527, D.SLEY_PIVOT[1], D.SLEY_PIVOT[2] - .035)), .003)
    # stand of the pulley
    g.beam((.53, D.SHAFT_Y, 1.99), (.53, D.SHAFT_Y, D.SHAFT_Z - .03), .06, .07, up=Y, bevel=.004)
    g.box((.05, .085, .06), frame((.525, D.SHAFT_Y, D.SHAFT_Z)), .003)
    g.beam((.53, D.SHAFT_Y + .33, 2.0), (.53, D.SHAFT_Y + .02, 2.75), .045, .05, up=X, bevel=.003)
    # hinge of the treadle
    for dx in (-.05, .05):
        g.box((.03, .11, .13), frame((D.TREADLE_PIVOT[0] + dx, D.TREADLE_PIVOT[1] + .01, .065)), .004)
    g.rod((D.TREADLE_PIVOT[0] - .075, *D.TREADLE_PIVOT[1:]), (D.TREADLE_PIVOT[0] + .075, *D.TREADLE_PIVOT[1:]), .008, "iron")
    return g


def comber(ends_x, full=True, r=.0011):
    """thin board bored for the harness; hangs between two rails."""
    g = Geo(102); w = D.CLOTH_W / 2 + .04 if full else max(abs(ends_x)) + .02
    g.box((2 * w, .11, .010), frame((0, D.MAIL_Y, D.COMBER_Z)), .0012, "wood_light", 0)
    for s in (-1, 1):
        g.beam((-PX + .02 if full else -w, D.MAIL_Y + s * .062, D.COMBER_Z), (PX - .02 if full else w, D.MAIL_Y + s * .062, D.COMBER_Z), .016, .034, bevel=.002)
        if full:                                     # uprights to the lower rails of the frame
            g.beam((s * .545, D.MAIL_Y, .27), (s * .545, D.MAIL_Y, D.COMBER_Z + .02), .045, .06, up=Y, bevel=.003)
    return g


def lease_rods(w):
    g = Geo(103)
    for y, z, r in D.LEASE:
        g.rod((-w / 2 - .05, y, z), (w / 2 + .05, y, z), r, "wood_light", 20, .002)
    return g


def _beam(c, r, half, seed, flange=0.0, gud=.012, mat="walnut", polish=0.0):
    y, z, _ = c; g = Geo(seed); g.polish = polish; M = frame((0, y, z), Y, Z, X)
    p = [(0, -half), (r, -half), (r, half), (0, half)]
    if flange:
        h = D.CLOTH_W / 2 + .03
        p = [(0, -half), (r, -half), (r, -h - .02), (flange, -h - .02), (flange, -h), (r, -h), (r, h), (flange, h), (flange, h + .02), (r, h + .02), (r, half), (0, half)]
    g.lathe(p, M, 56, mat, 20)
    for s in (-1, 1):
        g.rod((s * (half - .01), y, z), (s * .60, y, z), gud, "iron", 18)
    return g


def breast():
    return _beam(D.BREAST, D.BREAST[2] - .0012, .47, 104, gud=.008, polish=.9)


def cloth_beam():
    g = _beam(D.CLOTH_BEAM, D.CLOTH_BEAM[2] - .004, .50, 105)
    y, z, r = D.CLOTH_BEAM                            # ratchet wheel turns with the beam: see ratchet()
    return g


def ratchet(teeth=36):
    """toothed wheel on the right end of the cloth beam."""
    g = Geo(106); y, z, _ = D.CLOTH_BEAM; p = []
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        p += [(.066 * math.cos(a), .066 * math.sin(a)), (.074 * math.cos(a + .02), .074 * math.sin(a + .02))]
    hole = [(.045 * math.cos(a) , .045 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)[:-1]]
    M = frame((.512, y, z), Y, Z, X)
    g.plate(p, .012, M, .0006, "iron", [hole])
    g.lathe([(.011, -.012), (.022, -.012), (.022, .012), (.011, .012)], M, 24, "iron")
    for k in range(5):
        a = 2 * math.pi * k / 5; d = np.array([0, math.cos(a), math.sin(a)]); c = np.array([.512, y, z])
        g.beam(c + d * .018, c + d * .049, .008, .010, up=X, bevel=.001, mat="iron")
    return g


def warp_beam():
    g = _beam(D.WARP_BEAM, D.WARP_BEAM[2] - .012, .50, 107, flange=.135, gud=.014)
    y, z, r = D.WARP_BEAM
    h = D.CLOTH_W / 2 + .004
    g.lathe([(r - .02, -h), (r - .004, -h), (r - .0004, -h + .004), (r - .0004, h - .004), (r - .004, h), (r - .02, h)], frame((0, y, z), Y, Z, X), 96, "warp", 20)
    return g


def sley(full=True):
    """swings from the estases; carries reed, race and shuttle boxes. Drawn hanging plumb: reed plane on the pivot plane."""
    g = Geo(110); _, y, zp = D.SLEY_PIVOT; zc = zp - D.SLEY_R        # zc: cloth line in sley coordinates
    race = zc - D.RACE_DROP
    g.box((1.00, .062, .062), frame((0, y, zp)), .005, "walnut", 0)
    for s in (-1, 1):
        g.rod((s * .49, y, zp), (s * .542, y, zp), .011, "iron", 18)
        g.beam((s * .468, y + .034, zp - .02), (s * .468, y + .034, race - .085), .05, .026, up=Y, bevel=.004)
        bolt(g, (s * .468, y + .047, race - .045), Y, .008)
        bolt(g, (s * .468, y + .047, zc + .085), Y, .008)
    # race beam: its top falls towards the reed, so that with the sley back it lies along the lower threads
    T = frame((0, y + D.SHUTTLE_LY, race)) @ np.array([[1, 0, 0, 0], [0, math.cos(D.RACE_TILT), -math.sin(D.RACE_TILT), 0], [0, math.sin(D.RACE_TILT), math.cos(D.RACE_TILT), 0], [0, 0, 0, 1]])
    g.box((1.36, .074, .070), T @ frame((0, .001, -.0365)), .004, "walnut", 0)
    g.polish = .8
    g.box((1.36, .046, .004), T @ frame((0, -.001, -.002)), .0008, "wood_light", 0)
    g.polish = 0.0
    # hand rail over the reed
    g.box((1.00, .040, .048), frame((0, y - .000, zc + .085)), .007, "walnut", 0)
    g.polish = 0.0
    # shuttle boxes at both ends
    for s in (-1, 1):
        for yy, h in ((-.0305, .026), (.0265, .030)):
            g.box((.275, .010, h), T @ frame((s * .538, yy, h / 2 - .003)), .0025, "walnut", 0)
        g.box((.012, .058, .040), T @ frame((s * .672, -.002, .012)), .003, "walnut")
    # reed: steel dents between two pitched ribs
    n = 180 if full else 90
    top, bot = zc + .058, race - .010
    for z in (top, bot + .004):
        g.box((.80, .007, .010), frame((0, y + .001, z)), .002, "wood_light", 0)
    xs = np.linspace(-.375, .375, n)
    v, f = [], []
    for i, x in enumerate(xs):
        t, d = .00022, .0032
        v += [(x + a * t, y + b * d, c) for c in (bot, top) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        o = 8 * i
        f += [(o, o + 1, o + 5, o + 4), (o + 1, o + 2, o + 6, o + 5), (o + 2, o + 3, o + 7, o + 6), (o + 3, o, o + 4, o + 7)]
    v = np.array(v); nn = np.tile(np.array([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)] * 2) / math.sqrt(2), (n, 1))
    g.add(v, nn, [np.array(f)], "steel")
    return g


def shuttle():
    """boxwood boat with iron tips and a quill of blue silk. Origin: middle of its sole."""
    g = Geo(111); L, w, h = [q * D.MM for q in cycle.LOOM["loom"]["shuttle"]]
    n, m = 40, 24
    t = np.linspace(-1, 1, n); env = np.sqrt(np.clip(1 - np.abs(t) ** 3.2, 0, 1)) ** 1.15; env[[0, -1]] = 0.02
    a = np.arange(m) / m * 2 * math.pi
    sq = lambda c, p: np.sign(c) * np.abs(c) ** p
    prof = np.stack([sq(np.cos(a), .55) * w / 2, sq(np.sin(a), .55) * h / 2], 1)
    P = np.stack([np.stack([np.full(m, t[i] * L / 2), prof[:, 0] * env[i], h / 2 + prof[:, 1] * (.35 + .65 * env[i])], 1) for i in range(n)])
    # hollow: push the top down inside an oval well
    x, yy, z = P[..., 0], P[..., 1], P[..., 2]
    k = np.arange(n - 1)[:, None] * m + np.arange(m)[None]; k1 = np.arange(n - 1)[:, None] * m + (np.arange(m)[None] + 1) % m
    f = np.stack([k, k + m, k1 + m, k1], -1).reshape(-1, 4)
    v = P.reshape(-1, 3)
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); nn = np.zeros_like(v)
    for j in range(4): np.add.at(nn, f[:, j], fn)
    if (nn * (v - [0, 0, h / 2])).sum() < 0: f, nn = f[:, ::-1], -nn
    c = v[f].mean(1); well = (np.abs(c[:, 0]) < .062) & (np.abs(c[:, 1]) < w * .33) & (c[:, 2] > h * .75)
    tip = np.abs(c[:, 0]) > L / 2 - .022
    g.add(v, unit(nn), [f[~well & ~tip]], "wood_light", grain=v[:, [1, 2, 0]]).add(v, unit(nn), [f[tip]], "steel")
    # the well: walls, floor, spindle and quill
    q = np.linspace(0, 2 * math.pi, 41)[:-1]; ox, oy = .066, w * .36
    ring = lambda s, zz: np.stack([ox * s * sq(np.cos(q), .5), oy * s * sq(np.sin(q), .5), np.full(40, zz)], 1)
    i = np.arange(40); i1 = (i + 1) % 40
    vv = np.vstack([ring(1.0, h * .985), ring(.97, h * .3)])
    g.add(vv, np.vstack([-unit(ring(1, 0) * (1 / ox, 1 / oy, 0) + 1e-9)] * 2), [np.stack([i, i1, i1 + 40, i + 40], 1)[:, ::-1]], "wood_light")
    g.add(ring(.97, h * .3), np.tile(Z, (40, 1)), [np.arange(40)[None]], "wood_light")
    g.rod((-.06, 0, h * .66), (.06, 0, h * .66), .0011, "iron", 8)
    g.lathe([(.0015, -.05), (.0052, -.046), (.0066, -.03), (.0066, .02), (.0035, .046), (.0015, .048)], frame((0, 0, h * .66), Y, Z, X), 24, "weft", 50)
    g.box((.012, .010, .003), frame((-.060, 0, h * .66)), .0008, "brass"); g.box((.012, .010, .003), frame((.060, 0, h * .66)), .0008, "brass")
    return g


def treadle():
    """one plank hinged at the back, with a wide foot bar at the front that also takes the rope. Drawn level."""
    g = Geo(112); x, y, z = D.TREADLE_PIVOT; L = D.TREADLE_L
    g.beam((x, y + .05, z), (x, y - L + .02, z), .09, .040, bevel=.004)
    g.polish = .8
    g.beam((x - .17, y - L + .035, z + .004), (D.PULLEY_X + .035, y - L + .035, z + .004), .085, .034, bevel=.006)
    g.beam((x + .02, y - L + .50, z), (D.PULLEY_X - .06, y - L + .07, z), .045, .030, bevel=.004)
    g.tube([np.array([D.PULLEY_X, ROPE_LOCAL_Y(), z + .022]) + .011 * np.array([0, math.cos(a), math.sin(a)]) for a in np.linspace(0, 2 * math.pi, 17)[:-1]], .003, 8, "iron", True)
    return g


def ROPE_LOCAL_Y():
    return D.TREADLE_PIVOT[1] - D.TREADLE_L + .035


def bench():
    g = Geo(113); g.polish = .7
    g.beam((-.36, -.93, .60), (.36, -.93, .60), .24, .035, bevel=.008); g.polish = 0.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.beam((sx * .29, -.93 + sy * .07, .585), (sx * .33, -.93 + sy * .13, 0), .042, .042, up=Y, bevel=.004)
        g.beam((sx * .315, -1.02, .22), (sx * .315, -.84, .22), .03, .04, bevel=.003)
    g.beam((-.315, -.93, .22), (.315, -.93, .22), .03, .04, bevel=.003)
    return g
