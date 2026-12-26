"""build_loom(): the whole loom and workshop, or any part of it. See pose.py for motion."""
from __future__ import annotations
import math
import numpy as np
import bpy
from mathutils import Vector
from . import cycle, dims as D, deck as DK, machine as MC, loom as LM, room as RM, linkage as K, chain as CH, mats, cloth as CL
from .mesh import Geo, X, Y, Z, frame
from .threads import Cloud, Tubes, proto_collection
from .machine import W

ALL = ("room", "loom", "machine", "hooks", "needles", "harness", "warp", "chain", "cloth", "linkage", "props")


class Loom:
    """what build_loom returns. ob: named Blender objects; cloud: Cloud / Tubes; deck: the deck it is laced for."""

    def __init__(self):
        self.ob, self.cloud = {}, {}

    def show(self, *names, on=True):
        for n in names:
            o = self.ob.get(n) or (self.cloud[n].ob if n in self.cloud else None)
            if o is not None:
                o.hide_render = o.hide_viewport = not on


def _coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def reset():
    """empty the file."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_loom(parts=ALL, columns=None, rows=None, deck=None, detail="film", cutaway=False, cloth_width=None, room_front=True, yarn=None):
    """parts:   any of ALL.
    columns: None = all 50; a number k = the k columns nearest the weaver; or a list of column numbers.
    rows:    None = all 8, or a list (one needle and hook: columns=[1], rows=[4]).
    cutaway: leave out the front frame of the machine and saw boards, prism and cards open along the first column.
             It is on by itself when fewer than 50 columns are built.
    deck:    fixes the harness (hooks in use, repeats) and the punched cards. Default: a flower for look tests.
    detail:  "film", or "low" for previews (fewer corners on bored holes, no countersinks).
    yarn:    real interlaced yarn at the fell: (ends, picks) or (ends, picks, x of its middle). Default: the whole width
             for harnesses of up to 120 ends, none for more (the woven shader draws the cloth). For macros try (200, 80).
    cloth_width: metres; default 0.72, or 6 mm per thread for harnesses with very few threads."""
    L = Loom(); L.deck = deck = deck or DK.test_deck()
    parts = set(parts); L.parts = parts
    if detail != "web":                              # the browser export sets its own
        MC.SEG, MC.CHAMFER = (12, 1.0) if detail == "film" else (8, 0.0)
    col = {k: _coll(k) for k in ("Room", "LoomStatic", "Machine", "Moving", "Threads", "Cloth")}
    allc = np.arange(1, 51)
    L.columns = allc if columns is None else (allc[:columns] if isinstance(columns, int) else np.asarray(columns))
    L.rows = np.arange(1, 9) if rows is None else np.asarray(rows)
    full = len(L.columns) == 50
    front = full and not cutaway
    L.full, L.cutaway = full, not front
    cw = D.col_w(L.columns)
    L.hook_c = np.repeat(L.columns, len(L.rows)); L.hook_r = np.tile(L.rows, len(L.columns))
    L.hook_n = (L.hook_c - 1) * 8 + L.hook_r - 1
    L.hook_w = D.col_w(L.hook_c); L.hook_u = D.row_u(L.hook_r); L.hook_v = D.row_v(L.hook_r)

    def put(name, g, origin=(0, 0, 0), c="Machine", parent=None):
        L.ob[name] = g.object(name, origin, col[c], L.ob[parent] if parent else None)
        L.ob[name].rotation_mode = "XYZ"
        return L.ob[name]

    if "room" in parts:
        for k, g in RM.room(room_front).items():
            put(k, g, c="Room")
        put("RoomShell", RM.shell(room_front), c="Room").visible_camera = False
        for k in ("RoomSky", "RoomRoofs"):              # seen through the window, no part of the lighting
            for a in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_volume_scatter"):
                setattr(L.ob[k], a, False)
    if "loom" in parts:
        put("LoomFrame", LM.loom_frame(), c="LoomStatic")
        put("LeaseRods", LM.lease_rods(D.CLOTH_W), c="LoomStatic")
        put("BreastBeam", LM.breast(), c="LoomStatic")
        put("Bench", LM.bench(), c="LoomStatic")
        put("ClothBeam", LM.cloth_beam(), (0, *D.CLOTH_BEAM[:2]), "Moving")
        put("Ratchet", LM.ratchet(), (.512, *D.CLOTH_BEAM[:2]), "Moving")
        put("WarpBeam", LM.warp_beam(), (0, *D.WARP_BEAM[:2]), "Moving")
        put("Sley", LM.sley(), D.SLEY_PIVOT, "Moving")
        sh = put("Shuttle", LM.shuttle(), (0, 0, 0), "Moving")
        sh.parent = L.ob["Sley"]
        u = .0014                                     # it glides on the lower threads, a hair above the race
        sh.location = (0, D.SHUTTLE_LY - u * math.sin(D.RACE_TILT), -D.SLEY_R - D.RACE_DROP + u * math.cos(D.RACE_TILT)); sh.rotation_euler.x = D.RACE_TILT
        put("Treadle", LM.treadle(), D.TREADLE_PIVOT, "Moving")
        a, b = MC.brancard(True)
        put("LoomFrameStand", a, c="LoomStatic"); put("LoomFrameStandFront", b, c="LoomStatic")
    if "props" in parts:
        from . import props
        for k, g in props.everything().items():
            put(k, g, c="Room")
        L.ob["PropLampFlame"].visible_shadow = False
    if "machine" in parts:
        for k, g in MC.machine_frame(front=front).items():
            put(k, g)
        for k, g in MC.boards(cw, full, L.rows, not front).items():
            put(k, g)
        def pair(name, two, origin, parent=None):       # the weaver's end is a child of its own, left out in sections
            put(name, two[0], origin, "Moving", parent)
            if front:
                put(name + "Front", two[1], origin, "Moving", name)
        pair("Griffe", MC.griffe(cw, full, L.rows), W(137.5, 339, 0))
        put("AntiTwistGrid", MC.antitwist(cw, full, L.rows), W(137.5, 5, 0), "Moving")
        pair("CardBatten", MC.batten(), D.BATTEN_PIVOT)
        pair("Cylinder", MC.prism(cw, full, L.rows, not front), D.CYL_REST, "CardBatten")
        if front:
            g, o = MC.hammer(); put("Hammer", g, o, "Moving", "CardBatten")
            L.hammer_z = L.ob["Hammer"].location.z
            g, o = MC.catch(); put("Catch", g, o, "Moving")
        if "linkage" in parts:
            g, o = MC.top_shaft(); put("TopShaft", g, o, "Moving")
            L.cloud["Strap"] = Tubes("Strap", 1, 26, .020, 8, "rope", col["Threads"], up=X, flat=.07)
            L.cloud["Rope"] = Tubes("Rope", 1, 40, .0065, 10, "rope", col["Threads"])
    if "chain" in parts and full:
        a, b = MC.cradle()
        put("CardCradle", a, c="LoomStatic"); put("CardCradleHigh", b, c="LoomStatic")

    pc = proto_collection()
    def proto(name, g):
        o = bpy.data.objects.get(name) or g().object(name, collection=pc)
        return o
    P = L.proto = {}
    nh = len(L.hook_n)
    if "hooks" in parts:
        P["hook"] = proto("proto_hook", MC.proto_hook)
        L.cloud["Hooks"] = Cloud("Hooks", P["hook"], nh, col["Threads"], seed=1)
    if "needles" in parts:
        nc = proto_collection("LoomNeedles")
        for r in range(1, 9):
            if f"proto_needle_{r}" not in bpy.data.objects:
                MC.proto_needle(r).object(f"proto_needle_{r}", collection=nc)
        L.cloud["Needles"] = Cloud("Needles", nc, nh, col["Threads"], idx=L.hook_r - 1, seed=2)
        P["spring"] = proto("proto_spring", MC.proto_spring)
        L.cloud["Springs"] = Cloud("Springs", P["spring"], nh, col["Threads"], seed=3)

    # harness: ends from the weaver's left
    eh = deck.end_hook()
    E = L.n_ends_total = len(eh)
    L.cloth_w = cloth_width or min(D.CLOTH_W, E * .006)
    L.pitch = L.cloth_w / E
    L.end_all_x = (np.arange(E) + .5) * L.pitch - L.cloth_w / 2
    inv = np.full(400, -1); inv[L.hook_n] = np.arange(nh)
    keep = inv[eh] >= 0
    L.end_no = np.flatnonzero(keep)                    # numbers of the ends that are built
    L.end_hook = inv[eh[keep]]                          # index into the built hooks
    L.end_x = L.end_all_x[keep]
    ne = len(L.end_x)
    k = L.pitch / D.PICK_PITCH
    L.thick = min(2.6, max(1.0, k ** .45)); stagger = 1.0 if L.pitch < .0052 else 0.0
    L.end_y = D.MAIL_Y + (eh[keep] % 8 - 3.5) * D.MAIL_ROW * stagger
    L.yarn_r = min(.0022, .43 * L.pitch); L.weft_h = 0.0
    if "loom" in parts or "harness" in parts:
        put("ComberBoard", LM.comber(L.end_x, L.cloth_w > .5), c="LoomStatic")
    if "harness" in parts and ne:
        used = np.unique(L.end_hook); L.neck_hook = used
        L.cloud["NeckCords"] = Tubes("NeckCords", len(used), 5, .0011, 6, "linen", col["Threads"], seed=5)
        L.cloud["Harness"] = Tubes("Harness", ne, 4, .00042 * L.thick, 5, "linen", col["Threads"], seed=6)
        L.cloud["Leashes"] = Tubes("Leashes", ne, 2, .00036 * L.thick, 5, "linen", col["Threads"], seed=7)
        P["mail"] = proto("proto_mail", MC.proto_mail); P["lingo"] = proto("proto_lingo", MC.proto_lingo)
        L.cloud["Mails"] = Cloud("Mails", P["mail"], ne, col["Threads"], seed=8)
        L.cloud["Lingoes"] = Cloud("Lingoes", P["lingo"], ne, col["Threads"], seed=9)
        s = np.ones((ne, 3)) * [L.thick, L.thick, 1]
        L.cloud["Lingoes"].set(size=s); L.cloud["Mails"].set(size=np.ones((ne, 3)) * min(1.6, L.thick))
    if "warp" in parts and ne:
        L.cloud["Warp"] = Tubes("Warp", ne, 9, L.yarn_r, 6 if ne > 200 else 12, "warp", col["Threads"], up=Z, flat=.7, seed=10)
        mats.set_colour("warp", deck.warp)
    if "cloth" in parts:
        CL.build(L, col["Cloth"], yarn)
    if "chain" in parts:
        L.n_cards = deck.physical
        if full:
            cc = proto_collection("LoomCards")
            for o in list(cc.objects):
                bpy.data.objects.remove(o)
            seg = 12 if L.n_cards <= 160 and detail == "film" else 8
            for i in range(deck.n):
                (MC.card(deck.full(i).reshape(50, 8), seg, i + 1) if front else MC.card_section(deck.full(i).reshape(50, 8), cw, None, seg, True)).object(f"card_{i:05d}", collection=cc)
            L.cloud["Cards"] = Cloud("Cards", cc, L.n_cards, col["Threads"], idx=np.arange(L.n_cards) % deck.n, seed=11)
            L.cloud["Lacing"] = Tubes("Lacing", 6, L.n_cards * 4, .0009, 5, "linen", col["Threads"], closed=True, up=Y)
            if L.n_cards >= CH.LONG:
                f = CH.fold_of(L.n_cards)
                L.wire_joints = np.array([q for q in range(0, L.n_cards, f) if q == 0 or L.n_cards - q >= f // 2])
                L.cloud["CardWires"] = Tubes("CardWires", len(L.wire_joints), 2, .0015, 6, "wire", col["Threads"])
        else:
            CL.build_section_cards(L, col["Threads"])
    from .pose import pose
    pose(L, 0.0, 0)
    return L
