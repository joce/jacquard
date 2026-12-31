/**
 * The yarns of the cloth as round threads: where their middle runs and how thick they are. Pure numbers, no three.js; threads.ts draws the
 * same in the vertex shader (every formula stands there once more). Heights are above the middle plane of the cloth.
 * Thread i of the warp counts from the weaver's left, the selvage being -1, -2, .. and ends, ends + 1, ..; lines count up towards the fell.
 */
import { between, warpRadius, weftCurve, weftRadius, type V3 } from './beat'
import { CLOTH_Y, layout } from './dims'

/** a yarn in the cloth, in thread spacings: half its width, half its height, and how far warp and weft leave the middle plane. As in the film (loomlib/cloth.py). */
export const YARN = { w: 0.485, h: 0.29, warp: 0.34, weft: 0.26, /** half the thickness where it turns at the edge: round there */ tip: 0.31 }
/** turns of the twist in one thread spacing, and the plies one sees. The first times 256 has to be whole: line numbers wrap there. */
export const TWIST = 0.75, PLIES = 3
/** so many spacings behind the last line the warp is still drawn here; from there on harness.ts draws it */
export const SHED_ROWS = 11
/** half width and half height of the warp in the open shed, metres */
export const shedWarp = (pitch: number): [number, number] => { const r = warpRadius(pitch); return [Math.max(r, Math.min(0.0022, 0.37 * pitch)), r] }
/** the same for the weft that is not woven yet */
export const looseWeft = (pitch: number): [number, number] => { const r = weftRadius(pitch); return [Math.max(r, Math.min(0.4 * pitch, 1.2 * r)), r] }

export const ease = (t: number): number => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t) }
const sm = (a: number, b: number, x: number): number => ease((x - a) / (b - a))
const mix = (a: number, b: number, t: number): number => a + (b - a) * t

/**
 * The wave of a thread over and under its neighbours, in parts of its greatest height. Between two crossings it runs from s0 to s1 (each +-1), level at both;
 * how round it lies on a crossing depends on the crossings before and after, a and b: a hump between two opposite ones, a quarter of it
 * where a float begins, straight on the float. So neither its direction nor its curvature ever makes a step, and the light on it does not either.
 */
export const HUMP = Math.PI * Math.PI / 4
export const crest = (a: number, s: number, b: number): number => { const d = a + b - 2 * s; return (HUMP * d * Math.abs(d)) / 4 }
const Q = (t: number): number => { t = Math.min(1, Math.max(0, t)); return t * t * t * (10 - 15 * t + 6 * t * t) }
const A = (t: number): number => { t = Math.min(1, Math.max(0, t)); const u = 1 - t; return 0.5 * t * t * u * u * u }
export const wave = (a: number, s0: number, s1: number, b: number, t: number): number => mix(s0, s1, Q(t)) + crest(a, s0, s1) * A(t) + crest(s0, s1, b) * A(1 - t)
/** height of a warp thread between lines, in spacings; s = +1 where it lies above the weft */
export const warpHeight = (a: number, s0: number, s1: number, b: number, t: number): number => wave(a, s0, s1, b, t) * YARN.warp
export const weftHeight = (a: number, s0: number, s1: number, b: number, t: number): number => -wave(a, s0, s1, b, t) * YARN.weft

/**
 * The turn at the edge: from its hump over the outermost warp thread the weft goes on in one slanting bend to below the same thread in the
 * next line (or the other way round). The bend is a little wider than the lines are apart, as thread has to be to stay round: its middle never
 * curves more tightly than twice the thickness of half the thread. A curve of the seventh degree; these are its corners, out from the edge and towards the next line.
 */
export const BEND = { out: [-0.5, 0.078, -0.368, 1.782, 1.782, -0.368, 0.078, -0.5], on: [0, 0, 0, -1.574, 2.574, 1, 1, 1], /** height: at the ends it is bent as the hump is */ hump: -30.5, reach: 0.3 }
const B7 = [1, 7, 21, 35, 35, 21, 7, 1]
/** u = 0..1 from the middle of the outermost thread in one line to the same place in the next: [out from the edge, towards the next line, height as a share of the first line's, how far it has become round], in spacings */
export function turnAtEdge(u: number): [number, number, number, number] {
  let x = 0, y = 0; for (let i = 0; i < 8; i++) { const b = B7[i] * u ** i * (1 - u) ** (7 - i); x += BEND.out[i] * b; y += BEND.on[i] * b }
  const r = BEND.reach, h = Math.cos(Math.PI * u) + BEND.hump * r * r * (A(u / r) - A((1 - u) / r))
  return [x, y, h, sm(0.03, 0.24, Math.min(u, 1 - u))]
}
/** length of the turn, and the way along it as a share of that: u plus a few waves */
const LENGTH = ((): { all: number; a: number[] } => {
  const n = 1024, at: number[] = [0]; let o = turnAtEdge(0)
  for (let i = 1; i <= n; i++) { const q = turnAtEdge(i / n); at.push(at[i - 1] + Math.hypot(q[0] - o[0], q[1] - o[1], (q[2] - o[2]) * YARN.weft)); o = q }
  return { all: at[n], a: [1, 2, 3, 4].map((k) => { let c = 0; for (let i = 0; i < n; i++) c += (at[i] / at[n] - i / n) * Math.sin((2 * Math.PI * k * i) / n); return (2 * c) / n }) }
})()
export const TURN_LENGTH = LENGTH.all, TURN_WAVES = LENGTH.a
/** The twist has to fit on to both lines, which run opposite ways: so many spacings of thread are counted for one turn. `edge` = distance of the outermost thread from the middle, in spacings */
export function turnLength(edge: number): number { const rest = -2 * edge * TWIST; return (rest + Math.round(TURN_LENGTH * TWIST - rest)) / TWIST }
/** place along the thread at u; what the twist needs more or less is spread over the middle of the turn */
export const alongTurn = (u: number, counted: number): number => TURN_LENGTH * (u + TURN_WAVES.reduce((q, a, k) => q + a * Math.sin(2 * Math.PI * (k + 1) * u), 0)) + (counted - TURN_LENGTH) * Q(u)

/**
 * Height of a warp thread where it leaves the cloth for the shed. z0 = place of the last line; p, s0 = +-1 in the line before it and in it; base(z) = the
 * straight way to its mail. The weft in progress crosses at zw, there the thread needs the height `at`, will be s1 = +-1 and is woven in so far (0..1).
 */
export function shedHeight(z: number, pitch: number, z0: number, p: number, s0: number, base: (z: number) => number, zw: number, at: number, s1: number, woven: number): number {
  const amp = YARN.warp * pitch, d = (z0 - z) / pitch, w = Math.abs(z - zw) / pitch, on = zw < z0
  let y = base(z) + (s0 * amp - base(z0)) * (1 - Q(d)) + amp * crest(p, s0, on ? s1 * woven : 0) * A(d)
  if (on) y += (at - base(zw)) * (1 - Q(w)) + mix(-2 * HUMP * (at - base(zw)), amp * crest(s0, s1, 0), woven) * A(w)
  return y
}
/** behind z = 0, but without a corner there: how far, in metres */
export const back = (z: number, pitch: number): number => { const e = 0.5 * pitch; return 0.5 * (Math.sqrt(z * z + e * e) - z) }

export interface WeftIn { phase: number; dir: number; pitch: number; dry: boolean; ends: number; edge: number
  /** is thread i up in the line being woven; null as long as the shuttle has not been thrown */
  up: ((i: number) => boolean) | null
  /** is thread i up in the last beaten line */
  before(i: number): boolean
  /** the threads one can see: between them the weft is worked out in full */
  from: number; to: number; per: number }
export interface WeftOut {
  /** for every point x, y, z, place along the thread in spacings, half width, half height, how far it is woven in 0..1, 0 */
  points: Float32Array; count: number
  /** for every thread from -edge on: z and height above the middle plane of the weft where it crosses, how far it is woven in, 1 if it does cross */
  cross: Float32Array }
export const MAX_POINTS = 4096
export const weftOut = (): WeftOut => ({ points: new Float32Array(MAX_POINTS * 8), count: 0, cross: new Float32Array(4096 * 4) })

/** The weft in progress as one thread, from its hump on the outermost warp thread in the last line, round the bow and through the shed to the shuttle; at the beat it lies exactly as threads.ts draws the woven line and the turn before it. */
export function weftThread(o: WeftIn, out: WeftOut): WeftOut {
  const { pitch, ends, edge, up } = o, half = ends / 2 + edge, hw = half * pitch, c = weftCurve(o.phase, o.dir, hw, pitch, o.dry), { away, far, open, S, G, V, E, beaten, home, lift } = c
  const P = out.points, X = out.cross, [lw, lh] = looseWeft(pitch), cw = YARN.w * pitch, ch = YARN.h * pitch, tip = YARN.tip * pitch, sgn = (b: boolean): number => (b ? 1 : -1), R = warpRadius(pitch) + weftRadius(pitch)
  const outer = away < 0 ? ends + edge - 1 : -edge, xo = hw - pitch / 2, amp = YARN.weft * pitch, lo = -edge, hi = ends + edge - 1
  let n = 0
  const put = (q: V3, a: number, w: number, h: number, k: number): void => { if (n >= MAX_POINTS) return; const j = n++ * 8; P[j] = q[0]; P[j + 1] = q[1]; P[j + 2] = q[2]; P[j + 3] = a; P[j + 4] = w; P[j + 5] = h; P[j + 6] = k; P[j + 7] = 0 }
  const far2 = (q: V3, r: V3): number => Math.hypot(q[0] - r[0], q[1] - r[1], q[2] - r[2])
  const step = (q: V3, d: V3, l: number): V3 => [q[0] + d[0] * l, q[1] + d[1] * l, q[2] + d[2] * l], unit = (a: V3, b: V3): V3 => { const l = Math.max(1e-12, far2(a, b)); return [(b[0] - a[0]) / l, (b[1] - a[1]) / l, (b[2] - a[2]) / l] }
  /** height that the weave gives the weft at x, metres above the middle plane; beyond the outermost thread it eases away */
  const row = (f: (i: number) => boolean) => (i: number): number => sgn(f(Math.min(hi, Math.max(lo, i))))
  const crimp = (x: number): number => {
    if (!up) return 0
    const s = row(up), g = x / pitch + ends / 2 - 0.5, i = Math.floor(g)
    if (g < lo) return -amp * (s(lo) * (1 - Q(lo - g)) + crest(s(lo + 1), s(lo), s(lo)) * A(lo - g))
    if (g >= hi) return -amp * (s(hi) * (1 - Q(g - hi)) + crest(s(hi - 1), s(hi), s(hi)) * A(g - hi))
    return -amp * wave(s(i - 1), s(i), s(i + 1), s(i + 2), g - i)
  }
  /** how far the weft at this place is pressed into the weave: only near the cloth, and only where the open shed leaves it no room of its own */
  const woven = (x: number, z: number): number => { if (!up) return 0; const k = 1 - Math.min(1, Math.max(0, (home - z) / (6 * pitch))), room = (lift * Math.max(0, -z)) / 0.35; return k * k * (1 - Math.min(1, Math.max(0, (room - 1.2 * R) / (2 * R)))) * (1 - sm(hw, hw + far, Math.abs(x))) }
  /**
   * A soft bend that leaves a hump at A in the direction d and arrives at D along e: `a` and `b` say how far it keeps to each. At its beginning it
   * is bent downwards (or up) just as the hump is, so that hump and bend are one.
   */
  const bend = (A0: V3, d: V3, a: number, D: V3, e: V3, b: number, s: number) => {
    const C1 = step(A0, d, a), C2 = step(D, e, -b), r = Math.min(0.45, (0.45 * pitch) / a), need = -s * HUMP * amp * (3 * a / pitch) ** 2 - 6 * (C2[1] - 2 * C1[1] + A0[1])
    return (t: number): V3 => { const u = 1 - t, q = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t]; return [A0[0] * q[0] + C1[0] * q[1] + C2[0] * q[2] + D[0] * q[3], A0[1] * q[0] + C1[1] * q[1] + C2[1] * q[2] + D[1] * q[3] + need * r * r * A(t / r), A0[2] * q[0] + C1[2] * q[1] + C2[2] * q[2] + D[2] * q[3]] }
  }
  /** from a hump at the far edge, or after the beat, to the box: `level` is the height it goes down to, c how wide the bend is */
  const leave = (A0: V3, d: V3, level: number, width: number, s: number): { at(t: number): V3; L: V3 } => {
    const room = Math.max(1e-6, Math.abs(V[0] - A0[0])), b = Math.min(pitch / 2, 0.45 * room), w = Math.min(width, 0.35 * room), M = step(A0, d, b + w); M[1] = level
    const e = unit(M, V), l = Math.min(1.3 * w, 0.4 * far2(M, V)), raw = step(M, e, l), L = c.ease([...raw]), on = c.ease(step(raw, e, pitch / 50)); return { at: bend(A0, d, b + 1.15 * w, L, unit(L, on), l, s), L: raw }
  }
  /** near a hump the weft is still as wide as in the cloth; `l` = length of thread since */
  const wide = (l: number): number => 1 - sm(0.15 * pitch, far + pitch / 2, l)

  const s0 = -sgn(o.before(outer)), H0: V3 = [-away * xo, CLOTH_Y + s0 * amp, S[2]], outwards: V3 = [-away, 0, 0], a0 = half - 0.5, before = row(o.before)
  // it begins a little inside the last line, so that nothing shows of the joint
  { const b = outer, j = b + away, l = 2 * j - b; put([-away * (xo - pitch / 12), CLOTH_Y - amp * wave(before(b), before(b), before(j), before(l), 1 / 12), S[2]], a0 - 1 / 12, cw, ch, 1) }
  const box = (L: V3, a: number, m: (l: number) => number, from: number): void => { // straight on to the wall of the box and to the eye
    let l = from, old = c.ease([...L]); for (let i = 0; i < 16; i++) { const q = c.ease(i < 10 ? between(L, V, i / 10) : between(V, E, (i - 10) / 5)); l += far2(q, old); old = q; const k = m(l); put(q, a + l / pitch, mix(lw, cw, k), mix(lh, ch, k), k) }
  }
  for (let j = 3; j < 4 * (ends + 2 * edge); j += 4) X[j] = 0
  if (beaten) {
    const t = leave(H0, outwards, CLOTH_Y, far * open, s0), N = 48; let l = 0, old = H0
    for (let i = 0; i < N; i++) { const q = t.at((i / N) * (0.4 + (0.6 * i) / N)); l += far2(q, old); old = q; const k = wide(l); put(q, a0 + l / pitch, mix(lw, cw, k), mix(lh, ch, k), k) }
    box(t.L, a0, wide, l + far2(c.ease([...t.L]), old)); out.count = n; return out
  }
  // The straight way behind the bow: from J past the corner G to the far edge K, or to where the thread leaves the shuttle.
  const on = mix(pitch / 2, Math.min(far * 1.3, far2(G, V) * 0.4), open), J = step(G, unit(G, V), on); const past = (V[0] - away * xo) * away > 0; if (past) J[2] = Math.min(home, J[2])
  const K: V3 | null = past ? between(J, V, (away * xo - J[0]) / (V[0] - J[0])) : null; if (K) K[2] = Math.min(home, K[2])
  const end = K ?? V, level = (t: number): V3 => c.ease(between(J, end, t)), press = (q: V3): number => { const k = woven(q[0], q[2]); q[1] = mix(q[1], CLOTH_Y + crimp(q[0]), k); return k }
  const way = (t: number): V3 => { const q = level(t); press(q); return q }
  /** direction of the way at one of its ends, e = a little step inwards */
  const heading = (t: number, e: number): V3 => { const a = way(t), b = way(t + e), d = way(t + 2 * e), g = e > 0 ? 1 : -1; return unit([0, 0, 0], [0, 1, 2].map((i) => g * (4 * b[i] - 3 * a[i] - d[i])) as V3) }
  // 1. the bow; at the beat it is the turn of the cloth, and the twist is counted as there
  const J0 = way(0), kJ = woven(J0[0], J0[2]), counted = turnLength(half - 0.5), eps = Math.min(0.02, (0.05 * pitch) / Math.max(1e-6, far2(J, end))), open_ = bend(H0, outwards, pitch / 2 + 1.15 * far, J0, heading(0, eps), on, s0)
  // more places near the hump, where a fine thread bends within a hair's breadth
  const N = 64, at = (i: number): number => (i / N) * (0.4 + (0.6 * i) / N), bow: V3[] = [], len: number[] = [0]
  for (let i = 0; i <= N; i++) { const u = at(i), a = open_(u), t = turnAtEdge(u); bow.push(open > 0.9999 ? a : between([-away * (hw + t[0] * pitch), CLOTH_Y + s0 * amp * t[2], S[2] + (home - S[2]) * t[1]], a, open)); if (i) len.push(len[i - 1] + far2(bow[i], bow[i - 1])) }
  // Before the shuttle is thrown the thread only runs from the edge to the box. While it flies this turns into the bow and its twist into that of the line.
  const thrown = sm(0.38, 0.5, o.dry ? 0 : o.phase), aJ = a0 + counted + (away * J0[0]) / pitch + a0
  let g0 = 0, z0 = 0, y0 = 0, k0 = 0, first = true
  /** what the warp has to go round */
  const mark = (q: V3, k: number): void => {
    const g1 = q[0] / pitch + ends / 2 - 0.5, y = q[1] - CLOTH_Y
    if (up && !first) for (let e = Math.max(lo, Math.ceil(Math.min(g0, g1))); e <= Math.min(hi, Math.floor(Math.max(g0, g1))); e++) { const t = Math.abs(g1 - g0) < 1e-9 ? 1 : (e - g0) / (g1 - g0), j = (e + edge) * 4; X[j] = mix(z0, q[2], t); X[j + 1] = mix(y0, y, t); X[j + 2] = mix(k0, k, t); X[j + 3] = 1 }
    first = false; g0 = g1; z0 = q[2]; y0 = y; k0 = k
  }
  for (let i = 0; i < N; i++) {
    const u = at(i), q = bow[i], round = turnAtEdge(u)[3], k = Math.max(wide(len[i]), kJ * ease(2 * u - 1)), shut = alongTurn(u, counted), free = mix(len[i] / pitch, ((aJ - a0) * len[i]) / len[N], thrown)
    put(q, a0 + mix(shut, free, open), mix(mix(cw, tip, round), mix(lw, cw, k), open), mix(mix(ch, tip, round), mix(lh, ch, k), open), mix(1 - 0.6 * round, k, open))
    if (u > 0.5) mark(q, mix(1, k, open))
  }
  // 2. through the shed, close enough together for every thread in sight
  const ts: number[] = [0], span = (end[0] - J[0]) * away
  if (span > 3 * pitch) {
    const x0 = (o.from - ends / 2) * pitch, x1 = (o.to + 1 - ends / 2) * pitch, d = pitch / o.per, grid = (x: number): number => Math.round(x / d) * d, at = (x: number): number => ((x - J[0]) * away) / span
    const begin = Math.min(1, Math.max(0, at(grid(away > 0 ? x0 : x1)))), stop = Math.min(1, Math.max(0, at(away > 0 ? x1 : x0))), dt = d / span, off = at(grid(J[0])) // on the middles of the threads
    for (let k = 1; k < 12; k++) if ((begin * (12 - k)) / 12 > dt) ts.push((begin * k) / 12)
    for (let t = off + Math.ceil((begin - off) / dt - 1e-6) * dt; t < stop - 0.2 * dt && ts.length < 3600; t += dt) if (t > ts[ts.length - 1] + 0.2 * dt) ts.push(t)
    const e = ts[ts.length - 1]; for (let k = 1; k < 12; k++) if (((1 - e) * (12 - k)) / 12 > dt) ts.push(e + ((1 - e) * k) / 12)
  } else for (let i = 1; i < 40; i++) ts.push(i / 40)
  let l = 0, old = J0
  for (const t of ts) {
    const q = level(t), k = press(q); l += far2(q, old); old = q
    put(q, mix(a0 + (len[N] + l) / pitch, aJ + (away * (q[0] - J0[0])) / pitch, thrown), mix(lw, cw, k), mix(lh, ch, k), k); mark(q, k)
  }
  if (!K) { let z = l; for (let i = 0; i < 6; i++) { const q = c.ease(between(V, E, i / 5)); z += far2(q, old); old = q; put(q, mix(a0 + (len[N] + z) / pitch, aJ + (away * (V[0] - J0[0])) / pitch + (z - l) / pitch, thrown), lw, lh, 0) } out.count = n; return out }
  // 3. over the last thread and away to the box, as it will after the beat
  const HK = way(1), kK = woven(HK[0], HK[2]); mark(HK, kK)
  const t = leave(HK, heading(1, -eps), mix(level(1)[1], CLOTH_Y, kK), 0.8 * pitch, up ? -sgn(up(away > 0 ? hi : lo)) * kK : 0), aK = aJ + (away * (HK[0] - J0[0])) / pitch
  let z = 0; old = HK
  for (let i = 0; i < 48; i++) { const q = t.at((i / 48) * (0.4 + (0.6 * i) / 48)); z += far2(q, old); old = q; const k = kK * wide(z); put(q, aK + z / pitch, mix(lw, cw, k), mix(lh, ch, k), k) }
  box(t.L, aK, (x) => kK * wide(x), z + far2(c.ease([...t.L]), old))
  out.count = n
  return out
}
/** the height a warp thread needs where the weft in progress crosses it: over it or under it, never through it */
export function clearOf(s: number, base: number, weft: number, woven: number, pitch: number): number {
  const need = weft + s * mix(warpRadius(pitch) + weftRadius(pitch), (YARN.warp + YARN.weft) * pitch, woven)
  return mix(s > 0 ? Math.max(base, need) : Math.min(base, need), need, woven)
}

/** The way of the finished cloth: flat to the breast beam, round it, straight down and on to the cloth beam. */
export interface Way { flat: number; phi: number; R: number; /** length of the straight piece */ run: number }
export function clothWay(R: number): Way {
  const B = layout.breast, C = layout.clothBeam, dz = C.z - B.z, dy = C.y - B.y, D = Math.hypot(dz, dy), phi = Math.atan2(-dz, -dy) + Math.acos((R - B.r) / D)
  return { flat: B.z, phi, R, run: Math.hypot(C.y + R * Math.cos(phi) - B.y - B.r * Math.cos(phi), C.z + R * Math.sin(phi) - B.z - B.r * Math.sin(phi)) }
}
/** [y, z, normal y, normal z] at s metres from the fell */
export function onWay(w: Way, s: number): [number, number, number, number] {
  const B = layout.breast, C = layout.clothBeam
  if (s < w.flat) return [CLOTH_Y, s, 1, 0]
  s -= w.flat; const bend = B.r * w.phi, a = Math.min(w.phi, s / B.r), c = Math.cos(a), q = Math.sin(a)
  if (s < bend) return [B.y + B.r * c, B.z + B.r * q, c, q]
  s -= bend
  if (s < w.run) return [B.y + B.r * c - q * s, B.z + B.r * q + c * s, c, q]
  const e = w.phi + (s - w.run) / w.R; return [C.y + w.R * Math.cos(e), C.z + w.R * Math.sin(e), Math.cos(e), Math.sin(e)]
}
