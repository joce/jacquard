"""The Jacquard machine: frame, griffe, prism and batten, needle board, spring box. Millimetres in (u, v, w) -> metres."""
from __future__ import annotations
import math
import numpy as np
from mathutils import Vector, geometry
from . import cycle, dims as D, linkage as K
from .machine_paths import hook_path
from .mesh import Geo, X, Y, Z, arc, frame, unit, along

MM = D.MM
_m = cycle.LOOM["machine"]
BEND_WD = _m["lowerBendWidth"]


def W(u, v, w):
    return np.array([D.OX + u * MM, D.OY + w * MM, D.OZ + v * MM])


def rng(g, u, v, w, mat="walnut", bevel=1.5, length=None):
    a, b = W(u[0], v[0], w[0]), W(u[1], v[1], w[1])
    return g.box(b - a, frame((a + b) / 2), bevel * MM, mat, length)


def bolt(g, p, axis, r=.008, mat="iron", square=False):
    """bolt head with a washer, sitting on a surface at p, pointing along axis."""
    M = along(np.asarray(p) - unit(axis) * 1e-4, np.asarray(p) + unit(axis) * 1e-4)
    g.lathe([(0, 0), (r * 1.7, 0), (r * 1.7, .0012), (r * 1.55, .002), (0, .002)][1:], M, 20, mat)
    if square:
        g.box((r * 1.6, r * 1.6, .007), M @ frame((0, 0, .0055)), .0012, mat, 2)
    else:
        g.lathe([(r, .002), (r, .005), (r * .8, .0072), (r * .35, .0085), (0, .0088)], M, 16, mat, 60)


def cylinder_columns(columns):
    return D.col_w(np.arange(1, 51))[np.asarray(columns) - 1] if columns is not None else D.col_w(np.arange(1, 51))


CATCH_W = -226.0                                     # the catch turns in a slot through the front post, on a pin


def catch_post(g, v, inset=0.0, sawn=False):
    """the front post nearest the cards with the slot of the catch in it. v: its height; inset: thinner by this on every side (mm)."""
    u0, u1, w0, w1 = 8 + inset, 52 - inset, -257 + inset, -212 - inset; m = (u0 + u1) / 2, (w0 + w1) / 2, (v[0] + v[1]) / 2
    q = lambda a, b, c, d: np.array([(a, c), (b, c), (b, d), (a, d)]) * MM
    t = Geo(15); t.plate(q(w0 - m[1], w1 - m[1], v[0] - m[2], v[1] - m[2]), (u1 - u0) * MM, None, .0015 if not sawn else .0005, "walnut", [q(CATCH_W - 5.5 - inset - m[1], CATCH_W + 5.5 + inset - m[1], 322 - inset - m[2], 376 + inset - m[2])])
    a, n, _, wear = t.arrays(); fs = [f for f, _ in t.faces]
    g.add(a, n, fs, "walnut", frame(W(*np.array(m)[[0, 2, 1]]), Y, Z, X), np.column_stack([a[:, 2], a[:, 0], a[:, 1]]), wear)      # grain along the post
    if sawn:
        for z, s in ((v[0], -1), (v[1], 1)):
            p = [W(a, z + s * .05, b) for a, b in ((u0 + 1, w0 + 1), (u1 - 1, w0 + 1), (u1 - 1, w1 - 1), (u0 + 1, w1 - 1))]
            g.add(p, np.tile(Z * s, (4, 1)), [np.array([[0, 1, 2, 3] if s > 0 else [3, 2, 1, 0]])], "cut")
    return g


def cheek(g, s, col_top=700, posts=True):
    """one side frame of the machine; s = -1 front (weaver), +1 back."""
    w = sorted((s * 212, s * 257))
    if s < 0: catch_post(g, (-60, 640))
    else: rng(g, (8, 52), (-60, 640), w, length=2)
    rng(g, (298, 345), (-60, 640), w, length=2)
    rng(g, (-78, 362), (-79, -19), w, bevel=2.5, length=0)
    rng(g, (-78, 362), (640, 700), w, bevel=2.5, length=0)
    for u in (30, 321.5):                            # pegs through the tenons
        for v in (-49, 670):
            for du in (-9, 9):
                p = W(u + du, v + du * .6, s * 257)
                g.rod(p - Y * s * .01, p + Y * s * .002, .0042, "wood_light", 10)
    # iron spindle that guides the griffe
    g.rod(W(137.5, -20, s * 226), W(137.5, 641, s * 226), .006, "iron", 16)


def machine_frame(back=True, front=True):
    out = {}
    if front:
        g = Geo(11); cheek(g, -1); out["MachineFrameFront"] = g
    g = Geo(12)
    if back:
        cheek(g, 1)
    # rails across: the lower two carry the rest board by its long edges and leave its holes free; the upper two close the frame
    for u in ((0, 36), (238, 282)):
        rng(g, u, (-79, -19), (-212, 212), length=1)
    for u in ((8, 52), (298, 345)):
        rng(g, u, (648, 700), (-212, 212), length=1)
        rng(g, u, (700, 712), (-85, -35), "iron", 1)
    # bearings of the top shaft
    sv = (D.SHAFT_Z - D.OZ) / MM; sw = (D.SHAFT_Y - D.OY) / MM
    for u in (30, 321.5):
        poly = [(-34, 712 - sv), (34, 712 - sv), (30, 722 - sv), (17, 6), *arc(0, 4, 17, 0, 180, 12)[1:-1].tolist(), (-17, 6), (-30, 722 - sv)]
        g.plate(np.array(poly) * MM, .020, frame(W(u, sv, sw), Y, Z, X), .0012, "iron")
        for dw in (-26, 26):
            bolt(g, W(u, 716, sw + dw), Z, .004)
    # brackets and pointed screws that carry the batten
    for s in (-1, 1):
        if s < 0 and not front:
            continue
        a = [(-78, 0), (20, 0), (20, 60), (-78, 60)]
        g2 = out["MachineFrameFront"] if s < 0 else g
        pv = D.CYL_V + D.PIVOT_UP
        poly = np.array([(-20, 640), (46, 640), (46, 700), (-20, 700), (D.CYL_U - 13, 700), *(arc(D.CYL_U, pv, 13, 130, 250, 8)), (D.CYL_U + 4, 660)])
        poly = np.array([(46, 646), (46, 698), (D.CYL_U, 700), *arc(D.CYL_U, pv, 14, 100, 270, 9), (D.CYL_U + 14, 664)])
        g2.plate(poly * MM, .007, _side(s * 302), .001, "iron")
        for u in (0, 1):                             # spacer arms back to the rail
            rng(g2, (24 + u * 14, 32 + u * 14), (664, 682), sorted((s * 257, s * 299)), "iron", 1, 1)
        g2.rod(W(D.CYL_U, pv, s * 316), W(D.CYL_U, pv, s * 290), .005, "iron", 14, r1=.0015)
        g2.rod(W(D.CYL_U, pv, s * 309), W(D.CYL_U, pv, s * 306), .009, "iron", 6)
    out["MachineFrame"] = g
    return out


def _side(w):
    """frame for plates drawn in machine (u, v), standing in the plane of constant w."""
    return frame((D.OX, D.OY + w * MM, D.OZ), X, Z, -Y)


def brancard(front=True, joined=True):
    """stand that carries the machine on the estases. joined: the short braces run into post and beam (the browser model keeps them cut short)."""
    e = .030 if joined else 0.0
    g = Geo(13); top = D.OZ - .079
    gf = Geo(14)
    for y, gg in ((.0925, gf if front else g), (.6075, g)):
        gg.beam((-.68, y, 2.055), (.68, y, 2.055), .07, .11, bevel=.004)
        for x in (-.165, .205):
            gg.beam((x, y, 2.11), (x, y, top - .06), .07, .07, up=Y, bevel=.0035)
            for dz in (2.085, 2.03):
                gg.rod((x, y - .037 , dz), (x, y + .037, dz), .005, "wood_light", 10)
        gg.beam((-.215, y, top - .03), (.26, y, top - .03), .07, .06)
        gg.beam((.205 + .03, y, 2.32), (.52, y, 2.11), .045, .045, bevel=.003)
        gg.beam((-.165 - .03 + e, y, 2.19 + e), (-.27 - e, y, 2.115 - e), .04, .04, bevel=.003)
    for x in (-.165, .205):
        g.beam((x, .1275, top - .03), (x, .5725, top - .03), .06, .055)
        g.beam((x, .1275, 2.40), (x, .5725, 2.40), .05, .05)      # high up, where the harness is still narrow
    return g, gf


BODY = 26.0                                          # mm of plain wood behind the last column in section pieces


HOLE_OFF = 0.0                                      # mm: the holes under the hooks stand so much nearer the weaver than the hooks, under their taut cords (the film: joints.TAIL_Y)
SEG, CHAMFER = 12, 1.0                              # corners of the bored holes and their countersinks; the browser gets 6 and 0


def boards(cols, full=True, rows=None, cut=False, spare=()):
    """rest board, needle board, spring box, needle rack. cols: w (mm) of the columns present; cut: sawn open at the first one.
    spare: w of further columns bored in the rest board only (hooks of the selvage)."""
    out = {}
    cols = np.asarray(cols, float); rows = np.arange(1, 9) if rows is None else np.asarray(rows)
    w0, w1 = (-210, 210) if full else (cols[0], cols[-1] + 3.425 + BODY)
    if cut: w0 = cols[0]
    U, V = D.row_u(rows), D.row_v(rows); vm = D.CYL_V
    hv = (V[::-1] - vm) * MM; h = .035
    bore = lambda lo, hi, r: [(lo, hi, q - r, q + r) for q in hv]
    p = _m["columnPitch"] / 2
    plain = lambda g, F, a, b, y0=-h, y1=h: g.add([(a, y0, 0), (b, y0, 0), (b, y1, 0), (a, y1, 0)], np.tile(Z, (4, 1)), [np.arange(4)[None]], "walnut", F)

    def face(g, F, sgn, r, depth, floor, chamfer=0.0, seg=None):
        seg = seg or SEG; chamfer *= CHAMFER
        """bored face with normal F.z. F.x runs along sgn * w."""
        x = cols * MM
        if not cut:
            c = x if sgn > 0 else -x[::-1]
            lo, hi = (w0 * MM, w1 * MM) if sgn > 0 else (-w1 * MM, -w0 * MM)
            return g.bored(c, hv, (lo, hi, -h, h), r, seg, depth, F, "walnut", "dark", floor, chamfer=chamfer)
        if sgn > 0:
            g.half_bored(hv, -h, h, p * MM, r, depth, F @ frame((x[0], 0, 0)), 24, bottom=floor)
        else:                                         # same cell seen from the other side: mirror x
            M = F @ frame((-x[0], 0, 0)) @ np.diag([-1.0, 1, 1, 1])
            g.half_bored(hv, -h, h, p * MM, r, depth, M, 24, bottom=floor)
        a, b = x[0] + p * MM, w1 * MM
        lo, hi = (a, b) if sgn > 0 else (-b, -a)
        if len(x) > 1:
            c = x[1:] if sgn > 0 else -x[1:][::-1]
            g.bored(c, hv, (lo, hi, -h, h), r, seg, depth, F, "walnut", "dark", floor, chamfer=chamfer)
        else:
            plain(g, F, lo, hi)

    # rest board: top at v = 0, holes under the hook feet
    g = Geo(21); hs = D.HOOK_SIDE + HOLE_OFF
    if cut:
        b0, b1 = cols[0] - hs, (200 if full else w1)
        F = frame(W(0, 0, 0), Y, -X, Z)               # x = w, y = -u, z = up
        hu = -(U[::-1] - 5) * MM; x = (cols - hs) * MM; y0, y1 = -252.5 * MM, -22.5 * MM
        for z, n, dep in ((0, 1, .019), (-19, -1, .001)):
            G = F if n > 0 else frame(W(0, -19, 0), Y, -X, Z) @ np.diag([1.0, 1, -1, 1])
            g.half_bored(hu, y0, y1, p * MM, .0021, dep, G @ frame((x[0], 0, 0)), 24, bottom=False)
            r0 = (x[0] + p * MM, b1 * MM, y0, y1)
            if len(x) > 1: g.bored(x[1:], hu, r0, .0021, SEG, dep, G, "walnut", "dark", False)
            else: g.add([(r0[0], y0, 0), (r0[1], y0, 0), (r0[1], y1, 0), (r0[0], y1, 0)], np.tile(Z, (4, 1)), [np.arange(4)[None]], "walnut", G)
        g.cut_face((22.5 * MM, 252.5 * MM, -.019, 0), [((q - 5) * MM - .0021, (q - 5) * MM + .0021, -1, 1) for q in U], frame(W(0, 0, b0), X, Z, -Y))
        _skirt(g, (22.5, 252.5), (-19, 0), (b0, b1), skip=((1, -1),))
    else:
        b0, b1 = (-200, 200) if full else (w0 - 2.2, w1 - 2.2)
        hu, hw = (U - 5) * MM, (np.r_[cols, np.asarray(spare, float)] - hs) * MM
        g.bored(hu, hw, (22.5 * MM, 252.5 * MM, b0 * MM, b1 * MM), .0021, SEG, .019, frame(W(0, 0, 0)), "walnut", "dark", False, chamfer=.0012 * CHAMFER)
        g.bored(hu, -hw[::-1], (22.5 * MM, 252.5 * MM, -b1 * MM, -b0 * MM), .0021, SEG, .002, frame(W(0, -19, 0), X, -Y, -Z), "walnut", "dark", False)
        _skirt(g, (22.5, 252.5), (-19, 0), (b0, b1))
    out["RestBoard"] = g
    # needle board: front face at u = 0 looking to -X
    g = Geo(22)
    face(g, frame(W(0, vm, 0), -Y, Z, -X), -1, .0014, .012, False, .0006)
    face(g, frame(W(12, vm, 0), Y, Z, X), 1, .0014, .002, False, 0, min(8, SEG))
    if cut:
        g.cut_face((0, .012, -h, h), bore(-1, 1, .0014), frame(W(0, vm, w0), X, Z, -Y))
    _skirt(g, (0, 12), (vm - 35, vm + 35), (w0, w1), skip=((1, -1),) if cut else ())
    if full:                                         # sockets that take the pegs of the prism
        for w in ((1,) if cut else (-1, 1)):
            g.lathe([(.0, .0002), (.0062, .0002), (.0062, .0008), (.0085, .0008), (.0085, 0)][::-1], frame(W(0, vm, w * PEG_W), Y * -1, Z, -X), 24, "brass")
    out["NeedleBoard"] = g
    # spring box: bored nearly through; open towards the hooks
    g = Geo(23)
    face(g, frame(W(295, vm, 0), -Y, Z, -X), -1, .0029, .0485, True, .0003)
    if cut:
        g.cut_face((.295, .345, -h, h), bore(0, .3435, .0029), frame(W(0, vm, w0), X, Z, -Y))
    _skirt(g, (295, 345), (vm - 35, vm + 35), (w0, w1), back=True, skip=((1, -1),) if cut else ())
    out["SpringBox"] = g
    # rack: wires that carry the loops, and one thin pin through every row of loops: it stops the needles
    g = Geo(24)
    e0, e1 = (-184, 184) if full else (w0, w1)
    for v in np.r_[V + 3.4, V[-1] - 3.4]:
        g.rod(W(263, v, e0), W(263, v, e1), .0006, "wire", 6)
    for v in V:                                       # between the two wires of the loop, 1.5 mm above and below
        g.rod(W(286, v, e0), W(286, v, e1), .0005, "brass", 6)
    if full:                                          # uprights that hold wires and pins
        for s in ((1,) if cut else (-1, 1)):
            for u in (263, 286):
                rng(g, (u - 4, u + 4), (V[-1] - 13, V[0] + 13), sorted((s * 181, s * 188)), "walnut", .8, 2)
    for v in (V[-1] - 14, V[0] + 14):
        rng(g, (258, 295), (v - 3, v + 3), (w0, w1), "walnut", .8, 1)
    out["NeedleRack"] = g
    return out


def _skirt(g, u, v, w, back=False, mat="walnut", skip=()):
    """the narrow sides of a bored board (its large faces are made by Geo.bored)."""
    a, b = W(u[0], v[0], w[0]), W(u[1], v[1], w[1])
    c, h = (a + b) / 2, (b - a) / 2
    thin = int(np.argmin(h))
    faces = [(i, s) for i in range(3) for s in (-1, 1) if i != thin or (back and s > 0)]
    if thin != 0 and back:
        faces = [(i, s) for i in range(3) for s in (-1, 1) if not (i == 0 and s < 0)]
    elif thin != 0 and thin != 2:
        faces = [(i, s) for i in range(3) for s in (-1, 1) if i != 0]
    for i, s in faces:
        if (i, s) in skip:
            continue
        j, k = (i + 1) % 3, (i + 2) % 3
        p = []
        for sj, sk in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            q = c.copy(); q[i] += s * h[i]; q[j] += sj * h[j]; q[k] += sk * h[k]; p.append(q)
        n = np.zeros(3); n[i] = s
        o = [0, 1, 2, 3] if s > 0 else [3, 2, 1, 0]
        gr = np.array(p); gr = np.roll(gr, 1, 1) if w[1] - w[0] > 60 else gr
        g.add(np.array(p), np.tile(n, (4, 1)), [np.array([o])], mat, None, gr, .2)


PEG_W = 196.0                                        # |w| of the pegs, outside the columns


STRAP_V, STRAP_W = 490.0, 1.2                       # the bar round which the strap is folded, griffe down


def _strap_hook(g):
    """iron hook that holds the ring of the griffe by its upper wire; its eye carries the buckle in which the strap ends."""
    c = 436.0; r = 6.05; low = STRAP_V - 14           # c: middle of the ring's upper wire (3.5 thick) ; the hook is 2.5 thick
    p = [(-8.6, c + 9.5), (-6.9, c + 4.5)] + [tuple(q) for q in arc(0, c, r, 180, 360, 13)] + [(6.3, c + 5), (5.6, c + 12), (3.6, c + 18), (1.9, c + 24)]
    e = arc(STRAP_W, low, 4.8, -86, 225, 20)
    g.tube([W(137.5, v, w) for w, v in p + [(STRAP_W + .4, low - 8.5)] + [tuple(q) for q in e]], np.r_[.0013, .0022, np.full(len(p) + len(e) - 1, .0025)] * 1.0, 10, "iron", up=X)
    q = np.vstack([arc(22, STRAP_V - 3, 3, 0, 90, 5), arc(-22, STRAP_V - 3, 3, 90, 180, 5), arc(-22, low + 3, 3, 180, 270, 5), arc(22, low + 3, 3, 270, 360, 5)])
    g.tube([W(137.5 + u, v, STRAP_W) for u, v in q], .0022, 10, "iron", True)
    out = (D.SHAFT_Y + D.DRUM_R + .0015 - D.OY) / MM     # two seams of waxed thread hold the end of the strap, folded round the buckle, to the strap itself (pose._strap_and_rope)
    for v in (33.0, 45.0):
        for u in np.arange(-15.6, 16, 5.2):
            for w, s in ((out + 1.35, 1), (out - 4.35, -1)): g.tube([W(137.5 + u + a, STRAP_V + v, w + s * b) for a, b in ((-1.9, -.5), (-1.3, .25), (0, .45), (1.3, .25), (1.9, -.5))], .00050, 6, "twine")


def griffe(cols, full=True, rows=None, hook=False):
    g, gf = Geo(31), Geo(37)                          # gf: the end nearest the weaver, a separate object
    U = D.row_u(np.arange(1, 9) if rows is None else np.asarray(rows)); lean = math.radians(_m["knife"]["leanDeg"])
    deep, thick, top = D.KNIFE_DEEP, D.KNIFE_THICK, _m["knife"]["topV"]
    w0, w1 = (-190, 190) if full else (cols[0] - 9, cols[-1] + 5)
    d = np.array([-math.sin(lean), -math.cos(lean)]); n = np.array([math.cos(lean), -math.sin(lean)])
    for u in U:                                      # the back corner of the top edge stands gapToHook in front of the wire
        e = np.array([u - _m["hookWire"] / 2 - _m["knife"]["gapToHook"], top - thick * math.sin(lean)])
        c = e + d * deep / 2 - n * thick / 2
        M = frame(W(c[0], c[1], (w0 + w1) / 2), np.array([n[0], 0, n[1]]), np.array([-d[0], 0, -d[1]]), -Y)
        g.box((thick * MM, deep * MM, (w1 - w0) * MM), M, .0004, "knife", 2)
    if full:
        for s, g in ((-1, gf), (1, g)):
            rng(g, (24, 246), (306, 372), sorted((s * 188, s * 208)), bevel=2, length=0)
            rng(g, (100, 175), (300, 306), sorted((s * 189, s * 207)), "iron", 1)
            for v in (318, 392):                      # lugs on the spindle
                g.lathe([(.0065, -.009), (.013, -.009), (.013, .009), (.0065, .009), (.0065, -.009)], frame(W(137.5, v, s * 226)), 20, "iron")
                rng(g, (131, 144), (v - 7, v + 7), sorted((s * 207, s * 215)), "iron", 1)
            rng(g, (128, 147), (372, 400), sorted((s * 194, s * 204)), "iron", 1)
            # arm to the swan-neck roller
            a, r = (40, 385), (D.ROLLER_U, D.ROLLER_V)
            pts = np.array([(60, 372), (60, 384), (24, 400), (-30, 436), (-85, 438), (-93, 430), (-85, 422), (-34, 421), (8, 388), (20, 372)])
            g.plate(pts * MM, .008, _side(s * 201), .001, "iron")
            g.rod(W(D.ROLLER_U, D.ROLLER_V, s * 197), W(D.ROLLER_U, D.ROLLER_V, s * 252.5), .004, "iron", 14)
            g.lathe([(.0042, -.007), (.0072, -.007), (.0078, -.006), (.0078, .006), (.0072, .007), (.0042, .007)], along(W(D.ROLLER_U, D.ROLLER_V, s * 241), W(D.ROLLER_U, D.ROLLER_V, s * 255)), 24, "brass")
            for u in (72, 230):                           # clear of the posts, which they pass
                bolt(g, W(u, 340, s * 208), Y * s, .0045)
        for u in ((27, 47), (223, 243)):              # g is the main part again
            rng(g, u, (374, 402), (-206, 206), bevel=2, length=1)
        rng(g, (117, 158), (374, 412), (-206, 206), bevel=2, length=1)
        # eye that takes the hook of the strap
        g.tube([W(137.5 + 12 * math.cos(a), 424 + 12 * math.sin(a), 0) for a in np.linspace(0, 2 * math.pi, 25)[:-1]], .0035, 8, "iron", True)
        g.box((.05, .05, .003), frame(W(137.5, 413, 0)), .0006, "iron")
        if hook: _strap_hook(g)
    return g, gf


def antitwist(cols, full=True, rows=None):
    g = Geo(32); w0, w1 = (-183, 183) if full else (cols[0] - 9, cols[-1] + 5)
    for u in D.row_u(np.arange(1, 9) if rows is None else np.asarray(rows)) - 5:
        rng(g, (u - 3, u + 3), (5, 15), (w0, w1), "wood_light", .8, 1)
    if full:
        for s in (-1, 1):
            rng(g, (36, 229), (3, 17), sorted((s * 181, s * 193)), "wood_light", 1, 0)
    return g


def prism(cols, full=True, rows=None, cut=False):
    """the 'cylinder': square, bored on four faces, with pegs and lanterns."""
    g, gf = Geo(33), Geo(38); c = W(D.CYL_U, D.CYL_V, 0); h = D.HALF_WOOD * MM
    cols = np.asarray(cols, float); w0, w1 = (-215, 215) if full else (cols[0], cols[-1] + 3.425 + BODY)
    if cut: w0 = cols[0]
    V = (D.row_v(np.sort(np.arange(1, 9) if rows is None else np.asarray(rows))[::-1]) - D.CYL_V) * MM
    rb, db = _m["cylinder"]["bore"] / 2 * MM, _m["cylinder"]["boreDepth"] * MM
    b = .0012
    for k in range(4):
        a = -k * math.pi / 2                          # face 0 looks to +X
        nx = np.array([math.cos(a), 0, -math.sin(a)]); up = np.array([math.sin(a), 0, math.cos(a)])
        F = frame(c + nx * h, Y, up, nx)
        x = cols * MM; p = _m["columnPitch"] / 2 * MM; vv = V if k in (0, 3) else -V[::-1]
        if cut:
            g.half_bored(vv, -h + b, h - b, p, rb, db, F @ frame((x[0], 0, 0)))
            r0 = (x[0] + p, w1 * MM, -h + b, h - b)
            if len(x) > 1: g.bored(x[1:], vv, r0, rb, SEG, db, F, "walnut", "dark", True, chamfer=.0004 * CHAMFER)
            else: g.add([(r0[0], r0[2], 0), (r0[1], r0[2], 0), (r0[1], r0[3], 0), (r0[0], r0[3], 0)], np.tile(Z, (4, 1)), [np.arange(4)[None]], "walnut", F)
        else:
            g.bored(x, vv, (w0 * MM, w1 * MM, -h + b, h - b), rb, SEG, db, F, "walnut", "dark", True, chamfer=.0004 * CHAMFER)
        n2 = unit(nx + up); q0, q1 = c + nx * h + up * (h - b), c + nx * (h - b) + up * h
        v = [q0 + Y * w0 * MM, q0 + Y * w1 * MM, q1 + Y * w1 * MM, q1 + Y * w0 * MM]
        g.add(v, [nx, nx, up, up], [np.array([[0, 1, 2, 3]])], "walnut", wear=1)
        if full:
            for s in ((1,) if cut else (-1, 1)):
                r = _m["cylinder"]["pegBase"] / 2 * MM - .0002; L = _m["cylinder"]["pegHigh"] * MM
                g.lathe([(r, -.001), (r, .002), (r * .8, L * .6), (r * .55, L * .9), (r * .3, L), (0, L * 1.01)], F @ frame((s * PEG_W * MM, 0, 0)), 16, "brass", 60)
    if cut:                                           # the saw cut: a square with a slot for every bore on all four sides
        slot = [q for v in V for q in ((h - db, 1, v - rb, v + rb), (-1, -h + db, v - rb, v + rb), (v - rb, v + rb, h - db, 1), (v - rb, v + rb, -1, -h + db))]
        g.cut_face((-h, h, -h, h), slot, frame(c + Y * w0 * MM, X, Z, -Y))
    for s in ((1,) if cut else (-1, 1)):              # ends
        if not full:
            v = [c + np.array([x * h, (w0 if s < 0 else w1) * MM, z * h]) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            g.add(v, np.tile(Y * s, (4, 1)), [np.array([[0, 1, 2, 3] if s < 0 else [3, 2, 1, 0]])], "walnut")
            continue
        ex = np.array([(x * h, z * h) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        g.add([c + np.array([x, s * .2148, z]) for x, z in ex], np.tile(Y * s, (4, 1)), [np.array([[0, 1, 2, 3] if s < 0 else [3, 2, 1, 0]])], "walnut",
              grain=[(x, z, 0) for x, z in ex])
        main, g = g, (gf if s < 0 else g)
        g.box((.0596, .003, .0596), frame(W(D.CYL_U, D.CYL_V, s * 215)), .0008, "walnut", 0)
        if s > 0:                                     # catch and hammer work at the weaver's end only: here a plain plate, which keeps the cards in line, and the axle
            g.box((.070, .005, .070), frame(W(D.CYL_U, D.CYL_V, 219)), .0015, "iron", 0)
            for a in range(4): bolt(g, W(D.CYL_U + 21 * (-1) ** a, D.CYL_V + 21 * (-1) ** (a // 2), 221.5), Y, .0032)
            g.lathe([(.007, .0145), (.012, .0145), (.0135, .013), (.0135, 0), (.007, 0)][::-1], along(W(D.CYL_U, D.CYL_V, 221), W(D.CYL_U, D.CYL_V, 221.2)), 24, "iron")
            g.rod(W(D.CYL_U, D.CYL_V, 214), W(D.CYL_U, D.CYL_V, 300), .007, "iron", 18); g = main; continue
        for w, t in ((219, 5), (246.5, 5)):           # lantern: two square cheeks and four corner bars
            g.box((.070, t * MM, .070), frame(W(D.CYL_U, D.CYL_V, s * w)), .0015, "iron", 0)
        for k in range(4):
            a = math.radians(45 + 90 * k)
            p = W(D.CYL_U + K.BAR * math.sqrt(2) * math.cos(a), D.CYL_V + K.BAR * math.sqrt(2) * math.sin(a), 0)
            g.rod(p + Y * s * .219, p + Y * s * .2465, K.BAR_R * MM, "steel", 14)
        g.rod(W(D.CYL_U, D.CYL_V, s * 214), W(D.CYL_U, D.CYL_V, s * 300), .007, "iron", 18)
        g = main
    return g, gf


def batten():
    """frame that hangs from two pointed screws and carries the prism; with the swan-necks."""
    g, gf = Geo(34), Geo(39); u = D.CYL_U; pv = D.CYL_V + D.PIVOT_UP
    outer, slot, gr = K.swan_neck(17.0)
    for s, g in ((-1, gf), (1, g)):
        w = sorted((s * 258.5, s * 286))             # clear of the machine's side frame; the swan-neck stands on its inner side
        rng(g, (u - 17, u + 17), (D.CYL_V - 58, pv + 24), w, bevel=2.5, length=2)
        for v in (D.CYL_V, pv):                       # iron bushes
            g.lathe([(.0072, -.002), (.0125, -.002), (.0125, .0015), (.011, .0025), (.0072, .0025)], frame(W(u, v, s * 286), X, Z * -s, Y * s), 24, "brass")
            g.lathe([(.0072, -.0005), (.0125, -.0005), (.0125, .0010), (.0072, .0010)], frame(W(u, v, s * 258.5), X, Z * s, -Y * s), 24, "brass")
        # swan-neck: an S-shaped iron bar with a groove cut right through, so the roller is seen
        g.plate(outer * MM, .009, _side(s * 248), .001, "iron", [slot * MM])
        for q in (3, -4):                             # lugs on to the timber
            p = gr[q]
            rng(g, (p[0] + 12, u + 8), (p[1] - 9, p[1] + 9), sorted((s * 243.5, s * 252.5)), "iron", 1, 0)
            rng(g, (max(p[0] + 13, u - 16), u + 8), (p[1] - 9, p[1] + 9), sorted((s * 252, s * 259)), "iron", 1, 0)
            bolt(g, W(u - 5, p[1], s * 286), Y * s, .004)
            rng(g, (u - 17.5, u + 8), (p[1] - 9, p[1] + 9), sorted((s * 285.5, s * 288)), "iron", .6, 0)
    rng(g, (u - 14, u + 14), (568, 612), (-262, 262), bevel=2.5, length=1)
    rng(gf, (u - 12, u + 12), (372, 384), (-260, -222), "iron", 1)
    return g, gf


HAMMER_W = -240.0


def hammer():
    """T-shaped foot with a coil spring, pressed down on the front lantern. Origin: middle of the sole."""
    g = Geo(35); v0 = D.CYL_V + K.BAR + K.BAR_R; u = D.CYL_U
    rng(g, (u - 27, u + 27), (v0, v0 + 7), (HAMMER_W - 4, HAMMER_W + 5), "iron", 1)
    g.rod(W(u, v0 + 6, HAMMER_W), W(u, v0 + 100, HAMMER_W), .004, "iron", 12)
    g.lathe([(.004, 0), (.009, 0), (.009, .003), (.004, .003)], frame(W(u, v0 + 12, HAMMER_W)), 18, "iron")
    return g, W(u, v0, HAMMER_W)


def catch():
    """hook on the fixed frame that holds the upper outer bar of the lantern. Origin: its pivot."""
    g = Geo(36); pu, pv = K.CATCH_PIVOT
    g.plate(K.catch_outline() * MM, .008, _side(CATCH_W), .001, "iron")
    g.rod(W(pu, pv, -211), W(pu, pv, -258.5), .0045, "iron", 14)              # the pin goes through the post
    g.lathe([(0, 0), (.008, 0), (.008, .0014), (.0055, .0026), (0, .0028)], frame(W(pu, pv, -257), X, Z, -Y), 18, "iron")
    return g, W(pu, pv, 0)


def catch_stump():
    """the piece of the post that holds the pin of the catch. It hides inside the post and is seen, sawn off, when the front frame is left out."""
    return catch_post(Geo(16), (314, 384), .4, True)


STRAP_END = 2.2                                      # angle on the drum (from +Y, going up) where the strap is nailed on, griffe down


def top_shaft(strap=True):
    g = Geo(41); y, z = D.SHAFT_Y, D.SHAFT_Z
    Mx = frame((0, y, z), Y, Z, X)                    # local Z along the shaft
    g.box((.022, .022, .66), Mx @ frame((.215, 0, 0)) if False else frame((.18, y, z), Y, Z, X), .0015, "iron", 2)
    for x in (D.OX + .030, D.OX + .3215, .5):
        g.lathe([(0, -.014), (.0165, -.014), (.0165, .014), (0, .014)], frame((x, y, z), Y, Z, X), 24, "steel")
    r = D.DRUM_R
    g.lathe([(.011, -.032), (r + .008, -.032), (r + .008, -.026), (r, -.025), (r, .025), (r + .008, .026), (r + .008, .032), (.011, .032)], frame((0, y, z), Y, Z, X), 48, "walnut")
    if strap:                                         # iron strip with two nails over the end of the strap
        a = STRAP_END - .13; d = np.array([0, math.cos(a), math.sin(a)]); q = np.array([0, y, z]) + d * (r + .0036)
        g.box((.046, .011, .0016), frame(q, X, np.cross(d, X), d), .0005, "iron", 0)
        for x in (-.015, .015): g.lathe([(.0032, 0), (.0028, .0012), (.0012, .0020), (0, .0021)], frame(q + X * x + d * .0008, X, np.cross(d, X), d), 14, "iron", 60)
    R = D.PULLEY_R; P = frame((D.PULLEY_X, y, z), Y, Z, X)
    if strap:                                         # a deep round groove: the rope lies in it with its middle at ropework.WRAP
        q = R - .003; groove = [(q - .0070 * math.cos(b), .0070 * math.sin(b)) for b in np.linspace(-math.pi / 2, math.pi / 2, 15)]
        g.lathe([(R - .030, -.0145), (R - .0285, -.016), (R + .0045, -.016), (R + .006, -.0145), (R + .006, -.0115), (R + .0045, -.0100)] + groove + [(R + .0045, .0100), (R + .006, .0115), (R + .006, .0145), (R + .0045, .016), (R - .0285, .016), (R - .030, .0145), (R - .030, -.0145)], P, 72, "walnut", 25)
    else:
        g.lathe([(R - .030, -.016), (R + .004, -.016), (R + .006, -.013), (R - .004, 0), (R + .006, .013), (R + .004, .016), (R - .030, .016), (R - .030, -.016)], P, 72, "walnut", 25)
    g.lathe([(.011, -.024), (.030, -.024), (.030, .024), (.011, .024)], P, 32, "walnut")
    for k in range(6):
        a = math.pi / 3 * k; d = np.array([0, math.cos(a), math.sin(a)]); c = np.array([D.PULLEY_X, y, z])
        g.beam(c + d * .026, c + d * (R - .026), .022, .018, up=X, bevel=.003)
    return g, np.array([0.0, y, z])


def cradle():
    """two rails with their brackets, the front bar and the high bar on its own stand."""
    g = Geo(51)
    x0, x1 = D.RAIL_X0 + .02, D.RAIL_X1 - .03
    for y in D.RAIL_Y:
        s = -1 if y < .35 else 1
        g.beam((x0, y, D.rail_z(x0) - .017), (x1, y, D.rail_z(x1) - .017), .022, .030, bevel=.002)
        # carried by a timber outside the free box
        yo = y + s * .0685
        for x in (-.60, -1.10):
            g.beam((x, y + s * .008, D.rail_z(x) - .045), (x, yo + s * .02, D.rail_z(x) - .045), .035, .028, bevel=.002)
        g.beam((-.60, yo, 1.99), (-.60, yo, D.RAIL_Z - .03), .05, .05, up=Y)
        g.beam((-.62, yo, 2.10), (-1.10, yo, 2.56 + D.rail_z(-1.10) - D.RAIL_Z), .04, .045, bevel=.003)
        g.beam((-.58, yo, D.rail_z(-.58) - .085), (-1.16, yo, D.rail_z(-1.16) - .085), .045, .05, bevel=.003)
    g.rod((D.RAIL_X0, .06, D.RAIL_Z), (D.RAIL_X0, .64, D.RAIL_Z), .012, "wood_light", 20)
    h = Geo(52)
    for s, y in ((-1, .06), (1, .64)):
        h.beam((D.RAIL_X1 - .0, y, 2.53 + D.rail_z(D.RAIL_X1) - D.RAIL_Z), (D.RAIL_X1 - .0, y, 2.945), .04, .04, up=Y)
    h.rod((D.RAIL_X1, .045, 2.9), (D.RAIL_X1, .655, 2.9), .012, "wood_light", 20)
    return g, h


def coil(r, L, turns, wire, sides=6, per=12):
    from .mesh import helix
    return helix(r, L, turns, per, 2)


def proto_hook(sides=8, n=9, stand=0.0):
    p = hook_path(n, stand) * MM; g = Geo(61)
    g.tube(np.column_stack([p[:, 0], 0 * p[:, 0], p[:, 1]]), _m["hookWire"] / 2 * MM, sides, "wire", up=Y)
    return g


def needle_path(row, turn=14):
    """needle of a row: axis on w = 0, one full turn round its hook at w = -HOOK_SIDE, long flat loop at the back. (u, w, v) mm."""
    U = float(D.row_u(row)); s = D.HOOK_SIDE; r = _m["needleWire"] / 2
    a = np.linspace(0, 2 * math.pi, turn + 1)
    ring = np.stack([U + s * np.sin(a), -s + s * np.cos(a), np.linspace(-r * 1.05, r * 1.05, turn + 1)], 1)
    e = _m["needleLoopEndU"]; h = 1.5
    pts = [(_m["needlePointU"], 0, 0), (_m["needlePointU"] + 1.2, 0, 0), (U - 14, 0, 0), (U - 5, 0, -r * .9)] + ring.tolist() + [(U + 5, 0, r * .9), (U + 14, 0, 0)]
    if U + 14 < 255:
        pts.append((257, 0, 0))
    loop = [(e - 40, 0, -h * .7), (e - 36, 0, -h)] + [(e - r - h + h * math.sin(b), 0, -h * math.cos(b)) for b in np.linspace(0, math.pi, 7)] + [(e - 36, 0, h), (e - 41, 0, h * .55), (e - 44, 0, h * .55)]
    return np.array([p for p in pts if p[0] <= 258 or p in ring.tolist()] + loop, float)


def proto_needle(row, sides=8):
    p = needle_path(row) * MM; g = Geo(62 + row)
    r = np.full(len(p), _m["needleWire"] / 2 * MM); r[0] *= .55
    g.tube(p[:, [0, 1, 2]], r, sides, "wire", up=Z + .05 * Y)
    return g


def proto_spring(sides=6, per=12, turns=12):
    g = Geo(71); d = _m["spring"]
    from .mesh import helix
    p = helix((d["diameter"] / 2 - .35) * MM, d["rest"] * MM, turns, per, 0) * (-1, 1, 1)
    g.tube(p, .35 * MM, sides, "brass")
    return g


MAIL_EYE, MAIL_EYE_WIDE = .00085, .0015              # half width of the middle eye


def proto_mail(wide=False):
    """glass mail: a rounded oval 27 mm long with three eyes. Origin in the middle eye. wide: a larger eye in a thinner rim, for thick yarn."""
    g = Geo(72); n = 48; a = np.arange(n) / n * 2 * math.pi; h = D.MAIL_H / 2; R, flat = (.00027, .00040) if wide else (.00062, .00022); M = frame((0, 0, 0), X, Z, -Y)
    outer = np.stack([(.0022 if wide else .0023) * np.cos(a) * (1 - .22 * np.abs(np.sin(a)) ** 4), h * np.sin(a)], 1)
    eye = lambda z, rx, rz: np.stack([rx * np.cos(a[::2]), z + rz * np.sin(a[::2])], 1)
    caps = []
    for p, s in ((outer, 1), (eye(0, MAIL_EYE_WIDE if wide else MAIL_EYE, .0021), -1), (eye(.0098, .0007, .0011), -1), (eye(-.0098, .0007, .0011), -1)):
        t = np.roll(p, -1, 0) - np.roll(p, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; m = np.stack([t[:, 1], -t[:, 0]], 1) * s
        k = len(p); v, nn = [], []
        for q in np.linspace(-math.pi / 2, math.pi / 2, 10):      # the edge is a half round, lifted by `flat` on each side
            z = R * math.sin(q) + math.copysign(flat, q)
            v.append(np.column_stack([p - m * R * (1 - math.cos(q)), np.full(k, z)])); nn.append(np.column_stack([m * math.cos(q), np.full(k, math.sin(q))]))
        i, j = [q.ravel() for q in np.meshgrid(np.arange(9), np.arange(k), indexing="ij")]; j1 = (j + 1) % k
        f = np.stack([i * k + j, i * k + j1, (i + 1) * k + j1, (i + 1) * k + j], 1)
        g.add(np.vstack(v), np.vstack(nn), [f if s > 0 else f[:, ::-1]], "glass", M)
        caps.append(v[-1][:, :2])
    pts = np.vstack(caps); tri = np.array(geometry.tessellate_polygon([[Vector((*q, 0)) for q in c] for c in caps]))
    e1, e2 = pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]]; neg = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0; tri[neg] = tri[neg][:, ::-1]
    for s in (-1, 1):
        g.add(np.column_stack([pts, np.full(len(pts), s * (R + flat))]), np.tile([0, 0, float(s)], (len(pts), 1)), [tri if s > 0 else tri[:, ::-1]], "glass", M)
    return g


def glass_mail(wide=False, fine=0):
    """the mail of the film (proto_mail is the one of the browser model): a rounded oval 27 mm long with three eyes. Origin in the middle eye. wide: a larger eye in a thinner rim, for thick yarn.
    fine 1, 2, 3: more corners and small bubbles in the glass, every number its own (for pictures that a few mails fill)."""
    from . import knots as KN
    g = Geo(72 + 400 * fine); n, rim = (144, 10) if fine else (32, 5); b = np.arange(n // 2) / (n // 2) * 2 * math.pi; R = .00027 if wide else KN.MAIL_ROUND * MM; flat = KN.MAIL_HALF * MM - R; M = frame((0, 0, 0), X, Z, -Y)
    outer, *eyes = [q * MM for q in KN.mail_loops(n)]
    if wide: eyes[0] = np.stack([MAIL_EYE_WIDE * np.cos(b), .0021 * np.sin(b)], 1)
    caps = []
    for p, s in ((outer, 1), *((q, -1) for q in eyes)):
        t = np.roll(p, -1, 0) - np.roll(p, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]; m = np.stack([t[:, 1], -t[:, 0]], 1) * s
        k = len(p); v, nn = [], []
        for q in np.linspace(-math.pi / 2, math.pi / 2, rim):      # the edge is a half round, lifted by `flat` on each side
            z = R * math.sin(q) + math.copysign(flat, q)
            v.append(np.column_stack([p - m * R * (1 - math.cos(q)), np.full(k, z)])); nn.append(np.column_stack([m * math.cos(q), np.full(k, math.sin(q))]))
        i, j = [q.ravel() for q in np.meshgrid(np.arange(rim - 1), np.arange(k), indexing="ij")]; j1 = (j + 1) % k
        f = np.stack([i * k + j, i * k + j1, (i + 1) * k + j1, (i + 1) * k + j], 1)
        g.add(np.vstack(v), np.vstack(nn), [f if s > 0 else f[:, ::-1]], "glass", M)
        caps.append(v[-1][:, :2])
    pts = np.vstack(caps); tri = np.array(geometry.tessellate_polygon([[Vector((*q, 0)) for q in c] for c in caps]))
    e1, e2 = pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]]; neg = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0; tri[neg] = tri[neg][:, ::-1]
    for s in (-1, 1):
        g.add(np.column_stack([pts, np.full(len(pts), s * (R + flat))]), np.tile([0, 0, float(s)], (len(pts), 1)), [tri if s > 0 else tri[:, ::-1]], "glass", M)
    if fine:                                          # bubbles, drawn long with the glass: hollows, so their faces look inwards
        rng = np.random.default_rng(fine); at = []; u, v = np.meshgrid(np.arange(9), np.arange(14), indexing="ij"); th, ph = u / 8 * math.pi, v / 14 * 2 * math.pi; S = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1).reshape(-1, 3)
        i, j = [q.ravel() for q in np.meshgrid(np.arange(8), np.arange(14), indexing="ij")]; j1 = (j + 1) % 14; F = np.stack([i * 14 + j, i * 14 + j1, (i + 1) * 14 + j1, (i + 1) * 14 + j], 1); edge = np.vstack([outer, *eyes])
        while len(at) < 9:
            r = rng.uniform(.045, .13) * MM * (1 if len(at) % 3 else 1.3); c = np.array([rng.uniform(-1.6, 1.6), rng.uniform(-.35, .35), rng.uniform(-10.5, 10.5)]) * MM; q = c[[0, 2]]
            if np.linalg.norm(edge - q, axis=1).min() < r * 2 + R * .7 or any((abs(q[0] / a) ** 2 + (abs(q[1] - z) / b_) ** 2) < 1.2 for a, b_, z in ((.00085, .0021, 0), (.0007, .0011, .0098), (.0007, .0011, -.0098))) or any(np.linalg.norm(c - o) < 1.5 * MM for o in at): continue
            at.append(c); e = np.array([r, r * .9, r * rng.uniform(1.0, 2.2)]); g.add(S * e + c, -unit(S / e), [F], "glass")
    return g


def proto_lingo():
    """lead weight. Origin at its top."""
    g = Geo(73); L = D.LINGO_L; r = cycle.LOOM["loom"]["lingoDiameter"] / 2 * MM
    g.lathe([(0, -L), (r * .7, -L + .0004), (r, -L + .0015), (r, -.006), (r * .6, -.002), (r * .5, 0), (0, 0)], None, 10, "lead", 50)
    return g


CARD_ROWS = D.row_v(np.arange(1, 9)) - D.CYL_V
LACE_Y = (-203.6, 0.0, 203.6)                        # mm along the card: outside the pegs, and the middle gap
GAP_MID = (D.col_w(26) + D.col_w(27)) / 2


LACE_Z = 23.2                                        # mm from the middle line of the card to its lacing holes


_DIGIT = {  # handwritten strokes in a box 1 wide, 1.7 high
    "0": [[(.5, 1.7), (.1, 1.4), (0, .8), (.15, .2), (.5, 0), (.85, .25), (1, .9), (.85, 1.5), (.5, 1.7)]], "1": [[(.2, 1.3), (.6, 1.7), (.5, 0)]],
    "2": [[(.05, 1.3), (.3, 1.65), (.75, 1.6), (.9, 1.2), (.6, .7), (0, .05), (.95, .1)]], "3": [[(.1, 1.6), (.6, 1.7), (.85, 1.35), (.4, .95), (.9, .65), (.75, .1), (.35, 0), (0, .2)]],
    "4": [[(.65, 1.7), (0, .6), (1, .65)], [(.75, 1.0), (.65, 0)]], "5": [[(.9, 1.7), (.25, 1.65), (.15, .95), (.65, 1.0), (.9, .6), (.65, .08), (.05, .1)]],
    "6": [[(.85, 1.65), (.3, 1.2), (.05, .5), (.35, 0), (.8, .15), (.85, .6), (.5, .85), (.1, .55)]], "7": [[(.05, 1.6), (.95, 1.65), (.4, 0)], [(.3, .85), (.8, .9)]],
    "8": [[(.8, 1.4), (.45, 1.7), (.15, 1.35), (.75, .6), (.6, .05), (.2, .05), (.1, .5), (.8, 1.1), (.8, 1.4)]], "9": [[(.85, 1.3), (.45, 1.65), (.1, 1.3), (.35, .9), (.8, 1.1), (.9, 1.4), (.75, .5), (.45, 0)]]}


def _number(g, n, size=4.0):
    """the number of the card in brown ink at its first end, on the side that faces the needles."""
    rng = np.random.default_rng(n); v, f = [], []; x = -200.6
    for ch in str(n):
        for st in _DIGIT[ch]:
            q = np.array(st) * size + rng.normal(0, .12, (len(st), 2)); q[:, 0] += x + .18 * q[:, 1]; q[:, 1] += 7.2
            t = unit(np.gradient(q, axis=0)); nn = np.stack([-t[:, 1], t[:, 0]], 1); w = np.interp(np.linspace(0, 1, len(q)), [0, .3, 1], [.22, .44, .26])[:, None]
            o = len(v); v += [*(q + nn * w), *(q - nn * w)]; k = len(q); f += [(o + i + k, o + i + k + 1, o + i + 1, o + i) for i in range(k - 1)]
        x += size * 1.32
    v = np.array(v) * MM
    g.add(np.column_stack([np.full(len(v), .00005), v]), np.tile(X, (len(v), 1)), [np.array(f)], "ink")


def card(holes, seg=12, number=None):
    """a real card with real holes. holes: bool [50, 8]. Outer face on x = 0 looking to +X, row 1 up, column 1 at -Y. Origin: centre."""
    g = Geo(80); half_l, half_w = cycle.LOOM["card"]["length"] / 2 * MM, D.CARD_W / 2 * MM; t = D.CARD_T * MM
    r, rp = [cycle.LOOM["card"][k] / 2 * MM for k in ("hole", "pegHole")]; rl = cycle.LOOM["card"]["lacingHole"] / 2 * MM
    p = _m["columnPitch"] / 2 * MM; cols = D.col_w(np.arange(1, 51)) * MM; rows = CARD_ROWS[::-1] * MM
    holes = np.zeros((50, 8), bool) if holes is None else np.asarray(holes, bool)
    y0, y1 = cols[0] - p, cols[-1] + p; z0, z1 = rows[0] - p, rows[-1] + p; g1, g2 = cols[25] + p, cols[26] - p; lz, h = LACE_Z * MM, half_w
    for k, s in ((0, 1), (1, -1)):
        F = frame((-t if k else 0, 0, 0), Y * s, Z, X * s)
        def part(ys, zs, rect, rad, mask=None, n=16):
            """rect and holes in card coordinates (y, z)."""
            ys = np.asarray(ys, float); a, c = rect[:2]
            if s < 0:
                ys, a, c = -ys[::-1], -c, -a; mask = None if mask is None else mask[::-1]
            g.bored(ys, zs, (a, c, *rect[2:]), rad, n, t / 2, F, "card", "card", False, mask=mask)
        def plain(a, c, lo, hi):
            q = [(a, lo, 0), (c, lo, 0), (c, hi, 0), (a, hi, 0)] if s > 0 else [(-c, lo, 0), (-a, lo, 0), (-a, hi, 0), (-c, hi, 0)]
            g.add(q, np.tile(Z, (4, 1)), [np.arange(4)[None]], "card", F)
        for a, c, sel in ((y0, g1, slice(0, 26)), (g2, y1, slice(26, 50))):
            part(cols[sel], rows, (a, c, z0, z1), r, holes[sel][:, ::-1], seg)
            plain(a, c, -h, z0); plain(a, c, z1, h)
        m = GAP_MID * MM; e = LACE_Y[2] * MM
        part([m], [-lz], (g1, g2, -h, -.014), rl); part([m], [lz], (g1, g2, .014, h), rl); plain(g1, g2, -.014, .014)
        for a, c, q in ((-half_l, y0, -1), (y1, half_l, 1)):
            part([q * PEG_W * MM], [0.0], (a, c, -.014, .014), rp)
            part([q * e], [-lz], (a, c, -h, -.014), rl); part([q * e], [lz], (a, c, .014, h), rl)
    if number is not None:
        _number(g, number)
    for i, hl, o, ho in ((1, half_l, 2, half_w), (2, half_w, 1, half_l)):   # edges
        for s in (-1, 1):
            p = np.zeros((4, 3)); p[:, i] = s * hl; p[[0, 3], 0] = -t; p[[0, 1], o] = -ho; p[[2, 3], o] = ho
            n = np.zeros(3); n[i] = s
            nn = np.cross(p[1] - p[0], p[2] - p[0])
            g.add(p, np.tile(n, (4, 1)), [np.array([[0, 1, 2, 3] if nn @ n > 0 else [3, 2, 1, 0]])], "card", wear=1)
    return g


def card_section(holes, cols, rows=None, seg=12, full=False):
    """piece of card sawn open along the first column present, so that a hole is a gap in its edge. holes: bool [50, 8]."""
    g = Geo(81); x = np.asarray(cols, float) * MM; t = D.CARD_T * MM; hw = D.CARD_W / 2 * MM; r = cycle.LOOM["card"]["hole"] / 2 * MM
    rows = np.arange(1, 9) if rows is None else np.sort(np.asarray(rows)); ci = np.searchsorted(D.col_w(np.arange(1, 51)), np.asarray(cols) - .01)
    hh = np.asarray(holes, bool)[ci][:, rows - 1][:, ::-1]; vs = CARD_ROWS[rows - 1][::-1] * MM
    a, p, b = x[0], x[0] + _m["columnPitch"] / 2 * MM, (.208 if full else x[-1] + (3.425 + BODY) * MM)
    for F in (frame((0, 0, 0), Y, Z, X), frame((-t, 0, 0), Y, Z, X) @ np.diag([1.0, 1, -1, 1])):
        g.half_bored(vs, -hw, hw, p - a, r, t / 2, F @ frame((a, 0, 0)), 24, "card", "card", False, mask=hh[0])
        if len(x) > 1: g.bored(x[1:], vs, (p, b, -hw, hw), r, seg, t / 2, F, "card", "card", False, mask=hh[1:])
        else: g.add([(p, -hw, 0), (b, -hw, 0), (b, hw, 0), (p, hw, 0)], np.tile(Z, (4, 1)), [np.arange(4)[None]], "card", F)
    g.cut_face((-t, 0, -hw, hw), [(-1, 1, v - r, v + r) for v, o in zip(vs, hh[0]) if o], frame((0, a, 0), X, Z, -Y), "card")
    for z in (-1, 1):
        q = [(-t, a, z * hw), (0, a, z * hw), (0, b, z * hw), (-t, b, z * hw)]
        g.add(q, np.tile(Z * z, (4, 1)), [np.array([[0, 1, 2, 3] if z > 0 else [3, 2, 1, 0]])], "card", wear=1)
    q = [(-t, b, -hw), (0, b, -hw), (0, b, hw), (-t, b, hw)]
    g.add(q, np.tile(Y, (4, 1)), [np.array([[3, 2, 1, 0]])], "card", wear=1)
    return g
