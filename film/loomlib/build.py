"""build_loom(): the whole loom and workshop, or any part of it. See pose.py for motion."""
from __future__ import annotations
import math
import numpy as np
import bpy
from mathutils import Vector
from . import cycle, dims as D, deck as DK, machine as MC, loom as LM, room as RM, linkage as K, chain as CH, mats, cloth as CL, knots as KN, joints as JO, ropework as RW
from .mesh import Geo, X, Y, Z, frame
from .threads import Cloud, Tubes, proto_collection, for_the_shutter
from .machine import W
from .pose import LACE_R

ALL = ("room", "loom", "machine", "hooks", "needles", "harness", "warp", "chain", "cloth", "linkage", "props")


class Loom:
    """what build_loom returns. ob: named Blender objects; cloud: Cloud / Tubes; deck: the deck it is laced for."""

    def __init__(self):
        self.ob, self.cloud = {}, {}

    def near_mails(self, ends, plies=True):
        """positions in end_x whose mails and knots are drawn in full detail: every ply, clipped ends, bubbles in the glass.
        plies=False: only the glass."""
        i = np.zeros(self.cloud["Mails"].n, int); e = np.asarray(list(ends), int); i[e] = 1 + e // 8 % 3
        self.cloud["Mails"].set(idx=i); i = np.minimum(i, 1) * plies
        for n in ("MailJoints", "LeadJoints", "TwineJoints"): self.cloud[n].set(idx=i if n[0] == "M" else np.where((np.arange(len(i)) < 40) & (len(i) > 130), i, 0))
        self.cloud["NeckJoints"].set(idx=np.isin(self.neck_hook, self.end_hook[e]) * plies)

    def show(self, *names, on=True):
        for n in names:
            o = self.ob.get(n) or (self.cloud[n].ob if n in self.cloud else None)
            if o is not None:
                o.hide_render = o.hide_viewport = not on


def _hang(S, many, pc, P, coll, pfx=""):
    """the harness of one set of warp threads: the pattern's (S = the loom), or the selvage's (S = its edge; pfx = "Edge")."""
    ne = len(S.end_x)
    used = np.unique(S.end_hook); S.neck_hook = used
    # From the hook down (MECHANISM.md 1d; pose.harness moves it): tail cord looped on the hook, both strands through the board;
    # knot with the harness cords of the hook; knot of each cord with a doubled twine; both strands through the comber board to
    # the upper hole of the mail, tied there; a second doubled twine from the lower hole to the eye of the weight.
    s = S.mail_s = min(1.6, S.thick); wide = S.yarn_r > .9 * MC.MAIL_EYE * s       # thick yarn needs a wider eye
    T_ = coll; tubes = lambda n, k, r, m, seed: Tubes(pfx + n, k, 2, r * MC.MM, 5, m, T_, seed=seed)
    S.cloud["NeckCords"] = tubes("NeckCords", 2 * len(used), KN.CORD, "cord", 5)
    S.cloud["Harness"] = tubes("Harness", ne, KN.HARNESS * S.thick, "twine", 6)
    S.cloud["Sleepers"] = Tubes(pfx + "Sleepers", 2 * ne, 4, KN.TWINE * MC.MM, 5, "twine", T_, seed=12)
    S.cloud["Leashes"] = tubes("Leashes", 2 * ne, KN.TWINE * s, "twine", 7)
    S.cloud["HookLoops"] = Cloud(pfx + "HookLoops", JO.hook_loop(pc), len(used), T_, seed=13)
    S.cloud["NeckJoints"] = Cloud(pfx + "NeckJoints", JO.neck_joints(proto_collection("LoomNeckJoints")), len(used), T_, seed=14)
    S.cloud["TwineJoints"] = Cloud(pfx + "TwineJoints", JO.twine_joints(proto_collection("LoomTwineJoints")), ne, T_, seed=15)
    S.cloud["LeadJoints"] = Cloud(pfx + "LeadJoints", JO.lead_joints(proto_collection("LoomLeadJoints")), ne, T_, seed=16)
    # mails and their knots come in a plain form for the many and in fine ones for the few that fill a picture: see near_mails
    S.cloud["MailJoints"] = Cloud(pfx + "MailJoints", JO.mail_joints(proto_collection("LoomMailJoints")), ne, T_, seed=17)
    mc = proto_collection("LoomMailsWide" if wide else "LoomMails")
    for i in range(4):
        if f"{mc.name}_{i}" not in bpy.data.objects: MC.glass_mail(wide, i).object(f"{mc.name}_{i}", collection=mc)
    S.cloud["Mails"] = Cloud(pfx + "Mails", mc, ne, T_, seed=8)
    S.cloud["Lingoes"] = Cloud(pfx + "Lingoes", P["lingo"], ne, T_, seed=9)
    S.cloud["Lingoes"].set(size=np.ones((ne, 3)) * [S.thick, S.thick, 1])
    for n, q in (("Mails", s), ("MailJoints", s), ("LeadJoints", s), ("TwineJoints", S.thick)): S.cloud[n].set(size=np.ones((ne, 3)) * q)
    S.near_mails([] if many else range(ne), False)
    S.mail_yaw = np.random.default_rng(18).uniform(-1, 1, ne) * math.radians(4)      # they hang in twine: never quite square to the warp
    S.eye_play = max(0.0, (KN.EYE[1] * s - .02) * MC.MM - .7 * S.yarn_r)              # the thread lies against the upper end of the eye when the weight pulls, against the lower when the hook does
    S.neck_no = np.array([np.count_nonzero(S.end_hook[:i] == h) for i, h in enumerate(S.end_hook)]) % 3; S.neck_slot = np.searchsorted(used, S.end_hook); S.neck_out = JO.neck_out()


def _selvage(L, parts, pc, P, coll):
    """The edge threads, a small harness of their own beside the pattern's, so that nothing in the pattern is counted anew. They
    go on in the order of the pattern: the same rows in the comber board, and at the top a 51st column of hooks at the back end
    of the machine (its spare hooks). Up to three threads hang on one hook, like in the pattern; hooks of odd and even rows
    rise by turns. pose._pose_edge moves them."""
    S = L.edge = Loom(); S.is_edge = True; S.edge = None; S.deck, S.parts, S.pitch, S.cloth_w, S.thick, S.yarn_r, S.n_ends_total = L.deck, L.parts, L.pitch, L.cloth_w, L.thick, L.yarn_r, L.n_ends_total
    S.end_no = np.r_[np.arange(-L.selv, 0), np.arange(L.n_ends_total, L.n_ends_total + L.selv)]; S.end_x = (S.end_no + .5) * L.pitch - L.cloth_w / 2; r = S.end_no % 8; S.end_y = D.MAIL_Y + (r - 3.5) * D.MAIL_ROW
    used, S.end_hook = np.unique(r, return_inverse=True); S.hook_r = used + 1; S.hook_u = D.row_u(S.hook_r); S.hook_w = np.full(len(used), float(D.col_w(51))); n = len(S.end_no)
    if "hooks" in parts: S.cloud["Hooks"] = Cloud("EdgeHooks", P["hook"], len(used), coll, seed=1)
    _hang(S, L.n_ends_total > 130, pc, P, coll, "Edge")
    S.cloud["Warp"] = Tubes("EdgeWarp", n, 8 + sum(CL.GIVE_N) if L.gives else 9, S.yarn_r, 16 if L.gives else 6 if L.n_ends_total > 200 else 12, "warp", coll, up=Z, flat=.7, seed=10)
    if L.gives: S.cloud["Warp"].values(rnd=np.r_[.3 * np.ones(L.selv), .6 * np.ones(L.selv)])      # the same shade as in the cloth (cloth.build)
    for k, c in S.cloud.items(): L.cloud["Edge" + k] = c


HEMP = (.205, .135, .068)                             # linear colour of the ropes, as in drawboy.py


def _rope(name, n, coll, seed):
    """tubes for one rope: three strands of hemp and the thread round its two cut ends."""
    t = Tubes(name, 5, n, .003, 12, "hemp", coll, seed=seed); b = np.arange(12) / 12 * 2 * math.pi; at = t.me.attributes.new("round", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", np.tile(np.stack([np.cos(b), np.sin(b), 0 * b], 1), (5 * n, 1)).astype(np.float32).ravel()); q = np.random.default_rng(seed).uniform(.90, 1.08, (3, 1)); t.tint(np.vstack([q * HEMP, np.zeros((2, 3))])); return t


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
    MC.HOLE_OFF = 0.0 if detail == "web" else -JO.TAIL_Y
    col = {k: _coll(k) for k in ("Room", "LoomStatic", "Machine", "Moving", "Threads", "Cloth")}
    allc = np.arange(1, 51)
    L.columns = allc if columns is None else (allc[:columns] if isinstance(columns, int) else np.asarray(columns))
    L.rows = np.arange(1, 9) if rows is None else np.asarray(rows)
    full = len(L.columns) == 50
    front = full and not cutaway
    L.full, L.cutaway = full, not front
    cw = D.col_w(L.columns)
    # the selvage: 2 threads at each edge of a coarse cloth, 12 of a fine one (the browser model has none: the app draws its own cloth)
    E_ = len(deck.end_hook()); L.edge = None; L.selv = 0 if detail == "web" or not (full and {"harness", "warp", "cloth"} <= parts) else 2 if E_ <= 120 else 12
    L.gives = L.selv > 0 and E_ <= 120                  # thick threads: the warp bends round the loose weft (cloth.warp_gives)
    L.hook_c = np.repeat(L.columns, len(L.rows)); L.hook_r = np.tile(L.rows, len(L.columns))
    L.hook_n = (L.hook_c - 1) * 8 + L.hook_r - 1
    L.hook_w = D.col_w(L.hook_c); L.hook_u = D.row_u(L.hook_r); L.hook_v = D.row_v(L.hook_r)

    def put(name, g, origin=(0, 0, 0), c="Machine", parent=None):
        L.ob[name] = g.object(name, origin, col[c], L.ob[parent] if parent else None)
        L.ob[name].rotation_mode = "XYZ"
        return L.ob[name]

    if "room" in parts:
        for k, g in RM.room(room_front, old=detail != "web" and bpy.context.scene.render.engine == "CYCLES").items():
            put(k, g, c="Room")
        put("RoomShell", RM.shell(room_front), c="Room").visible_camera = False
        if detail != "web":                             # seen through the window, no part of the lighting
            from . import outside
            L.ob.update(outside.build(col["Room"]))
    if "loom" in parts:
        put("LoomFrame", LM.loom_frame(), c="LoomStatic")
        put("LeaseRods", LM.lease_rods(D.CLOTH_W), c="LoomStatic")
        put("BreastBeam", LM.breast(), c="LoomStatic")
        put("Bench", LM.bench(), c="LoomStatic")
        put("ClothBeam", LM.cloth_beam(), (0, *D.CLOTH_BEAM[:2]), "Moving")
        put("Ratchet", LM.ratchet(), (.512, *D.CLOTH_BEAM[:2]), "Moving")
        put("WarpBeam", LM.warp_beam(L.selv * (cloth_width or min(D.CLOTH_W, E_ * .006)) / E_), (0, *D.WARP_BEAM[:2]), "Moving")
        E_ = len(deck.end_hook()); w_ = cloth_width or min(D.CLOTH_W, E_ * .006)
        r_ = min(.0022, .43 * w_ / E_); L.sink = max(0.0, r_ - .0006); L.glide = max(.0014, 2 * r_ + .0002)      # thick threads: race lower, shuttle on top of them
        put("Sley", LM.sley(w_ / E_, w_, L.sink), D.SLEY_PIVOT, "Moving")
        sh = put("Shuttle", LM.shuttle(0.0 if detail == "web" else max(.0009, CL.WEFT_R * w_ / E_)), (0, 0, 0), "Moving")
        sh.parent = L.ob["Sley"]
        u = L.glide - L.sink                          # it glides on the lower threads, a hair above the race
        sh.location = (0, D.SHUTTLE_LY - u * math.sin(D.RACE_TILT), -D.SLEY_R - D.RACE_DROP + u * math.cos(D.RACE_TILT)); sh.rotation_euler.x = D.RACE_TILT
        put("Treadle", LM.treadle(detail != "web"), D.TREADLE_PIVOT, "Moving")
        a, b = MC.brancard(True, detail != "web")
        put("LoomFrameStand", a, c="LoomStatic"); put("LoomFrameStandFront", b, c="LoomStatic")
    if "props" in parts:
        from . import props
        for k, g in props.everything(detail != "web").items():
            put(k, g, c="Room")
        if detail != "web":                              # the ropes of the warp brake: three strands each, their cut ends bound with thread
            (y, z, r), eyes = D.WARP_BEAM, props.brake_eyes()
            for s, n in ((-1, "BrakeRopeL"), (1, "BrakeRopeR")):
                P, w, *_ = RW.brake(s, y, z, r - .012, s * props.BRAKE_X, *eyes); L.cloud[n] = _rope(n, P.shape[1], col["Room"], 21 + s); L.cloud[n].update(P, w)
        L.ob["PropLampFlame"].visible_shadow = False
    if "machine" in parts:
        for k, g in MC.machine_frame(front=front).items():
            put(k, g)
        for k, g in MC.boards(cw, full, L.rows, not front, [D.col_w(51)] if L.selv else ()).items():
            put(k, g)
        def pair(name, two, origin, parent=None):       # the weaver's end is a child of its own, left out in sections
            put(name, two[0], origin, "Moving", parent)
            if front:
                put(name + "Front", two[1], origin, "Moving", name)
        pair("Griffe", MC.griffe(cw, full, L.rows, "linkage" in parts and detail != "web"), W(137.5, 339, 0))
        put("AntiTwistGrid", MC.antitwist(cw, full, L.rows), W(137.5, 5, 0), "Moving")
        pair("CardBatten", MC.batten(), D.BATTEN_PIVOT)
        pair("Cylinder", MC.prism(cw, full, L.rows, not front), D.CYL_REST, "CardBatten")
        if front:
            g, o = MC.hammer(); put("Hammer", g, o, "Moving", "CardBatten")
            L.hammer_z = L.ob["Hammer"].location.z
            g, o = MC.catch(); put("Catch", g, o, "Moving")
            if detail != "web": put("CatchPost", MC.catch_stump())
        if "linkage" in parts:
            g, o = MC.top_shaft(detail != "web"); put("TopShaft", g, o, "Moving")
            L.cloud["Strap"] = Tubes("Strap", 1, 48, .0014, 12, "linen", col["Threads"], up=X, flat=.020 / .0014)      # 40 mm wide, lying flat on the drum
            if detail == "web": L.cloud["Rope"] = Tubes("Rope", 1, 40, .0065, 10, "rope", col["Threads"])
            else: L.rope = RW.TreadleRope(); L.cloud["Rope"] = _rope("Rope", L.rope.n, col["Threads"], 20); for_the_shutter(L.cloud["Rope"].ob); for_the_shutter(L.cloud["Strap"].ob)      # one rope with its knots: ropework.py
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
        P["hook"] = proto("proto_hook", MC.proto_hook if detail == "web" else lambda: MC.proto_hook(stand=JO.STAND))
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
    L.pitch = L.cloth_w / E; L.edge_w = L.cloth_w / 2 + L.selv * L.pitch      # from the middle to the very edge
    L.end_all_x = (np.arange(E) + .5) * L.pitch - L.cloth_w / 2
    inv = np.full(400, -1); inv[L.hook_n] = np.arange(nh)
    keep = inv[eh] >= 0
    L.end_no = np.flatnonzero(keep)                    # numbers of the ends that are built
    L.end_hook = inv[eh[keep]]                          # index into the built hooks
    L.end_x = L.end_all_x[keep]
    ne = len(L.end_x)
    k = L.pitch / D.PICK_PITCH
    L.thick = min(2.6, max(1.0, k ** .45)); n8 = eh[keep] % 8
    L.end_y = D.MAIL_Y + (n8 - 3.5) * D.MAIL_ROW           # eight rows one behind the other: neighbours' eyes never touch
    L.yarn_r = min(.0022, .43 * L.pitch); L.weft_h = 0.0
    if "loom" in parts or "harness" in parts:
        ex, ey = L.end_x, L.end_y
        if L.selv: e_ = np.r_[np.arange(-L.selv, 0), np.arange(E, E + L.selv)]; ex, ey = np.r_[ex, (e_ + .5) * L.pitch - L.cloth_w / 2], np.r_[ey, D.MAIL_Y + (e_ % 8 - 3.5) * D.MAIL_ROW]
        a, b = LM.comber(ex, ey, L.cloth_w > .5, .0011 if L.thick < 1.5 else .0019)
        put("ComberBoard", a, c="LoomStatic")
        if ne and detail != "web": put("ComberBoardHoles", b, c="LoomStatic")
    if "harness" in parts and ne:
        P["lingo"] = proto("proto_lingo", MC.proto_lingo); _hang(L, ne > 130, pc, P, col["Threads"])
    if "warp" in parts and ne:
        L.cloud["Warp"] = Tubes("Warp", ne, 8 + sum(CL.GIVE_N) if L.gives else 9, L.yarn_r, 16 if L.gives else 6 if ne > 200 else 12, "warp", col["Threads"], up=Z, flat=.7, seed=10)
        mats.set_colour("warp", deck.warp)
    if L.selv: _selvage(L, parts, pc, P, col["Threads"])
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
            L.cloud["Lacing"] = Tubes("Lacing", 6, L.n_cards * 6, LACE_R, 6, "linen", col["Threads"], closed=True, up=Y)
            if L.n_cards >= CH.LONG:
                f = CH.fold_of(L.n_cards)
                L.wire_joints = np.array([q for q in range(0, L.n_cards, f) if q == 0 or L.n_cards - q >= f // 2])
                L.cloud["CardWires"] = Tubes("CardWires", len(L.wire_joints), 2, .0015, 6, "wire", col["Threads"])
        else:
            CL.build_section_cards(L, col["Threads"])
    from .pose import pose
    pose(L, 0.0, 0)
    return L
