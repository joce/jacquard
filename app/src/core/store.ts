/** Holds the deck, its undo history, and tells listeners what changed. Decks are immutable, so a snapshot is only a reference. */
import type { Deck } from './contract'

export interface DeckChange {
  prev: Deck
  next: Deck
  /** changed cards: [from, to) in next replaces [from, oldTo) in prev */
  from: number; to: number; oldTo: number
  kind: 'edit' | 'load' | 'undo' | 'redo'
}
interface Entry { deck: Deck; label: string }

/** common head and tail by identity: O(n) comparisons of references, about 20 microseconds for 20 000 cards */
export function diffCards(a: Deck, b: Deck): { from: number; to: number; oldTo: number } {
  const x = a.cards, y = b.cards
  if (x === y) return { from: 0, to: 0, oldTo: 0 }
  const n = Math.min(x.length, y.length)
  let p = 0
  while (p < n && x[p] === y[p]) p++
  let s = 0
  while (s < n - p && x[x.length - 1 - s] === y[y.length - 1 - s]) s++
  return { from: p, to: y.length - s, oldTo: x.length - s }
}

export class DeckStore {
  private undoStack: Entry[] = []
  private redoStack: Entry[] = []
  private listeners = new Set<(c: DeckChange) => void>()
  private mergeKey: string | null = null
  /** undo keeps references to card lists; this bounds their total length (8 bytes each) */
  private static readonly BUDGET = 6_000_000
  private static readonly MAX_STEPS = 500
  constructor(private current: Deck) {}

  get deck(): Deck { return this.current }
  get canUndo(): boolean { return this.undoStack.length > 0 }
  get canRedo(): boolean { return this.redoStack.length > 0 }
  get undoLabel(): string { return this.undoStack.at(-1)?.label ?? '' }
  get redoLabel(): string { return this.redoStack.at(-1)?.label ?? '' }

  on(fn: (c: DeckChange) => void): () => void {
    this.listeners.add(fn)
    return () => this.listeners.delete(fn)
  }

  /** Apply an edit. Edits with the same mergeKey in a row (one brush stroke, one slider drag) become one undo step. */
  commit(next: Deck, label: string, mergeKey: string | null = null): void {
    const prev = this.current
    if (next === prev) return
    if (next.preset !== undefined && next.cards !== prev.cards) { next = { ...next }; delete next.preset } // no longer the ready-made one
    if (mergeKey === null || mergeKey !== this.mergeKey) {
      this.undoStack.push({ deck: prev, label })
      this.trim()
    }
    this.mergeKey = mergeKey
    this.redoStack.length = 0
    this.set(next, 'edit')
  }

  /** The next edit starts a new undo step. */
  endMerge(): void { this.mergeKey = null }

  /** Replace everything (preset, file). Can be undone too. */
  load(next: Deck, label = 'opening a pattern'): void {
    this.undoStack.push({ deck: this.current, label })
    this.trim()
    this.redoStack.length = 0
    this.mergeKey = null
    this.set(next, 'load')
  }

  undo(): string | null { return this.shift(this.undoStack, this.redoStack, 'undo') }
  redo(): string | null { return this.shift(this.redoStack, this.undoStack, 'redo') }

  private shift(from: Entry[], to: Entry[], kind: 'undo' | 'redo'): string | null {
    const e = from.pop()
    if (!e) return null
    to.push({ deck: this.current, label: e.label })
    this.mergeKey = null
    this.set(e.deck, kind)
    return e.label
  }

  private set(next: Deck, kind: DeckChange['kind']): void {
    const prev = this.current
    this.current = next
    const change = { prev, next, kind, ...diffCards(prev, next) }
    for (const fn of [...this.listeners]) fn(change)
  }

  private trim(): void {
    let sum = 0
    for (let i = this.undoStack.length - 1; i >= 0; i--) {
      sum += this.undoStack[i].deck.cards.length
      if (sum > DeckStore.BUDGET || this.undoStack.length - i > DeckStore.MAX_STEPS) {
        this.undoStack.splice(0, i + 1)
        break
      }
    }
  }
}
