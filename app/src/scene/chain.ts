/**
 * The endless chain of cards as a chain of rigid links: exact statics, port of film/loomlib/chain.py, so film and app agree.
 * Pure numbers, no three.js. Joint k is the lacing between card k-1 and card k; the curve is the outer (numbered) face of the cards.
 * The position depends only on the number of cards, on how far the prism has turned (`turn`, in quarter turns, may be wound
 * either way) and on its swing; it moves without jumps. A light spring on top lets the free cards sway.
 * World metres, x to the weaver's right, y up.
 */
import { cylinderAngle } from '../core/cycle'
import { CARD, CYL, layout } from './dims'

const L = CARD.wid
const BAR_R = 0.012
const G1X = layout.railX0, RAILY = layout.railY
const HIGH_Y = 2.9
/** cards between the prism's lower inner corner and the front bar */
const A1 = 8.5
/** from this many cards on, the chain runs through the cradle */
export const LONG = 38
/** cards drawn at most: sixteen folds. Longer chains have their seam deep in the folds. */
export const CAP = 192
/** short chains hang free, but have to pass in front of the upper beam of the stand */
const LEAN_X = 0.082, LEAN_Y = 2.6

type P2 = [number, number]
interface Hung { p: P2[]; at0: P2; at1: P2 }

/** joints of m rigid links hanging from P to Q, and the pull (in card weights) on both ends */
export function hang(P: P2, Q: P2, m: number, pullOnly = false): Hung {
  if (m <= 0) return { p: [P], at0: [0, 0], at1: [0, 0] }
  const d0 = (Q[0] - P[0]) / L, d1 = (Q[1] - P[1]) / L, c = 1 / 4000, e2 = 1e-10, k0 = -(m - 1) / 2
  let H = (d0 / m) * Math.max(1, m / 3), V = d1 * 0.1
  const val = (h: number, v: number): number => { let s = 0, q = 0; for (let i = 0; i < m; i++) { const t = h * h + (v + k0 + i) ** 2 + e2; s += Math.sqrt(t); q += t } return s + (c * q) / 2 - h * d0 - v * d1 }
  let f = val(H, V)
  for (let it = 0; it < 120; it++) {
    let g0 = c * m * H - d0, g1 = -d1, a = c * m, b = 0, e = c * m
    for (let i = 0; i < m; i++) { const v = V + k0 + i, r = 1 / Math.sqrt(H * H + v * v + e2), r3 = r * r * r; g0 += H * r; g1 += v * r + c * v; a += (v * v + e2) * r3; b -= H * v * r3; e += (H * H + e2) * r3 }
    if (Math.abs(g0) + Math.abs(g1) < 1e-7) break
    const det = a * e - b * b, sH = -(e * g0 - b * g1) / det, sV = -(a * g1 - b * g0) / det, slope = g0 * sH + g1 * sV
    let t = 1, fn = f
    while (t > 1e-5) { fn = val(H + t * sH, V + t * sV); if (fn <= f + 1e-4 * t * slope + 1e-13) break; t *= 0.5 }
    H += t * sH; V += t * sV; f = fn
  }
  const p: P2[] = [[P[0], P[1]]], at0: P2 = [H, V + k0 - 0.5], at1: P2 = [-H, -(V + k0 + m - 0.5)]
  if (pullOnly) return { p, at0, at1 }
  for (let i = 0; i < m; i++) { const v = V + k0 + i, r = 1 / Math.sqrt(H * H + v * v + e2), q = p[i]; p.push([q[0] + (H * r + c * H) * L, q[1] + (v * r + c * v) * L]) }
  const ex = Q[0] - p[m][0], ey = Q[1] - p[m][1]
  for (let i = 0; i <= m; i++) { p[i][0] += (ex * i) / m; p[i][1] += (ey * i) / m }
  if (d0 * d0 + d1 * d1 < (m - 0.02) ** 2) {
    // a card that hangs level at the bottom carries no pull: fix its length
    for (let it = 0; it < 500; it++) {
      let worst = 0
      for (let i = 0; i < m; i++) worst = Math.max(worst, Math.abs(Math.hypot(p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1]) - L))
      if (worst < 2e-4) break
      for (let j = 0; j < 2; j++) for (let i = j; i < m; i += 2) {
        const x = p[i + 1][0] - p[i][0], y = p[i + 1][1] - p[i][1], q = Math.max(1e-9, Math.hypot(x, y)), s = (q - L) / 2 / q
        p[i][0] += x * s; p[i][1] += y * s; p[i + 1][0] -= x * s; p[i + 1][1] -= y * s
      }
      p[0] = [P[0], P[1]]; p[m] = [Q[0], Q[1]]
    }
  }
  return { p, at0, at1 }
}

/** joints a (incoming side, share f of the card) and b of the card that lies across a bar; balance of torque decides its slope */
function seesaw(G: P2, side: number, f: number, sIn: (a: P2) => P2, sOut: (b: P2) => P2, lo: number, hi: number): [P2, P2] {
  const place = (x: number): [P2, P2] => {
    const c = Math.cos(x), s = Math.sin(x), cx = G[0] - BAR_R * s * side, cy = G[1] + BAR_R * c * side
    return [[cx - f * L * c, cy - f * L * s], [cx + (1 - f) * L * c, cy + (1 - f) * L * s]]
  }
  lo = (lo * Math.PI) / 180; hi = (hi * Math.PI) / 180
  for (let i = 0; i < 18; i++) {
    const x = (lo + hi) / 2, [a, b] = place(x), wo = sOut(b), wi = sIn(a)
    const w0 = (1 - f) * wo[0] - f * wi[0], w1 = (1 - f) * wo[1] - f * wi[1]
    if (w1 * Math.cos(x) - w0 * Math.sin(x) > 0) lo = x; else hi = x
  }
  return place((lo + hi) / 2)
}

/** corners of the card square: 0 upper outer, 1 upper inner, 2 lower inner, 3 lower outer, turned by `deg` (0..90) */
export function prismCorners(travelMm: number, deg: number): P2[] {
  const th = Math.asin(Math.min(1, travelMm / 1000 / CYL.pivot)), c = Math.cos(th), s = Math.sin(th), R = CYL.half * Math.SQRT2
  return [0, 1, 2, 3].map((k) => { const a = ((135 - 90 * k - deg) * Math.PI) / 180, x = R * Math.cos(a), y = -CYL.pivot + R * Math.sin(a); return [CYL.x + x * c + y * s, CYL.y + CYL.pivot - x * s + y * c] })
}

// joint number, counted from the pressed card, that sits on each corner when the chain leaves or enters there
const EXIT: Record<number, number> = { 1: 1, 2: 0, 3: -1 }, ENTRY: Record<number, number> = { 0: 2, 3: 3, 2: 4 }
const cross = (a: P2, b: P2, o: P2): number => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
const exitAt = (cor: P2[], first: (s: number) => P2): number => { for (const [s, n] of [[1, 2], [2, 3]]) if (cross(cor[n], first(s), cor[s]) >= 0) return s; return 3 }
const entryAt = (cor: P2[], first: (s: number) => P2): number => { for (const [s, n] of [[0, 3], [3, 2]]) if (cross(cor[n], first(s), cor[s]) <= 0) return s; return 2 }

/** pull neighbouring joints back to one card width, those with weight 0 stay */
function rigid(n: number, at: (i: number) => P2, w: (i: number) => number, rounds: number, ring = false): void {
  for (let r = 0; r < rounds; r++) for (let i = 0; i + (ring ? 0 : 1) < n; i++) {
    const k = i + 1 < n ? i + 1 : 0, wa = w(i), wb = w(k), s = wa + wb; if (s < 1e-3) continue
    const a = at(i), b = at(k), x = b[0] - a[0], y = b[1] - a[1], q = Math.max(1e-9, Math.hypot(x, y)), e = (q - L) / q / s
    a[0] += x * e * wa; a[1] += y * e * wa; b[0] -= x * e * wb; b[1] -= y * e * wb
  }
}

interface Cradle { high: P2; A2: number; sp: number; drop: number }
const cradles = new Map<number, Cradle>()
function cradle(N: number): Cradle {
  let c = cradles.get(N)
  if (!c) {
    const drop = (HIGH_Y - RAILY) / L, tx = CYL.x - CYL.half, ty = CYL.y + CYL.half
    let m = 40, width = 0, high: P2 = [0, 0], A2 = 0
    for (let i = 0; i < 8; i++) { width = Math.min(Math.abs(layout.railX1 - layout.railX0), L + 0.03 + m * 0.005); high = [G1X - width, HIGH_Y]; A2 = (Math.hypot(tx - high[0], ty - high[1]) * 1.012) / L; m = N - 2 - A1 - A2 - 1 - drop }
    c = { high, A2, sp: (width - L) / m, drop }; cradles.set(N, c)
  }
  return c
}
/** where the high bar has to stand for a chain of N cards (undefined: no bar needed) */
export const highBar = (N: number): P2 | undefined => (N < LONG ? undefined : cradle(N).high)

/** card on the bar whose end, r beyond it, is one card from the wire R */
function triangle(r: number, R: P2): [P2, P2] {
  const C: P2 = [G1X, RAILY + BAR_R], x = R[0] - C[0], y = R[1] - C[1], q = Math.hypot(x, y)
  const ca = Math.min(1, Math.max(-1, (r * r + q * q - L * L) / (2 * Math.max(r, 1e-9) * q))), u = Math.min(1, r / (0.35 * L)), TAU = Math.PI * 2
  const ang = Math.PI + (((Math.atan2(y, x) % TAU) + TAU) % TAU + Math.acos(ca) - Math.PI) * u * u * (3 - 2 * u)
  return [C, [Math.cos(ang), Math.sin(ang)]]
}
const mod = (a: number, n: number): number => ((a % n) + n) % n

export interface Shape {
  /** joints by material number modulo N */
  x: Float64Array; y: Float64Array
  /** how freely each joint may sway, 0 at prism, bars and wires */
  free: Float32Array
  /** wires on the rails */
  rods: P2[]
}
export const newShape = (n: number): Shape => ({ x: new Float64Array(n).fill(NaN), y: new Float64Array(n).fill(NaN), free: new Float32Array(n), rods: [] })

/**
 * Chain of N cards (N >= 8). `turn` = quarter turns made: its whole part is the number of the card pressed on the needles,
 * the rest is the turn in progress. `travelMm` = swing of the prism.
 */
export function solveChain(N: number, turn: number, travelMm: number, out: Shape): void {
  let n = Math.floor(turn + 1e-9)
  const cor = prismCorners(travelMm, Math.max(0, (turn - n) * 90))
  // keep the numbers small: only their value modulo N matters
  turn -= n; n = mod(n, N); turn += n
  out.rods.length = 0
  const put = (k: number, p: P2[]): void => { const m = p.length - 1; for (let i = 0; i <= m; i++) { const q = mod(k + i, N); out.x[q] = p[i][0]; out.y[q] = p[i][1]; const w = Math.min(1, Math.max(0, Math.min(i, m - i) - 0.5) / 4); out.free[q] = w * w * (3 - 2 * w) } }
  const corners = (order: number[], table: Record<number, number>, s: number): void => { for (const q of order) { const k = mod(n + table[q], N); out.x[k] = cor[q][0]; out.y[k] = cor[q][1]; out.free[k] = 0; if (q === s) break } }

  if (N < LONG) {
    const free = (se: number, si: number): { k: number; p: P2[] } => {
      const je = n + EXIT[se], ji = n + ENTRY[si] - N, p = hang(cor[si], cor[se], je - ji).p
      let low = Infinity; for (const q of p) low = Math.min(low, q[1])
      const lean = LEAN_X * Math.min(1, Math.max(0, (2.7 - low) / 0.1))
      if (lean > 0) {
        for (const q of p) { const t = Math.min(1, Math.max(0, (2.865 - q[1]) / (2.865 - LEAN_Y))); q[0] -= lean * t * (2 - t) }
        p[0] = [cor[si][0], cor[si][1]]; p[p.length - 1] = [cor[se][0], cor[se][1]]
        rigid(p.length, (i) => p[i], (i) => (i === 0 || i === p.length - 1 ? 0 : 1), 40)
      }
      return { k: ji, p }
    }
    let se = 2, si = 0
    for (let i = 0; i < 3; i++) { se = exitAt(cor, (s) => { const p = free(s, si).p; return p[p.length - 2] }); si = entryAt(cor, (s) => free(se, s).p[1]) }
    const { k, p } = free(se, si)
    put(k, p); corners([1, 2, 3], EXIT, se); corners([0, 3, 2], ENTRY, si)
    return
  }
  const lay = cradle(N), k1 = turn - A1, ki = turn + 2 - N + lay.A2
  const a1 = Math.ceil(k1 - 1e-9), f1 = a1 - k1, ai = Math.floor(ki + 1e-9), fi = ki - ai
  const fold = N >= 64 ? 12 : 6
  const isRod = (k: number): boolean => { const q = mod(k, N); return q % fold === 0 && (q === 0 || N - q >= fold >> 1) }
  const rk: number[] = [], pos = new Map<number, P2>()
  for (let k = ai + 1; k < a1; k++) if (isRod(k) && k > ki + lay.drop) { pos.set(k, [k > k1 - 1 ? G1X - (k1 - k) * L : G1X - L - (k1 - 1 - k) * lay.sp, RAILY + BAR_R]); rk.push(k) }
  const r0 = rk[0], r1 = rk[rk.length - 1], G1: P2 = [G1X, RAILY]

  const front = memo((s: number) => {
    const J = n + EXIT[s], mIn = J - a1, mOut = a1 - 1 - r1, R = pos.get(r1)!
    let a: P2, b: P2
    if (mOut === 0) { b = R; a = [b[0] + L, b[1]] }
    else if (mOut === 1) { const [C, d] = triangle((1 - f1) * L, R); a = [C[0] - f1 * L * d[0], C[1] - f1 * L * d[1]]; b = [C[0] + (1 - f1) * L * d[0], C[1] + (1 - f1) * L * d[1]] }
    else [a, b] = seesaw(G1, -1, f1, (q) => hang(q, cor[s], mIn, true).at0, (q) => hang(q, R, mOut, true).at0, 100, 300)
    return [hang(a, cor[s], mIn).p, hang(R, b, mOut).p]
  })
  const se = exitAt(cor, (s) => { const p = front(s)[0]; return p[p.length - 2] })
  put(a1, front(se)[0]); put(r1, front(se)[1])
  let last: Hung | null = null, lastKey = ''
  for (let i = 0; i + 1 < rk.length; i++) {
    // folds of equal width have equal shape
    const A = pos.get(rk[i])!, B = pos.get(rk[i + 1])!, m = rk[i + 1] - rk[i], key = `${m}|${(B[0] - A[0]).toFixed(7)}`
    if (key !== lastKey || !last) { last = hang([0, 0], [B[0] - A[0], B[1] - A[1]], m); lastKey = key }
    put(rk[i], last.p.map((q) => [q[0] + A[0], q[1] + A[1]] as P2))
  }
  const back = memo((s: number) => {
    const Ji = n + ENTRY[s] - N, R = pos.get(r0)!, mLow = r0 - (ai + 1), mTop = ai - Ji
    const [i1, i0] = seesaw(lay.high, 1, 1 - fi, (q) => hang(q, R, mLow, true).at0, (q) => hang(q, cor[s], mTop, true).at0, -80, 130)
    return [hang(cor[s], i0, mTop).p, hang(i1, R, mLow).p]
  })
  const si = entryAt(cor, (s) => back(s)[0][1])
  put(n + ENTRY[si] - N, back(si)[0]); put(ai + 1, back(si)[1])
  // the cards that lie across the two bars may slide a little, so that every card keeps its width while a wire lands on the rails
  for (const k of [a1, a1 - 1, ai, ai + 1]) out.free[mod(k, N)] = 0.06
  corners([1, 2, 3], EXIT, se); corners([0, 3, 2], ENTRY, si)
  for (let k = ai - 1; k <= a1; k++) if (isRod(k)) { const q = mod(k, N); out.free[q] = 0; out.rods.push([out.x[q], out.y[q]]) }
}
function memo<T>(f: (s: number) => T): (s: number) => T { const m = new Map<number, T>(); return (s) => { if (!m.has(s)) m.set(s, f(s)); return m.get(s)! } }

/**
 * Quarter turns the prism has made at this phase: whole treads, the turn in progress, and what was wound by hand.
 * Winding happens while the prism stands out (phase 0.36 or 0.59). Before that, also when a tread is scrubbed backwards,
 * the card that was pressed at the start of the tread is still the one at the needles.
 */
export const turnAt = (chain: number, wound: number, phase: number): number => chain + (phase < 0.34 ? 0 : wound) + cylinderAngle(phase) / 90

/** Number of cards in the drawn chain: short sets are laced several times over, very long ones are cut in the folds. */
export const drawnCards = (cards: number): number => (cards < 8 ? Math.ceil(8 / cards) * cards : Math.min(cards, CAP))
/** Deck index of the card in slot j (0 = pressed on the needles) when card `first` lies there. */
export function cardInSlot(j: number, first: number, cards: number, drawn: number): number { return mod(first + (cards > drawn && j > drawn / 2 ? j - drawn : j), cards) }

/** farthest a joint may sway from its place of rest; less than the room between two folds */
const SWAY = 0.009

/** The solved chain plus a little life. Joints are kept by material number, so nothing has to be handed on when the prism turns. */
export class Chain {
  readonly shape: Shape
  private px: Float64Array; private py: Float64Array; private vx: Float64Array; private vy: Float64Array
  /** what is left of a sudden tip-over (a card at the bottom of a narrow fold can only fall to one side or the other) */
  private readonly ox: Float64Array; private readonly oy: Float64Array; private readonly tx: Float64Array; private readonly ty: Float64Array
  /** what is drawn: rest shape plus sway, by material number */
  private readonly at: P2[]
  private last = NaN; private lastTravel = NaN; private still = 0
  constructor(readonly n: number) { this.shape = newShape(n); this.px = new Float64Array(n); this.py = new Float64Array(n); this.vx = new Float64Array(n); this.vy = new Float64Array(n); this.ox = new Float64Array(n); this.oy = new Float64Array(n); this.tx = new Float64Array(n); this.ty = new Float64Array(n); this.at = Array.from({ length: n }, (): P2 => [0, 0]) }
  /** false when nothing moved */
  update(turn: number, travelMm: number, dt: number, snap: boolean): boolean {
    const same = turn === this.last && travelMm === this.lastTravel
    if (same && (this.still > 240 || snap)) return false
    const { x, y } = this.shape, f = this.shape.free
    if (!same) {
      this.tx.set(x); this.ty.set(y)
      solveChain(this.n, turn, travelMm, this.shape); this.still = 0
      const usual = 0.012 + 0.2 * Math.abs(turn - this.last)
      for (let i = 0; i < this.n; i++) { const dx = this.tx[i] - x[i], dy = this.ty[i] - y[i]; if (Math.abs(dx) + Math.abs(dy) > usual) { this.ox[i] += dx; this.oy[i] += dy; this.px[i] -= dx; this.py[i] -= dy } }
    } else this.still++
    if (!(Math.abs(turn - this.last) < 0.7)) snap = true
    this.last = turn; this.lastTravel = travelMm
    const steps = Math.max(1, Math.min(4, Math.ceil(dt / 0.008))), h = Math.min(dt, 0.033) / steps
    for (let i = 0; i < this.n; i++) {
      if (snap) { this.px[i] = x[i]; this.py[i] = y[i]; this.vx[i] = this.vy[i] = 0; continue }
      for (let q = 0; q < steps; q++) {
        this.vx[i] += ((x[i] - this.px[i]) * 190 - this.vx[i] * 5.5) * h; this.vy[i] += ((y[i] - this.py[i]) * 300 - this.vy[i] * 7.7) * h
        this.px[i] += this.vx[i] * h; this.py[i] += this.vy[i] * h
      }
    }
    const fade = Math.exp(-dt * 8)
    for (let i = 0; i < this.n; i++) {
      if (snap) this.ox[i] = this.oy[i] = 0; else { this.ox[i] *= fade; this.oy[i] *= fade }
      const dx = this.px[i] - x[i], dy = this.py[i] - y[i], d = Math.hypot(dx, dy), k = f[i] && d > 1e-9 ? (f[i] * SWAY * Math.tanh(d / SWAY)) / d : 0
      const o = f[i] > 0 ? 1 : 0
      this.at[i][0] = x[i] + dx * k + this.ox[i] * o; this.at[i][1] = y[i] + dy * k * 0.6 + this.oy[i] * o
    }
    rigid(this.n, (i) => this.at[i], (i) => f[i], 10, true)
    return true
  }
  /** joint j counted from the pressed card `base`, sway included */
  joint(base: number, j: number): P2 { return this.at[mod(base + j, this.n)] }
}
