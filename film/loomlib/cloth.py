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
    return pick if phase >= BEAT else pick - 1


def fell_side(L, phase, pick, deck):
    up = deck.row(last_pick(phase, pick))[deck.end_hook()[L.end_no]]
    return np.where(up, 1.0, -1.0)


def fell_offset(L, phase, pick):
    """y of the last weft: 0 when it has just been beaten in, one spacing nearer the weaver after the take-up."""
    return -L.pitch * (pick - last_pick(phase, pick) + cycle.takeup(phase) - 1)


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
    x = np.linspace(-L.cloth_w / 2, L.cloth_w / 2, m)
    v = np.stack([np.tile(x, n), np.repeat(p[:, 0], m), np.repeat(p[:, 1], m)], 1)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); o = (i * m + j).ravel()
    f = np.stack([o, o + m, o + m + 1, o + 1], 1)
    me = bpy.data.meshes.new("Cloth"); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    nz = np.array([q.normal[:] for q in me.polygons]).mean(0)
    if np.array(me.polygons[0].normal)[2] < 0:
        me.flip_normals()
    uv = me.uv_layers.new(name="weave")                 # u: warp ends, v: picks behind the fell
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
    uvv = np.stack([np.tile(np.linspace(0, 1, m), n), np.repeat(s / L.pitch, m)], 1)
    uv.data.foreach_set("uv", uvv[vi].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    ob = bpy.data.objects.new("Cloth", me); coll.objects.link(ob); L.ob["Cloth"] = ob
    L.hole_image = hole_image(L, L.deck)
    L.cloth_mat = mats.cloth(L.hole_image, L.deck, L.n_ends_total)
    nd = L.cloth_mat.node_tree.nodes
    L.cloth_pick = nd["pick"]; nd["pitch"].outputs[0].default_value = L.pitch
    me.materials.append(L.cloth_mat)
    mats.set_colour("weft", L.deck.shuttles[0]["color"])
    E = L.n_ends_total
    if yarn is None and E <= 120:
        yarn = (E, 60)
    L.yarn = None
    x = np.linspace(-L.cloth_w / 2, L.cloth_w / 2, 65)
    if yarn:
        n, picks = min(int(yarn[0]), E), int(yarn[1]); mid = yarn[2] if len(yarn) > 2 else 0.0
        e0 = int(np.clip(round((mid + L.cloth_w / 2) / L.pitch - n / 2), 0, E - n))
        L.yarn = (e0, n, picks); L.yarn_key = None
        sides = 12 if n <= 260 else 8
        L.cloud["YarnWarp"] = Tubes("YarnWarp", n, picks * 4 + 1, L.pitch * .485, sides, "warp", coll, up=(0, 0, 1), flat=FLAT, seed=21)
        L.cloud["YarnWeft"] = Tubes("YarnWeft", picks, n * 4 + 13, L.pitch * .485, sides, "weft", coll, up=(0, 0, 1), flat=FLAT, seed=22)
        L.cloud["YarnWarp"].values(rnd=np.random.default_rng(10).random(E)[e0:e0 + n])
        x = np.unique(np.r_[x, L.end_all_x[e0] + (np.arange(n * 4) / 4 - .375) * L.pitch])
        me.vertices.foreach_get("co", (co := np.empty(len(me.vertices) * 3, np.float32)))
        co = co.reshape(-1, 3); co[np.arange(len(co)) // m < 40, 2] -= .45 * L.pitch      # the drawn cloth lies just under the yarn
        me.vertices.foreach_set("co", co.ravel()); me.update()
        if n == E:                                          # nothing but yarn as far as it reaches
            L.cloth_mat.node_tree.nodes["skip"].outputs[0].default_value = picks - 1.0
    L.weft_x = x
    L.cloud["Weft"] = Tubes("Weft", 1, len(x) + 8, L.pitch * .485, 12 if E <= 400 else 8, "weft", coll, up=(0, 0, 1), flat=.8)


def panel(deck, picks, width=None, name="ClothPanel", grid=(48, 96), collection=None, first=0):
    """a free piece of woven cloth in the plane z = 0: x across, y along the picks, `first` = its first pick.

    Upper side up (+Z): holes show warp. Its lower side is the other face of the silk: colours change places and the
    picture is mirrored. Bend or turn it as you like (vertices, modifiers, object rotation). Returns the object."""
    ends = len(deck.end_hook()); w = width or min(D.CLOTH_W, ends * .006); p = w / ends; n, m = grid[1] + 1, grid[0] + 1
    x, k = np.linspace(-w / 2, w / 2, m), np.linspace(0, picks, n)
    v = np.stack([np.tile(x, n), np.repeat(k * p - picks * p / 2, m), np.zeros(n * m)], 1)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing="ij"); o = (i * m + j).ravel()
    me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], np.stack([o, o + 1, o + m + 1, o + m], 1).tolist()); me.update()
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi); uv = me.uv_layers.new(name="weave")
    uv.data.foreach_set("uv", np.stack([np.tile(np.linspace(0, 1, m), n), np.repeat(-k, m)], 1)[vi].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))

    class _L:
        pass
    _L.deck = deck
    mt = mats.cloth(hole_image(_L, deck), deck, ends, name); nd = mt.node_tree.nodes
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
    e0, n, picks = L.yarn; p = L.pitch
    ks = last - np.arange(picks + 2)                        # weft numbers from the fell towards the weaver
    H = np.stack([deck.row(k) for k in ks])[:, deck.end_hook()[e0:e0 + n]]
    S = np.where(H, 1.0, -1.0)                              # +1: warp above
    x = L.end_all_x[e0:e0 + n]
    # warp: four points per crossing, easing from one side to the other between crossings
    j = np.arange(picks * 4 + 1); i, f = j // 4, _ease((j % 4) / 4.0)
    z = S[i] * (1 - f[:, None]) + S[i + 1] * f[:, None]
    P = np.empty((n, len(j), 3)); P[:, :, 0] = x[:, None]; P[:, :, 1] = -j / 4 * p; P[:, :, 2] = D.CLOTH_Z + z.T * WARP_AMP * p
    whole = n == L.n_ends_total
    dive = lambda t: 1.1 * p * _ease(np.clip(t, 0, 1))     # the patch dips under the drawn sheet at its borders
    P[:, :, 2] -= dive((j / 4 - picks + 7) / 6)
    if not whole:
        ce = np.minimum(np.arange(n), n - 1 - np.arange(n)); P[:, :, 2] -= dive((6 - ce) / 6)[:, None]
    L.cloud["YarnWarp"].update(P)
    # weft: the same the other way, with the turn at the selvage when the patch is as wide as the cloth
    j = np.arange(n * 4 + 1) - 2; c = np.clip(j / 4, 0, n - 1); i = np.minimum(np.floor(c).astype(int), n - 1); f = _ease(c - i)
    i1 = np.minimum(i + 1, n - 1)
    z = -(S[:picks][:, i] * (1 - f) + S[:picks][:, i1] * f) * WEFT_AMP * p
    xx = x[0] + j / 4 * p
    Q = np.empty((picks, n * 4 + 13, 3)); y = -np.arange(picks) * p
    Q[:, 6:-6, 0] = xx; Q[:, 6:-6, 1] = y[:, None]; Q[:, 6:-6, 2] = D.CLOTH_Z + z
    a = np.linspace(0, math.pi, 7)[1:]
    for m, k in enumerate(ks[:picks]):
        d = 1 if k % 2 == 0 else -1                         # this weft ran towards d and turns into weft k + 1 there
        for side in (-1, 1):
            edge = Q[m, -7] if side > 0 else Q[m, 6]
            if whole and side == d and m > 0:
                q = np.stack([edge[0] + side * np.sin(a) * p * .8, edge[1] + (1 - np.cos(a)) / 2 * p, np.full(6, D.CLOTH_Z)], 1)
            else:
                q = edge + np.outer(np.linspace(.02, .1, 6), [side * p, 0, 0])
            if side > 0: Q[m, -6:] = q
            else: Q[m, :6] = q[::-1]
    Q[:, :, 2] -= dive((np.arange(picks) - picks + 7) / 6)[:, None]
    if not whole:
        ce = np.minimum(Q[0, :, 0] - x[0], x[-1] - Q[0, :, 0]) / p; Q[:, :, 2] -= dive((6 - ce) / 6)
    L.cloud["YarnWeft"].update(Q)
    if len(deck.shuttles) > 1:
        c = np.array([mats.silk(s["color"])[:3] for s in deck.shuttles])
        L.cloud["YarnWeft"].tint(c[deck.shuttle[ks[:picks] % deck.n]])


def pose(L, phase, pick, deck, f, end_glow=None):
    # pick index at distance s from the fell: pick - 1 + takeup - s / pitch
    L.cloth_pick.outputs[0].default_value = ((pick - 1 + f["takeup"]) % deck.n) + .5
    k = L.cloth_mat.node_tree.nodes["fell"]; k.outputs[0].default_value = f["takeup"] - 1 + pick - last_pick(phase, pick)
    wc = mats.silk(deck.shuttles[deck.shuttle[pick % deck.n]]["color"])
    if len(deck.shuttles) > 1:
        L.cloud["Weft"].tint(np.array([wc[:3]]))
    if L.yarn:
        last = last_pick(phase, pick)
        if L.yarn_key != (id(deck), last):
            _yarn_patch(L, deck, last); L.yarn_key = (id(deck), last)
        y = fell_offset(L, phase, pick)
        L.cloud["YarnWarp"].ob.location.y = L.cloud["YarnWeft"].ob.location.y = y
        if end_glow is not None and len(end_glow) == L.n_ends_total:
            e0, n, _ = L.yarn; g = end_glow[e0:e0 + n]
            if g.any() or getattr(L, "_glowing", True):
                fade = np.exp(-np.arange(L.cloud["YarnWarp"].k) / 24.0)     # a lit thread cools down inside the cloth
                L.cloud["YarnWarp"].values(glow=g[:, None] * fade); L._glowing = bool(g.any())
    L.cloud["Weft"].update(weft_path(L, phase, pick, f, deck)[None])


def weft_path(L, phase, pick, f, deck):
    """the weft that is not woven yet: from the last turn at the selvage to the eye of the shuttle."""
    k = L.cloud["Weft"].k; d = 1 if pick % 2 == 0 else -1; w = L.cloth_w / 2; p = L.pitch
    a = D.sley_angle(f["reed"] * D.MM); y0, z0 = D.SLEY_PIVOT[1:]
    ly, lz = D.SHUTTLE_LY, -(D.SLEY_R + D.RACE_DROP) + .014       # eye of the shuttle in sley coordinates
    ey = np.array([y0 + ly * math.cos(a) - lz * math.sin(a), z0 + ly * math.sin(a) + lz * math.cos(a)])
    sx = d * (2 * f["shuttle"] - 1) * D.SHUTTLE_PARK
    behind = -d if f["shuttle"] > 0 else d                   # the yarn leaves the end that trails
    eye = np.array([sx + behind * .06, *ey])
    line = lambda A: A + (eye - A) * np.linspace(0, 1, k)[:, None]
    yf = fell_offset(L, phase, pick)
    if phase < .38 or phase >= BEAT:                         # yarn from the last turn to the waiting shuttle
        side = -d if phase < .38 else d
        return line(np.array([side * (w + .3 * p), yf, D.CLOTH_Z]))
    A = np.array([-d * w, yf, D.CLOTH_Z])
    if d * eye[0] < -w:
        return line(A)
    x = L.weft_x if d > 0 else -L.weft_x[::-1] if False else L.weft_x[::d]
    end = min(d * eye[0], w)                                 # as far as the shuttle has come
    q = np.minimum(d * x, end) * d
    u = (d * q + w) / max(1e-6, end + w)
    goal = ey[0] if abs(eye[0]) < w else ey[0]
    reed = f["reed"] * D.MM
    y = np.minimum(goal * np.clip(u, 0, 1) ** 1.0, reed - .0035 - L.yarn_r)
    y = np.maximum(y, 0.0)
    slope = D.SHED
    z = D.CLOTH_Z - y * slope * 1.0 + L.yarn_r * 1.6
    c = np.clip(1 - y / (9 * p + .004), 0, 1) ** 2           # takes its crimp as it is pressed home
    if L.n_ends_total <= 120 or L.yarn:
        hole = deck.row(pick)[deck.end_hook()]
        e = np.clip((q + w) / p - .5, 0, L.n_ends_total - 1); i = np.floor(e).astype(int); i1 = np.minimum(i + 1, L.n_ends_total - 1)
        S = np.where(hole, 1.0, -1.0); s = S[i] + (S[i1] - S[i]) * _ease(e - i)
        z = z * (1 - c) + (D.CLOTH_Z - s * WEFT_AMP * p) * c
    else:
        z = z * (1 - c) + D.CLOTH_Z * c
    if abs(eye[0]) < w:                                      # rises to the shuttle's eye over the last few centimetres
        r = np.clip((d * q - (end - .05)) / .05, 0, 1); z = z + (ey[1] - z) * r * r; y = y + (ey[0] - y) * r * r
    P = np.stack([q, y, z], 1)
    tail = P[-1] + (eye - P[-1]) * np.linspace(0, 1, 9)[1:, None]
    return np.vstack([P, tail])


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
