import { blankDeck } from '../src/core/deck'
import type { Deck } from '../src/core/contract'
export function rnd(seed: number): () => number {
  return () => ((seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32)
}
export function randomDeck(columns: number, cards: number, seed = 1, extra: Partial<Deck> = {}): Deck {
  const r = rnd(seed)
  return { ...blankDeck(columns, 1, 1), ...extra, cards: Array.from({ length: cards }, () => ({ holes: Uint8Array.from({ length: columns }, () => r() * 256), shuttle: 0 })) }
}
