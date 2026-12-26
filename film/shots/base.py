"""Common base of all shots (the part that runs inside Blender).

A shot module has two halves: plain functions of time (loom phase, camera keys), which the overlay and the sound
events import too, and a class SHOT(Shot) that builds the scene and sets it for one frame. Frames are independent."""
from __future__ import annotations
import json, math, shutil, sys, time
from pathlib import Path
from .timing import Clock, FILM, FPS, Track, Flow, smooth, heavy, window, mix, clamp

import numpy as np
from loomlib import dims as D, deck as DK, cycle
try:
    import bpy
    from mathutils import Vector, Matrix, Euler
    from loomlib import light as LT, build, pose as PO, mats
    from loomlib.threads import Cloud, Tubes, proto_collection
    from loomlib.mesh import Geo, frame, X, Y, Z
except ImportError:
    bpy = None

DECKS = FILM.parent / "shared" / "decks"
GOLD, MADDER, BLUE = "#E3A93B", "#B8352A", "#1D3E73"


def quality(name):
    q = {"draft": dict(size=(960, 540), samples=16), "test": dict(size=(960, 540), samples=8), "cyc": dict(size=(960, 540), samples=32, engine="CYCLES"), "good": dict(size=(1920, 1080), samples=32), "still": dict(size=(1920, 1080), samples=24), "cut2": dict(size=(1280, 720), samples=16), "final": dict(size=(1920, 1080), samples=48, engine="CYCLES")}
    return q.get(name, q["test"])


def split(P):
    """pick and phase from one running number."""
    n = math.floor(P + 1e-9); return int(n), max(0.0, P - n)


class Cam:
    """camera key: looks at (x, y, z) from yaw (0 = from the weaver's side, 90 = from the weaver's right) and pitch
    (90 = from above); `high` metres of the world fit the height of the picture at that point."""

    @staticmethod
    def key(at, yaw=0.0, pitch=0.0, high=1.0, lens=50.0, roll=0.0):
        return (*at, yaw, pitch, math.log(high), lens, roll)

    @staticmethod
    def solve(k):
        x, y, z, yaw, pitch, lh, lens, roll = k
        dist = math.exp(lh) * lens / (36.0 * 9 / 16)
        a, b = math.radians(yaw), math.radians(pitch)
        d = (math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b))
        return (x + d[0] * dist, y + d[1] * dist, z + d[2] * dist), dist


class Shot:
    fake_bounce = True                               # off as soon as loomlib bakes the bounced light
    clip = (.02, 60.0)

    def __init__(self, sid, qual):
        self.id, self.q, self.c = sid, qual, Clock(sid)
        self.qv = quality(qual); self.tpose = 0.0
        self.dir = FILM / "renders" / qual / sid; self.dir.mkdir(parents=True, exist_ok=True)
        self.views, self.anchors, self.state, self._last = {}, {}, {}, {}

        self.set = None

    # -- to write in each shot
    def which(self, t):
        """name of the set (scene) used at time t. A change of set rebuilds the file."""
        return "main"

    def engine_of(self, name):
        """another renderer for one set, or None for the usual one of this quality."""
        return None

    def build(self): ...
    def at(self, t, f): ...

    # -- scene
    def setup(self, name="main"):
        self.set = name; self.L = None; self._posed = None; build.reset(); mats.MODE = "tiled" if (self.engine_of(name) or self.qv.get("engine", "EEVEE")) == "EEVEE" else "procedural"; sc = self.sc = bpy.context.scene
        sc.render.fps = FPS
        eng = self.engine_of(name) or self.qv.get("engine", "EEVEE"); LT.settings(eng, self.qv["samples"] * (2 if eng == "CYCLES" and self.qv.get("engine", "EEVEE") == "EEVEE" else 1), self.qv["size"])
        e = sc.eevee; e.use_raytracing = False; e.shadow_resolution_scale = 1.0 if self.q == "final" else .5
        LT.look(); sc.render.image_settings.compression = 15
        w = sc.world = bpy.data.worlds.new("World")
        if w.node_tree is None:
            w.use_nodes = True
        self.world(( .010, .012, .018), 1.0)
        self.build()
        self.patch()

    def world(self, col, strength=1.0):
        b = next(n for n in self.sc.world.node_tree.nodes if n.type == "BACKGROUND")
        b.inputs[0].default_value = (*col, 1); b.inputs[1].default_value = strength

    def area(self, name, loc, at, watts, size=1.0, col=(1, 1, 1), size_y=None):
        l = bpy.data.lights.get(name)
        if l is None:
            l = bpy.data.lights.new(name, "AREA"); o = bpy.data.objects.new(name, l); self.sc.collection.objects.link(o)
        o = bpy.data.objects[name]; l.energy = watts; l.color = col; l.size = size
        if size_y:
            l.shape = "RECTANGLE"; l.size_y = size_y
        o.location = loc; o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    def spot(self, name, loc, at, watts, angle=30, soft=.4, size=.05, col=(1, 1, 1)):
        l = bpy.data.lights.get(name)
        if l is None:
            l = bpy.data.lights.new(name, "SPOT"); o = bpy.data.objects.new(name, l); self.sc.collection.objects.link(o)
        o = bpy.data.objects[name]; l.energy = watts; l.color = col; l.spot_size = math.radians(angle); l.spot_blend = soft; l.shadow_soft_size = size
        o.location = loc; o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return o

    def day(self, k=1.0, **kw):
        """the workshop by day; keywords go to loomlib.light.workshop_light."""
        eev = self.sc.render.engine != "CYCLES"; L = getattr(self, "L", None)
        from loomlib import bake
        baked = eev and L is not None and "RoomWalls" in L.ob and bake.available()
        LT.workshop_light(**{"volume": 0.0, **({"exposure": .28} if baked else {"fill": 2.0, "sky": 1.3, "exposure": .55}), **kw})
        import inspect
        if "rim" not in inspect.signature(LT.workshop_light).parameters:      # until loomlib has its own neutral sun, cloth key and rim
            for o in bpy.data.collections[LT.COLL].objects:      # a whiter sun, so that blue stays blue beside gold
                if o.name.startswith("Sun"): o.data.color = LT.kelvin(5000)
            self.area("CoolRim", (1.35, 1.75, 3.75), (-.05, .25, 2.85), 34 * k, .8, (.62, .78, 1)); self.area("ClothKey", (-.55, -1.15, 1.95), (0, -.12, 1.0), 7 * k, .35, (.90, .95, 1))
        if baked:
            bake.use_light(L)
        elif eev and self.fake_bounce:                   # EEVEE has no bounced light: an even glow stands in for it
            LT.world((.42, .36, .31), .42 * k)

    def dim(self, room=1.0, sun=None):
        """turns the workshop down (or up) for this frame."""
        for o in bpy.data.collections[LT.COLL].objects:
            if o.type == "LIGHT":
                if "e0" not in o: o["e0"] = o.data.energy
                o.data.energy = o["e0"] * (sun if sun is not None and o.name.startswith("Sun") else room)
        b = next(n for n in self.sc.world.node_tree.nodes if n.type == "BACKGROUND")
        if "w0" not in self.sc.world: self.sc.world["w0"] = b.inputs[1].default_value
        b.inputs[1].default_value = self.sc.world["w0"] * room
        for m in bpy.data.materials:                     # the baked light and the bounce
            if m.node_tree is None: continue
            if "@" in m.name:
                q = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if q:
                    if "e0" not in m: m["e0"] = q.inputs["Emission Strength"].default_value
                    q.inputs["Emission Strength"].default_value = m["e0"] * room
            elif (n := m.node_tree.nodes.get("bounce")):
                if "e0" not in m: m["e0"] = n.outputs[0].default_value
                n.outputs[0].default_value = m["e0"] * room

    def foot_light(self):
        self.area("Foot", (-.75, -1.5, 1.15), (.10, -.1, .15), 26, .5, (1, .82, .60))

    def section_light(self, c, w=.6, key=1.0):
        LT.section_light(tuple(c), w, key)
        for n, k_ in (("Key", 5600), ("RimLow", 4200)):
            if n in bpy.data.objects: bpy.data.objects[n].data.color = LT.kelvin(k_)

    # -- materials: glow, push and dissolve
    def patch(self):
        """adds to every material what it does not have yet: emission from "glow"/"push" and a dissolve by object alpha."""
        for m in bpy.data.materials:
            if m.node_tree is None or m.get("film"):
                continue
            N, L = m.node_tree.nodes, m.node_tree.links
            out = next((n for n in N if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
            if out is None or not out.inputs[0].is_linked:
                continue
            m["film"] = 1
            surf = out.inputs[0].links[0].from_socket
            if m.name.startswith("film "):             # the shots' own materials: glow and push like the loom's
                def attr(name):
                    s = []
                    for kind in ("GEOMETRY", "INSTANCER"):
                        a = N.new("ShaderNodeAttribute"); a.attribute_name = name; a.attribute_type = kind; s.append(a.outputs["Fac"])
                    q = N.new("ShaderNodeMath"); q.operation = "MAXIMUM"; L.new(s[0], q.inputs[0]); L.new(s[1], q.inputs[1]); return q.outputs[0]
                for name, col, k in (("glow", GOLD, 1.5), ("push", "#D8301F", 1.6)):
                    e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = mats.srgb(col); e.inputs[1].default_value = k; e.label = "film " + name
                    f = N.new("ShaderNodeMath"); f.operation = "MULTIPLY"; f.inputs[1].default_value = .86; L.new(attr(name), f.inputs[0])
                    x = N.new("ShaderNodeMixShader"); L.new(f.outputs[0], x.inputs[0]); L.new(surf, x.inputs[1]); L.new(e.outputs[0], x.inputs[2]); surf = x.outputs[0]
            if surf is not out.inputs[0].links[0].from_socket:
                L.new(surf, out.inputs[0])

    # A dissolve needs a transparent material, which is slow to draw: parts wear it only while they are dissolving.
    @staticmethod
    def _ghost(m):
        g = bpy.data.materials.get(m.name + "~")
        if g is None:
            g = m.copy(); g.name = m.name + "~"; N, L = g.node_tree.nodes, g.node_tree.links
            out = next(n for n in N if n.type == "OUTPUT_MATERIAL" and n.is_active_output); surf = out.inputs[0].links[0].from_socket
            oi = N.new("ShaderNodeObjectInfo"); tr = N.new("ShaderNodeBsdfTransparent"); x = N.new("ShaderNodeMixShader")
            L.new(oi.outputs["Alpha"], x.inputs[0]); L.new(tr.outputs[0], x.inputs[1]); L.new(surf, x.inputs[2]); L.new(x.outputs[0], out.inputs[0])
            g.surface_render_method = "DITHERED"
        return g

    def _dress(self, o, a):
        on = .004 <= a < .999
        if on != bool(o.get("ghost")):
            for s in o.material_slots:
                if s.material and s.material.node_tree:
                    s.material = self._ghost(s.material) if on else bpy.data.materials.get(s.material.name.rstrip("~")) or s.material
            o["ghost"] = on
        o.color[3] = a if on else 1.0

    def fade(self, a, *obs):
        """dissolve objects (Blender objects, or names of L.ob / L.cloud). 0 = gone."""
        for o in obs:
            if isinstance(o, str):
                o = self.L.ob.get(o) or (self.L.cloud[o] if o in self.L.cloud else None)
            if o is None:
                continue
            if hasattr(o, "ob"):
                o = o.ob; md = next((m for m in o.modifiers if m.type == "NODES"), None)
                if md and a >= .004:
                    for n in md.node_group.nodes:
                        if n.type == "OBJECT_INFO" and n.inputs["Object"].default_value:
                            self._dress(n.inputs["Object"].default_value, a)
                        if n.type == "COLLECTION_INFO" and n.inputs["Collection"].default_value:
                            for q in n.inputs["Collection"].default_value.objects:
                                self._dress(q, a)
            if a >= .004: self._dress(o, a)
            o.hide_render = a < .004

    # -- camera
    def cam(self, k, view="main", focus=None, fstop=None, size=None, near=None):
        """k: Cam.key tuple. focus: distance in metres, or a point."""
        c = bpy.data.objects.get("cam_" + view)
        if c is None:
            c = bpy.data.objects.new("cam_" + view, bpy.data.cameras.new("cam_" + view)); self.sc.collection.objects.link(c)
            c.data.sensor_fit = "HORIZONTAL"; c.data.sensor_width = 36
        loc, dist = Cam.solve(k); W, H = size or self.qv["size"]
        if size:                                         # keep `high` for pictures of any shape
            dist *= (W / H) / (16 / 9); at = np.array(k[:3]); loc = tuple(at + (np.array(loc) - at) * (W / H) / (16 / 9))
        c.location = loc
        q = (Vector(k[:3]) - Vector(loc)).to_track_quat("-Z", "Y")
        if abs(k[4]) > 89.5:                             # straight down: the weaver's side is the lower edge
            q = Euler((0, 0, math.radians(k[3]))).to_quaternion()
        c.rotation_euler = (q.to_matrix() @ Matrix.Rotation(math.radians(k[7]), 3, "Z")).to_euler()
        c.data.lens = k[6]; c.data.clip_start, c.data.clip_end = near or self.clip[0], self.clip[1]
        c.data.dof.use_dof = fstop is not None
        if fstop is not None:
            f = focus if isinstance(focus, (int, float)) else dist if focus is None else (Vector(focus) - Vector(loc)).length
            c.data.dof.focus_distance = f; c.data.dof.aperture_fstop = fstop
        self.views[view] = (c, (W, H))
        self._proj[view] = (np.array(loc), np.array(c.rotation_euler.to_matrix()), k[6] / 36.0, W / H)

    def mark(self, name, p, vis=1.0):
        """a 3D point that the overlay may point at."""
        self._marks[name] = (np.asarray(p, float), float(vis))

    TOP = ("Hooks", "Needles", "Springs", "Cards", "Lacing", "CardWires", "NeckCords")
    LOW = ("Warp", "Mails", "Leashes", "Lingoes", "Yarn", "YarnWarp", "YarnWeft")

    def seen(self, top=True, low=True, harness=True):
        """leaves out what the camera cannot see: hidden parts cost nothing."""
        for names, on in ((self.TOP, top), (self.LOW, low), (("Harness",), harness)):
            for n in names:
                if n in self.L.cloud: self.L.cloud[n].ob.hide_render = not on

    def pose(self, P, **kw):
        n, p = split(P); key = (round(P, 6), repr(sorted(kw.items())))
        if key == getattr(self, "_posed", None) and self.set == getattr(self, "_posed_set", None):
            return self.L                                # nothing has moved: do not send it all again
        self._posed, self._posed_set = key, self.set
        return PO.pose(self.L, p, n, **kw)

    # -- one frame
    def do(self, f, pictures=True):
        if self.which(f / FPS) != self.set:
            self.setup(self.which(f / FPS))
        t0 = time.time(); self.views, self._marks, self._proj, self.state = {}, {}, {}, {}
        self.at(f / FPS, f)
        self.tpose += time.time() - t0
        for v, (c, (W, H)) in self.views.items():
            pass
        out = {"f": f, "views": {}, "state": self.state}
        for v, (loc, R, lens, asp) in self._proj.items():
            d = {}
            for n, (p, vis) in self._marks.items():
                q = R.T @ (p - loc)
                if q[2] < -1e-4:
                    d[n] = [round(.5 + lens * q[0] / -q[2], 5), round(.5 - lens * asp * q[1] / -q[2], 5), round(vis, 3), round(-q[2], 4)]
            out["views"][v] = d
        if pictures:
            for v, (c, (W, H)) in sorted(self.views.items(), key=lambda x: x[0] == "main"):
                name = f"{f:05d}.png" if v == "main" else f"{f:05d}_{v}.png"
                still = (getattr(self, "_posed", None), tuple(round(x, 5) for row in c.matrix_basis for x in row), W)      # an inset in which nothing has moved is copied, not drawn again
                old = self._last.get(v)
                if v != "main" and old and still[0] is not None and old[0] == still and old[1].exists():
                    shutil.copyfile(old[1], self.dir / name); continue
                self._last[v] = (still, self.dir / name)
                self.sc.camera = c; r = self.sc.render; r.resolution_x, r.resolution_y = W, H; r.resolution_percentage = 100
                self.on_view(v); LT.pixel_size()
                tmp = self.dir / f"tmp_{name}"
                r.filepath = str(tmp); bpy.ops.render.render(write_still=True); tmp.replace(self.dir / name)
        (self.dir / f"{f:05d}.json").write_text(json.dumps(out, separators=(",", ":")))

    def on_view(self, v): ...


def deck(name):
    return DK.load(str(DECKS / f"{name}.deck.json"))


def uvw(u, v, w):
    """machine-local millimetres -> world metres."""
    return tuple(float(x) for x in D.world(u, v, w))


def bsdf(m):
    """the Principled node of a material (made if there is none)."""
    if m.node_tree is None:
        m.use_nodes = True
    N = m.node_tree.nodes; b = next((n for n in N if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        b = N.new("ShaderNodeBsdfPrincipled"); o = next((n for n in N if n.type == "OUTPUT_MATERIAL"), None) or N.new("ShaderNodeOutputMaterial"); m.node_tree.links.new(b.outputs[0], o.inputs[0])
    return b
