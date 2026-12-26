"""Materials, all procedural. Names are API: the app tunes them by name, and set_colour() recolours warp and weft.

Wood reads the vertex attribute "grain" (metres, z along the timber, shifted at random for every timber) and "wear"
(1 on edges). Thread and wire materials read "glow" (gold) and "push" (madder) from their mesh or their instance."""
from __future__ import annotations
import math
import bpy
from .cycle import LOOM
from .nodes import Tree

PAL = LOOM["palette"]


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1.0,)


GOLD, MADDER = srgb("#FFB637"), srgb("#D42A1C")
GLOW_STRENGTH = 2.2


MODE = "procedural"                      # or "tiled": the same materials from baked, repeating images (see tiles.py)
LIGHTMAPS = {}                           # object name -> image with baked light, filled by bake.load_lightmaps()


def silk(h):
    """a silk colour for rendering: a little deeper than on paper, because highlights and the AgX view wash it out;
    blues are lifted towards cyan, or they turn to purple under a warm key."""
    c = srgb(h)[:3]; m = max(max(c), 1e-6)
    c = [(q / m) ** 1.3 * m * .92 for q in c]
    if c[2] > 1.5 * c[0]:
        c = [c[0] * .70, c[1] * 1.55, c[2] * 1.28]
    elif c[0] > c[1] > 3 * c[2]:                  # gold: a little more yellow, its highlights drift to peach otherwise
        c = [c[0], c[1] * 1.13, c[2]]
    return tuple(min(1.0, q) for q in c) + (1.0,)


def get(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    from . import tiles
    make = tiles.maker(name) if MODE == "tiled" and tiles.available(name) else MAKERS[name]
    make(Tree(m.node_tree))
    m.diffuse_color = srgb(VIEW.get(name, "#808080"))
    return m


def _undimmed(t):
    return t.sub(1, t.sat(t.add(t.attr("dim"), t.attr("dim", "INSTANCER"))))


def _state(t, base, strength=GLOW_STRENGTH):
    """mixes the two signal colours into a base colour. -> colour, emission colour, emission strength."""
    g = t.sat(t.add(t.attr("glow"), t.attr("glow", "INSTANCER")))
    p = t.sat(t.add(t.attr("push"), t.attr("push", "INSTANCER")))
    col = t.mix(t.mul(g, .85), base, GOLD); col = t.mix(t.mul(p, .8), col, MADDER)
    em = t.mix(p, GOLD, MADDER)
    lit = _undimmed(t)                                                  # "dim" 0..1 lets single parts sink into the dark
    col = t.gain(col, lit)
    k = t.new("ShaderNodeValue"); k.name = "glow strength"; k.outputs[0].default_value = strength; k["base"] = strength
    return col, em, t.mul(lit, t.mul(t.max(g, t.mul(p, .8)), k.outputs[0]))


def _wood(dark, mid, light, worn, rough=(.36, .62), ring=210.0, wear=.32, dust=0.0, bump=.35):
    def make(t):
        g = t.attr("grain", out="Vector"); w = t.attr("wear")
        x, y, z = t.split(g)
        slow = t.noise(t.xyz(t.mul(x, 5), t.mul(y, 5), t.mul(z, 1.1)), 1, 2, .5, color=True)
        sx, sy, sz = t.split(slow)
        px, py = t.add(x, t.mul(t.sub(sx, .5), .055)), t.add(y, t.mul(t.sub(sy, .5), .055))
        r = t.m("SQRT", t.add(t.mul(px, px), t.mul(py, py)))
        ph = t.add(t.mul(r, ring), t.mul(t.noise(t.xyz(t.mul(x, 30), t.mul(y, 30), t.mul(z, 2.0)), 1, 3), 1.6))
        rings = t.pow(t.fract(ph), 2.2)                                  # slow early wood, sharp dark line
        fibre = t.noise(t.xyz(t.mul(x, 700), t.mul(y, 700), t.mul(z, 9)), 1, 3, .6)
        pores = t.step(t.noise(t.xyz(t.mul(x, 1300), t.mul(y, 1300), t.mul(z, 34)), 1, 1), .60, .72)
        broad = t.noise(t.xyz(t.mul(x, 7), t.mul(y, 7), t.mul(z, .55)), 1, 2)
        tone = t.add(t.mul(broad, .75), t.add(t.mul(fibre, .32), t.mul(rings, -.20)))
        col = t.ramp(tone, [(.18, dark), (.48, mid), (.80, light)])
        col = t.mix(t.mul(pores, .55), col, tuple(q * .25 for q in dark[:3]))
        P = t.pos()
        grime = t.noise(P, 3.2, 4, .6); scuff = t.noise(P, 38, 4, .65)
        col = t.mix(t.step(grime, .52, .78, 0, .55), col, tuple(q * .45 for q in dark[:3]))
        e = t.sat(t.mul(t.pow(w, 1.5), t.step(t.noise(P, 9, 5, .7), .36, .74)))
        col = t.mix(t.mul(e, wear), col, worn)
        ro = t.lerp(t.sat(t.add(t.mul(fibre, .5), t.mul(grime, .5))), rough[0], rough[1])
        ro = t.sub(ro, t.mul(e, .10))
        pol = t.mul(t.attr("polish"), t.step(scuff, .2, .55, .55, 1))      # places rubbed by hands, cloth and shuttle
        col = t.mix(t.mul(pol, .45), col, worn); ro = t.lerp(pol, ro, .24)
        if dust:
            up = t.split(t.new("ShaderNodeNewGeometry").outputs["Normal"])[2]
            du = t.mul(t.sub(1, pol), t.mul(t.step(up, .55, .98), t.step(t.noise(P, 11, 4, .7), .25, .75)))
            col = t.mix(t.mul(du, dust), col, srgb("#9B8F7C")); ro = t.lerp(t.mul(du, dust), ro, .92)
        h = t.add(t.mul(fibre, .5), t.add(t.mul(pores, -.6), t.mul(rings, .3)))
        n = t.bump(h, bump, .0006)
        n = t.bump(t.noise(t.xyz(t.mul(x, 18), t.mul(y, 18), t.mul(z, 6)), 1, 2), .25, .004, n)   # hand-planed surface
        t.finish(Base_Color=col, Roughness=ro, Normal=n, Specular_IOR_Level=.42)
    return make


def _iron(base, rough, bump=.35, rust=.35, edge=.55, along=False, signal=False):
    def make(t):
        P = t.obj(); w = t.attr("wear"); g = t.attr("grain", out="Vector")
        n1 = t.noise(P, 60, 5, .65); n2 = t.noise(P, 9, 3)
        dents = t.voronoi(P, 95, "SMOOTH_F1")
        col = t.mix(t.step(n1, .3, .75), tuple(q * .62 for q in base[:3]), base)
        rs = t.mul(t.step(t.mul(t.add(n2, n1), .5), .50, .68), rust)
        col = t.mix(rs, col, srgb("#5B3A25"))
        e = t.mul(t.pow(w, 1.5), t.step(t.noise(P, 130, 3), .35, .6))
        col = t.mix(t.mul(e, edge), col, srgb("#A9ABAD"))
        ro = t.add(t.lerp(n1, rough[0], rough[1]), t.mul(rs, .25))
        h = t.add(t.mul(dents, .8), t.mul(n1, .5))
        if along:
            x, y, z = t.split(g)
            s = t.noise(t.xyz(t.mul(x, 3000), t.mul(y, 3000), t.mul(z, 14)), 1, 2)
            h = t.mul(s, .6); ro = t.add(ro, t.mul(t.sub(s, .5), .2))
        kw = {}
        if signal:
            col, em, k = _state(t, col, .5)
            kw = dict(Emission_Color=em, Emission_Strength=k)
        t.finish(Base_Color=col, Metallic=t.sub(1.0, t.mul(rs, .8)), Roughness=t.sub(ro, t.mul(e, .12)), Normal=t.bump(h, bump, .0007), **kw)
    return make


def _wire(base, rough):
    def make(t):
        rnd = t.attr("rnd", "INSTANCER")
        n = t.noise(t.v("ADD", t.obj(), t.xyz(t.mul(rnd, 9), t.mul(rnd, 31), 0)), 55, 3)
        col = t.mix(t.step(n, .35, .72), base, tuple(q * .55 for q in base[:3]))
        col = t.gain(col, t.lerp(rnd, .82, 1.12))
        col, em, k = _state(t, col, .55)
        t.finish(Base_Color=col, Metallic=1.0, Roughness=t.lerp(n, *rough), Emission_Color=em, Emission_Strength=k)
    return make


def _thread(base, twist=0.0, rough=.75, strength=GLOW_STRENGTH, silk=False):
    def make(t):
        rnd = t.attr("rnd"); a, b, _ = t.split(t.attr("along", out="Vector"))
        c = t.new("ShaderNodeRGB"); c.name = "colour"; c.outputs[0].default_value = base
        tint = t.attr("tint", out="Vector")
        own = t.mix(t.m("GREATER_THAN", t.v("LENGTH", tint), .0001), c.outputs[0], tint)
        col = t.gain(own, t.lerp(rnd, .84, 1.12))
        nrm = None
        if twist:
            tw = t.sin(t.add(t.mul(a, twist), t.mul(b, 4 * math.pi)))
            col = t.gain(col, t.lerp(t.mul(t.add(tw, 1), .5), .68, 1.05)); nrm = t.bump(tw, .5, .0002)
        lit = _undimmed(t); kw = dict(Specular_IOR_Level=t.mul(lit, .5))
        if silk:                                                  # untwisted filaments that run with the yarn, slightly turning
            ang = t.mul(t.add(b, t.mul(a, 9)), 2 * math.pi)
            fil = t.noise(t.xyz(t.mul(t.cos(ang), 5), t.mul(t.sin(ang), 5), t.add(t.mul(a, 55), t.mul(rnd, 90))), 1, 3, .65)
            col = t.gain(col, t.step(fil, .28, .62, .62, 1.10))
            nrm = t.bump(fil, .35, .00012)
            kw = dict(Specular_IOR_Level=t.mul(lit, .8), Specular_Tint=own, Metallic=t.mul(lit, .18), Sheen_Weight=t.mul(lit, .25), Sheen_Roughness=.35, Sheen_Tint=own, Anisotropic=.6)
            rough_ = t.lerp(fil, rough + .10, rough - .06)
        col, em, k = _state(t, col, strength)
        t.finish(Base_Color=col, Roughness=rough_ if silk else rough, Emission_Color=em, Emission_Strength=k, Normal=nrm, **kw)
    return make


def _plaster(t):
    P = t.pos(); x, y, z = t.split(P)
    a, b, c = t.noise(P, .7, 4, .55), t.noise(P, 5, 5, .6), t.noise(P, 60, 4, .6)
    col = t.ramp(t.add(t.mul(a, .6), t.mul(b, .4)), [(.32, srgb("#B9AC92")), (.50, srgb("#CDC1A9")), (.68, srgb("#DAD0BB"))])
    low = t.mul(t.step(t.add(z, t.mul(t.sub(b, .5), .9)), .15, 1.05, 1, 0), .55)           # rising damp and boots
    col = t.mix(low, col, srgb("#86765E"))
    crack = t.voronoi(t.v("ADD", P, t.v("SCALE", t.noise(P, 2.5, 4, .6, color=True), scale=.5)), .55, "DISTANCE_TO_EDGE")
    ck = t.mul(t.step(crack, 0, .0035, 1, 0), t.step(a, .52, .60))
    col = t.mix(t.mul(ck, .45), col, srgb("#6A5B47"))
    soot = t.step(z, 2.6, 4.3); col = t.mix(t.mul(soot, .22), col, srgb("#7A6E5C"))
    h = t.add(t.add(t.mul(b, 1.0), t.mul(c, .22)), t.mul(ck, -.35))
    t.finish(Base_Color=col, Roughness=.93, Normal=t.bump(h, .45, .012), Specular_IOR_Level=.25)


def _sky(t):
    """evening sky behind the window; its brightness is what one sees, the light comes from the lamps in light.py."""
    x, y, z = t.split(t.pos())
    c = t.ramp(t.step(z, 1.2, 6.0, smooth=False), [(0, srgb("#F6C98E")), (.35, srgb("#F3DDBB")), (1, srgb("#A9C0D6"))])
    e = t.new("ShaderNodeEmission"); t.put(e.inputs[0], c); k = t.value(3.2, "sky strength"); t.put(e.inputs[1], k)
    t.finish(e.outputs[0])


def _roofs(t):
    e = t.new("ShaderNodeEmission"); e.inputs[0].default_value = srgb("#8C7A6C"); e.inputs[1].default_value = .9
    t.finish(e.outputs[0])


def _floor(t):
    g = t.attr("grain", out="Vector"); P = t.pos()
    x, y, z = t.split(g)
    plank = t.white(t.xyz(0, 0, t.floor(t.mul(z, .02))))
    slow = t.noise(t.xyz(t.mul(x, 6), t.mul(y, 6), t.mul(z, .8)), 1, 3, color=True); sx, sy, _ = t.split(slow)
    r = t.m("SQRT", t.add(t.pow(t.add(x, t.mul(sx, .12)), 2), t.pow(t.add(y, t.mul(sy, .10)), 2)))
    rings = t.pow(t.fract(t.mul(r, 95)), 2)
    fibre = t.noise(t.xyz(t.mul(x, 420), t.mul(y, 420), t.mul(z, 6)), 1, 4, .65)
    big = t.noise(P, .8, 4)
    tone = t.add(t.add(t.mul(fibre, .45), t.mul(big, .45)), t.add(t.mul(rings, -.16), t.mul(plank, .14)))
    col = t.ramp(tone, [(.25, srgb("#2C2017")), (.50, srgb("#54402D")), (.78, srgb("#80684C"))])
    dirt = t.step(t.noise(P, 2.2, 6, .65), .48, .72); col = t.mix(t.mul(dirt, .45), col, srgb("#3A2E22"))
    px, py, _ = t.split(P)
    path = t.step(t.v("LENGTH", t.xyz(t.sub(px, .1), t.mul(t.add(py, 1.0), .7), 0)), .3, 1.3, 1, 0)      # polished where the weaver stands
    col = t.mix(t.mul(path, .30), col, srgb("#8A7050"))
    ro = t.sub(t.lerp(fibre, .52, .82), t.mul(path, .14))
    n = t.bump(t.add(t.mul(fibre, .8), t.mul(rings, .4)), .55, .0012)
    t.finish(Base_Color=col, Roughness=ro, Normal=n, Specular_IOR_Level=.35)


def _card(t):
    rnd = t.attr("rnd", "INSTANCER"); oc = t.obj()
    v = t.v("ADD", oc, t.xyz(t.mul(rnd, 17), t.mul(rnd, 71), t.mul(rnd, 37)))
    fib = t.noise(v, 900, 4, .7); blot = t.noise(v, 14, 4, .6); fleck = t.step(t.noise(v, 420, 2), .70, .76)
    col = t.ramp(t.add(t.mul(blot, .8), t.mul(fib, .2)), [(.30, srgb("#947F52")), (.50, srgb("#B9A370")), (.72, srgb("#CBB888"))])
    col = t.gain(col, t.lerp(rnd, .80, 1.08))
    col = t.mix(t.mul(fleck, .5), col, srgb("#6B5232"))
    x, y, z = t.split(oc)
    edge = t.step(t.add(t.abs(z), t.mul(t.sub(blot, .5), .006)), .0255, .0300)
    col = t.mix(t.mul(edge, .40), col, srgb("#6F603C"))
    hand = t.mul(t.step(t.abs(y), .150, .208), t.step(blot, .4, .7)); col = t.mix(t.mul(hand, .35), col, srgb("#6E5534"))
    t.finish(Base_Color=col, Roughness=t.lerp(fib, .55, .8), Normal=t.bump(t.add(fib, t.mul(blot, 2)), .25, .0003), Specular_IOR_Level=.35)


def _brass(t):
    n = t.noise(t.obj(), 70, 4, .6)
    col = t.ramp(n, [(.3, srgb("#6E4F22")), (.52, srgb("#B08336")), (.75, srgb("#D2A654"))])
    col, em, k = _state(t, col, .5)
    t.finish(Base_Color=col, Metallic=1.0, Roughness=t.lerp(n, .42, .22), Emission_Color=em, Emission_Strength=k)


def _glass(t):
    """clear glass; when it glows only its edges light up, so that it stays glass."""
    clear = srgb("#E4EFE8"); col, em, k = _state(t, clear, 1.2)
    lw = t.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .30; edge = t.pow(lw.outputs["Facing"], 2.0)
    t.finish(Base_Color=t.mix(.22, t.gain(clear, _undimmed(t)), col), Roughness=.025, IOR=1.5, Transmission_Weight=.90, Specular_IOR_Level=.7,
             Emission_Color=em, Emission_Strength=t.mul(k, t.add(.05, t.mul(edge, .95))))


def _lead(t):
    n = t.noise(t.obj(), 220, 3)
    col, em, k = _state(t, t.mix(n, srgb("#4A4C52"), srgb("#83868C")), 1.2)
    t.finish(Base_Color=col, Metallic=.85, Roughness=t.lerp(n, .48, .68), Normal=t.bump(n, .3, .0003), Emission_Color=em, Emission_Strength=k)


def _plain(col, rough=.9, met=0.0):
    return lambda t: t.finish(Base_Color=srgb(col), Roughness=rough, Metallic=met)


def _stone(t):
    P = t.pos(); n = t.noise(P, 40, 6, .7)
    t.finish(Base_Color=t.mix(n, srgb("#6E675B"), srgb("#A59D8D")), Roughness=.9, Normal=t.bump(n, .6, .004))


def _paper(t):
    P = t.pos(); n = t.noise(P, 30, 5, .6)
    t.finish(Base_Color=t.mix(t.step(n, .35, .75), srgb("#D9CDAE"), srgb("#EFE6CF")), Roughness=.85, Normal=t.bump(n, .2, .001))


def _flame(t):
    x, y, z = t.split(t.obj())
    c = t.ramp(t.step(z, -.004, .030, smooth=False), [(0, srgb("#FF7A1A")), (.35, srgb("#FFC25E")), (1, srgb("#FFE3A6"))])
    e = t.new("ShaderNodeEmission"); t.put(e.inputs[0], c); e.inputs[1].default_value = 30
    t.finish(e.outputs[0])


def _clear(t):
    """lamp chimney and window panes: nearly invisible glass that lets light through."""
    a, b = t.new("ShaderNodeBsdfTransparent"), t.new("ShaderNodeBsdfGlossy")
    a.inputs[0].default_value = (.95, .97, .95, 1); b.inputs["Roughness"].default_value = .03
    f = t.new("ShaderNodeFresnel"); f.inputs[0].default_value = 1.35
    lp = t.new("ShaderNodeLightPath")
    k = t.mul(t.mul(f.outputs[0], .8), lp.outputs["Is Camera Ray"])
    mx = t.new("ShaderNodeMixShader"); t.put(mx.inputs[0], k)
    t.nt.links.new(a.outputs[0], mx.inputs[1]); t.nt.links.new(b.outputs[0], mx.inputs[2])
    t.finish(mx.outputs[0])


_W = dict(dark=srgb("#1E140C"), mid=srgb("#4A3624"), light=srgb("#6D5136"), worn=srgb("#92764E"))
MAKERS = {
    "walnut": _wood(**_W, dust=.22),
    "wood_light": _wood(srgb("#6E4A26"), srgb("#A2773F"), srgb("#C79F64"), srgb("#DDBB85"), (.32, .5), 260, .5),
    "cut": _wood(srgb("#40301E"), srgb("#614A2E"), srgb("#7C6240"), srgb("#8F7955"), (.55, .75), 330, .2, 0, .2),   # freshly sawn section
    "floor": _floor, "plaster": _plaster,
    "iron": _iron(srgb("#63656A"), (.46, .68)), "knife": _iron(srgb("#8D8E8E"), (.26, .42), .15, .12, .8, True, True),
    "steel": _iron(srgb("#A0A2A4"), (.22, .4), .1, .1), "brass": _brass,
    "wire": _wire(srgb("#8E8C88"), (.24, .42)), "glass": _glass, "lead": _lead,
    "linen": _thread(srgb("#B7A078"), 5200, .8), "rope": _thread(srgb("#97794B"), 420, .85),
    "warp": _thread(silk(PAL["warpGold"]), 0, .34, silk=True), "weft": _thread(silk(PAL["weftBlue"]), 0, .34, silk=True),
    "card": _card, "dark": _plain("#0D0906"), "ink": _plain("#3A2417", .7), "clay": _plain("#8A6248", .42), "stone": _stone, "paper": _paper, "flame": _flame, "sky": _sky, "roofs": _roofs, "clear": _clear,
}
VIEW = {"walnut": "#5A3A24", "wood_light": "#B08A58", "floor": "#6B4F36", "plaster": "#D8D3C4", "brass": "#B58A3C", "iron": "#4A4D52", "knife": "#8A8C8E",
        "wire": "#9A9B9C", "glass": "#CFE3DD", "lead": "#6E7075", "linen": "#C9B58E", "card": "#D9C49A", "rope": "#A98F63", "steel": "#AEB2B5", "dark": "#15100C",
        "cut": "#5C4A31", "warp": "#E3A93B", "weft": "#1D3E73", "stone": "#8F877A", "paper": "#F1ECDD"}


def set_colour(name, hexcol):
    m = get(name)
    m.node_tree.nodes["colour"].outputs[0].default_value = silk(hexcol) if name in ("warp", "weft") else srgb(hexcol)
    m.diffuse_color = srgb(hexcol)


def clear_glass(on=True):
    """EEVEE: true refraction in the mails, for close-ups. It costs an extra pass, so it is off by default. Cycles always refracts."""
    m = get("glass")
    m.use_raytrace_refraction = on; m.thickness_mode = "SLAB"


def set_glow(factor=1.0):
    """scales the light of all glowing threads and wires (1 = as designed)."""
    for m in bpy.data.materials:
        n = m.node_tree.nodes.get("glow strength") if m.node_tree else None
        if n:
            n.outputs[0].default_value = n["base"] * factor


def cloth(image, deck, ends, name="cloth", image_shuttles=None):
    """Woven surface: every crossing drawn from the hole image. -> material.

    UV map "weave": u 0..1 over the ends, v = picks counted from the fell. Values to set per frame: node "pick" (the
    pick at the fell) and node "pixel" (metres covered by one pixel at 1 m from the camera)."""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    t = Tree(m.node_tree)
    uv = t.new("ShaderNodeUVMap", uv_map="weave").outputs[0]
    u, v, _ = t.split(uv)
    fell, skip = t.value(-9, "fell"), t.value(-9, "skip")     # picks; the sheet is invisible before `fell` and before `skip`
    pick = t.value(0, "pick"); pixel = t.value(.0008, "pixel"); pitch = t.value(.0006, "pitch")
    e, q = t.mul(u, ends), t.sub(pick, v)
    ei, qi = t.floor(e), t.floor(q)
    fe, fq = t.sub(t.sub(e, ei), .5), t.sub(t.sub(q, qi), .5)                # -.5 .. .5 inside the crossing
    N = deck.n

    def tex(ex, qx, im=image):
        n = t.new("ShaderNodeTexImage", image=im, interpolation="Closest")
        t.put(n.inputs[0], t.xyz(ex, qx, 0)); return n.outputs[0]
    E0, Q0 = t.div(t.add(ei, .5), ends), t.div(t.add(qi, .5), N)
    se, sq = t.m("SIGN", fe), t.m("SIGN", fq)
    under = t.new("ShaderNodeNewGeometry").outputs["Backfacing"]                # on the lower side everything is the other way round
    hole = lambda ex, qx: t.abs(t.sub(tex(ex, qx), under))
    h = hole(E0, Q0)
    h_q = hole(E0, t.div(t.add(t.add(qi, .5), sq), N))
    h_e = hole(t.div(t.add(t.add(ei, .5), se), ends), Q0)
    ae, aq = t.abs(fe), t.abs(fq)
    # warp on top: round across x, dives in y where the next crossing has weft on top; weft on top: the other way
    dive_w = t.mul(t.step(aq, .12, .5), t.sub(1, h_q)); dive_f = t.mul(t.step(ae, .12, .5), h_e)
    dist = t.new("ShaderNodeCameraData").outputs["View Distance"]
    foot = t.div(t.mul(dist, pixel), pitch)                                    # crossings per pixel
    near = t.step(foot, .30, 1.1, 1, 0)
    # Far away the dives are left out but the roundness of the floats stays: many threads fall into one pixel and spread
    # the highlight ACROSS the thread only. That is what makes satin: a bright band that slides along the warp in a fold.
    nx = t.lerp(h, t.mul(t.mul(t.mul(se, dive_f), .95), near), t.mul(fe, 1.75))
    ny = t.lerp(h, t.mul(fq, 1.75), t.mul(t.mul(t.mul(sq, dive_w), .95), near))
    c_w, c_f = t.new("ShaderNodeRGB"), t.new("ShaderNodeRGB"); c_w.name, c_f.name = "warp colour", "weft colour"
    c_w.outputs[0].default_value, c_f.outputs[0].default_value = silk(deck.warp), silk(deck.shuttles[0]["color"])
    end_v = t.lerp(t.white(t.xyz(ei, 3, 7)), .88, 1.10); pick_v = t.lerp(t.white(t.xyz(5, qi, 11)), .85, 1.12)
    weft = c_f.outputs[0]
    if len(deck.shuttles) > 1:                                                 # weft colour of every pick
        weft = tex(.5, Q0, shuttle_image(deck))
    # a thread that comes up for one crossing only shows as a short oval: its neighbours close over it
    see = t.add(t.mul(h, t.sub(1, t.mul(t.step(aq, .22, .36), t.sub(1, h_q)))), t.mul(t.sub(1, h), t.mul(t.step(ae, .33, .47), h_e)))
    single = t.mul(h, t.sub(1, h_q))                                           # it also lies deeper, in the shade of the floats
    col = t.mix(see, t.gain(weft, pick_v), t.gain(c_w.outputs[0], end_v))
    edge = t.lerp(h, t.max(t.pow(t.mul(aq, 2), 3), t.mul(dive_f, .55)), t.max(t.pow(t.mul(ae, 2), 3), t.mul(dive_w, .55)))
    shade = t.sub(1, t.mul(edge, t.lerp(near, .0, .62)))
    col = t.gain(col, t.mul(t.mul(shade, t.lerp(near, .80, 1.0)), t.sub(1, t.mul(single, .35))))
    nm = t.new("ShaderNodeNormalMap", uv_map="weave")
    t.put(nm.inputs["Color"], t.xyz(t.add(t.mul(nx, .5), .5), t.sub(.5, t.mul(ny, .5)), 1.0))   # v runs against fq
    t.put(nm.inputs["Strength"], t.lerp(near, .60, .85))
    tan = t.new("ShaderNodeTangent", direction_type="UV_MAP", uv_map="weave").outputs[0]
    sheen = t.mix(h, weft, c_w.outputs[0])
    shine, rough = t.value(.22, "silk shine"), t.value(.36, "silk roughness")      # hero silk: about .55 and .27
    t.finish(Base_Color=col, Metallic=shine, Roughness=rough, Normal=nm.outputs[0], Specular_IOR_Level=.8, Specular_Tint=sheen,
             Alpha=t.m("GREATER_THAN", v, t.max(t.sub(fell, .5), skip)),
             Anisotropic=.75, Anisotropic_Rotation=t.mul(t.sub(1, h), .25), Tangent=tan, Sheen_Weight=.2, Sheen_Roughness=.35, Sheen_Tint=sheen)
    return m


def shuttle_image(deck):
    import numpy as np
    im = bpy.data.images.new("cloth_shuttles", 1, deck.n, alpha=False, float_buffer=True, is_data=True)
    c = np.array([silk(s["color"]) for s in deck.shuttles], np.float32)[deck.shuttle]
    im.pixels.foreach_set(c.ravel()); im.update(); im.pack()
    return im
