"""Mesh building with numpy. A Geo collects primitives (every vertex carries a normal, wood-grain coordinates and
an edge-wear value) and turns into one Blender object. Metres. World axes unless a frame M (4x4) is given."""
from __future__ import annotations
import math
import numpy as np
import bpy
from mathutils import Matrix, Vector, geometry

X, Y, Z = np.eye(3)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def frame(origin=(0, 0, 0), x=X, y=Y, z=Z):
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, origin
    return M


def along(p0, p1, up=Z):
    """frame at the middle of p0-p1 with local Z along it and local Y as close to `up` as possible."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    z = unit(p1 - p0)
    up = np.asarray(up, float)
    if abs(z @ unit(up)) > .99:
        up = Y if abs(z @ Y) < .9 else X
    x = unit(np.cross(up, z))
    return frame((p0 + p1) / 2, x, np.cross(z, x), z)


def _box_topology():
    """24 outer vertices (4 on each main face) + 24 inset ones; faces wound outwards."""
    vid = lambda a, s, sb, sc: (a * 2 + s) * 4 + sb * 2 + sc
    P = np.zeros((48, 3)); Nn = np.zeros((48, 3)); kind = np.zeros((48, 3))
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for s in (0, 1):
            for sb in (0, 1):
                for sc in (0, 1):
                    for inner in (0, 1):
                        i = vid(a, s, sb, sc) + 24 * inner
                        P[i, a], P[i, b], P[i, c] = 2 * s - 1, 2 * sb - 1, 2 * sc - 1
                        Nn[i, a] = 2 * s - 1
                        kind[i, b] = kind[i, c] = 1 + inner        # 1: pulled in by the bevel, 2: by the inset
    Q, T = [], []
    for a in range(3):
        for s in (0, 1):
            ring = [(0, 0), (1, 0), (1, 1), (0, 1)]
            Q.append([vid(a, s, *r) + 24 for r in ring])
            for k in range(4):
                r0, r1 = ring[k], ring[(k + 1) % 4]
                Q.append([vid(a, s, *r0), vid(a, s, *r1), vid(a, s, *r1) + 24, vid(a, s, *r0) + 24])
    for a in range(3):                                             # bevels between face a and face b
        b, c = (a + 1) % 3, (a + 2) % 3
        for sa in (0, 1):
            for sb in (0, 1):
                Q.append([vid(a, sa, sb, 0), vid(a, sa, sb, 1), vid(b, sb, 1, sa), vid(b, sb, 0, sa)])
    for sx in (0, 1):
        for sy in (0, 1):
            for sz in (0, 1):
                T.append([vid(0, sx, sy, sz), vid(1, sy, sz, sx), vid(2, sz, sx, sy)])
    E = P * np.where(kind == 1, .9, np.where(kind == 2, .6, 1.0))
    def fix(f):
        out = []
        for q in f:
            n = np.cross(E[q[1]] - E[q[0]], E[q[2]] - E[q[0]])
            out.append(q if n @ E[q].mean(0) > 0 else q[::-1])
        return np.array(out)
    return P, Nn, kind, fix(Q), fix(T)


_BP, _BN, _BK, _BQ, _BT = _box_topology()


FACETS = 1.0                                         # the film sets 3: round parts are seen filling the picture. The browser model keeps 1.


class Geo:
    def __init__(self, seed=0):
        self.v, self.n, self.g, self.w, self.p, self.faces, self.count = [], [], [], [], [], [], 0
        self.polish = 0.0                              # set before adding a part that hands or cloth have polished
        self.rng = np.random.default_rng(seed)

    # -- basics -------------------------------------------------------------------------------------------------
    def add(self, v, n, faces, mat="walnut", M=None, grain=None, wear=0.0):
        """faces: list of integer arrays (count, corners)."""
        v, n = np.asarray(v, float), np.asarray(n, float)
        if grain is None:
            grain = v
        if M is not None:
            M = np.asarray(M)
            v = v @ M[:3, :3].T + M[:3, 3]
            n = unit(n @ np.linalg.inv(M[:3, :3]))
            if np.linalg.det(M[:3, :3]) < 0:
                faces = [f[:, ::-1] for f in faces]
        grain = np.asarray(grain, float) + self.rng.uniform(-1, 1, 3) * (.12, .12, 400)
        self.v.append(v); self.n.append(n); self.g.append(grain)
        self.w.append(np.broadcast_to(np.asarray(wear, float), len(v))); self.p.append(np.full(len(v), self.polish))
        for f in faces:
            if len(f):
                self.faces.append((np.asarray(f, int) + self.count, mat))
        self.count += len(v)
        return self

    # -- primitives ---------------------------------------------------------------------------------------------
    def box(self, size, M=None, bevel=0.003, mat="walnut", length=None, at=None):
        """bevelled box centred on the origin of M. `length` = axis of the grain (default: the longest)."""
        h = np.asarray(size, float) / 2
        b = min(bevel, h.min() * .45)
        inset = np.minimum(b + np.clip(h * .5, .002, .010), h * .85)
        v = _BP * (h - np.where(_BK == 1, b, 0) - np.where(_BK == 2, inset, 0))
        wear = np.r_[np.ones(24), np.zeros(24)]
        if length is None:
            length = int(np.argmax(size))
        g = np.roll(v, 2 - length, axis=1)
        if at is not None:
            M = frame(at) if M is None else M @ frame(at)
        return self.add(v, _BN, [_BQ, _BT], mat, M, g, wear)

    def slab(self, size, M=None, mat="card", length=0):
        """plain box of 12 triangles, for things made of thousands of plates."""
        h = np.asarray(size, float) / 2; v = _BP[:24] * h
        q = np.array([[k * 4, k * 4 + 2, k * 4 + 3, k * 4 + 1] for k in range(6)])
        c = v[q]; flip = (np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]) * _BN[q[:, 0]]).sum(1) < 0; q[flip] = q[flip][:, ::-1]
        return self.add(v, _BN[:24], [q], mat, M, np.roll(v, 2 - length, 1), .35)

    def beam(self, p0, p1, w, h, up=Z, bevel=0.003, mat="walnut"):
        """timber from p0 to p1; h is measured along `up`, w across it."""
        L = np.linalg.norm(np.subtract(p1, p0))
        return self.box((w, h, L), along(p0, p1, up), bevel, mat, 2)

    def lathe(self, prof, M=None, seg=32, mat="walnut", sharp=35, wear=0.0, arc=(0, 2 * math.pi)):
        """profile [(r, z), ...] turned about local Z. Going up with the outside on the right gives outward normals."""
        p = np.asarray(prof, float)
        if seg > 8: seg = max(seg, min(96, round(seg * FACETS)))      # 6 and 8 are real nuts and square-cut pieces
        full = abs(arc[1] - arc[0] - 2 * math.pi) < 1e-6
        a = np.linspace(arc[0], arc[1], seg + 1)[: seg if full else seg + 1]
        t = unit(np.diff(p, axis=0)); sn = np.stack([t[:, 1], -t[:, 0]], 1)
        cs = math.cos(math.radians(sharp))
        for i in range(len(p) - 1):
            if np.allclose(p[i], p[i + 1]):
                continue
            n0 = unit(sn[i] + sn[i - 1]) if i and sn[i] @ sn[i - 1] > cs else sn[i]
            n1 = unit(sn[i] + sn[i + 1]) if i + 2 < len(p) and sn[i] @ sn[i + 1] > cs else sn[i]
            ring = lambda q: np.stack([q[0] * np.cos(a), q[0] * np.sin(a), np.full(len(a), q[1])], 1)
            v = np.vstack([ring(p[i]), ring(p[i + 1])]); n = np.vstack([ring((n0[0], n0[1])), ring((n1[0], n1[1]))])
            m = len(a); k = np.arange(m if full else m - 1); k1 = (k + 1) % m
            f = np.stack([k, k1, k1 + m, k + m], 1)
            if p[i][0] < 1e-9: f = f[:, [0, 2, 3]]
            elif p[i + 1][0] < 1e-9: f = f[:, [0, 1, 3]]
            self.add(v, n, [f], mat, M, wear=wear)
        return self

    def rod(self, p0, p1, r, mat="iron", seg=16, bevel=None, r1=None):
        L = float(np.linalg.norm(np.subtract(p1, p0))); b = min(r * .25, L * .2) if bevel is None else bevel
        r1 = r if r1 is None else r1
        M = along(p0, p1)
        return self.lathe([(0, -L / 2), (r - b, -L / 2), (r, -L / 2 + b), (r1, L / 2 - b), (r1 - b, L / 2), (0, L / 2)], M, seg, mat)

    def tube(self, path, r, sides=8, mat="iron", closed=False, M=None, up=None, flat=1.0):
        """round wire along a path; r may vary along it; flat < 1 squeezes it along the frame's second axis."""
        if sides >= 6: sides = max(sides, min(24, round(sides * (1 + (FACETS - 1) / 2))))
        v, n, f = sweep(np.asarray(path, float)[None], r, sides, closed, up, flat)
        caps = []
        if not closed:
            k = len(path)
            caps = [np.arange(sides)[None, ::-1], np.arange((k - 1) * sides, k * sides)[None]]
        return self.add(v[0].reshape(-1, 3), n[0].reshape(-1, 3), [f] + caps, mat, M)

    def plate(self, outline, thick, M=None, bevel=0.0008, mat="iron", holes=(), sharp=35):
        """flat shape [(x, y)] counter-clockwise, extruded +-thick/2 along local Z."""
        cs = math.cos(math.radians(sharp)); loops = [np.asarray(outline, float)] + [np.asarray(h, float) for h in holes]
        inner = []
        for li, p in enumerate(loops):
            area = ((p[:, 0] * np.roll(p[:, 1], -1)) - (np.roll(p[:, 0], -1) * p[:, 1])).sum()
            if (area < 0) != (li > 0):
                p = p[::-1]
            q = np.roll(p, -1, 0); t = unit(q - p); sn = np.stack([t[:, 1], -t[:, 0]], 1)
            prev = np.roll(sn, 1, 0); c = (sn * prev).sum(1)
            mit = unit(sn + prev) / np.maximum(.4, np.sqrt((1 + c) / 2))[:, None]
            inner.append(p - mit * bevel)
            ns = np.where((c > cs)[:, None], unit(sn + prev), sn); ne = np.roll(np.where((c > cs)[:, None], unit(sn + prev), prev), -1, 0)
            m = len(p); h = thick / 2; k = np.arange(m)
            z = lambda a, s: np.column_stack([a, np.full(m, s)])
            pin, qin = inner[-1], np.roll(inner[-1], -1, 0)
            rows = [(pin, qin, -h, -1), (p, q, -h + bevel, 0), (p, q, h - bevel, 0), (pin, qin, h, 1)]
            v = np.vstack([np.vstack([z(a, s), z(b, s)]) for a, b, s, _ in rows])
            nn = np.vstack([np.vstack([np.column_stack([ns * (1 - abs(e)), np.full(m, float(e))]), np.column_stack([ne * (1 - abs(e)), np.full(m, float(e))])]) for *_, e in rows])
            f = [np.stack([k + 2 * m * i, k + m + 2 * m * i, k + m + 2 * m * (i + 1), k + 2 * m * (i + 1)], 1) for i in range(3)]
            self.add(v, nn, f, mat, M, wear=np.r_[np.ones(2 * m), np.ones(2 * m), np.ones(2 * m), np.ones(2 * m)] * .8)
        flat = np.vstack(inner)
        tri = np.array(geometry.tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in inner]))
        e1, e2 = flat[tri[:, 1]] - flat[tri[:, 0]], flat[tri[:, 2]] - flat[tri[:, 0]]
        neg = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0
        tri[neg] = tri[neg][:, ::-1]
        for s in (-1, 1):
            v = np.column_stack([flat, np.full(len(flat), s * thick / 2)])
            self.add(v, np.tile([0, 0, float(s)], (len(v), 1)), [tri if s > 0 else tri[:, ::-1]], mat, M)
        return self

    def bored(self, xs, ys, rect, r, seg=12, depth=0.012, M=None, mat="walnut", mat_in=None, bottom=True, mask=None, chamfer=0.0):
        """flat face z = 0 (normal +Z) of the rectangle (x0, x1, y0, y1) with round holes at the grid xs * ys, bored down."""
        xs, ys = np.asarray(xs, float), np.asarray(ys, float)
        mid = lambda a, lo, hi: np.r_[max(lo, a[0] - (a[1] - a[0]) / 2) if len(a) > 1 else lo, (a[1:] + a[:-1]) / 2, min(hi, a[-1] + (a[-1] - a[-2]) / 2) if len(a) > 1 else hi]
        gx, gy = mid(xs, rect[0], rect[1]), mid(ys, rect[2], rect[3])
        cx, cy = [q.ravel() for q in np.meshgrid(xs, ys, indexing="ij")]
        x0, y0 = [q.ravel() for q in np.meshgrid(gx[:-1], gy[:-1], indexing="ij")]
        x1, y1 = [q.ravel() for q in np.meshgrid(gx[1:], gy[1:], indexing="ij")]
        hole = np.ones(len(cx), bool) if mask is None else np.asarray(mask, bool).ravel()
        q = seg // 4; u = np.arange(q) / q
        sx = np.r_[u, np.ones(q), 1 - u, np.zeros(q)]; sy = np.r_[np.zeros(q), u, np.ones(q), 1 - u]
        a = np.arange(seg) / seg * 2 * math.pi - 3 * math.pi / 4
        def bore(sel):
            m = sel.sum()
            if not m: return
            ox = x0[sel, None] + sx * (x1 - x0)[sel, None]; oy = y0[sel, None] + sy * (y1 - y0)[sel, None]
            rc = r + chamfer
            ring = lambda rad, z: np.stack([cx[sel, None] + rad * np.cos(a), cy[sel, None] + rad * np.sin(a), np.full((m, seg), z)], -1)
            outer = np.stack([ox, oy, np.zeros((m, seg))], -1)
            up = np.broadcast_to([0, 0, 1.0], (m, seg, 3)); inn = np.broadcast_to(np.stack([-np.cos(a), -np.sin(a), 0 * a], -1), (m, seg, 3))
            layers = [(outer, up), (ring(rc, 0), up)]
            self._layers(layers, seg, m, mat, M)
            wall = [(ring(rc, 0), unit(inn + up) if chamfer else inn), (ring(r, -max(chamfer, 1e-6)), unit(inn + up) if chamfer else inn)] if chamfer else []
            if wall: self._layers(wall, seg, m, mat, M)
            self._layers([(ring(r, -chamfer), inn), (ring(r, -depth), inn)], seg, m, mat_in or mat, M)
            if bottom:
                self.add(ring(r, -depth).reshape(-1, 3), np.tile([0, 0, 1.0], (m * seg, 1)), [np.arange(m * seg).reshape(m, seg)], mat_in or mat, M)
        bore(hole)
        p = ~hole
        if p.any():
            v = np.stack([np.stack([x0, y0], -1), np.stack([x1, y0], -1), np.stack([x1, y1], -1), np.stack([x0, y1], -1)], 1)[p].reshape(-1, 2)
            self.add(np.column_stack([v, 0 * v[:, 0]]), np.tile([0, 0, 1.0], (len(v), 1)), [np.arange(len(v)).reshape(-1, 4)], mat, M)
        X0, X1, Y0, Y1 = rect; a0, a1, b0, b1 = gx[0], gx[-1], gy[0], gy[-1]
        for r0 in ((X0, X1, Y0, b0), (X0, X1, b1, Y1), (X0, a0, b0, b1), (a1, X1, b0, b1)):
            if r0[1] - r0[0] > 1e-7 and r0[3] - r0[2] > 1e-7:
                v = [(r0[0], r0[2], 0), (r0[1], r0[2], 0), (r0[1], r0[3], 0), (r0[0], r0[3], 0)]
                self.add(v, np.tile([0, 0, 1.0], (4, 1)), [np.arange(4)[None]], mat, M)
        return self

    def half_bored(self, ys, y0, y1, width, r, depth, M, seg=24, mat="walnut", mat_in="dark", bottom=True, mask=None, mat_floor=None):
        """like bored(), for the one cell cut open by the plane x = 0: face z = 0, 0 < x < width, half holes on x = 0."""
        ys = np.asarray(ys, float); mask = np.ones(len(ys), bool) if mask is None else np.asarray(mask, bool)
        if len(ys) == 0:
            return self.add([(0, y0, 0), (width, y0, 0), (width, y1, 0), (0, y1, 0)], np.tile(Z, (4, 1)), [np.arange(4)[None]], mat, M)
        e = np.r_[y0, (ys[1:] + ys[:-1]) / 2, y1]
        q = seg // 4; a = np.linspace(-math.pi / 2, math.pi / 2, 2 * q + 1)
        for k, y in enumerate(ys):
            lo, hi = e[k], e[k + 1]
            if not mask[k]:
                self.add([(0, lo, 0), (width, lo, 0), (width, hi, 0), (0, hi, 0)], np.tile(Z, (4, 1)), [np.arange(4)[None]], mat, M); continue
            m = len(a); c, sn = np.cos(a), np.sin(a)
            t = np.linspace(0, 1, m) * 3
            ox = np.where(t < 1, t * width, np.where(t < 2, width, (3 - t) * width)); oy = np.where(t < 1, lo, np.where(t < 2, lo + (t - 1) * (hi - lo), hi))
            # corners must be hit exactly
            for corner, at in (((width, lo), 1), ((width, hi), 2)):
                i = int(np.argmin(abs(t - at))); ox[i], oy[i] = corner
            i = np.arange(m - 1)
            v = np.vstack([np.column_stack([ox, oy, 0 * ox]), np.column_stack([r * c, y + r * sn, 0 * c])])
            self.add(v, np.tile(Z, (2 * m, 1)), [np.stack([i, i + 1, i + 1 + m, i + m], 1)], mat, M)
            v = np.vstack([np.column_stack([r * c, y + r * sn, 0 * c]), np.column_stack([r * c, y + r * sn, 0 * c - depth])])
            self.add(v, np.tile(np.column_stack([-c, -sn, 0 * c]), (2, 1)), [np.stack([i, i + 1, i + 1 + m, i + m], 1)], mat_in, M)
            if bottom:
                self.add(np.column_stack([r * c, y + r * sn, 0 * c - depth]), np.tile(Z, (m, 1)), [np.arange(m)[None]], mat_in, M)
        return self

    def cut_face(self, rect, holes, M, mat="cut"):
        """flat face z = 0 of rect (x0, x1, y0, y1) without the rectangles in `holes`."""
        xs = np.unique(np.clip(np.r_[rect[0], rect[1], [q for h in holes for q in h[:2]]], rect[0], rect[1]).round(8))
        ys = np.unique(np.clip(np.r_[rect[2], rect[3], [q for h in holes for q in h[2:]]], rect[2], rect[3]).round(8))
        x0, y0 = [q.ravel() for q in np.meshgrid(xs[:-1], ys[:-1], indexing="ij")]; x1, y1 = [q.ravel() for q in np.meshgrid(xs[1:], ys[1:], indexing="ij")]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; ok = np.ones(len(cx), bool)
        for h in holes:
            ok &= ~((cx > h[0]) & (cx < h[1]) & (cy > h[2]) & (cy < h[3]))
        v = np.stack([np.stack([x0, y0], -1), np.stack([x1, y0], -1), np.stack([x1, y1], -1), np.stack([x0, y1], -1)], 1)[ok].reshape(-1, 2)
        return self.add(np.column_stack([v, 0 * v[:, 0]]), np.tile(Z, (len(v), 1)), [np.arange(len(v)).reshape(-1, 4)], mat, M)

    def _layers(self, layers, seg, m, mat, M):
        """bands between two rings, for m holes at once."""
        (v0, n0), (v1, n1) = layers
        v = np.concatenate([v0, v1], 1).reshape(-1, 3); n = np.concatenate([n0, n1], 1).reshape(-1, 3)
        k = np.arange(seg); k1 = (k + 1) % seg
        f = (np.stack([k, k1, k1 + seg, k + seg], 1)[None] + (np.arange(m) * 2 * seg)[:, None, None]).reshape(-1, 4)
        self.add(v, n, [f], mat, M)

    # -- output -------------------------------------------------------------------------------------------------
    def arrays(self):
        return np.vstack(self.v), np.vstack(self.n), np.vstack(self.g), np.concatenate(self.w)

    def mesh(self, name, origin=(0, 0, 0)):
        v, n, g, w = self.arrays()
        mats = list(dict.fromkeys(m for _, m in self.faces))
        me = bpy.data.meshes.new(name)
        loops = np.concatenate([f.ravel() for f, _ in self.faces])
        sizes = np.concatenate([np.full(len(f), f.shape[1]) for f, _ in self.faces])
        mi = np.concatenate([np.full(len(f), mats.index(m)) for f, m in self.faces])
        me.vertices.add(len(v)); me.vertices.foreach_set("co", (v - np.asarray(origin)).astype(np.float32).ravel())
        me.loops.add(len(loops)); me.loops.foreach_set("vertex_index", loops.astype(np.int32))
        me.polygons.add(len(sizes)); me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(sizes)[:-1]].astype(np.int32))
        me.polygons.foreach_set("material_index", mi.astype(np.int32))
        me.update(calc_edges=True)
        for nm, arr, ty in (("grain", g, "FLOAT_VECTOR"), ("wear", w, "FLOAT"), ("polish", np.concatenate(self.p), "FLOAT")):
            at = me.attributes.new(nm, ty, "POINT"); at.data.foreach_set("vector" if arr.ndim > 1 else "value", arr.astype(np.float32).ravel())
        uv = me.uv_layers.new(name="UVMap")              # metres: v along the grain, u across it, box-projected face by face
        uv.data.foreach_set("uv", np.concatenate([_grain_uv(g, f) for f, _ in self.faces]).astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", np.ones(len(sizes), bool))
        me.normals_split_custom_set_from_vertices(unit(n).tolist())
        from . import mats as MT
        for m in mats:
            me.materials.append(MT.get(m))
        return me

    def object(self, name, origin=(0, 0, 0), collection=None, parent=None):
        ob = bpy.data.objects.new(name, self.mesh(name, origin))
        ob.location = origin
        (collection or bpy.context.scene.collection).objects.link(ob)
        if parent is not None:
            ob.parent = parent
            ob.location = Vector(origin) - _world_loc(parent)
        return ob


def _grain_uv(g, f):
    q = g[f]; n = np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])); k = np.argmax(n * (1, 1, .999), 1)
    a = np.where((k == 0)[:, None], q[..., 1], q[..., 0]); b = np.where((k == 2)[:, None], q[..., 1], q[..., 2])
    return np.stack([a, b - 8.0 * np.floor(b.mean(1, keepdims=True) / 8.0)], -1).reshape(-1, 2)


def _world_loc(ob):
    v = Vector(ob.location)
    while ob.parent:
        ob = ob.parent
        v += ob.location
    return v


def sweep(P, r, sides, closed=False, up=None, flat=1.0):
    """tubes round many polylines at once. P [n, k, 3]; r scalar, [k] or [n, k]. -> verts, normals [n, k, sides, 3], faces."""
    P = np.asarray(P, float); n, k = P.shape[:2]
    d = np.roll(P, -1, 1) - P
    if not closed:
        d[:, -1] = d[:, -2]
    d = unit(d)
    t = unit(d + np.roll(d, 1, 1)) if closed else unit(np.concatenate([d[:, :1], d[:, 1:] + d[:, :-1]], 1)); t[:, -1] = d[:, -1] if not closed else t[:, -1]
    if up is None:                                     # parallel transport
        a = np.zeros_like(P)
        s = np.where(np.abs(t[:, 0, 2:3]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]])
        a[:, 0] = unit(np.cross(s, t[:, 0]))
        for i in range(1, k):
            c = a[:, i - 1] - t[:, i] * (a[:, i - 1] * t[:, i]).sum(-1, keepdims=True)
            a[:, i] = unit(c)
    else:
        a = unit(np.cross(np.broadcast_to(np.asarray(up, float), P.shape), t))
    b = np.cross(t, a)
    ang = np.arange(sides) / sides * 2 * math.pi
    c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
    ra = np.broadcast_to(np.asarray(r, float), (n, k))[:, :, None, None]
    v = P[:, :, None] + ra * (c * a[:, :, None] + s * flat * b[:, :, None])
    nn = unit(c * flat * a[:, :, None] + s * b[:, :, None])
    return v, nn, sweep_faces(1, k, sides, closed)


def sweep_faces(n, k, sides, closed=False):
    i = np.arange(k if closed else k - 1); j = np.arange(sides)
    i, j = [q.ravel() for q in np.meshgrid(i, j, indexing="ij")]
    i1, j1 = (i + 1) % k, (j + 1) % sides
    f = np.stack([i * sides + j, i * sides + j1, i1 * sides + j1, i1 * sides + j], 1)
    return (f[None] + (np.arange(n) * k * sides)[:, None, None]).reshape(-1, 4)


def helix(r, length, turns, per=10, axis=0, ends=1.0):
    """spring path along +axis starting at 0; `ends` closed turns at each end."""
    n = int((turns + 2 * ends) * per) + 1
    a = np.arange(n) / per * 2 * math.pi
    wire = length * .02
    z = np.interp(np.arange(n) / per, [0, ends, ends + turns, turns + 2 * ends], [0, wire, length - wire, length])
    p = np.stack([z, r * np.cos(a), r * np.sin(a)], 1)
    return np.roll(p, axis, axis=1)


def arc(cx, cy, r, a0, a1, n):
    a = np.radians(np.linspace(a0, a1, n))
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1)
