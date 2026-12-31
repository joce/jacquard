"""Section through the machine (loomlib saws it open along the first column) with helpers for s05 and s06."""
from .base import *
import bmesh


def section(columns, deck_, rows=None, only=None, one=None, parts=("machine", "hooks", "needles", "chain")):
    """columns: the strip of columns that is built. only: function(column, row) -> bool: which hooks and needles are shown.
    one: this row's knife becomes an object of its own ("GriffeOne"), so that the others can be left out."""
    L = build.build_loom(parts=parts, columns=None if len(columns) == 50 else list(columns), rows=rows, deck=deck_, cutaway=True)
    L.w0 = D.OY + float(D.col_w(columns[0])) * D.MM; mm = D.MM
    for n in ("MachineFrame", "CardBatten", "NeedleRack"):
        if n in L.ob:
            L.ob[n].hide_render = True
    if one:
        o = L.ob["Griffe"]; c = o.copy(); c.data = o.data.copy(); o.users_collection[0].objects.link(c); c.name = "GriffeOne"
        u0 = float(D.row_u(one)) - 16; u1 = u0 + 18
        for q, inside in ((o, False), (c, True)):
            bm = bmesh.new(); bm.from_mesh(q.data)
            k = lambda f: u0 <= (f.calc_center_median().x + o.location.x - D.OX) / mm <= u1
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if k(f) != inside], context="FACES"); bm.to_mesh(q.data); bm.free()
        c.parent = o; c.matrix_parent_inverse = Matrix.Identity(4); c.location = (0, 0, 0); L.ob["GriffeOne"] = c
    L.shown = np.ones(len(L.hook_n), bool)
    if only:
        L.shown = np.array([only(int(c), int(r)) for c, r in zip(L.hook_c, L.hook_r)])
        for n in ("Hooks", "Needles", "Springs"):
            L.cloud[n].set(shown=L.shown)
    return L


def thicken(name, by):
    """makes a wire prototype thicker by `by` metres on every side (teaching sections only)."""
    me = bpy.data.objects[name].data
    n = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("normal", n)
    v = np.empty_like(n); me.vertices.foreach_get("co", v); me.vertices.foreach_set("co", v + n * by); me.update()


def tint(name, rgb, spec=None):
    """multiplies the colour of one of the loom's materials (and of its tiled or ghost variants) in this file only."""
    for m in bpy.data.materials:
        if m.node_tree is None or m.name.split("@")[0].split("~")[0].split(".")[0].split(" ")[0] != name: continue
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b is None: continue
        N, L = m.node_tree.nodes, m.node_tree.links; i = b.inputs["Base Color"]
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1
        A_, B_, R_ = [q for q in x.inputs if q.type == "RGBA"][0], [q for q in x.inputs if q.type == "RGBA"][1], [q for q in x.outputs if q.type == "RGBA"][0]
        if i.is_linked: L.new(i.links[0].from_socket, A_)
        else: A_.default_value = i.default_value
        B_.default_value = (*rgb, 1); L.new(R_, i)
        if spec is not None: b.inputs["Specular IOR Level"].default_value = spec


def flat(name, hexcol, metal=0.0, rough=.5):
    """a plain material of the shots' own; the name must begin with "film "."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); b = bsdf(m)
    b.inputs["Base Color"].default_value = mats.srgb(hexcol); b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    return m
