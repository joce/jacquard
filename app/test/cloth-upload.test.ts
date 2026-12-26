/** The cloth's textures are sent row by row while weaving, but whole whenever the card holds nothing valid: a mix of both would leave the cloth black or stale. */
import { describe, expect, it } from 'vitest'
import { Loom } from '../src/core/runtime'
import { DeckStore } from '../src/core/store'
import { buildCloth, type Cloth } from '../src/scene/cloth'
import { randomDeck } from './helpers'

/** what three does with a texture when it is drawn: one row per range, or everything when there are none */
function draw(c: Cloth, card: Map<unknown, Uint8Array>, seen: Map<unknown, number>): void {
  for (const t of c.textures) {
    if (seen.get(t) === t.version) continue
    const src = t.image.data as unknown as Uint8Array, had = card.get(t) ?? new Uint8Array(src.length)
    if (t.updateRanges.length) for (const r of t.updateRanges) had.set(src.subarray(r.start, r.start + r.count), r.start); else had.set(src)
    card.set(t, had); t.clearUpdateRanges(); seen.set(t, t.version); t.onUpdate?.(t)
  }
}
const same = (c: Cloth, card: Map<unknown, Uint8Array>): boolean => c.textures.every((t) => { const a = t.image.data as unknown as Uint8Array, b = card.get(t)!; return a.length === b.length && a.every((v, i) => v === b[i]) })

describe('cloth textures', () => {
  it('are whole on the card after a lost context, new cloth or a long jump, at every phase', () => {
    for (const phase of [0, 0.3, 0.74, 0.76, 0.9, 0.999]) for (const what of ['lost', 'lost, two updates before the first picture', 'cleared', 'jump'] as const) {
      const loom = new Loom(new DeckStore(randomDeck(3, 24, 5))), c = buildCloth()
      let card = new Map<unknown, Uint8Array>(), seen = new Map<unknown, number>()
      loom.on('cloth-cleared', () => c.reset())
      const frame = (): void => { c.sync(loom); c.frame(loom, 0, loom.phase) }
      loom.weave(40, 0.1); for (let i = 0; i < 60; i++) { loom.tick(1 / 60); frame(); draw(c, card, seen) }
      if (what === 'cleared') loom.clearCloth()
      if (what === 'jump') { loom.weave(5000, 0.05); for (let i = 0; i < 20; i++) loom.tick(1 / 60) }
      loom.scrub(phase)
      if (what.startsWith('lost')) { card = new Map(); seen = new Map(); c.reset(); for (const t of c.textures) t.clearUpdateRanges() }
      frame()
      if (what.includes('two')) { loom.scrub(phase > 0.5 ? 0.2 : 0.8); frame() }
      draw(c, card, seen)
      expect(same(c, card), `${what}, phase ${phase}`).toBe(true)
      // and rows by themselves are enough again afterwards
      loom.run(); for (let i = 0; i < 200; i++) { loom.tick(1 / 60); frame(); draw(c, card, seen) }
      expect(same(c, card), `${what}, weaving on from phase ${phase}`).toBe(true)
    }
  }, 30_000)
})
