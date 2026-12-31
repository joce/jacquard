/** The baked model keeps its round parts at few sides, to load fast. From close by that shows, so here they are made round again. */
import * as THREE from 'three'
import { CYL, MX, MZ } from './dims'

type V = [number, number, number]
const LEAST = Math.cos((4 * Math.PI) / 180), MOST = Math.cos((40 * Math.PI) / 180)

/** how far the middle of the edge p0-p1 has to move to lie on the curve that its normals belong to; null when it is straight */
function bulge(p0: V, p1: V, n0: V, n1: V): V | null {
  const dot = n0[0] * n1[0] + n0[1] * n1[1] + n0[2] * n1[2]
  if (dot > LEAST || dot < MOST) return null
  // turned parts lie along x, y or z; anything else bends about the line square to both normals
  let ax: V | null = null
  for (let k = 0; k < 3 && !ax; k++) if (Math.abs(n0[k] - n1[k]) < 0.02 && Math.abs(n0[k]) < 0.9) { ax = [0, 0, 0]; ax[k] = 1 }
  if (!ax) { const c = new THREE.Vector3(...n0).cross(new THREE.Vector3(...n1)).normalize(); ax = [c.x, c.y, c.z] }
  const flat = (v: V): V => { const d = v[0] * ax[0] + v[1] * ax[1] + v[2] * ax[2]; return [v[0] - d * ax[0], v[1] - d * ax[1], v[2] - d * ax[2]] }
  const len = (v: V): number => Math.hypot(v[0], v[1], v[2])
  const a = flat(n0), b = flat(n1), la = len(a), lb = len(b)
  const e = flat([p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]]), le = len(e)
  if (le < 1e-7) return null
  const turn = Math.acos(Math.min(1, (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) / la / lb))
  const m: V = [a[0] / la + b[0] / lb, a[1] / la + b[1] / lb, a[2] / la + b[2] / lb], lm = len(m)
  // the edge has to run across the normals, as a chord does, and out of the solid means along them
  if (Math.abs(e[0] * m[0] + e[1] * m[1] + e[2] * m[2]) > 0.35 * le * lm) return null
  const hollow = (e[0] * (b[0] - a[0]) + e[1] * (b[1] - a[1]) + e[2] * (b[2] - a[2])) < 0 ? -1 : 1
  const s = (hollow * (le / 2) * Math.tan(turn / 4)) / lm
  return [m[0] * s, m[1] * s, m[2] * s]
}

/** a turned part: profile [radius, place along the axis] going up with the outside on the right, about axis k (0 x, 1 y, 2 z) through c */
function turned(profile: [number, number][], k: number, c: V, seg: number): { pos: number[]; nor: number[]; idx: number[]; along: number[]; round: number[]; mid: number[] } {
  const o = { pos: [] as number[], nor: [] as number[], idx: [] as number[], along: [] as number[], round: [] as number[], mid: [] as number[] }, u = (k + 1) % 3, v = (k + 2) % 3
  for (let j = 0; j + 1 < profile.length; j++) {
    const [r0, z0] = profile[j], [r1, z1] = profile[j + 1], l = Math.hypot(r1 - r0, z1 - z0)
    // four points for every face, so that each face can have its own place in the light map
    for (let i = 0; i < seg; i++) { const base = o.pos.length / 3; for (const e of [0, 1]) {
      const a = ((i + e) / seg) * 2 * Math.PI, x = Math.cos(a), y = Math.sin(a)
      for (const [r, z] of [[r0, z0], [r1, z1]]) {
        const p: V = [0, 0, 0], n: V = [0, 0, 0]
        p[k] = c[k] + z; p[u] = c[u] + r * x; p[v] = c[v] + r * y; n[k] = -(r1 - r0) / l; n[u] = (x * (z1 - z0)) / l; n[v] = (y * (z1 - z0)) / l
        o.pos.push(...p); o.nor.push(...n); o.along.push(z); o.round.push(a * Math.max(r0, r1)); o.mid.push(((i + 0.5) / seg) * 2 * Math.PI)
      } }
      o.idx.push(base, base + 2, base + 1, base + 1, base + 2, base + 3)
    }
  }
  return o
}
/** the pegs of the prism stand this far from the middle of the cards (PEG_W in film/loomlib) */
const PEG_Z = 0.196
const RODS = [0.012, 0.006, 0.005, 0.0042], SEG = 32

/**
 * Packing the model also pushed the points of parts far from the origin on to a grid of 2 mm: thin rods and pegs come out lumpy.
 * They are looked for by their thickness (film/loomlib/machine.py) and turned anew in the same place.
 */
export function newRods(g: THREE.BufferGeometry): THREE.BufferGeometry {
  const p = g.attributes.position, n = g.attributes.normal, uv = g.attributes.uv, uv1 = g.attributes.uv1, ix = g.index; if (!p || !n || !uv || !ix) return g
  const root = new Map<string, string>(), key = Array.from({ length: p.count }, (_, i) => `${p.getX(i)},${p.getY(i)},${p.getZ(i)}`)
  const find = (a: string): string => { let q = a; while (root.has(q)) q = root.get(q)!; if (q !== a) root.set(a, q); return q }
  const join = (a: string, b: string): void => { const x = find(a), y = find(b); if (x !== y) root.set(x, y) }
  for (let t = 0; t < ix.count; t += 3) { join(key[ix.getX(t)], key[ix.getX(t + 1)]); join(key[ix.getX(t)], key[ix.getX(t + 2)]) }
  const parts = new Map<string, number[]>(); for (let i = 0; i < p.count; i++) { const r = find(key[i]), q = parts.get(r); if (q) q.push(i); else parts.set(r, [i]) }
  const gone = new Set<number>(), names = Object.keys(g.attributes), more = names.map(() => [] as number[]), tri: number[] = []; let count = p.count
  for (const part of parts.values()) {
    const lo: V = [9, 9, 9], hi: V = [-9, -9, -9]; for (const i of part) for (let c = 0; c < 3; c++) { lo[c] = Math.min(lo[c], p.getComponent(i, c)); hi[c] = Math.max(hi[c], p.getComponent(i, c)) }
    const size = lo.map((q, c) => hi[c] - q), caps = [0, 1, 2].map((c) => part.filter((i) => Math.abs(n.getComponent(i, c)) > 0.99).length / part.length), k = caps.indexOf(Math.max(...caps)), a = size[(k + 1) % 3], b = size[(k + 2) % 3]
    const slanted = part.filter((i) => Math.max(...[0, 1, 2].map((c) => Math.abs(n.getComponent(i, c)))) < 0.97).length / part.length
    const r = RODS.find((q) => Math.abs(a - 2 * q) < 0.0022 && Math.abs(b - 2 * q) < 0.0022); if (!r || slanted < 0.3) continue
    const c = lo.map((q, j) => (q + hi[j]) / 2) as V, h = size[k] / 2, e = Math.min(r * 0.25, h * 0.4), t = turned([[0, -h], [r - e, -h], [r, -h + e], [r, h - e], [r - e, h], [0, h]], k, c, r > 0.01 ? SEG : 18)
    // the grain runs on as it did: how fast the picture goes along the rod
    let i0 = part[0], i1 = part[0]; for (const i of part) { if (p.getComponent(i, k) < p.getComponent(i0, k)) i0 = i; if (p.getComponent(i, k) > p.getComponent(i1, k)) i1 = i }
    const way = [uv.getX(i1) - uv.getX(i0), uv.getY(i1) - uv.getY(i0)], m = Math.abs(way[0]) > Math.abs(way[1]) ? 0 : 1, rate = way[m] / Math.max(size[k], 1e-4), start = [uv.getX(i0), uv.getY(i0)]
    // and the light: every edge that ran along the old rod tells it for its side
    const side = part.find((i) => Math.abs(n.getComponent(i, k)) < 0.3) ?? i0, mine = new Set(part), light: { a: number; lo: number; hi: number }[] = []
    if (uv1) for (let q = 0; q < ix.count; q++) {
      const i = ix.getX(q), j = ix.getX(q % 3 === 2 ? q - 2 : q + 1); if (!mine.has(i) || Math.abs(p.getComponent(i, k) - p.getComponent(j, k)) < size[k] * 0.6) continue
      const up = p.getComponent(i, k) < p.getComponent(j, k), same = n.getX(i) * n.getX(j) + n.getY(i) * n.getY(j) + n.getZ(i) * n.getZ(j)
      if (same > 0.97) light.push({ a: Math.atan2(n.getComponent(i, (k + 2) % 3), n.getComponent(i, (k + 1) % 3)), lo: up ? i : j, hi: up ? j : i })
    }
    const lit = (a: number, z: number): [number, number] => {
      let best = { a, lo: side, hi: side }, d = 9; for (const q of light) { const e = 1 - Math.cos(q.a - a); if (e < d) { d = e; best = q } }
      const f = Math.min(1, Math.max(0, (z + h) / (2 * h))); return [uv1.getX(best.lo) * (1 - f) + uv1.getX(best.hi) * f, uv1.getY(best.lo) * (1 - f) + uv1.getY(best.hi) * f]
    }
    names.forEach((name, j) => {
      for (let q = 0; q < t.along.length; q++) {
        if (name === 'position') more[j].push(...t.pos.slice(3 * q, 3 * q + 3)); else if (name === 'normal') more[j].push(...t.nor.slice(3 * q, 3 * q + 3))
        else if (name === 'uv') { const w = [0, 0]; w[m] = start[m] + rate * (t.along[q] + h); w[1 - m] = start[1 - m] + Math.abs(rate) * t.round[q]; more[j].push(...w) }
        else if (name === 'uv1') more[j].push(...lit(t.mid[q], t.along[q]))
        else for (let d = 0; d < g.attributes[name].itemSize; d++) more[j].push(g.attributes[name].getComponent(side, d))
      }
    })
    for (const i of t.idx) tri.push(count + i)
    count += t.along.length; for (const i of part) gone.add(i)
  }
  if (!tri.length) return g
  const o = new THREE.BufferGeometry(), old: number[] = []
  for (let t = 0; t < ix.count; t++) if (!gone.has(ix.getX(t - (t % 3)))) old.push(ix.getX(t))
  names.forEach((name, j) => { const a = g.attributes[name], all = new Float32Array(count * a.itemSize); for (let i = 0; i < a.count; i++) for (let d = 0; d < a.itemSize; d++) all[i * a.itemSize + d] = a.getComponent(i, d); all.set(more[j], a.count * a.itemSize); o.setAttribute(name, new THREE.BufferAttribute(all, a.itemSize)) })
  o.setIndex([...old, ...tri]); return o
}

/** The two brass plates that take the pegs of the prism in the needle board, turned anew for the same reason. */
export function pegPlates(): THREE.BufferGeometry {
  const o = new THREE.BufferGeometry(), pos: number[] = [], nor: number[] = [], idx: number[] = []
  for (const s of [-1, 1]) {
    const t = turned([[0, -0.0002], [0.0062, -0.0002], [0.0062, -0.0008], [0.0085, -0.0008], [0.0085, 0]], 0, [MX, CYL.y, MZ + s * PEG_Z], SEG), at = pos.length / 3
    pos.push(...t.pos); nor.push(...t.nor); idx.push(...t.idx.map((i) => i + at))
  }
  const n = pos.length / 3
  o.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); o.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3))
  o.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(n * 2), 2)); o.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(n * 3).fill(1), 3))
  o.setIndex(idx); return o
}

/**
 * More sides for the parts that have few: edges that run round a curve are halved, and the new point is put on the curve, until the
 * flat stays within `tol` of it. Which edges those are is told by the normals: they turn a little from one end to the other. Flat
 * faces, sharp edges, nuts with six or eight sides and the bevels of timber stay as they are.
 */
export function roundOff(g: THREE.BufferGeometry, tol = 0.00008, passes = 3): THREE.BufferGeometry {
  if (!g.index || !g.attributes.normal) return g
  const names = Object.keys(g.attributes), size = names.map((n) => g.attributes[n].itemSize)
  const val = names.map((n, k) => { const a = g.attributes[n], o: number[] = []; for (let i = 0; i < a.count; i++) for (let c = 0; c < size[k]; c++) o.push(a.getComponent(i, c)); return o })
  const P = val[names.indexOf('position')], N = val[names.indexOf('normal')], at = (A: number[], i: number): V => [A[3 * i], A[3 * i + 1], A[3 * i + 2]]
  let tri = Array.from(g.index.array), changed = false
  for (let pass = 0; pass < passes; pass++) {
    // the same place in space, whatever its normal: faces that meet there must stay together
    const place = new Map<string, number>(), id: number[] = []
    for (let i = 0; i < P.length / 3; i++) { const k = `${Math.round(P[3 * i] * 1e6)},${Math.round(P[3 * i + 1] * 1e6)},${Math.round(P[3 * i + 2] * 1e6)}`; let q = place.get(k); if (q === undefined) place.set(k, (q = place.size)); id.push(q) }
    const key = (i: number, j: number): number => { const a = id[i], b = id[j]; return a < b ? a * 1e6 + b : b * 1e6 + a }
    const moved = new Map<number, V>()
    for (let t = 0; t < tri.length; t += 3) for (let c = 0; c < 3; c++) {
      const i = tri[t + c], j = tri[t + ((c + 1) % 3)], d = bulge(at(P, i), at(P, j), at(N, i), at(N, j)); if (!d) continue
      const k = key(i, j), old = moved.get(k), h = Math.hypot(...d); if (h > tol && (!old || h > Math.hypot(...old))) moved.set(k, d)
    }
    if (!moved.size) break
    changed = true
    const mid = new Map<number, number>(), out: number[] = []
    const half = (i: number, j: number): number => {
      const d = moved.get(key(i, j)); if (!d) return -1
      const k = i < j ? i * 1e6 + j : j * 1e6 + i; let m = mid.get(k); if (m !== undefined) return m
      m = P.length / 3; mid.set(k, m)
      for (let a = 0; a < val.length; a++) for (let c = 0; c < size[a]; c++) val[a].push((val[a][i * size[a] + c] + val[a][j * size[a] + c]) / 2)
      for (let c = 0; c < 3; c++) P[3 * m + c] += d[c]
      const l = Math.hypot(...at(N, m)) || 1; for (let c = 0; c < 3; c++) N[3 * m + c] /= l
      return m
    }
    for (let t = 0; t < tri.length; t += 3) {
      const v = [tri[t], tri[t + 1], tri[t + 2]], m = [half(v[0], v[1]), half(v[1], v[2]), half(v[2], v[0])], n = m.filter((q) => q >= 0).length
      if (n === 0) out.push(...v)
      else if (n === 3) out.push(v[0], m[0], m[2], m[0], v[1], m[1], m[2], m[1], v[2], m[0], m[1], m[2])
      else if (n === 1) { const c = m.findIndex((q) => q >= 0), a = v[c], b = v[(c + 1) % 3], o = v[(c + 2) % 3]; out.push(a, m[c], o, m[c], b, o) }
      else { const c = m.findIndex((q) => q < 0), a = v[c], b = v[(c + 1) % 3], o = v[(c + 2) % 3], mb = m[(c + 1) % 3], ma = m[(c + 2) % 3]; out.push(o, ma, mb, ma, a, mb, a, b, mb) }
    }
    tri = out
  }
  if (!changed) return g
  const r = new THREE.BufferGeometry()
  names.forEach((n, k) => r.setAttribute(n, new THREE.Float32BufferAttribute(val[k], size[k]))); r.setIndex(tri)
  return r
}
