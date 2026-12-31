"""Fast geometry for the thousands of thin parts.

Cloud: rigid copies (hooks, needles, springs, cards ...) = one point mesh + Geometry Nodes instancing; a frame only
       rewrites a few arrays of positions, rotations and scales.
Tubes: threads whose shape changes = one mesh with fixed topology; a frame rewrites the vertex positions.
Per-copy values reach the shaders: attribute "glow" (0..1, warp gold), "push" (0..1, madder), "dim" (0..1, sinks into the dark), "rnd" (0..1, fixed)."""
from __future__ import annotations
import numpy as np
import bpy
from . import mesh as MS

F32 = np.float32
_PROTO = "LoomPrototypes"


def proto_collection(name=_PROTO):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)            # not linked to the scene: only instances are seen
    return c


def _attr(me, name, kind, n):
    a = me.attributes.get(name)
    return a if a is not None else me.attributes.new(name, kind, "POINT")


def _instancer(src):
    """node group: an instance of `src` (object, or a collection picked by index) on every vertex."""
    ng = bpy.data.node_groups.new("Copies " + src.name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    ins = N.new("GeometryNodeInstanceOnPoints")
    def named(name, kind, sock):
        a = N.new("GeometryNodeInputNamedAttribute"); a.data_type = kind; a.inputs["Name"].default_value = name
        out = next(o for o in a.outputs if o.enabled and o.name == "Attribute")
        L.new(out, sock)
    named("rot", "QUATERNION", ins.inputs["Rotation"])
    named("size", "FLOAT_VECTOR", ins.inputs["Scale"])
    named("shown", "BOOLEAN", ins.inputs["Selection"])
    if isinstance(src, bpy.types.Collection):
        ci = N.new("GeometryNodeCollectionInfo")
        ci.inputs["Collection"].default_value = src
        ci.inputs["Separate Children"].default_value = True
        ci.inputs["Reset Children"].default_value = True
        L.new(ci.outputs[0], ins.inputs["Instance"])
        ins.inputs["Pick Instance"].default_value = True
        named("idx", "INT", ins.inputs["Instance Index"])
    else:
        oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = src
        oi.inputs["As Instance"].default_value = True
        L.new(next(o for o in oi.outputs if o.name == "Geometry"), ins.inputs["Instance"])
    L.new(gi.outputs[0], ins.inputs["Points"])
    L.new(ins.outputs[0], go.inputs[0])
    return ng


def for_the_shutter(ob):
    """nothing you can see: Cycles blurs a mesh whose points move from frame to frame only if some modifier bends it. (Cloud has its nodes.)"""
    if bpy.context.scene.render.engine == "CYCLES" and "for the shutter" not in ob.modifiers: q = ob.modifiers.new("for the shutter", "DISPLACE"); q.direction, q.strength, q.mid_level = "X", 1e-7, 0.0


class Cloud:
    def __init__(self, name, src, n, collection, idx=None, seed=0):
        self.n = n
        me = self.me = bpy.data.meshes.new(name)
        me.vertices.add(n)
        for a, k in (("rot", "QUATERNION"), ("size", "FLOAT_VECTOR"), ("glow", "FLOAT"), ("push", "FLOAT"), ("dim", "FLOAT"), ("rnd", "FLOAT"), ("shown", "BOOLEAN"), ("idx", "INT")):
            _attr(me, a, k, n)
        self.ob = bpy.data.objects.new(name, me)
        collection.objects.link(self.ob)
        md = self.ob.modifiers.new("Copies", "NODES"); md.node_group = _instancer(src)
        self.set(rot=np.tile([1, 0, 0, 0], (n, 1)), size=np.ones((n, 3)), glow=np.zeros(n), push=np.zeros(n), dim=np.zeros(n),
                 rnd=np.random.default_rng(seed).random(n), shown=np.ones(n, bool), idx=np.zeros(n, int) if idx is None else idx)

    def set(self, pos=None, **kw):
        me = self.me
        if pos is not None:
            me.vertices.foreach_set("co", np.asarray(pos, F32).ravel())
        for k, v in kw.items():
            a = me.attributes[k]
            prop = "vector" if a.data_type == "FLOAT_VECTOR" else "value"
            dt = {"BOOLEAN": bool, "INT": np.int32}.get(a.data_type, F32)
            a.data.foreach_set(prop, np.ascontiguousarray(v, dtype=dt).ravel())
        me.update()


class Tubes:
    """n tubes of k rings and `sides` corners. update(P [n,k,3]) moves them."""

    def __init__(self, name, n, k, r, sides, mat, collection, closed=False, up=None, flat=1.0, seed=0):
        self.n, self.k, self.r, self.sides, self.closed, self.up, self.flat = n, k, r, sides, closed, up, flat
        me = self.me = bpy.data.meshes.new(name)
        nv = n * k * sides
        me.vertices.add(nv)
        f = MS.sweep_faces(n, k, sides, closed)
        me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
        me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 4, dtype=np.int32))
        me.update(calc_edges=True)
        me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        for a in ("glow", "push", "dim", "rnd"):
            _attr(me, a, "FLOAT", nv)
        _attr(me, "tint", "FLOAT_VECTOR", nv)           # a colour of its own; black = the colour of the material
        _attr(me, "along", "FLOAT_VECTOR", nv)          # (length from the start, angle 0..1, tube number)
        self.values(rnd=np.random.default_rng(seed).random(n))
        from . import mats
        me.materials.append(mats.get(mat))
        self.ob = bpy.data.objects.new(name, me)
        collection.objects.link(self.ob); for_the_shutter(self.ob)
        self._along = False

    def values(self, **kw):
        """one value per tube (n) or per ring (n, k)."""
        for a, v in kw.items():
            v = np.asarray(v, F32)
            if v.ndim == 1:
                v = v[:, None]
            self.me.attributes[a].data.foreach_set("value", np.ascontiguousarray(np.broadcast_to(v[:, :, None], (self.n, self.k, self.sides))).ravel())

    def tint(self, rgb):
        """linear colour per tube (n, 3)."""
        c = np.broadcast_to(np.asarray(rgb, F32)[:, None, :], (self.n, self.k * self.sides, 3))
        self.me.attributes["tint"].data.foreach_set("vector", np.ascontiguousarray(c).ravel())

    def put(self, v):
        """vertices worked out elsewhere: [n, k, sides, 3]."""
        self.me.vertices.foreach_set("co", np.ascontiguousarray(v, dtype=F32).ravel()); self.me.update()

    def update(self, P, r=None):
        P = np.asarray(P, float)
        v, _, _ = _sweep_fast(P, self.r if r is None else r, self.sides, self.closed, self.up, self.flat)
        self.me.vertices.foreach_set("co", v.astype(F32).ravel())
        if not self._along:
            s = np.concatenate([np.zeros((self.n, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
            a = np.empty((self.n, self.k, self.sides, 3), F32)
            a[..., 0] = s[:, :, None]; a[..., 1] = np.arange(self.sides) / self.sides; a[..., 2] = np.arange(self.n)[:, None, None]
            self.me.attributes["along"].data.foreach_set("vector", a.ravel())
            self._along = True
        self.me.update()


def _sweep_fast(P, r, sides, closed, up, flat):
    return MS.sweep(P, r, sides, closed, up, flat)


def quat_y(a):
    a = np.asarray(a, float) / 2
    return np.stack([np.cos(a), 0 * a, np.sin(a), 0 * a], -1)


def quat_x(a):
    a = np.asarray(a, float) / 2
    return np.stack([np.cos(a), np.sin(a), 0 * a, 0 * a], -1)
