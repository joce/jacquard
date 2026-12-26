"""Baked light for the parts that never move: everything except the direct sun and the lamp.

bake_light() (minutes, once) writes loomlib/assets/light/: one EXR per group and the texture coordinates.
use_light(L) puts it on a built loom, for EEVEE: Cycles quality for room and timbers at almost no cost.
Unit: scene-linear; reflected radiance = base colour * texel."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import bpy
from . import light, mats
from .nodes import Tree

DIR = Path(__file__).resolve().parent / "assets" / "light"
GROUPS = {"room": (2048, ("RoomWalls", "RoomFloor", "RoomCeiling", "RoomWindow")),
          "loom": (2048, ("LoomFrame", "LoomFrameStand", "LoomFrameStandFront", "BreastBeam", "LeaseRods", "ComberBoard", "Bench", "CardCradle", "CardCradleHigh", "MachineFrame", "MachineFrameFront")),
          "props": (1024, ("PropLamp", "PropWarpBrake", "PropRack", "PropRackCards", "PropTable", "PropQuills", "PropStool", "PropWinder"))}
SOFT = ("Sky", "KeySoft", "FillFront", "RimBack")


def unwrap(obs):
    """one atlas for several objects, in the UV map "light"."""
    vl = bpy.context.view_layer
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in obs:
        me = o.data; uv = me.uv_layers.get("light") or me.uv_layers.new(name="light"); me.uv_layers.active = uv; o.select_set(True)
    vl.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.0028, area_weight=0.0, correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake_light(L, samples=160, groups=None):
    DIR.mkdir(parents=True, exist_ok=True)
    sc = bpy.context.scene; light.settings("CYCLES", samples); c = sc.cycles
    c.use_adaptive_sampling = False; c.max_bounces = 8; c.diffuse_bounces = 6; c.sample_clamp_indirect = 6
    haze = bpy.data.objects.get("Haze")
    if haze: haze.hide_render = True
    lights = [o for o in bpy.data.collections[light.COLL].objects if o.type == "LIGHT"]
    uvs = dict(np.load(DIR / "uv.npz")) if available() else {}
    for g, (size, names) in GROUPS.items():
        if groups and g not in groups:
            continue
        obs = [L.ob[n] for n in names if n in L.ob]
        unwrap(obs)
        im = bpy.data.images.new("bake_" + g, size, size, float_buffer=True, is_data=True)
        for m in {s.material for o in obs for s in o.material_slots}:
            n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; n.name = "BAKE"; m.node_tree.nodes.active = n
        for o in sc.objects: o.select_set(o in obs)
        bpy.context.view_layer.objects.active = obs[0]
        total = 0
        for passes, on in (({"INDIRECT"}, None), ({"DIRECT"}, SOFT)):
            for o in lights: o.hide_render = o.name == "RimCool" or (on is not None and o.name not in on)
            bpy.ops.object.bake(type="DIFFUSE", pass_filter=passes, margin=6, margin_type="EXTEND", use_clear=True)
            a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); total = total + a.reshape(size, size, 4)[..., :3]
        for o in lights: o.hide_render = False
        for m in {s.material for o in obs for s in o.material_slots}:
            m.node_tree.nodes.remove(m.node_tree.nodes["BAKE"])
        total = _denoise(total)
        px = np.ones((size, size, 4), np.float32); px[..., :3] = total; im.pixels.foreach_set(px.ravel())
        r = sc.render.image_settings; r.file_format = "OPEN_EXR"; r.color_mode = "RGB"; r.color_depth = "16"; r.exr_codec = "DWAA"
        im.save_render(str(DIR / f"{g}.exr"), scene=sc); r.file_format = "PNG"
        for o in obs:
            u = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers["light"].uv.foreach_get("vector", u); uvs[o.name] = u.reshape(-1, 2)
        print("light", g, "max", total.max(), "mean", total.mean(), flush=True)
    np.savez_compressed(DIR / "uv.npz", **uvs)
    if haze: haze.hide_render = False


def _denoise(a, r=3, sig=.30):
    """removes speckles (median of 3 x 3), then a small blur among neighbours of similar brightness."""
    a = np.median(np.stack([np.roll(a, (dy, dx), (0, 1)) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]), 0).astype(np.float32)
    for _ in range(2):
        lum = np.log(a.mean(-1) + .004); out = np.zeros_like(a); wsum = np.zeros(a.shape[:2], np.float32)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                b = np.roll(a, (dy, dx), (0, 1)); l = np.roll(lum, (dy, dx), (0, 1))
                w = np.exp(-(dx * dx + dy * dy) / (2 * 1.8 ** 2) - (l - lum) ** 2 / (2 * sig ** 2)).astype(np.float32)
                out += b * w[..., None]; wsum += w
        a = out / wsum[..., None]
    return a


def available():
    return (DIR / "uv.npz").exists()


def use_light(L, bounce=1.0):
    """static parts take their soft light from the bake; the soft lamps then only reach the parts that move."""
    uvs = np.load(DIR / "uv.npz"); done = set()
    for g, (_, names) in GROUPS.items():
        im = bpy.data.images.get("light_" + g)
        if im is None:
            im = bpy.data.images.load(str(DIR / f"{g}.exr")); im.name = "light_" + g; im.colorspace_settings.name = "Non-Color"
        for n in names:
            o = L.ob.get(n)
            if o is None or n not in uvs or len(uvs[n]) != len(o.data.loops):
                if o is not None: print("no baked light for", n)
                continue
            uv = o.data.uv_layers.get("light") or o.data.uv_layers.new(name="light"); uv.uv.foreach_set("vector", uvs[n].ravel())
            for s in o.material_slots:
                if not s.material.name.endswith("@" + g):
                    s.material = _lit(s.material, g, im)
            done.add(o.name)
    dyn = bpy.data.collections.get("SoftLightReceivers") or bpy.data.collections.new("SoftLightReceivers")
    for o in bpy.context.scene.objects:
        if o.type == "MESH" and o.name not in done and o.name not in dyn.objects:
            dyn.objects.link(o)
    for n in SOFT:
        o = bpy.data.objects.get(n)
        if o: o.light_linking.receiver_collection = dyn
    for n in SOFT[2:]:                                      # their part is in the bounce
        o = bpy.data.objects.get(n)
        if o: o.hide_render = True
    light.world((.6, .55, .5), .03)
    for m in {s.material for o in dyn.objects for s in o.material_slots if s.material} | {s.material for c in bpy.data.collections if c.name.startswith("Loom") for o in c.objects if o.type == "MESH" for s in o.material_slots if s.material}:
        _moving(m, bounce)


def _moving(m, bounce):
    """adds the light from the walls to a material of the moving parts (in place, once)."""
    nt = m.node_tree; b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None or "@" in m.name:
        return
    if nt.nodes.get("bounce"):
        nt.nodes["bounce"].outputs[0].default_value = bounce; return
    t = Tree(nt, clear=False); k = t.value(bounce, "bounce")
    n = t.split(t.new("ShaderNodeNewGeometry").outputs["Normal"]); A = light.AMB; v = t.xyz(*A[0])
    for q in range(3):
        v = t.v("ADD", v, t.v("SCALE", A[q + 1], scale=n[q]))
    get = lambda name: (lambda s: s.links[0].from_socket if s.links else (tuple(s.default_value) if s.type == "RGBA" else s.default_value))(b.inputs[name])
    base, ec, es, met = get("Base Color"), get("Emission Color"), get("Emission Strength"), b.inputs["Metallic"].default_value
    if met > .5:                                          # metal: the same light as a dull reflection of the room, a little greyer
        base = t.v("ADD", base, (.055, .052, .048))
    e = t.gain(t.mix(1.0, base, v, "MULTIPLY"), k)
    if not (isinstance(es, float) and es == 0.0):
        e = t.v("ADD", e, t.gain(ec, es))
    t.put(b.inputs["Emission Color"], e)
    for l in list(b.inputs["Emission Strength"].links): nt.links.remove(l)
    b.inputs["Emission Strength"].default_value = 1.0


def _lit(m, g, im):
    k = f"{m.name}@{g}"; c = bpy.data.materials.get(k)
    if c:
        return c
    c = m.copy(); c.name = k; nt = c.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return c
    t = Tree(nt, clear=False)
    tx = t.new("ShaderNodeTexImage", image=im); t.put(tx.inputs[0], t.new("ShaderNodeUVMap", uv_map="light").outputs[0])
    s = b.inputs["Base Color"]; base = s.links[0].from_socket if s.links else tuple(s.default_value)
    met = b.inputs["Metallic"]; k = 1 - (met.default_value if not met.links else .8) * .55       # metals: a rough stand-in for blurred reflections
    t.put(b.inputs["Emission Color"], t.mix(1.0, base, tx.outputs[0], "MULTIPLY")); b.inputs["Emission Strength"].default_value = k
    return c
