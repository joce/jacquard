"""Writes app/public/models/: loom.glb, lm_*.webp + lightmaps.json, room.hdr.

  blender -b --factory-startup -P export_glb.py                 geometry, materials, light maps (no GPU needed)
  blender -b --factory-startup -P export_glb.py -- env          room.hdr (GPU, about a minute: use gpu.py)
Needs the images of loomlib/tiles.py and loomlib/bake.py."""
import json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
import numpy as np
from loomlib import bake, build, light, machine as MC, mats, tiles, dims as D

ROOT = Path(r"C:\code\jacquard"); OUT = ROOT / "app" / "public" / "models"; OUT.mkdir(parents=True, exist_ok=True)
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def environment():
    """the room as the moving parts see it: no loom, no disc of the sun, but the sunlit patches on the walls."""
    build.reset(); mats.MODE = "tiled"
    build.build_loom(parts=("room",)); light.workshop_light(); light.settings("CYCLES", 256, (1024, 512))
    bpy.data.objects["Sky"].visible_camera = True
    c = bpy.data.objects.new("Env", bpy.data.cameras.new("Env")); bpy.context.scene.collection.objects.link(c); bpy.context.scene.camera = c
    c.data.type = "PANO"; c.data.panorama_type = "EQUIRECTANGULAR"
    c.location = (0, -.3, 1.8); c.rotation_euler = (math.pi / 2, 0, 0)          # middle of the picture = +Y in Blender = -Z in three.js
    sc = bpy.context.scene; sc.cycles.use_denoising = True
    r = sc.render.image_settings; r.file_format = "HDR"; r.color_mode = "RGB"; sc.view_settings.view_transform = "Raw"; sc.view_settings.look = "None"
    sc.render.filepath = str(OUT / "room.hdr"); bpy.ops.render.render(write_still=True)
    print("ENV", (OUT / "room.hdr").stat().st_size)


def lightmaps():
    nodes, peak = {}, {}
    ims = {}
    for g, (_, names) in bake.GROUPS.items():
        im = bpy.data.images.load(str(bake.DIR / f"{g}.exr")); im.colorspace_settings.name = "Non-Color"
        w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); ims[g] = a.reshape(h, w, 4)[..., :3]
        for n in names: nodes[n] = f"lm_{g}.webp"
    gain = 4.0                                              # brighter texels (window reveal) clip
    for g, a in ims.items():
        q = np.clip(a / gain, 0, 1); q = np.where(q <= .0031308, q * 12.92, 1.055 * np.maximum(q, 1e-9) ** (1 / 2.4) - .055)
        q = q + np.random.default_rng(1).uniform(-.5, .5, q.shape) / 255         # dither against banding
        tiles._save(OUT / f"lm_{g}.webp", q, 94)
    return gain, nodes


def material(name, uses_wear=True):
    """plain glTF material from the repeating images. Colours of the plain ones follow the film's materials."""
    m = bpy.data.materials.new(name + "_x")
    if m.node_tree is None: m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"); nt = m.node_tree
    plain = {"brass": ("#A87E35", 1.0, .34), "dark": ("#0D0906", 0.0, .9), "wire": ("#7E7C78", 1.0, .33), "linen": ("#B7A078", 0, .8), "rope": ("#97794B", 0, .85), "glass": ("#CFE8DE", 0, .08),
             "lead": ("#6A6C72", .85, .58), "card": ("#B8A772", 0, .68), "warp": (mats.PAL["warpGold"], 0, .36), "weft": (mats.PAL["weftBlue"], 0, .36), "paper": ("#E6DBC0", 0, .85),
             "sky": ("#F3DDBB", 0, 1), "roofs": ("#8C7A6C", 0, 1), "flame": ("#FFC25E", 0, 1), "clear": ("#FFFFFF", 0, .05), "cut": ("#5C4A31", 0, .65), "clay": ("#8A6248", 0, .42), "ink": ("#3A2417", 0, .7)}
    if tiles.available(name):
        (su, sv), _, met = tiles.SPEC[name]
        rough = _orm(name, met)
        for kind, im in (("color", tiles.image(name, "color")), ("orm", rough), ("normal", tiles.image(name, "normal"))):
            n = nt.nodes.new("ShaderNodeTexImage"); n.image = im
            if kind == "color":
                nt.links.new(n.outputs[0], b.inputs["Base Color"])
            elif kind == "orm":
                s = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(n.outputs[0], s.inputs[0]); nt.links.new(s.outputs[1], b.inputs["Roughness"]); nt.links.new(s.outputs[2], b.inputs["Metallic"])
            else:
                nm = nt.nodes.new("ShaderNodeNormalMap"); nm.uv_map = "UVMap"; nt.links.new(n.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    else:
        c, met, ro = plain[name]
        b.inputs["Base Color"].default_value = mats.srgb(c); b.inputs["Metallic"].default_value = met; b.inputs["Roughness"].default_value = ro
        if name == "flame": b.inputs["Emission Color"].default_value = mats.srgb(c); b.inputs["Emission Strength"].default_value = 8
        if name in ("glass", "clear"): b.inputs["Alpha"].default_value = .45 if name == "glass" else .12
    return m


def _orm(name, met):
    im = bpy.data.images.get(name + "_orm")
    if im: return im
    src = tiles.image(name, "rough"); w, h = src.size; a = np.empty(w * h * 4, np.float32); src.pixels.foreach_get(a); a = a.reshape(h, w, 4)
    o = np.ones_like(a); o[..., 1] = a[..., 0]; o[..., 2] = met * .95
    im = bpy.data.images.new(name + "_orm", w, h, alpha=False, is_data=True); im.pixels.foreach_set(o.ravel()); im.pack(); return im


def model():
    build.reset(); mats.MODE = "tiled"; MC.SEG, MC.CHAMFER = 8, 0.0
    L = build.build_loom(parts=("room", "loom", "machine", "chain", "linkage", "props"), detail="web")
    for c in list(L.cloud.values()):                         # threads, cards and cords are drawn by the app
        bpy.data.objects.remove(c.ob)
    sc = bpy.context.scene; col = sc.collection
    pr = {"proto_hook": lambda: MC.proto_hook(6), "proto_spring": lambda: MC.proto_spring(4, 8), "proto_mail": MC.proto_mail, "proto_lingo": MC.proto_lingo,
          "proto_card": lambda: MC.card(None, 8), **{f"proto_needle_{r}": (lambda r=r: MC.proto_needle(r, 6)) for r in range(1, 9)}}
    for name, f in pr.items():
        o = bpy.data.objects.get(name)
        if o: bpy.data.objects.remove(o)
        f().object(name, collection=col)
    for n in ("RoomSky", "RoomRoofs", "RoomShell", "PropLampFlame"):
        if n in L.ob: bpy.data.objects.remove(L.ob.pop(n))
    uvs = np.load(bake.DIR / "uv.npz"); tri = {}; vx = {}; new = {}
    for o in [o for o in sc.objects if o.type == "MESH"]:
        me = o.data
        # texture coordinates: metres -> repeats of the image
        uv = me.uv_layers["UVMap"]; u = np.empty(len(me.loops) * 2, np.float32); uv.uv.foreach_get("vector", u); u = u.reshape(-1, 2)
        size = np.ones((len(me.materials), 2))
        for i, m in enumerate(me.materials):
            if m.name in tiles.SPEC: size[i] = tiles.SPEC[m.name][0]
        pi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", pi); lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt)
        u /= size[np.repeat(pi, lt)]; uv.uv.foreach_set("vector", u.astype(np.float32).ravel())
        if o.name in uvs and len(uvs[o.name]) == len(me.loops):
            l = me.uv_layers.get("light") or me.uv_layers.new(name="light"); l.uv.foreach_set("vector", uvs[o.name].ravel())
        # worn edges and polished places as vertex colours: the image is multiplied by them
        w = np.empty(len(me.vertices), np.float32); me.attributes["wear"].data.foreach_get("value", w); pl = np.empty(len(me.vertices), np.float32); me.attributes["polish"].data.foreach_get("value", pl)
        if any(m.name in ("walnut", "wood_light", "floor", "iron") for m in me.materials):
            co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
            var = .5 + .5 * np.sin(co @ (31.0, 47.0, 23.0)) * np.sin(co @ (-13.0, 9.0, 17.0))
            k = np.clip(.74 + .26 * np.maximum(w * (.45 + .55 * var), pl), 0, 1); c = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
            rgba = np.ones((len(k), 4), np.float32); rgba[:, :3] = k[:, None]; c.data.foreach_set("color", rgba.ravel()); me.color_attributes.active_color = c; me.color_attributes.render_color_index = 0
        for i, m in enumerate(list(me.materials)):
            if m.name not in new: new[m.name] = material(m.name)
            me.materials[i] = new[m.name]
        me.calc_loop_triangles(); tri[o.name] = len(me.loop_triangles); vx[o.name] = len(me.vertices)
    for n, m in new.items():
        old = bpy.data.materials.get(n)
        if old: old.name = n + "_film"
        m.name = n
        if tiles.available(n) and n in ("walnut", "wood_light", "floor", "iron"):  # colour attribute into the graph, so that the exporter writes COLOR_0
            nt = m.node_tree; b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"); s = b.inputs["Base Color"].links[0].from_socket
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
            v = nt.nodes.new("ShaderNodeVertexColor"); v.layer_name = "Col"; q = [i for i in mx.inputs if i.type == "RGBA"]
            nt.links.new(s, q[0]); nt.links.new(v.outputs[0], q[1]); nt.links.new(next(o for o in mx.outputs if o.type == "RGBA"), b.inputs["Base Color"])
    print("TRIANGLES", sum(tri.values()), dict(sorted(tri.items(), key=lambda q: -q[1])[:12]))
    path = OUT / "loom.glb"
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_apply=False, export_yup=True, export_animations=False, export_attributes=False, export_tangents=False,
                              export_cameras=False, export_lights=False, export_image_format="WEBP", export_image_quality=88, export_vertex_color="MATERIAL", export_meshopt_compression_enable="raw" not in args)
    gain, nodes = lightmaps()
    nodes = {n: f for n, f in nodes.items() if n in tri}
    (OUT / "lightmaps.json").write_text(json.dumps({"gain": gain, "encoding": "srgb", "nodes": nodes}, indent=1), "utf-8")
    print("GLB %.2f MB" % (path.stat().st_size / 1e6), "objects", len(tri), {p.name: round(p.stat().st_size / 1e3) for p in OUT.glob("lm_*")})


environment() if "env" in args else model()
