"""Repeating textures baked from the procedural materials: much cheaper to render, and what the browser gets.

bake() writes loomlib/assets/tiles/<name>_{color,rough,normal}.webp; maker(name) builds a material from them.
Texture coordinates are UV map "UVMap" in metres (v along the grain)."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import bpy
from .nodes import Tree

DIR = Path(__file__).resolve().parent / "assets" / "tiles"
#            metres u, v      pixels       metallic
SPEC = {"walnut": ((.5, 1.0), (1024, 2048), 0.0), "wood_light": ((.25, .5), (512, 1024), 0.0), "floor": ((.8, 1.6), (1024, 2048), 0.0),
        "plaster": ((2.4, 2.4), (1024, 1024), 0.0), "iron": ((.25, .25), (512, 512), 1.0), "steel": ((.25, .25), (256, 256), 1.0), "knife": ((.12, .24), (512, 512), 1.0),
        "stone": ((.4, .4), (512, 512), 0.0)}
MARGIN = .125
RELIEF = {"iron": 3.0, "steel": 2.0, "knife": 3.0, "stone": 2.0, "plaster": 3.0}      # the baked relief is raised, 8 bits would lose it


def available(name):
    return name in SPEC and (DIR / f"{name}_color.webp").exists()


def _seamless(a):
    for ax in (0, 1):
        a = np.moveaxis(a, ax, 0); n = round(a.shape[0] / (1 + MARGIN)); m = a.shape[0] - n
        w = np.linspace(0, 1, m + 2)[1:-1].reshape(-1, *([1] * (a.ndim - 1))); w = w * w * (3 - 2 * w)
        out = a[:n].copy(); out[:m] = a[:m] * w + a[n:n + m] * (1 - w)
        a = np.moveaxis(out, 0, ax)
    return a


def bake(names=None, samples=16):
    from . import mats
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = False
    DIR.mkdir(parents=True, exist_ok=True)
    mode, mats.MODE = mats.MODE, "procedural"
    for name in names or SPEC:
        (su, sv), (pw, ph), _ = SPEC[name]; W, H = round(pw * (1 + MARGIN)), round(ph * (1 + MARGIN)); U, V = su * (1 + MARGIN), sv * (1 + MARGIN)
        me = bpy.data.meshes.new("tile"); at = np.array([1.9, 2.4, 1.2])
        q = np.array([(0, 0), (U, 0), (U, V), (0, V)])
        me.from_pydata([tuple(at + (a, 0, b)) for a, b in q], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", (q / (U, V)).astype(np.float32).ravel())
        g = me.attributes.new("grain", "FLOAT_VECTOR", "POINT"); g.data.foreach_set("vector", np.column_stack([q[:, 0] - U / 2, 0 * q[:, 0] + .035, q[:, 1] + 3]).astype(np.float32).ravel())
        for a in ("wear", "polish"):
            me.attributes.new(a, "FLOAT", "POINT")
        ob = bpy.data.objects.new("tile", me); sc.collection.objects.link(ob)
        old = bpy.data.materials.get(name)
        if old: old.name = name + "_keep"
        m = mats.get(name); me.materials.append(m)
        im = bpy.data.images.new("bake", W, H, float_buffer=True, is_data=True)
        nd = m.node_tree.nodes.new("ShaderNodeTexImage"); nd.image = im; m.node_tree.nodes.active = nd
        for o in sc.objects: o.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); met = b.inputs["Metallic"]
        for l in list(met.links): m.node_tree.links.remove(l)
        met.default_value = 0.0                         # the diffuse colour pass is empty for metals
        for kind, args in (("color", dict(type="DIFFUSE", pass_filter={"COLOR"})), ("rough", dict(type="ROUGHNESS")), ("normal", dict(type="NORMAL"))):
            bpy.ops.object.bake(margin=0, use_clear=True, **args)
            a = np.empty(W * H * 4, np.float32); im.pixels.foreach_get(a); a = _seamless(a.reshape(H, W, 4)[..., :3])
            if kind == "normal":
                n = a * 2 - 1; n[..., :2] *= RELIEF.get(name, 4.0); n /= np.linalg.norm(n, axis=-1, keepdims=True); a = n * .5 + .5
            if kind == "color":
                a = np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-9) ** (1 / 2.4) - .055)
            _save(DIR / f"{name}_{kind}.webp", a, 92 if kind != "normal" else 90)
        bpy.data.objects.remove(ob); bpy.data.images.remove(im); m.name = name + "_baked_from"; bpy.data.materials.remove(m)
        if old: old.name = name
        print("tile", name, flush=True)
    mats.MODE = mode


def _save(path, a, quality):
    h, w = a.shape[:2]
    im = bpy.data.images.new("save", w, h, alpha=False, is_data=True); im.colorspace_settings.name = "sRGB"
    px = np.ones((h, w, 4), np.float32); px[..., :3] = np.clip(a, 0, 1); im.pixels.foreach_set(px.ravel())
    im.filepath_raw = str(path); im.file_format = "WEBP"; im.save(quality=quality); bpy.data.images.remove(im)


def image(name, kind):
    key = f"{name}_{kind}"
    im = bpy.data.images.get(key)
    if im is None:
        im = bpy.data.images.load(str(DIR / f"{key}.webp")); im.name = key
        im.colorspace_settings.name = "sRGB" if kind == "color" else "Non-Color"
    return im


def maker(name):
    (su, sv), _, met = SPEC[name]

    def make(t):
        from . import mats
        uv = t.new("ShaderNodeUVMap", uv_map="UVMap").outputs[0]
        q = t.v("MULTIPLY", uv, (1 / su, 1 / sv, 0))
        def tex(kind):
            n = t.new("ShaderNodeTexImage", image=image(name, kind)); t.put(n.inputs[0], q); return n.outputs[0]
        col, ro = tex("color"), tex("rough"); P = t.pos()
        nm = t.new("ShaderNodeNormalMap", uv_map="UVMap"); t.put(nm.inputs["Color"], tex("normal")); t.put(nm.inputs["Strength"], 1.0)
        n = t.noise(P, 9, 3, .7); w = t.attr("wear")
        kw = {}
        if name in ("walnut", "wood_light", "floor"):
            worn = mats.srgb("#92764E" if name != "wood_light" else "#DDBB85")
            e = t.mul(t.pow(w, 1.5), t.step(n, .36, .74)); pol = t.attr("polish")
            col = t.gain(col, t.step(t.noise(P, 2.2, 2), .35, .7, 1.12, .72))
            if name != "floor":
                col = t.mix(t.mul(e, .30), col, worn); col = t.mix(t.mul(pol, .4), col, worn); ro = t.lerp(pol, ro, .24)
        elif met:
            e = t.mul(t.pow(w, 1.5), t.step(n, .38, .6)); col = t.mix(t.mul(e, .5), col, mats.srgb("#A9ABAD"))
            if name == "knife":
                col, em, k = mats._state(t, col, .5); kw = dict(Emission_Color=em, Emission_Strength=k)
        elif name == "plaster":
            z = t.split(P)[2]
            col = t.gain(col, t.step(t.noise(P, .7, 3), .3, .7, .86, 1.06))
            col = t.mix(t.mul(t.step(t.add(z, t.mul(t.sub(n, .5), .9)), .15, 1.05, 1, 0), .5), col, mats.srgb("#86765E"))
        t.finish(Base_Color=col, Roughness=ro, Metallic=met * .95, Normal=nm.outputs[0], Specular_IOR_Level=.4 if not met else .5, **kw)
    return make
