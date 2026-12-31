"""pose(loom, phase, pick, deck=None, ...): puts every part where it is at one moment.

phase 0..1 within the pick, pick = number of the pick (any integer). Card `pick` is pressed at phase 0, card pick+1 at
phase 1. Everything follows from loomlib/cycle.py; calling it twice with the same arguments gives the same picture."""
from __future__ import annotations
import math
import numpy as np
from . import cycle, dims as D, linkage as K, chain as CH, cloth as CL
from .machine import W, PEG_W, LACE_Y, LACE_Z, GAP_MID, STRAP_V, STRAP_W, STRAP_END
from .loom import ROPE_LOCAL_Y
from .threads import quat_y

MM = D.MM
WIRE_W = .2155                                      # half length of a card wire: past the cards, on to the rails, short of the lanterns
LACE_R = .00085


def hook_arrays(L, phase, pick, deck):
    """lift, head tilt (degrees), needle push (mm) the hole of the working card and of the card that faces the needles, per built hook."""
    now, nxt = deck.full(pick)[L.hook_n], deck.full(pick + 1)[L.hook_n]
    tab = np.array([[[[(s := cycle.hook_state(phase, r, bool(a), bool(b)))["lift"], s["tilt"], s["needle"]] for b in (0, 1)] for a in (0, 1)] for r in range(1, 9)])
    t = tab[L.hook_r - 1, now.astype(int), nxt.astype(int)]
    return t[:, 0], t[:, 1], t[:, 2], now, (now if cycle.rising(phase) else nxt)


class shutter:
    """with shutter(L): poses for the sub-frames of motion blur. The renderer blends vertex n of one moment with vertex n of
    the next, so nothing may be renumbered while the shutter is open: neither the wefts (when a line is beaten in) nor the
    cards, hooks and turns (when one pick ends and the next begins). The count of the frame's own moment is held instead;
    the shapes on both sides of such a step are the same, so nothing is lost."""
    def __init__(self, L): self.L = L
    def __enter__(self):
        if self.L is not None: self.L._held = getattr(self.L, "_now", None)      # a scene may have no loom
        return self
    def __exit__(self, *a):
        if self.L is not None: self.L._held = None


def pose(L, phase, pick=0, deck=None, *, show=None, show_columns=None, glow_hooks=None, glow_ends=None, treadle=True, adjust=None):
    """show: None = natural colours; "state" = lifted hooks, cords and threads glow gold, pushed needles and hooks madder.
    show_columns: limits "state" to these columns of the machine, e.g. [1].
    glow_hooks / glow_ends: arrays (or dicts index -> 0..1) that light single hooks (built order) or warp ends.
    adjust: function(lift, tilt, push, facing) -> lift, tilt, push, for teaching pictures with one hook."""
    deck = deck or L.deck
    pick = int(pick) + int(math.floor(phase)) if phase != 1 else int(pick)
    phase = phase % 1.0 if phase != 1 else 1.0
    held = getattr(L, "_held", None)
    if held is None:
        CL.HOLD = None; L._now = (pick, CL.last_pick(phase, pick))
    else:
        if pick != held[0]:
            phase, pick = (1.0 if pick > held[0] else 0.0), held[0]
        CL.HOLD = held[1]
    try:
        return _pose(L, phase, pick, deck, show, show_columns, glow_hooks, glow_ends, treadle, adjust)
    finally:
        CL.HOLD = None


def _pose(L, phase, pick, deck, show, show_columns, glow_hooks, glow_ends, treadle, adjust):
    f = cycle.frame(phase); L.frame = f
    ob, cl = L.ob, L.cloud
    h = f["griffe"] * MM
    lift, tilt, push, now, facing = hook_arrays(L, phase, pick, deck)
    if adjust: lift, tilt, push = adjust(lift, tilt, push, facing)
    L.lift, L.tilt, L.push, L.holes, L.facing = lift, tilt, push, now, facing

    # -- the big parts
    if "Griffe" in ob:
        ob["Griffe"].location.z = D.OZ + .339 + h
        ob["AntiTwistGrid"].location.z = D.OZ + .005 + (lift.max() if len(lift) else 0) * MM
        ob["CardBatten"].rotation_euler.y = math.radians(f["battenDeg"])
        ob["Cylinder"].rotation_euler.y = math.radians((90 * pick + f["cylAngle"]) % 360)
        if "Hammer" in ob:
            ob["Hammer"].location.z = L.hammer_z + f["hammer"] * MM
            ob["Catch"].rotation_euler.y = K.catch_angle(phase)
    if "TopShaft" in ob:
        a = math.radians(f["topShaftDeg"]); ob["TopShaft"].rotation_euler.x = a
        _strap_and_rope(L, a, h, f["treadle"])
    if "Sley" in ob:
        ob["Sley"].rotation_euler.x = D.sley_angle(f["reed"] * MM, CL.WEFT_R * L.pitch)
        s = f["shuttle"]; d = 1 if pick % 2 == 0 else -1
        L.shuttle_x = d * (2 * s - 1) * D.SHUTTLE_PARK
        ob["Shuttle"].location.x = L.shuttle_x
        ob["Treadle"].rotation_euler.x = D.treadle_angle(f["treadle"])
        adv = (pick + f["takeup"]) * L.pitch
        ob["ClothBeam"].rotation_euler.x = ob["Ratchet"].rotation_euler.x = (adv / D.CLOTH_BEAM[2]) % (2 * math.pi)
        ob["WarpBeam"].rotation_euler.x = (adv / D.WARP_BEAM[2]) % (2 * math.pi)

    # -- hooks and needles
    # gold grows and fades with the lift: a hook that lands must not lose its colour from one picture to the next
    q = np.clip((np.asarray(lift, float) - .3) / 24, 0, 1); gold = q * q * (3 - 2 * q) if show == "state" else np.zeros(len(lift))
    red = np.clip(push / cycle.NEEDLE_TRAVEL, 0, 1) * ~facing if show == "state" else np.zeros(len(lift))
    if show_columns is not None:
        sel = np.isin(L.hook_c, show_columns); gold = gold * sel; red = red * sel
    if glow_hooks is not None:
        gold = np.maximum(gold, _values(glow_hooks, len(lift)))
    if "Hooks" in cl:
        cl["Hooks"].set(_w(L.hook_u, lift, L.hook_w - D.HOOK_SIDE), rot=quat_y(np.radians(tilt)), glow=gold, push=red)
    if "Needles" in cl:
        cl["Needles"].set(_w(push, L.hook_v, L.hook_w), glow=0 * gold, push=red)
        sp = cycle._M["spring"]
        cl["Springs"].set(_w(np.full(len(push), 343.0), L.hook_v, L.hook_w), size=np.stack([(sp["rest"] - push) / sp["rest"], 1 + 0 * push, 1 + 0 * push], 1), push=red)

    # -- harness and warp
    el = cord_lift(L, lift); eg = gold[L.end_hook]
    if glow_ends is not None:
        eg = np.maximum(eg, _values(glow_ends, len(el)))
    zm = D.mail_rest(L.end_y) + el; ne = len(el)
    L.end_lift = el
    if "Harness" in cl:
        zm = _harness(L, zm, el, lift, eg, gold)
    if "Warp" in cl:
        P = warp_path(L, zm, phase, pick, deck)
        if getattr(L, "bare", None) is not None: P[L.bare] = NOWHERE
        CL.draw_warp(L, L, P, phase, pick, f, deck) if L.gives else cl["Warp"].update(P); cl["Warp"].values(glow=eg)
    if getattr(L, "edge", None) is not None: L.edge.slide = getattr(L, "slide", 0.0); _pose_edge(L, L.edge, phase, pick, deck, show)
    if "cloth" in L.parts:
        CL.pose(L, phase, pick, deck, f, eg if ne else None)

    # -- cards
    if "Cards" in cl:
        N = L.n_cards
        J, _ = CH.chain(N, pick % N, phase)
        c, d = CH.cards(J)
        pos = np.stack([c[:, 0], np.full(N, D.OY), c[:, 1]], 1)
        cl["Cards"].set(pos, rot=quat_y(np.arctan2(d[:, 0], d[:, 1])))
        _lacing(L, c, d)
        if "CardWires" in cl:
            q = J[L.wire_joints]
            cl["CardWires"].update(np.stack([np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1) for y in (D.OY - WIRE_W, D.OY + WIRE_W)], 1))
    elif "SectionCards" in cl:
        CL.pose_section_cards(L, phase, pick, deck)
    return L


def _pose_edge(L, S, phase, pick, deck, show):
    """the selvage: its hooks rise by turns, plain weave, with the same timing as all the others."""
    now, nxt = CL.plain(S.hook_r - 1, pick), CL.plain(S.hook_r - 1, pick + 1)
    st = [cycle.hook_state(phase, int(r), bool(a), bool(b)) for r, a, b in zip(S.hook_r, now, nxt)]; lift, tilt = np.array([s["lift"] for s in st]), np.array([s["tilt"] for s in st])
    q = np.clip((lift - .3) / 24, 0, 1); gold = q * q * (3 - 2 * q) if show == "state" else np.zeros(len(lift)); S.lift, S.tilt, S.frame = lift, tilt, None
    if "Hooks" in S.cloud: S.cloud["Hooks"].set(_w(S.hook_u, lift, S.hook_w - D.HOOK_SIDE), rot=quat_y(np.radians(tilt)), glow=gold)
    el = S.end_lift = cord_lift(S, lift); eg = gold[S.end_hook]; zm = _harness(S, D.mail_rest(S.end_y) + el, el, lift, eg, gold); P = warp_path(S, zm, phase, pick, deck)
    if getattr(S, "bare", None) is not None: P[S.bare] = NOWHERE
    CL.draw_warp(L, S, P, phase, pick, L.frame, deck) if L.gives else S.cloud["Warp"].update(P); S.cloud["Warp"].values(glow=eg)


def edge_follows(L):
    """the selvage is seen or hidden with the parts it belongs to. Called before a picture is drawn, after the scene has hidden things."""
    S = getattr(L, "edge", None)
    for n, c in S.cloud.items() if S is not None else ():
        if n in L.cloud: c.ob.hide_render = L.cloud[n].ob.hide_render
    if "EdgeTurns" in L.cloud: L.cloud["EdgeTurns"].ob.hide_render = L.ob["Cloth"].hide_render


# what hangs on one warp end, and how many of each: for glow, dim and shown per end
NOWHERE = np.array([[0, 1.0, -1.0 - i * .001] for i in range(9)])      # under the floor: a thread that is not shown
KN_OFF = .36                                        # knots.BOARD_OFF
END_PARTS = dict(Mails=1, MailJoints=1, Lingoes=1, LeadJoints=1, TwineJoints=1, Harness=1, Sleepers=2, Leashes=2, Warp=1)
HOOK_PARTS = dict(NeckCords=2, NeckJoints=1, HookLoops=1)


def _give(L, parts, names, kw):
    for n in names or parts:
        if n in L.cloud:
            q = {a: np.repeat(np.asarray(v), parts[n]) for a, v in kw.items()}; o = L.cloud[n]; o.values(**q) if hasattr(o, "values") else o.set(**q)


def by_end(L, names=None, **kw):
    """glow=, dim=: one value per warp end, for all that hangs on it (or only the parts named). The selvage is dimmed like the
    threads that are dimmed most: it is never the one that is told about."""
    _give(L, END_PARTS, names, kw); S = getattr(L, "edge", None)
    if S is not None and "dim" in kw: _give(S, END_PARTS, names, {"dim": np.full(len(S.end_x), float(np.max(kw["dim"])))})


def by_neck(L, **kw):
    """glow=, dim=: one value per hook, for its tail cord with loop and knot."""
    _give(L, HOOK_PARTS, None, {a: np.asarray(v)[L.neck_hook] for a, v in kw.items()}); S = getattr(L, "edge", None)
    if S is not None and "dim" in kw:
        q = np.full(len(S.hook_r), float(np.max(kw["dim"]))); _give(S, HOOK_PARTS, None, {"dim": q})
        if "Hooks" in S.cloud: S.cloud["Hooks"].set(dim=q)


def cord_lift(L, lift):
    """metres each warp end rises when the hooks stand at `lift` (mm). The cord keeps its length, so where it slants to the edge
    of the cloth it draws a little less than its hook rises [Bell]."""
    if "NeckJoints" not in L.cloud: return lift[L.end_hook] * MM
    from . import joints as JO
    h = L.end_hook; k = _w(L.hook_u[h] - JO.BEND_WD / 2, JO.STAND, L.hook_w[h] - D.HOOK_SIDE) + [0, JO.TAIL_Y * MM, -D.NECK] + L.neck_out[L.neck_no]
    k -= np.stack([L.end_x, L.end_y, np.full(len(h), D.COMBER_Z + .005)], 1); r = np.linalg.norm(k, axis=1); k[:, 2] += lift[h] * MM
    return np.linalg.norm(k, axis=1) - r


def _harness(L, zt, el, lift, eg, gold):
    """places everything between hook and weight. All of it keeps its length: loop, tail cord and knot rise with their hook, and
    twine, mail and weight with their cord. zt: heights the threads would have in the middle of their eyes. -> their real heights."""
    from . import joints as JO
    cl = L.cloud; j = L.neck_hook; q = JO.lines(); mm = MM; s = L.mail_s; ne = len(el); x, y = L.end_x, L.end_y; TOP, LEAD = q["mail_a"][0, 2], q["lead_a"][0, 2]
    c = lambda z, dx=0.0, dy=0.0: np.stack(np.broadcast_arrays(x + dx, y + dy, z), 1)
    # hook to knot
    foot = _w(L.hook_u[j], lift[j] + JO.STAND, L.hook_w[j] - D.HOOK_SIDE); bend = foot - [JO.BEND_WD / 2 * mm, 0, 0]; knot = bend + [0, JO.TAIL_Y * mm, -D.NECK]      # straight under its two strands
    cl["HookLoops"].set(foot); cl["NeckJoints"].set(knot)
    bare = getattr(L, "bare", None)                   # ends of which nothing is shown under the comber board (a scene may leave out some)
    ends = [np.stack([bend + q["loop"][e] * mm, knot + q["neck_a"][e] * mm], 1) for e in (0, -1)]
    cl["NeckCords"].update(np.stack(ends, 1).reshape(-1, 2, 3)); by_neck(L, glow=gold)
    # knot of the harness cord with the twine, on the straight line from the comber board up to the hook's knot
    k = knot[L.neck_slot] + L.neck_out[L.neck_no]; b = c(D.COMBER_Z + .005); d = k - b; d /= np.linalg.norm(d, axis=1)[:, None]; t = L.thick; p = b + d * (D.SLEEPER + el)[:, None]
    r = np.stack([1 + d[:, 2], d[:, 0] - d[:, 1], d[:, 0] + d[:, 1], 1 + d[:, 2]], 1); r /= np.linalg.norm(r, axis=1)[:, None]      # turns z into d and x into y: the two legs stand one behind the other, like the strands at the mail
    side = np.stack([-d[:, 0] * d[:, 1] / (1 + d[:, 2]), 1 - d[:, 1] ** 2 / (1 + d[:, 2]), -d[:, 1]], 1)
    cl["TwineJoints"].set(p, rot=r); cl["Harness"].update(np.stack([p + d * q["twine_b"][0, 2] * t * mm, k], 1))
    # mail: hangs lower than the thread while the weight pulls the eye down on it, higher when the hook pulls the eye up
    mz = zt - L.eye_play; u = np.clip((D.mail_rest(y) + el - D.CLOTH_Z + .005) / .010, 0, 1); zt = zt - 2 * L.eye_play * u * u * (3 - 2 * u)
    cy, sy = np.cos(L.mail_yaw), np.sin(L.mail_yaw); turn = np.stack([np.cos(L.mail_yaw / 2), 0 * el, 0 * el, np.sin(L.mail_yaw / 2)], 1)
    cl["Mails"].set(c(mz), rot=turn); cl["MailJoints"].set(c(mz), rot=turn)
    at = lambda v: c(mz + v[2] * s * mm, (v[0] * cy - v[1] * sy) * s * mm, (v[0] * sy + v[1] * cy) * s * mm)
    S = []
    for e, v in ((1, q["mail_a"][0]), (-1, q["mail_b"][0])):      # straight from the edge of the glass to the knot above the board; only the board bends them
        o = q["twine_a"][0 if e < 0 else -1]; S.append(np.stack([at(v), c(D.COMBER_Z - .005, 0, e * KN_OFF * t * mm), c(D.COMBER_Z + .005, 0, e * KN_OFF * t * mm), p + side * (o[0] * t * mm) + d * (o[2] * t * mm)], 1))
    ra = np.array([s, t, t, t]) * JO.T * mm; S = np.stack(S, 1).reshape(-1, 4, 3)
    if bare is not None:
        S[np.repeat(bare, 2), 0] = S[np.repeat(bare, 2), 1] - [0, 0, .0002]
        for n in ("Mails", "MailJoints", "Lingoes", "LeadJoints"): cl[n].set(shown=~bare)
    cl["Sleepers"].update(S, np.tile(ra, (2 * ne, 1)))
    lt = D.LINGO_TOP + el; cl["Lingoes"].set(c(lt)); cl["LeadJoints"].set(c(lt))
    low = [np.stack([at(q["mail_c"][-1 if v[1] < 0 else 0]), c(lt + v[2] * s * mm, v[0] * s * mm, v[1] * s * mm)], 1) for v in (q["lead_a"][0], q["lead_b"][0])]
    low = np.stack(low, 1).reshape(-1, 2, 3)
    if bare is not None: low[np.repeat(bare, 2)] = NOWHERE[:2]
    cl["Leashes"].update(low)
    by_end(L, [n for n in END_PARTS if n not in ("Warp", "Lingoes")], glow=eg); cl["Lingoes"].set(glow=0 * eg); L.mail_z, L.mail_knot = mz, p
    return zt


def dim_except(L, ends=(), amount=.92):
    """lets every thread, mail, weight, cord, hook and needle sink into the dark except those of the given warp ends
    (positions in L.end_x). amount 0 takes the dimming away; animate it from 0 upwards. Stays until called again."""
    ne = len(L.end_x); e = np.full(ne, float(amount)); e[list(ends)] = 0.0
    h = np.full(len(L.hook_n), float(amount)); h[L.end_hook[list(ends)]] = 0.0
    by_end(L, dim=e)
    for k in ("Hooks", "Needles", "Springs"):
        if k in L.cloud: L.cloud[k].set(dim=h)
    if "NeckCords" in L.cloud: by_neck(L, dim=h)


def _values(v, n):
    if isinstance(v, dict):
        a = np.zeros(n)
        for i, x in v.items():
            a[i] = x
        return a
    return np.broadcast_to(np.asarray(v, float), n)


def _w(u, v, w):
    u, v, w = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float), np.asarray(w, float))
    return np.stack([D.OX + u * MM, D.OY + w * MM, D.OZ + v * MM], 1)


def warp_path(L, zm, phase, pick, deck):
    """[ends, 9, 3]: warp beam, two lease rods, mail, fell."""
    n = len(zm); r = L.yarn_r; x, y = L.end_x, L.end_y
    odd = np.where(L.end_no % 2 == 0, 1.0, -1.0)
    (y1, z1, r1), (y2, z2, r2) = D.LEASE
    by, bz, br = D.WARP_BEAM
    P = np.empty((n, 9, 3)); P[:, :, 0] = x[:, None]
    def touch(q, cy, cz, R, s, back):
        """where a straight thread from point q comes to lie on a rod; s: +1 on top, -1 below; back: q is behind the rod."""
        dy, dz = q[0] - cy, q[1] - cz; a = np.arctan2(dz, dy) + s * (1 if back else -1) * np.arccos(R / np.hypot(dy, dz))
        return cy + R * np.cos(a), cz + R * np.sin(a)
    R1, R2 = r1 + .7 * r + .00003, r2 + .7 * r + .00003                      # .7: the threads are a little flat
    mid = (y2 + (y1 - y2) * R2 / (R1 + R2), z2 + (z1 - z2) * R2 / (R1 + R2)); top = (by, bz + br + r)
    up = CL.fell_side(L, phase, pick, deck)             # which side of the last weft the thread leaves the cloth
    zf = D.CLOTH_Z + up * CL.WARP_AMP * L.pitch; yf = CL.fell_offset(L, phase, pick)
    e = .004
    pts = [(by + .05, bz + br * .87), top, touch(top, y2, z2, R2, odd, True), touch(mid, y2, z2, R2, odd, False),      # straight from rod to rod, bent only round them
           touch(mid, y1, z1, R1, -odd, True), touch((y, zm), y1, z1, R1, -odd, False), (y, zm), None, (0 * y + yf, zf)]
    for i, q in enumerate(pts):
        if q is not None:
            P[:, i, 1], P[:, i, 2] = q
    P[:, 7] = P[:, 8] + (P[:, 6] - P[:, 8]) * .02
    # keep the bend at the mail rounder than a point: nothing to do at this size
    return P


def _strap_and_rope(L, a, h, tr):
    y, z, r, R = D.SHAFT_Y, D.SHAFT_Z, D.DRUM_R + .0015, D.PULLEY_R + .001
    # strap: nailed to the drum, which winds it up; leaves it at the back, goes down, round the bar of its buckle and is sewn back on itself
    p = [(0.0, y + r * math.cos(q), z + r * math.sin(q)) for q in np.linspace(STRAP_END + a, 0, 30)]
    b, yb, rb = D.OZ + STRAP_V * MM + h, D.OY + STRAP_W * MM, .0037         # the bar and the bend of the strap round it
    p += [(0.0, y + r, b + (z - b) * k) for k in (.8, .55)] + [(0.0, y + r, b + .052), (0.0, y + r, b + .026)]
    p += [(0.0, yb + rb * math.cos(q), b + rb * math.sin(q)) for q in np.linspace(.12, -math.pi - .12, 11)]
    p += [(0.0, y + r - .0030, b + q) for q in (.026, .034, .050)]
    L.cloud["Strap"].update(np.array(p)[None])
    if getattr(L, "rope", None) is not None: L.cloud["Rope"].update(*L.rope.at(a, D.treadle_angle(tr))); return      # the film: one laid rope with its knots (ropework.py)
    # the browser model: fixed to the rim, leaves it at the front, goes straight to the eye of the treadle
    ta = D.treadle_angle(tr); c, s = math.cos(ta), math.sin(ta)
    ly, lz = ROPE_LOCAL_Y() - D.TREADLE_PIVOT[1], .032
    end = np.array([D.TREADLE_PIVOT[1] + ly * c - lz * s, D.TREADLE_PIVOT[2] + ly * s + lz * c])
    ctr = np.array([y, z]); v = end - ctr; dist = math.hypot(*v); base = math.atan2(v[1], v[0])
    tan = base - math.acos(R / dist)                    # tangent point on the weaver's side
    q = np.linspace(tan - 2.6 + a, tan, 30)             # its end is fixed to the rim and turns with it
    pts = [(D.PULLEY_X, y + R * math.cos(k), z + R * math.sin(k)) for k in q]
    p1 = np.array(pts[-1][1:])
    pts += [(D.PULLEY_X, *(p1 + (end - p1) * k)) for k in np.linspace(.02, 1, 10)]
    L.cloud["Rope"].update(np.array(pts)[None])


def _lacing(L, c, d):
    """six endless cords, two at each of three places. Of the two, one lies on the face of a card and one on its back; both
    go through each lacing hole, side by side, to the other side of the card, and change sides again between two cards."""
    N = len(c); W2 = D.CARD_W / 2 * MM; lac = LACE_Z * MM; r = LACE_R + .00003; e = .0010
    nrm = np.stack([d[:, 1], -d[:, 0]], 1)
    P = np.empty((6, N, 6, 3))
    for k, yy in enumerate((LACE_Y[0], GAP_MID, LACE_Y[2])):
        for m in (0, 1):
            side = np.where((np.arange(N) + m) % 2 == 0, 1.0, -1.0)
            for q, (s, k_) in enumerate(((-W2 - .0005, -1), (-lac - e, -1), (-lac + e, 1), (lac - e, 1), (lac + e, -1), (W2 + .0005, -1))):
                o = np.where(side * k_ > 0, r, -D.CARD_T * MM - r)
                xz = c + d * s + nrm * o[:, None]
                P[k * 2 + m, :, q, 0] = xz[:, 0]; P[k * 2 + m, :, q, 2] = xz[:, 1]
                P[k * 2 + m, :, q, 1] = D.OY + yy * MM + (1 - 2 * m) * .00095
    L.cloud["Lacing"].update(P.reshape(6, N * 6, 3))
