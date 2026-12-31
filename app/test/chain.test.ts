import { describe, expect, it } from 'vitest'
import { cylinderAngle, cylinderTravel, griffe } from '../src/core/cycle'
import { CARD, layout } from '../src/scene/dims'
import { Chain, highBar, LONG, newShape, solveChain } from '../src/scene/chain'

const BAR = 0.012
/** smallest distance of the drawn cards from a bar, mm, minus what the bar takes */
const room = (n: number, at: (k: number) => [number, number], G: [number, number], R: number): number => {
  let best = Infinity
  for (let k = 0; k < n; k++) {
    const a = at(k), b = at((k + 1) % n), dx = b[0] - a[0], dy = b[1] - a[1]
    const t = Math.min(1, Math.max(0, ((G[0] - a[0]) * dx + (G[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    best = Math.min(best, Math.hypot(a[0] + t * dx - G[0], a[1] + t * dy - G[1]))
  }
  return (best - R) * 1000
}
const front: [number, number] = [layout.railX0, layout.railY]

describe('the cards on the two bars of the cradle', () => {
  for (const n of [LONG, 46, 48, 64, 96, 136, 192]) {
    it(`${n} cards never cut the wood and keep their width`, () => {
      const s = newShape(n); let low = Infinity, high = Infinity, off = 0
      for (let u = 0; u < 12; u++) for (let i = 0; i <= 24; i++) {
        const p = 0.115 + (0.13 * i) / 24
        solveChain(n, 6 + u + cylinderAngle(p) / 90, cylinderTravel(griffe(p)), s)
        const at = (k: number): [number, number] => [s.x[k], s.y[k]]
        low = Math.min(low, room(n, at, front, BAR)); high = Math.min(high, room(n, at, highBar(n)!, BAR + CARD.thick))
        for (let k = 0; k < n; k++) off = Math.max(off, Math.abs(Math.hypot(s.x[(k + 1) % n] - s.x[k], s.y[(k + 1) % n] - s.y[k]) - CARD.wid) * 1000)
      }
      expect(low).toBeGreaterThan(-0.3); expect(high).toBeGreaterThan(-0.3); expect(off).toBeLessThan(2)
    })
  }
  it('also while the chain sways', () => {
    const n = 96, c = new Chain(n); let low = Infinity, high = Infinity
    for (let f = 0; f < 780; f++) {
      const u = 6 + f / 60, p = u % 1; c.update(Math.floor(u) + cylinderAngle(p) / 90, cylinderTravel(griffe(p)), 1 / 60, f === 0)
      const at = (k: number): [number, number] => c.joint(0, k) as [number, number]
      low = Math.min(low, room(n, at, front, BAR)); high = Math.min(high, room(n, at, highBar(n)!, BAR + CARD.thick))
    }
    expect(low).toBeGreaterThan(-0.5); expect(high).toBeGreaterThan(-0.5)
  })
})
