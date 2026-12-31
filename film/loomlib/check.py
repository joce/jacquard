"""Geometric check for collisions over the pick. Pure numpy: uv run python -m loomlib.check"""
from __future__ import annotations
import math
import numpy as np
from . import cycle, dims as D, linkage as K, chain as CH, deck as DK, machine_paths as MP

PHASES = (0, .04, .08, .12, .15, .18, .21, .25, .34, .45, .68, .75, .78, .81, .83, .86, .90, .95)
_m = cycle.LOOM["machine"]


def rect_dist(p, c, ax, ay, hx, hy):
    """signed distance of points p to a rectangle with centre c, unit axes, half sizes (negative = inside)."""
    d = np.asarray(p, float) - c
    q = np.abs(np.stack([d @ ax, d @ ay], -1)) - (hx, hy)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0)


def prism_axes(p):
    f = cycle.frame(p); a = math.radians(f["battenDeg"] + f["cylAngle"])
    c = K.from_batten((0, -D.PIVOT_UP), math.radians(f["battenDeg"]))
    return c, np.array([math.cos(a), -math.sin(a)]), np.array([math.sin(a), math.cos(a)])


def knives(h):
    lean = math.radians(_m["knife"]["leanDeg"]); d = np.array([-math.sin(lean), -math.cos(lean)]); n = np.array([math.cos(lean), -math.sin(lean)])
    for r in range(1, 9):
        e = np.array([D.row_u(r) - _m["hookWire"] / 2 - _m["knife"]["gapToHook"], _m["knife"]["topV"] - D.KNIFE_THICK * math.sin(lean) + h])
        yield r, e + d * D.KNIFE_DEEP / 2 - n * D.KNIFE_THICK / 2, n, d


def run(verbose=True):
    bad = []; low = {}

    def need(name, value, limit, where):
        if name not in low or value < low[name][0]:
            low[name] = (value, where)
        if value < limit:
            bad.append((name, round(float(value), 2), where))
    path = MP.hook_path()
    seg = np.concatenate([np.linspace(a, b, max(2, int(np.hypot(*(b - a)) / 1.0))) for a, b in zip(path[:-1], path[1:])])
    for p in PHASES:
        h = cycle.griffe(p); f = cycle.frame(p); c, ax, ay = prism_axes(p)
        for r in range(1, 9):
            for hole in (False, True):
                for nxt in (False, True):
                    s = cycle.hook_state(p, r, hole, nxt); now = hole if cycle.rising(p) else nxt
                    # 1. needle point against prism and card (31 mm to the outer face of the card)
                    tip = np.array([_m["needlePointU"] + s["needle"], D.row_v(r)])
                    if now:                             # free only inside its own bore: sideways play in the 5.2 mm bore / 4.5 mm hole
                        q = tip - c; inside = 31 - max(abs(q @ ax), abs(q @ ay))
                        if inside > 0:
                            face = max((ax, ay, -ax, -ay), key=lambda v: v[0]); up = np.array([-face[1], face[0]])
                            off = abs(q @ up - (D.row_v(r) - D.CYL_V))
                            need("needle in its hole: play, mm", _m["cylinder"]["bore"] / 2 - _m["needleWire"] / 2 - off, 0, (p, r))
                    else:
                        need("blank against needle point, mm", float(rect_dist(tip, c, ax, ay, 31, 31)), -.35, (p, r))
                    # 2. hook wire against all knives
                    t = math.radians(s["tilt"]); w = np.stack([seg[:, 0] * math.cos(t) + seg[:, 1] * math.sin(t), -seg[:, 0] * math.sin(t) + seg[:, 1] * math.cos(t)], 1)
                    w = w + (D.row_u(r), s["lift"])
                    for k, kc, kn, kd in knives(h):
                        dist = rect_dist(w, kc, kn, kd, D.KNIFE_THICK / 2, D.KNIFE_DEEP / 2).min() - _m["hookWire"] / 2
                        kind = "hook on its knife, mm" if k == r else "hook against another knife, mm"
                        need(kind, dist, -.6 if k == r else -.05, (p, r, "hole" if hole else "blank", "next hole" if nxt else "next blank", k))
        # 3. card chain against the prism, the needle board and the harness
        for N in (8, 13, 24, 37, 40, 46, 96, 136, 480):
            for n in (5, 6, 11):
                J, _ = CH.chain(N, n, p); nx = np.roll(J, -1, 0)
                if np.isnan(J).any():
                    bad.append(("chain: undefined joint", N, (p, n))); continue
                P = (J[:, None] + (nx - J)[:, None] * np.linspace(0, 1, 9)[None, :, None]).reshape(-1, 2)
                uv = np.stack([(P[:, 0] - D.OX) / D.MM, (P[:, 1] - D.OZ) / D.MM], 1)
                need("card chain against the wood, mm", float(rect_dist(uv, c, ax, ay, D.HALF_WOOD, D.HALF_WOOD).min()), .2, (p, N, n))
                g = uv[(uv[:, 1] > D.CYL_V - 35) & (uv[:, 1] < D.CYL_V + 35)]
                need("card chain against the needle board, mm", float(-g[:, 0].max()), 1.5, (p, N, n))
                z = P[:, 1]; cord = -.0875 - .005 - np.interp(z, [D.COMBER_Z, D.OZ - D.NECK], [D.CLOTH_W / 2 - .0925, 0]); m = z < D.OZ - .02
                if m.any():
                    need("card chain against the harness, mm", float((cord[m] - P[m, 0]).min() * 1000), 4, (p, N, n))
                e = np.linalg.norm(nx - J, axis=1) * 1000
                need("card pitch error (minus), mm", -abs(e - 62).max(), -6.5, (p, N, n))
                if N >= CH.LONG:                                          # the two bars of the cradle; at the high one the inner face touches
                    for name, G, R in (("front", CH.G1, CH.BAR_R), ("high", CH.layout(N)["high"], CH.BAR_R + D.CARD_T * D.MM)):
                        d_ = nx - J; t_ = np.clip(((G - J) * d_).sum(1) / (d_ * d_).sum(1), 0, 1); need(f"card chain against the {name} bar, mm", float(np.linalg.norm(J + t_[:, None] * d_ - G, axis=1).min() - R) * 1000, -.3, (p, N, n))
        # 4. shuttle against the shed
        if 0 < f["shuttle"] < 1:
            a = D.sley_angle(f["reed"] * D.MM); y0, z0 = D.SLEY_PIVOT[1:]
            L, wd, ht = [q * D.MM for q in cycle.LOOM["loom"]["shuttle"]]
            ct, st = math.cos(D.RACE_TILT), math.sin(D.RACE_TILT)
            for e in (-wd / 2, wd / 2):
                for up, side in ((.0014, -1), (.0014 + ht, 1)):
                    yy, zz = D.SHUTTLE_LY + e * ct - up * st, -(D.SLEY_R + D.RACE_DROP) + e * st + up * ct
                    y, z = y0 + yy * math.cos(a) - zz * math.sin(a), z0 + yy * math.sin(a) + zz * math.cos(a)
                    for row in (0, 7):
                        my = D.MAIL_Y + (row - 3.5) * D.MAIL_ROW
                        th = D.CLOTH_Z + (D.mail_rest(my) - D.CLOTH_Z + (.090 if side > 0 else 0)) * y / my
                        need("shuttle under the lifted threads, mm" if side > 0 else "shuttle above the lower threads, mm", (th - z) * side * 1000, 0, (p, row + 1))
        # 5. treadle
        ta = D.treadle_angle(f["treadle"])
        zf = D.TREADLE_PIVOT[2] + (-D.TREADLE_L) * math.sin(ta)
        need("foot bar above the floor, mm", (zf - .017 + .004) * 1000, 5, p)
        ym = D.MAIL_Y - D.TREADLE_PIVOT[1]
        need("treadle under the lingoes, mm", (D.LINGO_TOP - D.LINGO_L - (D.TREADLE_PIVOT[2] + ym * math.sin(ta) + .02)) * 1000, 30, p)
    if verbose:
        for k, (v, w) in low.items():
            print(f"{k:45s} smallest {float(v):8.2f}   at {w}")
        print("COLLISIONS" if bad else "no collisions", len(bad))
        for b in bad[:20]:
            print("  ", b)
    return bad


def mistakes():
    """MECHANISM.md section 9, item by item. "measured" = computed here, "by design" = true by construction or seen in
    the renders of lookdev/phases, not tested by this script. -> number of failures"""
    H, C, P = cycle.hook_state, cycle, np.linspace(0, 1, 401); rows = range(1, 9); path = MP.hook_path(); fails = 0

    def item(n, text, ok, seen=""):
        nonlocal fails
        fails += ok is False or (ok is not None and not ok)
        print(f"  {n:>2}  {'by design' if ok is None else 'measured ' if ok else 'FAIL     '} {text}{': ' + seen if seen else ''}")
    lift = lambda p, r, a, b: H(p, r, a, b)["lift"]
    item(1, "a hole lifts, a blank does not", all(abs(lift(.45, r, 1, b) - 90) < 1e-9 and lift(.45, r, 0, b) == 0 for r in rows for b in (0, 1)), "hook lift at full shed 90 and 0 mm")
    item(2, "needles only slide along themselves; the lift comes from the griffe", all(lift(p, r, 1, 1) <= max(0, C.griffe(p) - C.IDLE) + 1e-9 for p in P for r in rows))
    item(3, "square prism with four bored faces", None, "59.6 mm wood + 1.2 mm card = 62; 4 x 400 bores in machine.prism")
    turn = [(C.cylinder_travel(C.griffe(p)), C.cylinder_angle(p), p) for p in P]
    item(4, "it turns only on the way out, between 15 and 77 mm", all((a in (0.0, 90.0)) or (p < .34 and 15 <= s <= 77.01) for s, a, p in turn))
    item(5, "it swings away and back", max(t[0] for t in turn) == C.TRAVEL, f"{C.TRAVEL} mm")
    deep = -_m["needlePointU"] + D.CYL_U + D.HALF_WOOD
    item(6, "the bores take the needle points", deep < _m["cylinder"]["boreDepth"], f"a free needle stands {deep:.1f} mm deep in a {_m['cylinder']['boreDepth']} mm bore")
    item(7, "a hook left alone stands upright over its knife", all(H(0, r, 1, 1)["head"] == 0 for r in rows))
    item(8, "hooks tilt about the foot", None, f"head {H(0, 1, 0, 0)['head']:.1f} to {H(0, 8, 0, 0)['head']:.1f} mm, foot 0 mm")
    k = list(knives(0))[0]
    item(9, "crooks open towards the cards; knives lean with the upper edge back", path[0][0] < 0 and k[3][0] < 0 and k[3][1] < 0, f"lean {_m['knife']['leanDeg']} degrees")
    U, V = D.row_u(np.arange(1, 9)), D.row_v(np.arange(1, 9)); gap = D.HOOK_SIDE - (_m["hookWire"] + _m["needleWire"]) / 2
    item(10, "each needle holds one hook; the eyes fall in a diagonal, top needle nearest the cards", (np.diff(U) > 0).all() and (np.diff(V) < 0).all() and gap > 0, f"the other hooks pass {gap:.2f} mm beside it")
    item(11, "hooks left behind stand on the board, lifted ones leave it", all(lift(p, r, 0, b) == 0 for p in P for r in rows for b in (0, 1)))
    item(12, "the card is pressed before the foot goes down", C.cylinder_travel(0) == 0 and H(0, 4, 0, 1)["needle"] == C.NEEDLE_TRAVEL and C.treadle(0) == 0)
    d = DK.random_deck(16); e = d.end_hook()
    item(13, "one hook pulls one thread in every repeat", (np.bincount(e) == 3).all(), "3 cords per hook, 1200 threads")
    item(14, "a column of 8 holes is 8 neighbouring threads", list(e[:9]) == list(range(9)) and (d.row(3)[:8] == d.holes[3, 0]).all())
    item(15, "weights pull the warp down, springs act on needles only", None, f"lingoes hang {1000 * (D.MAIL_REST - D.LINGO_TOP):.0f} mm under the mails, no spring in the harness")
    item(16, "one treadle, no drawboy", None)
    item(17, "the weaver throws the shuttle and beats", None, "shuttle, reed and treadle are separate motions of one pick")
    item(18, "the cards control the warp, the shuttle brings the weft colour", None)
    item(19, "both sides of the cloth exist", None, "the lower side shows the opposite thread at every crossing")
    item(20, "the shuttle flies only through an open shed with the reed back", all(C.griffe(p) == C.STROKE and C.reed(p) == 230 for p in P if 0 < C.shuttle(p) < 1))
    item(21, "cords bend at the comber board", None, f"8 rows, {D.MAIL_ROW * 1000:.0f} mm apart, 230 mm above the mails")
    item(22, "no wrong history", None, "nothing written on the model")
    item(23, "no iron, double-lift or two-cylinder machine", None, "walnut frame, one griffe, one prism")
    return fails


if __name__ == "__main__":
    a = run(); print("MECHANISM.md section 9"); b = mistakes()
    raise SystemExit(1 if a or b else 0)
