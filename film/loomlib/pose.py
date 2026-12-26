"""pose(loom, phase, pick, deck=None, ...): puts every part where it is at one moment.

phase 0..1 within the pick, pick = number of the pick (any integer). Card `pick` is pressed at phase 0, card pick+1 at
phase 1. Everything follows from loomlib/cycle.py; calling it twice with the same arguments gives the same picture."""
from __future__ import annotations
import math
import numpy as np
from . import cycle, dims as D, linkage as K, chain as CH, cloth as CL
from .machine import W, PEG_W, LACE_Y, LACE_Z, GAP_MID
from .loom import ROPE_LOCAL_Y
from .threads import quat_y

MM = D.MM


def hook_arrays(L, phase, pick, deck):
    """lift, head tilt (degrees), needle push (mm) and the hole of the working card, per built hook."""
    now, nxt = deck.full(pick)[L.hook_n], deck.full(pick + 1)[L.hook_n]
    tab = np.array([[[[(s := cycle.hook_state(phase, r, bool(a), bool(b)))["lift"], s["tilt"], s["needle"]] for b in (0, 1)] for a in (0, 1)] for r in range(1, 9)])
    t = tab[L.hook_r - 1, now.astype(int), nxt.astype(int)]
    return t[:, 0], t[:, 1], t[:, 2], now


def pose(L, phase, pick=0, deck=None, *, show=None, show_columns=None, glow_hooks=None, glow_ends=None, treadle=True):
    """show: None = natural colours; "state" = lifted hooks, cords and threads glow gold, pushed needles and hooks madder.
    show_columns: limits "state" to these columns of the machine, e.g. [1].
    glow_hooks / glow_ends: arrays (or dicts index -> 0..1) that light single hooks (built order) or warp ends."""
    deck = deck or L.deck
    pick = int(pick) + int(math.floor(phase)) if phase != 1 else int(pick)
    phase = phase % 1.0 if phase != 1 else 1.0
    f = cycle.frame(phase); L.frame = f
    ob, cl = L.ob, L.cloud
    h = f["griffe"] * MM
    lift, tilt, push, now = hook_arrays(L, phase, pick, deck)
    L.lift, L.tilt, L.push, L.holes = lift, tilt, push, now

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
        ob["Sley"].rotation_euler.x = D.sley_angle(f["reed"] * MM)
        s = f["shuttle"]; d = 1 if pick % 2 == 0 else -1
        L.shuttle_x = d * (2 * s - 1) * D.SHUTTLE_PARK
        ob["Shuttle"].location.x = L.shuttle_x
        ob["Treadle"].rotation_euler.x = D.treadle_angle(f["treadle"])
        adv = (pick + f["takeup"]) * L.pitch
        ob["ClothBeam"].rotation_euler.x = ob["Ratchet"].rotation_euler.x = (adv / D.CLOTH_BEAM[2]) % (2 * math.pi)
        ob["WarpBeam"].rotation_euler.x = (adv / D.WARP_BEAM[2]) % (2 * math.pi)

    # -- hooks and needles
    gold = (lift > .5) * 1.0 if show == "state" else np.zeros(len(lift))
    red = np.clip(push / cycle.NEEDLE_TRAVEL, 0, 1) if show == "state" else np.zeros(len(lift))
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
    el = lift[L.end_hook] * MM; eg = gold[L.end_hook]
    if glow_ends is not None:
        eg = np.maximum(eg, _values(glow_ends, len(el)))
    zm = D.mail_rest(L.end_y) + el; ne = len(el)
    L.end_lift = el
    if "Harness" in cl:
        j = L.neck_hook; foot = _w(L.hook_u[j] - 5, lift[j], L.hook_w[j] - D.HOOK_SIDE)
        tl = np.radians(tilt[j]) * 0
        P = np.stack([foot + [-.0016, 0, .0045], foot + [0, 0, .0005], foot + [0, 0, -.019], foot + [0, 0, -.09], foot + [0, 0, -.150]], 1)
        P[:, 2, 2] = np.minimum(P[:, 2, 2], D.OZ - .012)
        cl["NeckCords"].update(P); cl["NeckCords"].values(glow=gold[j])
        k = _w(L.hook_u[L.end_hook] - 5, 0 * el, L.hook_w[L.end_hook] - D.HOOK_SIDE); k[:, 2] = D.OZ - .148 + el
        s = min(1.6, L.thick)
        top = zm + D.MAIL_H / 2 * s - .0025
        c = lambda z: np.stack([L.end_x, L.end_y, np.broadcast_to(z, ne)], 1)
        cl["Harness"].update(np.stack([k, c(D.COMBER_Z + .005), c(D.COMBER_Z - .005), c(top)], 1)); cl["Harness"].values(glow=eg)
        lt = D.LINGO_TOP + el
        cl["Leashes"].update(np.stack([c(zm - D.MAIL_H / 2 * s + .0025), c(lt - .001)], 1)); cl["Leashes"].values(glow=eg)
        cl["Mails"].set(c(zm), glow=eg); cl["Lingoes"].set(c(lt), glow=0 * eg)
    if "Warp" in cl:
        cl["Warp"].update(warp_path(L, zm, phase, pick, deck)); cl["Warp"].values(glow=eg)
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
            cl["CardWires"].update(np.stack([np.stack([q[:, 0], np.full(len(q), y), q[:, 1]], 1) for y in (D.OY - .243, D.OY + .243)], 1))
    elif "SectionCards" in cl:
        CL.pose_section_cards(L, phase, pick, deck)
    return L


def dim_except(L, ends=(), amount=.92):
    """lets every thread, mail, weight, cord, hook and needle sink into the dark except those of the given warp ends
    (positions in L.end_x). amount 0 takes the dimming away; animate it from 0 upwards. Stays until called again."""
    ne = len(L.end_x); e = np.full(ne, float(amount)); e[list(ends)] = 0.0
    h = np.full(len(L.hook_n), float(amount)); h[L.end_hook[list(ends)]] = 0.0
    for k in ("Mails", "Lingoes"):
        if k in L.cloud: L.cloud[k].set(dim=e)
    for k in ("Harness", "Leashes", "Warp"):
        if k in L.cloud: L.cloud[k].values(dim=e)
    for k in ("Hooks", "Needles", "Springs"):
        if k in L.cloud: L.cloud[k].set(dim=h)
    if "NeckCords" in L.cloud:
        L.cloud["NeckCords"].values(dim=h[L.neck_hook])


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
    up = CL.fell_side(L, phase, pick, deck)             # which side of the last weft the thread leaves the cloth
    zf = D.CLOTH_Z + up * CL.WARP_AMP * L.pitch; yf = CL.fell_offset(L, phase, pick)
    e = .004
    pts = [(by + .05, bz + br * .87), (by, bz + br + r), (y2 + .02, z2 + odd * (r2 + r) * .75), (y2, z2 + odd * (r2 + r)),
           (y1, z1 - odd * (r1 + r)), (y1 - .02, z1 - odd * (r1 + r) * .75), (y, zm), None, (0 * y + yf, zf)]
    for i, q in enumerate(pts):
        if q is not None:
            P[:, i, 1], P[:, i, 2] = q
    P[:, 7] = P[:, 8] + (P[:, 6] - P[:, 8]) * .02
    # keep the bend at the mail rounder than a point: nothing to do at this size
    return P


def _strap_and_rope(L, a, h, tr):
    y, z, r, R = D.SHAFT_Y, D.SHAFT_Z, D.DRUM_R + .0015, D.PULLEY_R + .001
    # strap: fixed to the drum, leaves it at the back, hooks into the eye of the griffe
    t = np.linspace(-1.9 - 0.0, 0.0, 22) * -1            # angles from the +Y direction, going up and over the front
    start = max(.25, 2.2 + 0 * a)
    th = np.linspace(start, 0, 22)
    p = [(0.0, y + r * math.cos(q), z + r * math.sin(q)) for q in th]
    eye = D.OZ + .4365 + h
    p += [(0.0, y + r, z - (z - eye) * k) for k in (.33, .66, .97, 1.0)]
    L.cloud["Strap"].update(np.array(p)[None])
    # rope: fixed to the rim, leaves it at the front, goes straight to the eye of the treadle
    ta = D.treadle_angle(tr); c, s = math.cos(ta), math.sin(ta)
    ly, lz = ROPE_LOCAL_Y() - D.TREADLE_PIVOT[1], .032
    end = np.array([D.TREADLE_PIVOT[1] + ly * c - lz * s, D.TREADLE_PIVOT[2] + ly * s + lz * c])
    ctr = np.array([y, z]); v = end - ctr; dist = math.hypot(*v); base = math.atan2(v[1], v[0])
    tan = base - math.acos(R / dist)                    # tangent point on the weaver's side
    q = np.linspace(tan - 2.6, tan, 30)
    pts = [(D.PULLEY_X, y + R * math.cos(k), z + R * math.sin(k)) for k in q]
    p1 = np.array(pts[-1][1:])
    pts += [(D.PULLEY_X, *(p1 + (end - p1) * k)) for k in np.linspace(.02, 1, 10)]
    L.cloud["Rope"].update(np.array(pts)[None])


def _lacing(L, c, d):
    """six endless cords: two at each of three places, crossing between every two cards."""
    N = len(c); W2 = D.CARD_W / 2 * MM; lac = LACE_Z * MM
    nrm = np.stack([d[:, 1], -d[:, 0]], 1)
    P = np.empty((6, N, 4, 3))
    for k, yy in enumerate((LACE_Y[0], GAP_MID, LACE_Y[2])):
        for m in (0, 1):
            side = np.where((np.arange(N) + m) % 2 == 0, 1.0, -1.0)
            for q, (s, off, lat) in enumerate(((-W2 - .0004, .2, .15), (-lac, 1, 1), (lac, 1, 1), (W2 + .0004, .2, .15))):
                o = np.where(side > 0, .0007, -D.CARD_T * MM - .0007) * off + (1 - off) * -.0006
                xz = c + d * s + nrm * o[:, None]
                P[k * 2 + m, :, q, 0] = xz[:, 0]; P[k * 2 + m, :, q, 2] = xz[:, 1]
                P[k * 2 + m, :, q, 1] = D.OY + yy * MM + side * .0018 * lat
    L.cloud["Lacing"].update(P.reshape(6, N * 4, 3))
