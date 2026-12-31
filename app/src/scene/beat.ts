/**
 * Where the reed, its blades and the weft in progress may be, so that nothing passes through anything else.
 * Pure numbers, no three.js. World metres: x to the weaver's right, y up, z towards the weaver; the finished cloth begins at z = 0.
 * Sley coordinates: the same axes, from the sley's pivot, hanging plumb; the blades stand on its plane z = 0.
 */
import { griffe, IDLE, reed as reedLaw, shuttle as shuttleLaw, takeup } from '../core/cycle'
import { CLOTH_Y, LM, MAIL_Y, MAIL_Z, MM } from './dims'

export type V3 = [number, number, number]
const PIVOT_Y = LM.sleyPivotZ * MM, PIVOT_Z = -0.04, ARM = PIVOT_Y - CLOTH_Y, BACK = LM.reedBack * MM

/** Blades of the reed, as in the model (film/loomlib/loom.py). */
export const BLADE = { halfDepth: 0.0032, halfThick: 0.00022, y0: -1.001, y1: -0.892, reach: 0.3745 }
/** Front wall of the shuttle boxes, sley coordinates: it begins at this |x| and stands between z0 and z1 */
export const BOX = { x: 0.4004, z0: 0.0449, z1: 0.0615, top: -0.9585 }
/** the shuttle in sley coordinates: where it rests at either end, half its length, and the eye in the middle of its front, where the weft comes out */
export const SHUTTLE = { park: 0.525, half: 0.125, eyeY: -0.9755, eyeZ: 0.0406 }

export const warpRadius = (pitch: number): number => Math.min(pitch * 0.33, 0.0016)
export const weftRadius = (pitch: number): number => Math.max(0.0001, Math.min(0.0016, pitch * 0.4))

/**
 * How far the middle of the blades stands behind the edge of the cloth. The law in core/cycle.ts brings it to 0 at the beat, but a blade
 * has depth: its FRONT has to stop at the last weft. The difference fades out towards the drawn back position, where the race must
 * still lie along the lower threads.
 */
export const reedBehind = (lawMm: number): number => { const d = lawMm * MM; return d + (BLADE.halfDepth + 0.0001) * (1 - d / BACK) }
/** rotation of the sley about x that brings the blades there */
export const sleyAngle = (behind: number): number => Math.atan2(behind + PIVOT_Z, ARM)
export function sleyToWorld(p: V3, angle: number): V3 { const c = Math.cos(angle), s = Math.sin(angle); return [p[0], PIVOT_Y + p[1] * c - p[2] * s, PIVOT_Z + p[1] * s + p[2] * c] }

/**
 * Blades stand in gaps between warp threads: a whole number of threads per gap, near 4 mm for fine silk, every gap for coarse threads.
 * Threads that share a gap are pressed a little closer together where they pass the reed, as in a real one.
 */
export interface ReedLayout { spacing: number; offset: number; count: number; first: number; squeeze: number }
export function reedLayout(ends: number, pitch: number): ReedLayout {
  const k = Math.max(1, Math.round(0.004 / pitch)), spacing = k * pitch
  const offset = ends % 2 ? pitch / 2 : 0 // boundaries between threads lie at (j - ends/2) * pitch
  const lo = Math.ceil((-BLADE.reach - offset) / spacing), hi = Math.floor((BLADE.reach - offset) / spacing)
  const room = spacing / 2 - BLADE.halfThick - 0.00002 - warpRadius(pitch)
  return { spacing, offset, count: hi - lo + 1, first: offset + lo * spacing, squeeze: k > 1 ? Math.min(1, room / (((k - 1) / 2) * pitch)) : 1 }
}
/** x of a warp thread where it passes the reed */
export function xInReed(x: number, r: ReedLayout): number { const c = (Math.floor((x - r.offset) / r.spacing) + 0.5) * r.spacing + r.offset; return c + (x - c) * r.squeeze }

/** The race lies 0.9 mm under the lower threads of a fine warp. Thick threads need more room, so their mails hang a little higher. */
export const mailRaise = (pitch: number): number => 1.7 * Math.max(0, warpRadius(pitch) - 0.0007)
/** height of the threads that stay down, and of those lifted by `lift` metres, at z <= 0 */
export const lowerWarp = (z: number, pitch: number): number => CLOTH_Y - ((CLOTH_Y - MAIL_Y - mailRaise(pitch)) / -MAIL_Z) * Math.max(0, -z)
export const upperWarp = (z: number, lift: number, pitch: number): number => lowerWarp(z, pitch) + (lift * Math.max(0, -z)) / -MAIL_Z
/** top of the race in sley coordinates; it falls towards the reed */
export const RACE = { z0: 0.0068, z1: 0.0513, tilt: Math.atan2(BACK + PIVOT_Z, ARM) + Math.atan((CLOTH_Y - MAIL_Y) / -MAIL_Z) }
export const raceTop = (z: number): number => { // drawn back it lies 0.9 mm under the plane of the lower threads
  const a = sleyAngle(BACK), c = Math.cos(a), s = Math.sin(a), k = (CLOTH_Y - MAIL_Y) / -MAIL_Z
  return (CLOTH_Y - 0.0009 + k * PIVOT_Z - PIVOT_Y + z * (s + k * c)) / (c - k * s)
}
/** the shuttle slides on the threads, so on thick ones it rides higher */
export const shuttleRaise = (pitch: number): number => Math.max(0, warpRadius(pitch) - 0.0005)

const sm = (a: number, b: number, x: number): number => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t) }
export const WEFT_POINTS = 68

/** The turn of the weft in the finished cloth: half an oval round the outermost thread, from the middle of one line to the middle of the next. cloth.ts draws the same one. In parts of the thread pitch. */
export const TURN = { out: 0.8, r: 0.42, tip: 0.3 }
/** how far the bow of the weft stands out from the cloth while it is open */
export const bowOut = (pitch: number): number => 0.0045 + 0.5 * pitch
/** 1 = the bow at the edge is open, 0 = drawn to the small turn. The reed closes it as it comes home; behind the shuttle the next one opens. */
export const bowOpen = (phase: number): number => (phase >= 0.75 ? sm(0.75, 0.92, phase) : phase < 0.5 ? 1 : sm(0, 60, reedLaw(phase)))

/**
 * The weft in progress. It is one thread with the line woven last: it begins where that line leaves the outermost warp thread, runs out in
 * a bow round that thread and through the open shed to the eye of the shuttle. The reed draws the bow to the small turn and lays the
 * thread in its place; from then on (phase 0.75) cloth.ts draws both, and what is left here is the piece from the far edge to the shuttle.
 * halfWidth is that of the whole cloth with its edge threads. dir = +1 when the shuttle flies to the weaver's right on this pick.
 * `dry` = the machine is trodden without weaving. `full` tells for every point how far the thread has spread to its width in the cloth, 0..1.
 */
export function weftPath(phase: number, dir: number, halfWidth: number, pitch: number, dry = false, out: V3[] = [], full: number[] = []): V3[] {
  const { beaten, open, far, away, S, J, K, L, V, E, bow, corner, ease, leave } = weftCurve(phase, dir, halfWidth, pitch, dry)
  const nBow = 16, nEnd = 6, nTail = K ? 17 : 0, nWay = WEFT_POINTS - nBow - nEnd - nTail
  for (let i = 0; i < nBow; i++) out[i] = bow(i / nBow)
  for (let i = 0; i < nWay; i++) out[nBow + i] = beaten ? leave(J, i / nWay) : between(J, K ?? V, Math.pow(i / nWay, 1.7)) // closer together where it climbs on to the lower threads
  if (K) for (let i = 0; i < nTail; i++) out[nBow + nWay + i] = i < 9 ? corner(i / 9) : leave(L, (i - 9) / (nTail - 9))
  for (let i = 0; i < nEnd; i++) out[WEFT_POINTS - nEnd + i] = between(V, E, i / (nEnd - 1))
  out.length = WEFT_POINTS
  out.forEach((q, i) => {
    const near = 1 - sm(0, far, Math.hypot(q[0] - S[0], q[1] - S[1], q[2] - S[2])), past = away * q[0] - halfWidth
    full[i] = beaten ? near : Math.max(near, (1 - open) * (past > 0 ? 1 - sm(0, far, past) : 1))
    ease(q)
  })
  return out
}

export const between = (A: V3, B: V3, t: number): V3 => [A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, A[2] + (B[2] - A[2]) * t]
/** The pieces of that way: the bow from S to J, straight on to K, the far edge (if the shuttle is past it), and by V, the end of the box wall, to the eye E. `ease` lays a point of them where the threads and the slack let it lie. */
export interface WeftCurve { beaten: boolean; open: number; far: number; away: number; home: number; lift: number; S: V3; G: V3; J: V3; K: V3 | null; /** the rounded corner where it leaves the warp at K, and where that ends */ corner(t: number): V3; L: V3; V: V3; E: V3; bow(t: number): V3; ease(q: V3): V3; leave(A: V3, t: number): V3 }
export function weftCurve(phase: number, dir: number, halfWidth: number, pitch: number, dry = false): WeftCurve {
  const p = dry ? 0 : phase, beaten = p >= 0.75, rf = weftRadius(pitch), rw = warpRadius(pitch), R = rw + rf
  const a = sleyAngle(reedBehind(dry ? 0 : reedLaw(p))), up = beaten ? 0 : takeup(p), home = 0.5 * pitch, far = bowOut(pitch)
  // silk does not break off sharply: where it leaves the warp for the box it always keeps a bend about one thread wide
  const least = (0.8 * pitch) / far, open = beaten ? Math.max(least, bowOpen(p)) : bowOpen(p)
  const from = beaten ? dir : -dir, sx = dir * SHUTTLE.park * (2 * (dry ? 0 : shuttleLaw(p)) - 1)
  const lift = Math.max(0, griffe(p) - IDLE) * MM
  // Inside the warp it lies over the lower threads and under the lifted ones; close to the cloth they leave no room, and it runs in the middle.
  // Outside, over the length of a bow, it eases to where it wants to be.
  const settle = (x: number, y: number, z: number): number => {
    const k = 1 - sm(halfWidth, halfWidth + far, Math.abs(x)); if (k <= 0) return y
    const low = lowerWarp(z, pitch), high = upperWarp(z, lift, pitch)
    return y + ((low + R > high - R ? (low + high) / 2 : Math.min(high - R, Math.max(low + R, y))) - y) * k
  }
  const mix = between
  const E = sleyToWorld([sx, SHUTTLE.eyeY + shuttleRaise(pitch), SHUTTLE.eyeZ + rf], a), side = Math.sign(sx) || 1
  // once the shuttle is in its box, the thread turns round the end of the box wall
  const wall = sleyToWorld([side * (BOX.x - 0.0004 - rf), -0.9715, Math.min(BOX.z0 - rf - 0.0002, 0.042)], a)
  const V = mix(E, wall, sm(BOX.x - 0.002, BOX.x + 0.03, Math.abs(E[0]))); V[0] = side * Math.min(Math.abs(E[0]), Math.abs(wall[0]))
  // S: the end of the last line; the cloth has moved on by the take-up of this pick. G: the far corner of the bow, at the end level with the new line, before that as far back as the reed leaves room
  const S: V3 = [from * halfWidth, CLOTH_Y, (0.5 + up) * pitch], G: V3 = [from * (halfWidth + far * open), CLOTH_Y, home - (dry ? 0 : 0.8 * far * open * sm(0, 60, reedLaw(p)))]
  const len = Math.hypot(V[0] - G[0], V[1] - G[1], V[2] - G[2]), small = beaten ? 0 : (4 / 3) * TURN.out * pitch
  const out0 = small + (far * 1.15 - small) * open, back = small * (1 - open), on = Math.min(far * 1.3 * open, len * 0.4)
  const P1: V3 = [S[0] + from * out0, S[1], S[2]], P2 = mix(G, V, -back / len), J = mix(G, V, on / len)
  // where it leaves the warp again it is never further forward than the place of the new line
  const away = -from, edge = away * halfWidth, K = !beaten && (V[0] - edge) * away > 0 ? mix(J, V, (edge - J[0]) / (V[0] - J[0])) : null
  if (K) K[2] = Math.min(home, K[2])
  // out of the warp to the box: it lies on the last thread there, bends as it does after the beat, and falls to the box; most points where it does
  const at: V3 = K ? [K[0], settle(K[0], K[1], K[2]), K[2]] : S, wide = K ? Math.min(least * far, 0.4 * Math.abs(V[0] - K[0])) : 0
  const G2: V3 = [at[0] + away * wide, at[1], at[2]], len2 = Math.max(1e-9, Math.hypot(V[0] - G2[0], V[1] - G2[1], V[2] - G2[2])), L = mix(G2, V, Math.min(1.3 * wide, len2 * 0.4) / len2), Q1: V3 = [at[0] + away * wide * 1.15, at[1], at[2]]
  const cubic = (A: V3, B: V3, C: V3, D: V3, t: number): V3 => { const u = 1 - t, b = [u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t]; return [0, 1, 2].map((i) => A[i] * b[0] + B[i] * b[1] + C[i] * b[2] + D[i] * b[3]) as V3 }
  const corner = (t: number): V3 => cubic(at, Q1, G2, L, t), bow = (t: number): V3 => cubic(S, P1, P2, J, t)
  const leave = (A: V3, u: number): V3 => { const t = Math.min(0.8, far / Math.max(1e-6, Math.abs(V[0] - A[0]))); return mix(A, V, u < 0.7 ? (u / 0.7) * t : t + ((u - 0.7) / 0.3) * (1 - t)) }
  // gently slack while the shuttle flies
  const slack = beaten || p < 0.38 ? 0 : 0.005 * sm(0.38, 0.45, p) * (1 - sm(0.54, 0.61, p)), whole = Math.max(1e-6, away * (E[0] - S[0]))
  const ease = (q: V3): V3 => {
    const sag = slack * Math.min(1, whole / 0.1) * Math.sin(Math.PI * Math.min(1, Math.max(0, (away * (q[0] - S[0])) / whole)))
    q[2] -= sag; q[1] = settle(q[0], q[1] - sag / 2, q[2]); return q
  }
  return { beaten, open, far, away, home, lift, S, G, J, K, L, V, E, bow, corner, ease, leave }
}
