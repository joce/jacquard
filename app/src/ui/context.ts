import type { Deck, SceneApi } from '../core/contract'
import type { DeckStore } from '../core/store'
import type { Loom } from '../core/runtime'

export class Signal<T> {
  private fns = new Set<(v: T) => void>()
  constructor(private v: T, private same: (a: T, b: T) => boolean = Object.is) {}
  get value(): T { return this.v }
  set value(v: T) { if (this.same(v, this.v)) return; this.v = v; for (const f of [...this.fns]) f(v) }
  on(f: (v: T) => void): () => void { this.fns.add(f); return () => this.fns.delete(f) }
}

export interface Spot { hook: number; card: number }
export interface Range { from: number; to: number }
const sameSpot = (a: Spot | null, b: Spot | null): boolean => a === b || (!!a && !!b && a.hook === b.hook && a.card === b.card)
const sameRange = (a: Range | null, b: Range | null): boolean => a === b || (!!a && !!b && a.from === b.from && a.to === b.to)

/** What the parts of the interface share. */
export interface Ctx {
  store: DeckStore
  loom: Loom
  scene: SceneApi
  /** square under the pointer, in either editor view or in 3D (card = -1 when only the hook is known) */
  hover: Signal<Spot | null>
  /** selected cards */
  cards: Signal<Range | null>
  /** a deck being drawn but not yet committed */
  preview: Signal<Deck | null>
  toast(text: string, action?: { label: string; run: () => void }): void
  say(text: string): void
  sound(name: 'punch'): void
}
export const makeSignals = () => ({
  hover: new Signal<Spot | null>(null, sameSpot), cards: new Signal<Range | null>(null, sameRange), preview: new Signal<Deck | null>(null),
})

/** Preferences kept between visits. Never throws: storage may be off. */
export const prefs = {
  get<T>(k: string, d: T): T { try { const v = localStorage.getItem(`jacquard.${k}`); return v === null ? d : JSON.parse(v) } catch { return d } },
  set(k: string, v: unknown): void { try { localStorage.setItem(`jacquard.${k}`, JSON.stringify(v)) } catch { /* private mode or full */ } },
}
