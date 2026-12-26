/**
 * Binding (French: liage): how a picture becomes cloth. Port of film/patterns/binding.py,
 * proven against shared/decks/binding-vectors.json. Grid: x = hook, y = pick (0 = first card).
 *
 * The one idea: a table of ranks 0..n-1 laid out as an n-end satin. "Hole if rank < level" gives a
 * nested ladder of satins with `level` threads out of n on top, so no float is longer than n-1.
 */
import type { Grid } from './ops'

export const N = 8
export const STEP = 3
export const MAX_FLOAT = 9
export type Tie = 'straight' | 'point'

export function rankTable(n = N, step = STEP): Uint8Array {
  const rank = new Uint8Array(n)
  let k = 0
  for (let r = 0; r < n; r++) { rank[k] = r; k = (((k - step) % n) + n) % n }
  return rank
}
const rankAt = (rank: Uint8Array, p: number, h: number, n: number, step: number): number =>
  rank[(((h - step * p) % n) + n) % n]

/** level per square, 1..n-1 threads out of n on top */
export function weaveLevels(level: Grid, n = N, step = STEP): Grid {
  const rank = rankTable(n, step)
  const data = new Uint8Array(level.data.length)
  for (let p = 0, i = 0; p < level.h; p++) for (let h = 0; h < level.w; h++, i++)
    data[i] = rankAt(rank, p, h, n, step) < Math.min(n - 1, Math.max(1, level.data[i])) ? 1 : 0
  return { w: level.w, h: level.h, data }
}

export interface DamaskOptions { n?: number; step?: number; figure?: number; ground?: number; clean?: boolean; maxFloat?: number; tie?: Tie }

/** Two-tone cloth. mask 1 = figure (warp satin), 0 = ground (weft satin). */
export function damask(mask: Grid, o: DamaskOptions = {}): Grid {
  const { n = N, step = STEP, figure = n - 1, ground = 1, clean = true, maxFloat = MAX_FLOAT, tie = 'straight' } = o
  let holes = weaveLevels({ ...mask, data: mask.data.map(v => (v ? figure : ground)) }, n, step)
  if (clean) holes = cleanEdges(holes, mask, maxFloat, tie)
  return limitFloats(holes, maxFloat, tie)
}

export interface ShadedOptions { levels?: number; n?: number; step?: number; maxFloat?: number; tie?: Tie }

/** Many-tone cloth, as in woven portraits. gray 0..1 (1 = warp colour), levels 2..25. */
export function shaded(gray: { w: number; h: number; data: Float64Array }, o: ShadedOptions = {}): Grid {
  const { levels = 13, n = N, step = STEP, maxFloat = MAX_FLOAT, tie = 'straight' } = o
  const rank = rankTable(n, step), m = 2 * n
  const thr = new Int32Array(m * m)
  const SUB = [[0, 2], [3, 1]]
  for (let p = 0; p < m; p++) for (let h = 0; h < m; h++)
    thr[p * m + h] = 4 * rankAt(rank, p, h, n, step) + SUB[Math.floor(p / n)][Math.floor(h / n)]
  const data = new Uint8Array(gray.w * gray.h)
  for (let p = 0, i = 0; p < gray.h; p++) for (let h = 0; h < gray.w; h++, i++) {
    const g = Math.min(1, Math.max(0, gray.data[i]))
    const q = Math.floor(g * (levels - 1) + 0.5) / (levels - 1)
    const t = 4 + Math.floor(q * 4 * (n - 2) + 0.5)
    data[i] = thr[(p % m) * m + (h % m)] < t ? 1 : 0
  }
  return limitFloats({ w: gray.w, h: gray.h, data }, maxFloat, tie)
}

/** Hook index of each warp thread over one full repeat of the cloth. */
export function tieOrder(hooks: number, tie: Tie): Uint16Array {
  if (tie === 'point' && hooks > 2) {
    const o = new Uint16Array(2 * hooks - 2)
    for (let i = 0; i < o.length; i++) o[i] = i < hooks ? i : 2 * hooks - 2 - i
    return o
  }
  return Uint16Array.from({ length: hooks }, (_, i) => i)
}

/** Cells of the same value through i on a closed ring; `v` is the value to assume at i. */
function runThrough(at: (k: number) => number, len: number, i: number, v: number): number {
  let a = 0
  while (a < len - 1 && at((i - a - 1 + len) % len) === v) a++
  let b = 0
  while (b < len - 1 - a && at((i + b + 1) % len) === v) b++
  return a + b + 1
}

/** First run longer than max, in the order of a closed ring starting at its first change. */
function firstLong(at: (k: number) => number, len: number, max: number): [start: number, length: number] | null {
  let first = -1, start = -1
  let prev = at(len - 1)
  for (let i = 0; i < len; i++) {
    const v = at(i)
    if (v !== prev) {
      if (first < 0) first = i
      else if (i - start > max) return [start, i - start]
      start = i
      prev = v
    }
  }
  if (first < 0) return len > max ? [0, len] : null
  const l = first + len - start
  return l > max ? [start, l] : null
}

/** Break every float longer than maxFloat by turning one point of it: picks first, then threads, until nothing changes. */
export function limitFloats(g: Grid, maxFloat = MAX_FLOAT, tie: Tie = 'straight', passes = 40): Grid {
  const { w, h } = g
  const d = g.data.slice()
  const order = tieOrder(w, tie)
  const E = order.length

  const fix = (count: number, len: number, at: (i: number, k: number) => number,
    other: (i: number, k: number, v: number) => number, flip: (i: number, k: number) => void): boolean => {
    let changed = false
    for (let i = 0; i < count; i++) {
      const line = (k: number): number => at(i, k)
      for (let guard = 0; guard < 400; guard++) {
        if (len <= maxFloat) break
        const long = firstLong(line, len, maxFloat)
        if (!long) break
        const [s, l] = long
        let lo = Math.max(0, l - 1 - maxFloat), hi = Math.min(l - 1, maxFloat)
        if (lo > hi) { lo = maxFloat - 3; hi = maxFloat }
        let bestRun = Infinity, bestMid = Infinity, best = -1
        for (let j = lo; j <= hi; j++) {
          const c = (s + j) % len
          const run = other(i, c, 1 - line(c)), mid = Math.abs(2 * j - (l - 1))
          if (run < bestRun || (run === bestRun && mid < bestMid)) { bestRun = run; bestMid = mid; best = c }
        }
        flip(i, best)
        changed = true
      }
    }
    return changed
  }

  for (let k = 0; k < passes; k++) {
    const a = fix(h, E, (p, c) => d[p * w + order[c]],
      (p, c, v) => runThrough(q => d[q * w + order[c]], h, p, v), (p, c) => { d[p * w + order[c]] ^= 1 })
    const b = fix(w, h, (x, p) => d[p * w + x],
      (x, p, v) => { // a point tie mirrors the changed hook, so every end it drives takes the new value
        const row = p * w
        return runThrough(c => (order[c] === x ? v : d[row + order[c]]), E, x, v)
      }, (x, p) => { d[p * w + x] ^= 1 })
    if (!a && !b) break
  }
  return { w, h, data: d }
}

/** Remove single tie points that touch the outline of a figure and make it look bitten, where the floats allow it. */
export function cleanEdges(holes: Grid, mask: Grid, maxFloat = MAX_FLOAT, tie: Tie = 'straight'): Grid {
  const { w, h } = holes
  const d = holes.data.slice(), m = mask.data
  const order = tieOrder(w, tie)
  for (let p = 0; p < h; p++) for (let x = 0; x < w; x++) {
    const i = p * w + x, v = m[i] ? 1 : 0
    if (holes.data[i] === v) continue
    const on = (q: number, y: number): boolean => !!m[((q + h) % h) * w + ((y + w) % w)]
    if (on(p, x - 1) === !!v && on(p, x + 1) === !!v && on(p - 1, x) === !!v && on(p + 1, x) === !!v) continue
    d[i] ^= 1
    if (runThrough(q => d[q * w + x], h, p, d[i]) > maxFloat || runThrough(c => d[p * w + order[c]], order.length, x, d[i]) > maxFloat) d[i] ^= 1
  }
  return { w, h, data: d }
}
