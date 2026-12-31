"""Light, camera helpers and render settings: workshop_light(), section_light(), camera(), settings()."""
from __future__ import annotations
import math
import bpy
import numpy as np
from mathutils import Vector
from . import dims as D
from .nodes import Tree

COLL = "Lights"
def bake_probe(n=(14, 14, 10), samples=512, bounces=3):
    """EEVEE only: bakes the bounced light of the room into a grid. Call once, after build, light and a first pose."""
    sc = bpy.context.scene; (x0, x1), (y0, y1), z1 = D.ROOM_X, D.ROOM_Y, D.ROOM_Z
    old = bpy.data.objects.get("Probe")
    if old:
        bpy.data.objects.remove(old)
    d = bpy.data.lightprobes.new("Probe", "VOLUME"); o = bpy.data.objects.new("Probe", d); _coll().objects.link(o)
    o.location = ((x0 + x1) / 2, (y0 + y1) / 2, z1 / 2); o.scale = ((x1 - x0) / 2 - .02, (y1 - y0) / 2 - .02, z1 / 2 - .02)
    for k, v in (("resolution_x", n[0]), ("resolution_y", n[1]), ("resolution_z", n[2]), ("bake_samples", samples), ("capture_world", False), ("capture_indirect", True),
                 ("capture_emission", False), ("surfel_density", 14), ("dilation_threshold", .5), ("normal_bias", .3), ("view_bias", 0.0)):
        if hasattr(d, k):
            setattr(d, k, v)
    sc.render.engine = "BLENDER_EEVEE"
    vl = bpy.context.view_layer; vl.update()
    vl.objects.active = o; o.select_set(True)
    return bpy.ops.object.lightprobe_cache_bake(subset="ALL")


LAMP_AT = (.83, -.60, 1.66)


def clear():
    c = bpy.data.collections.get(COLL)
    if c:
        for o in list(c.objects):
            bpy.data.objects.remove(o)


def _coll():
    c = bpy.data.collections.get(COLL)
    if c is None:
        c = bpy.data.collections.new(COLL)
        bpy.context.scene.collection.children.link(c)
    return c


def kelvin(k):
    """linear RGB of a black body, brightest channel 1."""
    t = k / 100
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -.1332
    g = 99.47 * math.log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -.0755
    b = 255 if t >= 66 else 0 if t <= 19 else 138.52 * math.log(t - 10) - 305.04
    c = np.clip([r, g, b], 0, 255) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    return tuple(float(q) for q in c / c.max())


def lamp(name, kind, loc, target=None, energy=10.0, color=(1, 1, 1), size=.5, size_y=None, spot=None, direction=None, visible=False):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = color
    if kind == "AREA":
        d.shape = "RECTANGLE" if size_y else "SQUARE"; d.size = size
        if size_y: d.size_y = size_y
    elif kind == "SUN":
        d.angle = size
    else:
        d.shadow_soft_size = size
    if kind == "SPOT" and spot:
        d.spot_size, d.spot_blend = spot
    o = bpy.data.objects.new(name, d); o.location = loc
    if target is not None:
        direction = Vector(target) - Vector(loc)
    if direction is not None:
        o.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = visible
    _coll().objects.link(o)
    return o


def world(color=(0, 0, 0), strength=0.0):
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("World"); sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    t = Tree(w.node_tree)
    b = t.new("ShaderNodeBackground"); b.inputs[0].default_value = (*color, 1); b.inputs[1].default_value = strength
    o = t.new("ShaderNodeOutputWorld"); t.nt.links.new(b.outputs[0], o.inputs[0])


# Light that comes back from the walls on to a surface with normal n: AMB[0] + AMB[1] n.x + AMB[2] n.y + AMB[3] n.z
# (radiance of a white surface). bake.use_light() adds it to the materials of the moving parts.
AMB = ((.345, .302, .258), (-.128, -.142, -.160), (-.078, -.072, -.064), (.052, .043, .030))


def haze(density=.03, aniso=.45):
    """a box of dusty air that catches the window light."""
    me = bpy.data.meshes.new("Haze"); ob = bpy.data.objects.new("Haze", me)
    (x0, x1), (y0, y1), z1 = D.ROOM_X, D.ROOM_Y, D.ROOM_Z
    v = [(x, y, z) for x in (x0 + .01, x1 - .01) for y in (y0 + .01, y1 - .01) for z in (.01, z1 - .01)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); me.update()
    m = bpy.data.materials.get("haze") or bpy.data.materials.new("haze")
    if m.node_tree is None:
        m.use_nodes = True
    t = Tree(m.node_tree); n = t.new("ShaderNodeVolumeScatter"); n.name = "haze"
    n.inputs["Color"].default_value = (1, .93, .82, 1)
    n.inputs["Density"].default_value = density; n.inputs["Anisotropy"].default_value = aniso
    o = t.new("ShaderNodeOutputMaterial"); t.nt.links.new(n.outputs[0], o.inputs["Volume"])
    me.materials.append(m); _coll().objects.link(ob); ob.display_type = "WIRE"
    return ob


COOL = ("Griffe", "CardBatten", "Cylinder", "Catch", "Hammer", "TopShaft", "NeedleRack", "Hooks", "Needles", "Springs", "Lingoes", "Shuttle", "Ratchet")


def workshop_light(sun=36.0, sky=1.0, lamp_power=1.0, fill=1.0, volume=0.0, exposure=0.0, rim=1.0):
    """Late sun through the tall window, sky light from the same window, a soft key on the cloth, a warm lamp as an accent,
    and a cool rim that only the iron, hooks and wires receive."""
    clear(); world((.10, .13, .19), .25)
    cy, cz = sum(D.WINDOW_Y) / 2, sum(D.WINDOW_Z) / 2; x = D.ROOM_X[0]
    lamp("Sun", "SUN", (x - 3, cy, cz + 1), energy=sun, color=kelvin(4800), size=math.radians(.6), direction=D.SUN_DIR)
    lamp("Sky", "AREA", (x - .36, cy, cz), energy=250 * sky, color=kelvin(7000), size=1.25, size_y=2.6, direction=(1, .05, -.12))
    lamp("KeySoft", "AREA", (-1.55, -1.75, 2.45), (0, -.1, 1.1), energy=62 * fill, color=kelvin(5300), size=1.1)
    lamp("LampLight", "POINT", LAMP_AT, energy=11 * lamp_power, color=kelvin(2150), size=.025)
    lamp("FillFront", "AREA", (1.9, -3.1, 3.0), (0, .3, 1.6), energy=42 * fill, color=kelvin(4600), size=2.6)
    lamp("RimBack", "AREA", (1.6, 2.7, 3.6), (0, .3, 2.6), energy=34 * fill, color=kelvin(4100), size=1.6)
    if rim:
        o = lamp("RimCool", "AREA", (-1.75, 1.75, 3.55), (0, .3, 2.75), energy=26 * rim, color=kelvin(9500), size=.7)
        c = bpy.data.collections.get("CoolRimReceivers") or bpy.data.collections.new("CoolRimReceivers")
        for q in bpy.context.scene.objects:
            if q.type == "MESH" and q.name.removesuffix("Front") in COOL and q.name not in c.objects:
                c.objects.link(q)
        o.light_linking.receiver_collection = c
    if volume:
        haze(volume)
    look(exposure)


def section_light(target=None, width=.42, key=1.0, exposure=0.0):
    """Darkness around the parts under discussion: a narrow key from the card side, a thin rim from behind, faint fill.

    target: what to light (metres); default the middle of the needles. width: size of the lit field in metres."""
    clear(); world((.0045, .0062, .011), 1.0)
    p = np.array(target if target is not None else (D.OX + .137, D.OY - .17, D.OZ + .235)); w = width
    k = w * w * 5.6
    lamp("Key", "AREA", p + np.array([-1.55, -2.1, 1.45]) * w, p, 44 * k * key, kelvin(3900), w * .55)
    lamp("Rim", "AREA", p + np.array([1.3, 1.9, 1.9]) * w, p, 105 * k * key, kelvin(5800), w * .7)
    lamp("RimLow", "AREA", p + np.array([-1.9, 1.6, -.5]) * w, p, 30 * k * key, kelvin(2900), w * .7)
    lamp("Fill", "AREA", p + np.array([.9, -2.8, -.3]) * w, p, 5 * k * key, kelvin(7000), w * 2.2)
    look(exposure)


def look(exposure=0.0, contrast="AgX - Medium High Contrast"):
    v = bpy.context.scene.view_settings
    v.view_transform = "AgX"; v.exposure = exposure
    for q in (contrast, "Medium High Contrast", "None"):
        try:
            v.look = q; break
        except TypeError:
            pass


def camera(loc, target, lens=50, fstop=None, focus=None, name="Camera"):
    sc = bpy.context.scene
    o = bpy.data.objects.get(name) or bpy.data.objects.new(name, bpy.data.cameras.new(name))
    if o.name not in sc.collection.objects:
        sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c = o.data; c.lens = lens; c.clip_start = .005; c.clip_end = 60; sc.camera = o
    c.dof.use_dof = fstop is not None
    if fstop:
        c.dof.aperture_fstop = fstop
        c.dof.focus_distance = (Vector(focus if focus is not None else target) - Vector(loc)).length
    pixel_size()
    return o


def pixel_size():
    """tells the cloth shaders how large a pixel is. Call after changing lens or resolution (camera() does)."""
    sc = bpy.context.scene; c = sc.camera.data
    p = c.sensor_width / c.lens / (sc.render.resolution_x * sc.render.resolution_percentage / 100)
    for m in bpy.data.materials:
        n = m.node_tree.nodes.get("pixel") if m.node_tree else None
        if n:
            n.outputs[0].default_value = p
    return p


def settings(engine="CYCLES", samples=None, size=(1920, 1080), percent=100, motion_blur=False):
    sc = bpy.context.scene; r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = *size, percent
    r.film_transparent = False; r.use_persistent_data = True; r.use_motion_blur = motion_blur
    r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"; r.image_settings.compression = 15
    if engine == "CYCLES":
        r.engine = "CYCLES"; c = sc.cycles
        p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.refresh_devices()
        for d in p.devices: d.use = d.type == "OPTIX"
        c.device = "GPU"; c.samples = samples or 48; c.use_adaptive_sampling = True; c.adaptive_threshold = .03 if c.samples > 64 else .04; c.adaptive_min_samples = 16
        c.use_denoising = True; c.denoiser = "OPTIX"; c.denoising_input_passes = "RGB_ALBEDO_NORMAL"; c.denoising_prefilter = "FAST"
        c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 3; c.transmission_bounces = 4; c.transparent_max_bounces = 6; c.volume_bounces = 0
        c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 3; c.sample_clamp_direct = 6; c.blur_glossy = 1.0
        c.use_light_tree = True
    else:
        r.engine = "BLENDER_EEVEE"; e = sc.eevee
        e.taa_render_samples = samples or 48; e.use_raytracing = True; e.ray_tracing_method = "SCREEN"
        e.use_shadows = True; e.shadow_ray_count = 1; e.shadow_step_count = 6
        e.volumetric_tile_size = "8"; e.volumetric_samples = 48; e.use_volumetric_shadows = True; e.volumetric_end = 9; e.volumetric_start = .2
        e.use_overscan = True; e.overscan_size = 4
    if sc.camera:
        pixel_size()
    return sc
