/** Finds what would trouble a weaver: loose threads (floats), empty cards, hooks that never work. */
import type { Card, Deck } from './contract'
import { endCount } from './tie'
import { isBlank } from './deck'

/** Passing over or under more threads than this in one go, a thread catches on things. An 8-thread satin has 7. */
export const FLOAT_LIMIT = 16

export interface FloatSpot { kind: 'warp' | 'weft'; hook: number; card: number; length: number }
export interface Report {
  /** number of places where a warp thread lies loose along the cloth / the weft lies loose across it */
  warpFloats: number; weftFloats: number
  worst: FloatSpot | null
  blankCards: number; firstBlank: number
  idleHooks: number; firstIdle: number
}
interface CardRuns { count: number; hook: number; length: number }

export class Checker {
  /** per card result; survives edits of other cards because cards are immutable */
  private cache = new WeakMap<Card, CardRuns>()
  private key = ''

  check(d: Deck, limit = FLOAT_LIMIT): Report {
    const key = `${d.columns}/${d.tie}/${Math.min(d.repeats, 2)}/${limit}`
    if (key !== this.key) { this.cache = new WeakMap(); this.key = key }
    const C = d.columns, H = C * 8, n = d.cards.length
    const r: Report = { warpFloats: 0, weftFloats: 0, worst: null, blankCards: 0, firstBlank: -1, idleHooks: 0, firstIdle: -1 }
    const seen = (kind: 'warp' | 'weft', hook: number, card: number, length: number): void => {
      if (!r.worst || length > r.worst.length) r.worst = { kind, hook, card, length }
    }

    // across the cloth: the weft
    const any = new Uint8Array(C)
    for (let i = 0; i < n; i++) {
      const c = d.cards[i]
      for (let k = 0; k < C; k++) any[k] |= c.holes[k]
      let runs = this.cache.get(c)
      if (!runs) { runs = weftRuns(d, c, limit); this.cache.set(c, runs) }
      if (isBlank(c)) { r.blankCards++; if (r.firstBlank < 0) r.firstBlank = i; continue } // reported on its own
      if (runs.count) { r.weftFloats += runs.count; seen('weft', runs.hook, i, runs.length) }
    }
    for (let h = 0; h < H; h++) if (!(any[h >> 3] & (0x80 >> (h & 7)))) { r.idleHooks++; if (r.firstIdle < 0) r.firstIdle = h }

    // along the cloth: the warp. The set repeats, so the last card is followed by the first.
    const start = new Int32Array(H).fill(-1) // card where the present run began; -1 = no change seen yet
    const first = new Int32Array(H).fill(-1) // card of the first change
    const end = (h: number, from: number, to: number): void => {
      if (to - from > limit) { r.warpFloats++; seen('warp', h, from % n, to - from) }
    }
    for (let i = 1; i < n; i++) {
      const a = d.cards[i - 1].holes, b = d.cards[i].holes
      if (a === b) continue
      for (let k = 0; k < C; k++) {
        let x = a[k] ^ b[k]
        while (x) {
          const bit = Math.clz32(x) - 24
          x &= ~(0x80 >> bit)
          const h = k * 8 + bit
          if (start[h] < 0) first[h] = i
          else end(h, start[h], i)
          start[h] = i
        }
      }
    }
    const A = d.cards[n - 1].holes, B = d.cards[0].holes
    for (let h = 0; h < H; h++) {
      const m = 0x80 >> (h & 7)
      const flips = ((A[h >> 3] ^ B[h >> 3]) & m) !== 0
      if (start[h] < 0) { // never changes: idle hooks are reported on their own; always up is one endless float
        if (B[h >> 3] & m) { r.warpFloats++; seen('warp', h, 0, Infinity) }
      } else if (flips) { end(h, 0, first[h]); end(h, start[h], n) } else end(h, start[h], n + first[h])
    }
    return r
  }
}

/** Long runs of equal bits in one card, as they lie in the cloth: repeats join up, a point tie doubles at its turns. */
function weftRuns(d: Deck, c: Card, limit: number): CardRuns {
  const H = d.columns * 8
  const out: CardRuns = { count: 0, hook: 0, length: 0 }
  const note = (hook: number, length: number): void => {
    if (length <= limit) return
    out.count++
    if (length > out.length) { out.length = length; out.hook = hook }
  }
  const lens: number[] = [], at: number[] = []
  let prev = -1, from = 0
  for (let k = 0; k < d.columns; k++) {
    const b = c.holes[k]
    if (prev >= 0 && b === (prev ? 0xff : 0)) continue
    for (let i = 0; i < 8; i++) {
      const v = (b >> (7 - i)) & 1
      if (v !== prev) {
        if (prev >= 0) { lens.push(k * 8 + i - from); at.push(from) }
        from = k * 8 + i
        prev = v
      }
    }
  }
  lens.push(H - from); at.push(from)
  if (lens.length === 1) { note(0, endCount(d)); return out }
  const last = lens.length - 1
  for (let i = 1; i < last; i++) note(at[i], lens[i])
  if (d.tie === 'point') {
    note(at[last], lens[last] * 2 - 1)
    note(0, d.repeats > 1 ? lens[0] * 2 - 1 : lens[0])
  } else if (d.repeats > 1 && (c.holes[0] >> 7) === (c.holes[d.columns - 1] & 1)) note(at[last], lens[0] + lens[last])
  else { note(0, lens[0]); note(at[last], lens[last]) }
  return out
}
