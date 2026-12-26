"""A thin layer over shader nodes so that materials can be written as formulas."""
from __future__ import annotations
import bpy


class Tree:
    def __init__(self, nt, clear=True):
        self.nt = nt
        if clear:
            nt.nodes.clear()

    def new(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        elif sock.type == "RGBA" and not isinstance(v, (int, float)):
            sock.default_value = tuple(v) if len(v) == 4 else (*v, 1.0)
        elif sock.type in ("VECTOR", "RGBA") and isinstance(v, (int, float)):
            sock.default_value = (v,) * len(sock.default_value)
        else:
            sock.default_value = v

    # scalars
    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        for s, v in zip(n.inputs, (a, b, c)):
            self.put(s, v)
        return n.outputs[0]

    def add(self, a, b): return self.m("ADD", a, b)
    def sub(self, a, b): return self.m("SUBTRACT", a, b)
    def mul(self, a, b): return self.m("MULTIPLY", a, b)
    def div(self, a, b): return self.m("DIVIDE", a, b)
    def pow(self, a, b): return self.m("POWER", a, b)
    def floor(self, a): return self.m("FLOOR", a)
    def fract(self, a): return self.m("FRACT", a)
    def abs(self, a): return self.m("ABSOLUTE", a)
    def sin(self, a): return self.m("SINE", a)
    def cos(self, a): return self.m("COSINE", a)
    def sat(self, a): return self.m("ADD", a, 0.0, clamp=True)
    def max(self, a, b): return self.m("MAXIMUM", a, b)
    def min(self, a, b): return self.m("MINIMUM", a, b)

    def step(self, a, lo, hi, to0=0.0, to1=1.0, smooth=True):
        n = self.new("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        for s, v in zip(n.inputs, (a, lo, hi, to0, to1)):
            self.put(s, v)
        return n.outputs[0]

    def lerp(self, t, a, b):
        return self.add(a, self.mul(t, self.sub(b, a)))

    # vectors
    def v(self, op, a, b=None, scale=None):
        n = self.new("ShaderNodeVectorMath", operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs["Scale"], scale)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs[0]

    def xyz(self, x=0.0, y=0.0, z=0.0):
        n = self.new("ShaderNodeCombineXYZ")
        for s, q in zip(n.inputs, (x, y, z)):
            self.put(s, q)
        return n.outputs[0]

    def split(self, a):
        n = self.new("ShaderNodeSeparateXYZ"); self.put(n.inputs[0], a)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    # colours
    def mix(self, t, a, b, mode="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        self.put(n.inputs[0], t)
        q = [s for s in n.inputs if s.type == "RGBA"]
        self.put(q[0], a); self.put(q[1], b)
        return next(o for o in n.outputs if o.type == "RGBA")

    def gain(self, col, f):
        n = self.new("ShaderNodeVectorMath", operation="SCALE")
        if isinstance(col, bpy.types.NodeSocket):
            self.nt.links.new(col, n.inputs[0])
        else:
            n.inputs[0].default_value = tuple(col)[:3]
        self.put(n.inputs["Scale"], f)
        return n.outputs[0]

    def ramp(self, t, stops, smooth=False):
        n = self.new("ShaderNodeValToRGB"); r = n.color_ramp
        r.interpolation = "EASE" if smooth else "LINEAR"
        while len(r.elements) < len(stops):
            r.elements.new(1.0)
        for e, (p, c) in zip(r.elements, stops):
            e.position = p; e.color = c if len(c) == 4 else (*c, 1.0)
        self.put(n.inputs[0], t)
        return n.outputs[0]

    # textures: 0..1
    def noise(self, vec, scale=1.0, detail=3.0, rough=.5, dist=0.0, color=False):
        n = self.new("ShaderNodeTexNoise"); self.put(n.inputs["Vector"], vec)
        for k, q in (("Scale", scale), ("Detail", detail), ("Roughness", rough), ("Distortion", dist)):
            self.put(n.inputs[k], q)
        return n.outputs["Color" if color else 0]

    def voronoi(self, vec, scale=1.0, feature="F1", rnd=1.0, out="Distance"):
        n = self.new("ShaderNodeTexVoronoi", feature=feature); self.put(n.inputs["Vector"], vec)
        self.put(n.inputs["Scale"], scale); self.put(n.inputs["Randomness"], rnd)
        return n.outputs[out]

    def white(self, vec):
        n = self.new("ShaderNodeTexWhiteNoise", noise_dimensions="3D"); self.put(n.inputs["Vector"], vec)
        return n.outputs["Value"]

    def attr(self, name, kind="GEOMETRY", out="Fac"):
        n = self.new("ShaderNodeAttribute", attribute_name=name, attribute_type=kind)
        return n.outputs[out]

    def pos(self):
        return self.new("ShaderNodeNewGeometry").outputs["Position"]

    def obj(self):
        return self.new("ShaderNodeTexCoord").outputs["Object"]

    def value(self, v, label=""):
        n = self.new("ShaderNodeValue"); n.outputs[0].default_value = v; n.label = n.name = label or n.name
        return n.outputs[0]

    def bump(self, height, strength=.3, distance=.001, normal=None):
        n = self.new("ShaderNodeBump"); self.put(n.inputs["Height"], height)
        self.put(n.inputs["Strength"], strength); self.put(n.inputs["Distance"], distance)
        if normal is not None:
            self.put(n.inputs["Normal"], normal)
        return n.outputs[0]

    def finish(self, shader=None, **inputs):
        """Principled BSDF with the given inputs (underscores for spaces), wired to the output."""
        if shader is None:
            b = self.new("ShaderNodeBsdfPrincipled")
            for k, q in inputs.items():
                self.put(b.inputs[k.replace("_", " ")], q)
            shader = b.outputs[0]
        o = self.new("ShaderNodeOutputMaterial")
        self.nt.links.new(shader, o.inputs["Surface"])
        return shader
