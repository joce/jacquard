"""The weaver, from the knees down: the right foot works the pedal, the left one stands on the floor.

    from loomlib import weaver
    L = build.build_loom(...); weaver.build(L); ...light...       # before or after bake.use_light(L)
    pose.pose(L, phase, pick); weaver.pose(L, running_phase, take="s05", t=seconds)      # or weaver.pose(L, phase), pick=n

Two objects, L.ob["WeaverFoot"] (works the pedal) and L.ob["WeaverStill"]. L.show("Weaver*", on=False) hides both.
The thighs END in open tubes at the hip (y -.85 to -1.05, z .75 to 1.0). HIDE BOTH LEGS in every view that sees that place:
the wide workshop view, the whole loom, anything on the cloth, the shed or the breast beam from the weaver's side, and any
side view that shows the seat of the bench. In views from behind, hide the bench as the shots do. They are made for views of the pedal, whose upper edge lies below the hips.

How it moves (weaver_act.py): the bar follows the loom exactly, the body leads it. The leg gathers before the press, the
ankle gives as the load comes on and pushes through, the pelvis drops and turns with it, everything overshoots a little and
settles; the heel lifts inside the open clog; the left leg takes the balance; no two picks are quite the same.
The contact is never at stake: the wooden sole is a cylinder of radius ROCK under the ball of the foot and ROLLS on the flat
top of the foot bar (weaver_geo.foot_frame), so it can neither slide, float nor sink in.
The trousers are a cloth simulation through time, baked with the acting for each scene (weaver_bake.py, assets/weaver/*.npz)
and kept as folds on the bent leg; any moment can be drawn alone and in any order, also the moments inside one shutter.
If a scene is retimed, bake it again: uv run python loomlib/weaver_bake.py s05   (pose() says when that is needed)."""
from __future__ import annotations
import fnmatch, math
from pathlib import Path
import numpy as np
import bpy
from mathutils import noise as MN, Vector
from . import cycle, dims as D, mats, weaver_act as ACT
from .nodes import Tree
from .weaver_geo import *
from .weaver_geo import _leg_radii, _tube, _rz, _rot_x

TAKES = Path(__file__).resolve().parent / "assets" / "weaver"
srgb = mats.srgb

# ---- solids from distance fields ---------------------------------------------------------------------------------
def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def _metric(F, h):
    """any smooth implicit function -> nearly a distance close to its surface."""
    g = np.gradient(F, h); return F / np.maximum(np.sqrt(g[0] ** 2 + g[1] ** 2 + g[2] ** 2), 1e-3)


def _sample(F, lo, h, p):
    q = (p - lo) / h; i = np.clip(np.floor(q).astype(int), 0, np.array(F.shape) - 2); t = q - i; out = 0
    for c in np.ndindex(2, 2, 2):
        w = np.prod(np.where(np.array(c), t, 1 - t), 1); out = out + w * F[i[:, 0] + c[0], i[:, 1] + c[1], i[:, 2] + c[2]]
    return out


def solid(F, lo, h, polish=4):
    """surface nets: field on a grid (negative inside) -> vertices, quads wound outwards."""
    F = F.astype(float); s = F < 0; n = np.array(F.shape) - 1
    acc = np.zeros((*n, 3)); cnt = np.zeros(n)
    cut = lambda a, c: a[c[0]:a.shape[0] - 1 + c[0], c[1]:a.shape[1] - 1 + c[1], c[2]:a.shape[2] - 1 + c[2]]
    for ax in range(3):
        for c in np.ndindex(2, 2, 2):
            if c[ax]: continue
            e = list(c); e[ax] = 1; a, b = cut(F, c), cut(F, e); x = (a < 0) != (b < 0)
            t = np.where(x, a / np.where(x, a - b, 1), 0); p = np.zeros((*n, 3)); p += c; p[..., ax] = t
            acc += p * x[..., None]; cnt += x
    on = cnt > 0; idx = np.full(n, -1); idx[on] = np.arange(on.sum())
    v = lo + h * (np.argwhere(on) + acc[on] / cnt[on][:, None]); Q = []
    for ax in range(3):
        b, c = (ax + 1) % 3, (ax + 2) % 3
        A = np.moveaxis(s, (ax, b, c), (0, 1, 2)); I = np.moveaxis(idx, (ax, b, c), (0, 1, 2))
        x = A[:-1, 1:-1, 1:-1] != A[1:, 1:-1, 1:-1]; k = np.argwhere(x) + (0, 1, 1); i, j, l = k.T
        q = np.stack([I[i, j - 1, l - 1], I[i, j, l - 1], I[i, j, l], I[i, j - 1, l]], 1); f = ~A[i, j, l]
        q[f] = q[f][:, ::-1]; Q.append(q)
    g = np.gradient(F, h)
    for _ in range(polish):                          # pull the vertices exactly on to the surface
        G = np.stack([_sample(q, lo, h, v) for q in g], 1); d = _sample(F, lo, h, v)
        v = v - G * (np.clip(d, -h, h) / np.maximum((G ** 2).sum(1), .05))[:, None]
    return v, np.vstack(Q)


def _grid(lo, hi, h):
    ax = [np.arange(a, b + h, h) for a, b in zip(lo, hi)]; return np.array(lo, float), np.meshgrid(*ax, indexing="ij")


def _fbm(p, scale, seed=0.0, octaves=3):
    o = Vector((seed, 1.7 * seed, -seed)); return np.array([MN.fractal(Vector(q) * scale + o, .6, 2.0, octaves) for q in p.tolist()])


# ---- the clog ----------------------------------------------------------------------------------------------------
def _sole(y):
    """height of the underside along the foot: rolling part, hollow under the arch, heel block."""
    r = ROCK - np.sqrt(np.maximum(ROCK ** 2 - y ** 2, 1e-6))
    arch = table(y, [(-.20, .0010), (-.185, 0), (-.122, 0), (-.112, .010), (-.100, .0165), (-.080, .0175), (-.060, .0115), (-.045, .0070), (.2, .0070)])
    return np.where(y > -.045, r, np.where(y > -.060, np.maximum(arch, r), arch))


def clog(h=.0016):
    lo, (x, y, z) = _grid((-.064, -.212, -.010), (.064, .134, .140), h)
    y1 = y[0, :, 0]; c = lambda f: f[None, :, None]
    cx = c(table(y1, [(-.2, .000), (-.10, .001), (0, .000), (.06, -.006), (.13, -.013)]))
    w = c(table(y1, [(-.215, .0385), (-.145, .0385), (-.11, .0375), (-.065, .0370), (-.02, .0455), (.02, .0505), (.05, .0465), (.080, .0335), (.104, .0190), (.118, .0095), (.124, .002)]))
    top = c(table(y1, [(-.2, .150), (-.09, .140), (-.055, .118), (-.02, .096), (.02, .080), (.06, .066), (.095, .056), (.118, .050), (.125, .046)]))
    bot = c(_sole(y1))
    t = np.clip((z - bot) / (top - bot), -.3, 1.3)
    side = np.where(t < .34, 1 - .20 * ((.34 - t) / .34) ** 2, 1.0)                     # sides lean in towards the sole
    q = np.abs(x - cx) / (w * side); up = np.clip((t - .42) / .58, 0, 2)
    body = _metric(np.sqrt((q ** 2.4 + up ** 2.6) + 1e-9) - 1, h)
    back = _metric(np.sqrt((x / .0425) ** 2 + (np.minimum(y + .148, 0) / (.0510 + .05 * (z - .04))) ** 2 + 1e-9) - 1, h)
    body = smax(body, np.where(y < -.148, back, -.03), .006)                                    # round heel
    F = smax(body, bot - z, .0055)
    F = smax(F, (y - .121) * .9, .010)
    inner = smax(body + .0095, .021 + np.maximum(0, y + .02) * .10 - z, .012); inner = smax(inner, y - .070, .02)
    F = smax(F, -inner, .003)
    rim = c(table(y1, [(-.2, .083), (-.17, .076), (-.12, .068), (-.075, .073), (-.045, .086), (-.030, .098), (-.022, .13), (.2, .3)]))
    F = smax(F, _metric(z - rim, h), .0045)
    v, f = solid(F, lo, h)
    lap = sum(np.gradient(np.gradient(F, h, axis=a), h, axis=a) for a in range(3)); wear = np.clip((_sample(lap, lo, h, v) - 90) / 260, 0, 1)
    # knife facets, dents and knocks; the rolling part of the sole stays true
    a = v.copy(); under = (v[:, 2] < _sole(v[:, 1]) + .004)
    n = unit(np.stack([_sample(g, lo, h, v) for g in np.gradient(F, h)], 1)); cells = np.array([MN.voronoi(Vector((p[0] * 46, p[1] * 22, p[2] * 46)))[0][:2] for p in v.tolist()])
    dent = -.0009 * np.clip(1 - cells[:, 0] * 1.5, 0, 1) + .0004 * _fbm(v, 24, 3, 2) - .0060 * np.clip(_fbm(v, 90, 9, 2) - .40, 0, 1) * (.15 + wear)
    rl = table(v[:, 1], [(-.2, .083), (-.17, .076), (-.12, .068), (-.075, .073), (-.045, .086), (-.030, .098), (-.022, .13), (.2, .3)])
    dent = dent - .0009 * np.exp(-((v[:, 2] - rl + .0125) / .0011) ** 2)                      # a line cut along the opening
    v = v + n * (dent * ~under)[:, None]
    ball = under & (np.abs(a[:, 1]) < .043) & (n[:, 2] < -.93); v[ball, 2] = _sole(v[ball, 1])
    return v, f, wear, np.abs(n[:, 1])


# ---- leg and stocking --------------------------------------------------------------------------------------------
def stocking(h=.0022):
    lo, (x, y, z) = _grid((-.075, -.225, .012), (.075, .070, .455), h); z1 = z[0, 0, :] - ANKLE[2]
    rx, ry, cy = [q[None, None, :] for q in _leg_radii(z1)]
    e = np.sqrt((x / rx) ** 2 + ((y - ANKLE[1] - cy) / ry) ** 2 + 1e-9); F = _metric(e - 1, h); F = np.maximum(F, .075 - z)
    F = smax(F, .088 - z, .02)
    heel = _metric(np.sqrt((x / .0290) ** 2 + ((y + .151) / .0340) ** 2 + ((z - .062) / .042) ** 2 + 1e-9) - 1, h)
    a, b = np.array([0, -.118, .084]), np.array([-.002, .035, .046]); d = b - a; p = np.stack([x, y, z], -1) - a; t = np.clip(p @ d / (d @ d), 0, 1)
    foot = np.linalg.norm((p - t[..., None] * d) * (.96, 1, 1.0), axis=-1) - lerp(t, .0335, .0225)
    F = smin(smin(F, heel, .022), foot, .030)
    v, f = solid(F, lo, h, 3); k = v[:, 2] - ANKLE[2]
    n = unit(np.stack([_sample(g, lo, h, v) for g in np.gradient(F, h)], 1)); an = np.arctan2(v[:, 0], v[:, 1] - ANKLE[1])
    # the stocking has slipped: soft rolls round the ankle, lying aslant, none of them all the way round
    nz = _fbm(v * (1, 1, .6), 17, 5, 2); where = table(k, [(-.05, 0), (-.018, .55), (.02, 1), (.075, .85), (.12, .35), (.17, .05), (.4, 0)])
    roll = 0
    for per, slant, ph, amp in ((.026, 1.5, .3, 1.0), (.019, -2.0, 2.2, .55), (.043, 1.0, 4.0, .9)):
        s = np.sin(2 * math.pi * k / per + slant * np.sin(an + ph) + 3.6 * nz + ph); keep = np.clip(.5 + .75 * np.sin(an * 1 + ph * 2.1 + k * 40) + .5 * nz, 0, 1)
        roll = roll + amp * keep * (1 - np.sqrt(1 - .985 * (.5 + .5 * s))) ** 1.0
    v = v + n * (.0008 + .0036 * where * roll + .0007 * nz)[:, None]
    return v, f


def _tube_faces(rows, start=0, NU=NU):
    i, j = [q.ravel() for q in np.meshgrid(np.arange(rows - 1), np.arange(NU), indexing="ij")]; j1 = (j + 1) % NU
    return start + np.stack([i * NU + j, (i + 1) * NU + j, (i + 1) * NU + j1, i * NU + j1], 1)


def _finer(d):
    """simulated folds [k, CV * CU, 3] -> drawn cloth: the points between by cubic interpolation, closed round the leg."""
    d = d.reshape(len(d), CV, CU, 3)
    for _ in range(1):                               # heavy cloth: no wrinkles as small as the threads of the simulation
        q = np.concatenate([d[:, :1], d, d[:, -1:]], 1); d = (q[:, :-2] + 2 * q[:, 1:-1] + q[:, 2:]) / 4
    d = (np.roll(d, 1, 2) + 2 * d + np.roll(d, -1, 2)) / 4
    mid = lambda a, b, c, e: (9 * (b + c) - a - e) / 16
    r = lambda k: np.roll(d, -k, 2); x = np.stack([d, mid(r(-1), d, r(1), r(2))], 3).reshape(len(d), CV, NU, 3)
    q = np.concatenate([2 * x[:, :1] - x[:, 1:2], x, 2 * x[:, -1:] - x[:, -2:-1]], 1); out = np.empty((len(d), NV, NU, 3), np.float32)
    out[:, ::2] = x; out[:, 1::2] = mid(q[:, :-3], q[:, 1:-2], q[:, 2:-1], q[:, 3:]); return out.reshape(len(d), -1, 3)


# ---- stored performances -----------------------------------------------------------------------------------------
class Take:
    """one piece of acting: the channels of weaver_act and the folds of the trousers, RATE samples a second.
    Any moment can be asked for in any order; between the samples a cubic curve runs, so speed is continuous too."""

    def __init__(self, name):
        z = np.load(TAKES / f"{name}.npz"); self.name, self.t0, self.rate, self.loop = name, float(z["t0"]), float(z["rate"]), float(z["loop"]); self.P = z["P"]; self.ch = z["ch"].astype(float); self.n = len(self.ch)
        self.cloth = {s: (z[f"{s}_mean"].astype(np.float32) * 1e-5, z[f"{s}_basis"].astype(np.float32) * z[f"{s}_scale"][:, None], z[f"{s}_c"].astype(np.float32)) for s in "RL" if f"{s}_c" in z}

    def weights(self, t):
        x = (t - self.t0) * self.rate
        if self.loop: x %= self.n; i = int(x); u = x - i; k = np.arange(i - 1, i + 3) % self.n
        else: x = min(max(x, 0.0), self.n - 1.0); i = min(int(x), self.n - 2); u = x - i; k = np.clip(np.arange(i - 1, i + 3), 0, self.n - 1)
        return k, np.array([-.5 * u + u * u - .5 * u ** 3, 1 - 2.5 * u * u + 1.5 * u ** 3, .5 * u + 2 * u * u - 1.5 * u ** 3, -.5 * u * u + .5 * u ** 3])

    def at(self, t):
        """channels (dict) and the folds of each leg at time t."""
        k, w = self.weights(t); q = dict(zip(ACT.NAMES, w @ self.ch[k])); return q, {s: m + (w.astype(np.float32) @ c[k]) @ B for s, (m, B, c) in self.cloth.items()}

    def fits(self, t, phase):
        """does the scene still run as it did when this was baked? (whole picks do not matter)"""
        k, w = self.weights(t); d = float(w @ self.P[k]) - phase; return abs(d - round(d)) < .02


_TAKES = {}


def _load(name):
    if name not in _TAKES: _TAKES[name] = Take(name)
    return _TAKES[name]


# ---- materials ---------------------------------------------------------------------------------------------------
def _material(name, make):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        if m.node_tree is None: m.use_nodes = True
        make(Tree(m.node_tree))
    return m


def _wool(t):
    """fulled grey-brown wool, years old: light and dark hairs carded together, a diagonal weave half lost in the nap, paler and
    smoother over the knee and along the edge of the hem, dust from the floor below, small creases that never went away."""
    x, y, z = t.split(t.attr("rest", out="Vector")); hem = t.attr("hem"); lit = t.attr("lit"); fold = t.attr("fold")
    ang = t.m("ARCTAN2", x, t.sub(y, ANKLE[1])); u = t.mul(ang, .082); P = t.xyz(x, y, z)
    tw = t.sin(t.mul(t.add(u, z), 2 * math.pi / .0024)); slub = t.noise(t.xyz(t.mul(u, 1100), t.mul(z, 90), 0), 1, 2); pick = t.noise(t.xyz(t.mul(u, 80), t.mul(z, 1000), 3), 1, 2)
    hair = t.noise(P, 1500, 2, .8); fuzz = t.noise(P, 420, 4, .7); big = t.noise(P, 11, 4, .6); mid = t.noise(P, 48, 4, .65); dust = t.noise(P, 30, 5, .7)
    col = t.ramp(t.add(t.mul(big, .55), t.mul(mid, .45)), [(.30, srgb("#2F2A23")), (.50, srgb("#403A30")), (.72, srgb("#524A3E"))])
    col = t.gain(col, t.lerp(t.step(hair, .30, .72), .58, 1.46)); col = t.gain(col, t.mul(t.lerp(slub, .84, 1.17), t.lerp(pick, .88, 1.13))); col = t.gain(col, t.add(.97, t.mul(tw, .055)))
    knee = t.mul(t.step(t.abs(t.sub(z, KNEE)), .03, .13, 1, 0), t.step(t.sub(y, ANKLE[1]), .01, .07)); col = t.mix(t.mul(knee, t.lerp(mid, .10, .42)), col, srgb("#6F695D"))      # the knee, rubbed pale
    col = t.gain(col, t.lerp(t.step(fold, -.25, .45), .72, 1.18))                                                         # crests catch the wear, hollows keep the dirt
    low = t.mul(t.step(z, HEM, HEM + .17, 1, 0), t.step(dust, .38, .72)); col = t.mix(t.mul(low, .46), col, srgb("#756D5F"))
    lint = t.step(t.noise(P, 260, 1), .80, .83); col = t.mix(t.mul(lint, .35), col, srgb("#A8A296"))
    st = t.mul(t.step(t.abs(t.sub(hem, .0235)), .0006, .0012, 1, 0), t.step(t.abs(t.sub(t.fract(t.add(t.mul(ang, 58 / (2 * math.pi)), t.mul(mid, .5))), .5)), .12, .20, 1, 0))      # small stitches of the needle
    fold_ = t.step(hem, .0250, .0290, 1, 0); dip = t.step(t.abs(t.sub(hem, .0245)), .001, .006, 1, 0); edge = t.step(hem, .0, .0035, 1, 0)
    seam = t.step(t.abs(t.sub(t.abs(ang), math.pi / 2)), .008, .030, 1, 0)                                     # seams on both sides of the leg
    col = t.gain(col, t.sub(1, t.mul(dip, .16))); col = t.gain(col, t.sub(1, t.mul(seam, .20))); col = t.mix(t.mul(st, .55), col, srgb("#23211E")); col = t.mix(t.mul(edge, t.lerp(mid, .15, .75)), col, srgb("#8B8374"))
    n = t.bump(t.add(t.add(t.mul(tw, .22), t.mul(fuzz, 1.2)), t.add(t.mul(slub, .8), t.add(t.mul(pick, .6), t.mul(hair, .7)))), .55, .0006)
    n = t.bump(t.add(t.sub(t.mul(fold_, .8), t.add(t.mul(st, .9), t.mul(dip, .7))), t.mul(seam, -.9)), .7, .0014, n)
    ridge = t.abs(t.sub(t.noise(t.xyz(t.mul(x, 1), t.mul(y, 1), t.mul(z, 1.9)), 38, 3, .55), .5)); n = t.bump(t.add(t.mul(ridge, 1.6), t.mul(mid, .8)), .55, .0032, n)      # creases that stayed
    t.finish(Base_Color=t.gain(col, lit), Roughness=.96, Normal=n, Specular_IOR_Level=.10, Sheen_Weight=.20, Sheen_Roughness=.45, Sheen_Tint=srgb("#A9A294"))


def _knit(t):
    x, y, z = t.split(t.attr("rest", out="Vector")); P = t.xyz(x, y, z); lit = t.attr("lit")
    ang = t.m("ARCTAN2", x, t.sub(y, ANKLE[1])); w = t.mul(ang, 92 / (2 * math.pi)); a = t.abs(t.sub(t.fract(w), .5))
    row = t.add(t.mul(z, 1 / .0024), t.mul(a, 1.2)); loop = t.mul(t.add(t.sin(t.mul(row, 2 * math.pi)), 1), .5); wale = t.sub(1, t.pow(t.mul(a, 2), 2.0))
    big = t.noise(P, 16, 4, .6); fuzz = t.noise(P, 520, 3, .7); dirt = t.noise(P, 30, 5, .7)
    col = t.ramp(t.add(t.mul(big, .7), t.mul(fuzz, .3)), [(.30, srgb("#4E473C")), (.52, srgb("#6F675A")), (.76, srgb("#8C8372"))])
    col = t.gain(col, t.mul(t.lerp(wale, .60, 1.06), t.lerp(loop, .84, 1.05)))
    col = t.mix(t.mul(t.step(z, .10, .22, 1, 0), t.mul(t.step(dirt, .40, .68), .5)), col, srgb("#54432F"))
    n = t.bump(t.add(t.add(wale, t.mul(loop, .45)), t.mul(fuzz, .5)), .75, .0009)
    t.finish(Base_Color=t.gain(col, lit), Roughness=.95, Normal=n, Specular_IOR_Level=.12, Sheen_Weight=.30, Sheen_Roughness=.5, Sheen_Tint=srgb("#B9B09C"))


def _sabot(t):
    """willow or poplar, once pale, grey with years of handling: long quiet grain, dirt in the hollows, edges rubbed bright."""
    x, y, z = t.split(t.attr("grain", out="Vector")); w = t.attr("wear"); P = t.xyz(x, y, z)
    slow = t.noise(t.xyz(t.mul(x, 14), t.mul(y, 14), t.mul(z, 4)), 1, 2, .5, color=True); a, b, _ = t.split(slow)
    px, py = t.add(x, t.mul(a, .030)), t.add(y, t.mul(b, .030)); rad = t.m("SQRT", t.add(t.mul(px, px), t.mul(py, py)))
    ring = t.pow(t.fract(t.mul(rad, 135)), 3.0)
    fibre = t.noise(t.xyz(t.mul(x, 380), t.mul(y, 380), t.mul(z, 8)), 1, 4, .6); pores = t.step(t.noise(t.xyz(t.mul(x, 900), t.mul(y, 900), t.mul(z, 40)), 1, 1), .62, .74)
    end = t.step(t.attr("hem"), .35, .85)                                  # end grain at heel and toe: quiet, only the rings show
    fibre = t.lerp(end, fibre, .5); pores = t.mul(pores, t.sub(1, end))
    big = t.noise(P, 17, 4, .6); grime = t.noise(P, 26, 3, .5)
    col = t.ramp(t.add(t.add(t.mul(big, .30), t.mul(fibre, .70)), t.mul(ring, -.10)), [(.30, srgb("#33271D")), (.47, srgb("#5A4836")), (.68, srgb("#806C51"))])
    col = t.mix(t.mul(pores, .4), col, srgb("#2A1E14")); col = t.mix(t.mul(t.step(grime, .52, .74), .35), col, srgb("#33271C"))
    foot = t.step(t.split(t.attr("rest", out="Vector"))[2], .004, .030, 1, 0); col = t.mix(t.mul(foot, .5), col, srgb("#3A2E22"))       # dirt from the floor
    r = t.split(t.attr("rest", out="Vector")); R = t.xyz(*r); wall = t.step(r[2], .006, .050, 1, 0)
    scuff = t.step(t.noise(t.xyz(t.mul(r[0], 60), t.mul(r[1], 26), t.mul(r[2], 210)), 1, 4, .65), .60, .74); scuff = t.mul(scuff, t.lerp(wall, .45, 1.0)); col = t.mix(t.mul(scuff, .40), col, srgb("#94836A"))      # knocks against the loom: raw wood shows
    soot = t.mul(t.step(t.noise(R, 38, 5, .7), .44, .66), t.lerp(wall, .30, .9)); col = t.mix(t.mul(soot, .50), col, srgb("#2B241D"))
    e = t.sat(t.mul(w, t.step(t.noise(P, 60, 4, .7), .30, .62))); col = t.mix(t.mul(e, .50), col, srgb("#A08C6C"))
    n = t.bump(t.add(t.mul(fibre, .6), t.add(t.mul(pores, -.5), t.mul(ring, .20))), .75, .0007); n = t.bump(t.sub(t.noise(R, 140, 4, .7), t.mul(scuff, .6)), .16, .0008, n)
    t.finish(Base_Color=col, Roughness=t.add(t.sub(t.lerp(fibre, .58, .78), t.mul(e, .14)), t.mul(t.add(soot, scuff), .14)), Normal=n, Specular_IOR_Level=.28)


# ---- build and pose ----------------------------------------------------------------------------------------------
class _Leg:
    pass


_PARTS = {}


def _parts():
    """rest shapes, made once per Blender session."""
    if not _PARTS:
        _PARTS["clog"] = clog(); _PARTS["stocking"] = stocking(); _PARTS["tube"] = _tube()
    return _PARTS


HEM_IN = 7                                            # rows of hem_edge()


def _object(name, mirror, coll):
    P = _parts(); (cv, cf, cw, ce), (sv, sf), tv = P["clog"], P["stocking"], P["tube"]; m = _Leg(); m.mirror = mirror
    m.n = np.cumsum([0, len(cv), len(sv), len(tv), HEM_IN * NU]); a, b, c, d = m.n[:-1]
    inner = np.arange(NU); rows = [c + inner] + [d + q * NU + inner for q in range(HEM_IN)]
    turn = [np.stack([rows[q], np.roll(rows[q], -1), np.roll(rows[q + 1], -1), rows[q + 1]], 1) for q in range(HEM_IN)]
    F = np.vstack([cf, sf + b, _tube_faces(NV, c)] + turn)
    if mirror: F = F[:, ::-1]
    rest = np.vstack([cv, sv, tv, np.tile(tv[:NU], (HEM_IN, 1))]); N = len(rest)
    me = bpy.data.meshes.new(name); me.vertices.add(N); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", (np.arange(len(F)) * 4).astype(np.int32))
    me.polygons.foreach_set("material_index", np.r_[np.zeros(len(cf)), np.ones(len(sf)), np.full(len(F) - len(cf) - len(sf), 2)].astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); me.vertices.foreach_set("co", rest.astype(np.float32).ravel()); me.update(calc_edges=True)
    shift = np.array([.31, .17, .4]) if mirror else np.zeros(3)
    grain = np.vstack([cv[:, [0, 2, 1]] * 1.0 + (.030, -.055, 0), rest[b:]]) + shift
    hem = np.r_[ce, np.full(c - b, 1.0), np.repeat(tv.reshape(NV, NU, 3)[:, 0, 2] - HEM, NU), np.repeat((0, 0, 0, .1, .1, .1, .1), NU)]
    lit = np.ones(N)
    lit[d:] = np.repeat((.95, .85, .7, .5, .35, .2, .1), NU)
    for nm, arr, ty in (("rest", rest, "FLOAT_VECTOR"), ("grain", grain, "FLOAT_VECTOR"), ("wear", np.r_[cw, np.zeros(N - len(cw))], "FLOAT"), ("polish", np.r_[.25 * cw + .10, np.zeros(N - len(cw))], "FLOAT"), ("hem", hem, "FLOAT"), ("lit", lit, "FLOAT"), ("fold", np.zeros(N), "FLOAT")):
        at = me.attributes.new(nm, ty, "POINT"); at.data.foreach_set("vector" if arr.ndim > 1 else "value", arr.astype(np.float32).ravel())
    for q in (("weaver sabot", _sabot), ("weaver knit", _knit), ("weaver wool", _wool)): me.materials.append(_material(*q))
    o = bpy.data.objects.new(name, me); coll.objects.link(o); m.ob = o
    if bpy.context.scene.render.engine == "CYCLES": q = o.modifiers.new("for the shutter", "DISPLACE"); q.direction, q.strength, q.mid_level = "X", 1e-7, 0.0      # nothing you can see: Cycles blurs a moving mesh only if some modifier bends it
    m.lit = lit; m.sector = np.round(np.arctan2(sv[:, 0], sv[:, 1] - ANKLE[1]) / (2 * math.pi) * NU).astype(int) % NU; m.z = sv[:, 2]
    m.ankle_w = np.clip((sv[:, 2] - .080) / .085, 0, 1); m.ankle_w = m.ankle_w ** 2 * (3 - 2 * m.ankle_w)
    return m


def build(L):
    """adds the two legs to a loom made with build_loom(). Works before or after bake.use_light(L)."""
    c = bpy.data.collections.get("Weaver") or bpy.data.collections.new("Weaver")
    if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
    L.weaver = {n: _object(n, k, c) for n, k in (("WeaverFoot", False), ("WeaverStill", True))}
    for n, m in L.weaver.items(): L.ob[n] = m.ob
    plain = type(L).show
    def show(*names, on=True):                      # L.show with wildcards
        plain(L, *[k for n in names for k in ([q for q in [*L.ob, *L.cloud] if fnmatch.fnmatchcase(q, n)] if "*" in n else [n])], on=on)
    L.show = show
    soft = bpy.data.collections.get("SoftLightReceivers")
    if soft:                                         # the room light is already set up: take part in it
        from . import bake
        k = next((m.node_tree.nodes["bounce"].outputs[0].default_value for m in bpy.data.materials if m.node_tree and m.node_tree.nodes.get("bounce")), 1.0)
        for m in L.weaver.values():
            if m.ob.name not in soft.objects: soft.objects.link(m.ob)
            for s in m.ob.material_slots: bake._moving(s.material, k)
    pose(L, 0.0)
    return L


def _crest(T):
    """how far each point of the drawn cloth stands out of (+) or lies below (-) its surroundings, about -1..1."""
    X = T.reshape(NV, NU, 3); s = 4; Y = np.concatenate([X[:1]] * s + [X] + [X[-1:]] * s); mean = (Y[:-2 * s] + Y[2 * s:] + np.roll(X, s, 1) + np.roll(X, -s, 1)) / 4
    n = np.cross(np.roll(X, -1, 1) - np.roll(X, 1, 1), Y[s + 1:NV + s + 1] - Y[s - 1:NV + s - 1]); n = unit(n); o = X - X.mean(1, keepdims=True)
    n = n * np.sign((n * o).sum(-1).mean(1))[:, None, None]; d = ((X - mean) * n).sum(-1); return np.clip(d / .0022 - .15, -1, 1).ravel()


def _set(m, side, origin, R, slip, H, pole, folds):
    """puts one leg: clog at origin / R, the foot turned in it by slip degrees, hip at H, knee towards pole."""
    P = _parts(); a, b, c, d = m.n[:-1]; flip, foot, shank, S, (A, K, flex) = bones(side, origin, R, slip, H, pole)
    out = np.empty((m.n[-1], 3)); out[a:b] = (P["clog"][0] * flip) @ R.T + origin
    v = P["stocking"][0]; w = m.ankle_w[:, None]; out[b:c] = foot(v) * (1 - w) + shank(v) * w
    t = bend(P["tube"], flex) + turn(_finer(folds[None])[0].astype(float), flex)
    m.lit[b:c] = np.clip(1 - (m.z - t[:NU, 2][m.sector] + .004) / .022, .15, 1)                    # dark up inside the trouser leg
    m.ob.data.attributes["lit"].data.foreach_set("value", m.lit.astype(np.float32))
    T = shank(t); out[c:d] = T; m.ob.data.attributes["fold"].data.foreach_set("value", np.r_[np.zeros(c), _crest(T), np.zeros(m.n[-1] - d)].astype(np.float32)); T = T.reshape(NV, NU, 3)
    T, turned = hem_edge(T); out[c:d] = T.reshape(-1, 3); out[d:] = turned.reshape(-1, 3)
    m.ob.data.vertices.foreach_set("co", out.astype(np.float32).ravel()); m.ob.data.update()
    m.co, m.joints = out, (A, K, flex)


def pose(L, phase, pick=None, take=None, t=None, still=True):
    """puts both legs for the running phase of the pick (whole picks are ignored).
      take="s05", t=seconds   the acting baked for that scene, at the time of the scene: use this wherever there is one;
      pick=n                  the loop of four picks at working speed; four different presses, no step between them;
      neither                 one pick that joins itself end to end.
    The foot bar always follows `phase` itself, so the sole lies on it exactly. still=False hides the left foot."""
    p = phase % 1.0; T = None
    if take is not None:
        T = _find(take); x = t
        if T is not None and not T.fits(t, phase): _warn(take, f"weaver: the scene {take} has been retimed: bake its legs again (loomlib/weaver_bake.py). The loop is used instead."); T = None
        if T is None and pick is None: pick = math.floor(phase + 1e-9)
    if T is None:
        T = _load("one" if pick is None else "loop"); x = ((0 if pick is None else pick) + p) * T.loop
    q, folds = T.at(x)
    for s, n in (("R", "WeaverFoot"), ("L", "WeaverStill")):
        if s in folds: _set(L.weaver[n], s, *stance(p, q)[s], folds[s])
    if not still: L.ob["WeaverStill"].hide_render = L.ob["WeaverStill"].hide_viewport = True
    return L


def _find(name):
    try: return _load(name)
    except FileNotFoundError: _warn(name, f"weaver: no acting baked for {name}; the loop is used instead."); return None


_SAID = set()


def _warn(k, text):
    if k not in _SAID: _SAID.add(k); print("[weaver]", text, flush=True)
