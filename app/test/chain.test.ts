/** The drawn chain of cards: never cuts anything it hangs beside, for any size of set, and always shows the card that is obeyed. */
import { describe, expect, it } from 'vitest'
import { cylinderAngle, cylinderTravel, griffe } from '../src/core/cycle'
import { DeckStore } from '../src/core/store'
import { Loom } from '../src/core/runtime'
import { randomDeck } from './helpers'
import { cardInSlot, Chain, drawnCards, LONG, prismCorners, turnAt } from '../src/scene/chain'
import { CARD, CYL, MX, MY } from '../src/scene/dims'

type P = [number, number]
/** signed distance to an upright rectangle, negative inside */
const box = (p: P, x0: number, y0: number, x1: number, y1: number): number => { const dx = Math.max(x0 - p[0], p[0] - x1), dy = Math.max(y0 - p[1], p[1] - y1); return Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) + Math.min(Math.max(dx, dy), 0) }
/** timbers of the model that span the room of the cards (measured from loom.glb): x0 y0 x1 y1 */
const TIMBER: [string, number, number, number, number][] = [
  ['front bar', -0.5313, 2.6074, -0.5078, 2.6328], ['upper beam of the stand', -0.1953, 2.5176, -0.1348, 2.5742], ['lower beam of the stand', -0.1895, 2.1348, -0.1406, 2.1855],
  ['long rail of the loom', -0.6504, 1.8496, -0.5391, 2.0],
]
const eye = (r: number): number => MY + (288 - r * 6.85) / 1000
function clearances(N: number, c: Chain, turn: number, travel: number): Record<string, number> {
  const base = Math.floor(turn + 1e-9), cor = prismCorners(travel, (turn - base) * 90), cx = (cor[0][0] + cor[2][0]) / 2, cy = (cor[0][1] + cor[2][1]) / 2
  const ux = (cor[1][0] - cor[0][0]) / CARD.wid, uy = (cor[1][1] - cor[0][1]) / CARD.wid, half = CYL.half - CARD.thick
  const r: Record<string, number> = { prism: 1, 'needle board': 1, 'needle points': 1, lacing: 0 }; for (const t of TIMBER) r[t[0]] = 1
  for (let j = 0; j < N; j++) {
    const a = c.joint(base, j), b = c.joint(base, j + 1), l = Math.hypot(b[0] - a[0], b[1] - a[1])
    r.lacing = Math.max(r.lacing, Math.abs(l - CARD.wid))
    const dx = (b[0] - a[0]) / l, dy = (b[1] - a[1]) / l, mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2
    if (Math.hypot(mx - cx, my - cy) > 0.2 && !TIMBER.some(([, x0, y0, x1, y1]) => box([mx, my], x0, y0, x1, y1) < 0.08)) continue
    for (let i = 0; i <= 12; i++) for (const t of [0, CARD.thick]) {
      const s = (i / 12 - 0.5) * CARD.draw, p: P = [mx + dx * s - dy * t, my + dy * s + dx * t] // t: towards the inner side
      const q: P = [(p[0] - cx) * ux + (p[1] - cy) * uy, -(p[0] - cx) * uy + (p[1] - cy) * ux]
      r.prism = Math.min(r.prism, box(q, -half, -half, half, half))
      r['needle board'] = Math.min(r['needle board'], box(p, MX, MY + 0.229, MX + 0.012, MY + 0.299))
      // needles at rest stick out 12 mm; only the card on the prism may touch them
      if (j > 0 || turn - base > 0.02) r['needle points'] = Math.min(r['needle points'], box(p, MX - 0.012 + (travel < 9 ? 0.009 - travel / 1000 : 0), eye(7) - 0.001, MX, eye(0) + 0.001))
      for (const [n, x0, y0, x1, y1] of TIMBER) if (!(n === 'front bar' && N >= LONG)) r[n] = Math.min(r[n], box(p, x0, y0, x1, y1))
    }
  }
  return r
}

describe('chain of cards', () => {
  it('draws at the needles the card the hooks obey, whatever is chosen, wound, scrubbed or edited', () => {
    let seed = 11; const r = (): number => (seed = (seed * 16807) % 2147483647) / 2147483647
    for (const n of [1, 2, 5, 8, 17, 60, 500]) {
      const loom = new Loom(new DeckStore(randomDeck(4, n, n)))
      let last = loom.chain + loom.wound, seen = 0
      for (let i = 0; i < 20000; i++) {
        const q = r()
        if (q < 0.01) loom.goToCard(Math.floor(r() * n)); else if (q < 0.013) loom.run(); else if (q < 0.015) loom.pause(); else if (q < 0.02) loom.scrub(r()); else if (q < 0.03) loom.footDown(); else if (q < 0.04) loom.footUp()
        loom.tick(1 / 60)
        const p = loom.phase, turn = turnAt(loom.chain, loom.wound, p)
        if (cylinderTravel(griffe(p)) < 9) { // a card touches the needles
          const drawn = cardInSlot(0, ((Math.floor(turn + 1e-9) % n) + n) % n, n, drawnCards(n))
          expect(drawn, `${n} cards, step ${i}, phase ${p}`).toBe(p < 0.47 ? loom.cardIndex : loom.nextCardIndex); seen++
          expect(Math.abs(turn - Math.round(turn))).toBeLessThan(1e-6) // and lies square on them
        }
        expect(loom.wound % 1 === 0 || cylinderTravel(griffe(p)) > 77, 'wound only while the prism is out').toBe(true)
        last = turn
      }
      expect(seen).toBeGreaterThan(1000); expect(Number.isFinite(last)).toBe(true)
    }
  }, 60_000)

  const sizes = [...Array.from({ length: 200 }, (_, i) => i + 1), 400, 1000, 3200]
  it('clears prism, needles, beams and cradle at 100 phases for every size of set', () => {
    const worst: Record<string, [number, string]> = {}, done = new Set<number>()
    for (const cards of sizes) {
      const N = drawnCards(cards); if (done.has(N)) continue; done.add(N)
      const c = new Chain(N)
      for (let k = 0; k < 200; k++) { // two treads at 36 a minute, sway included; the start differs so that the wires are met everywhere
        const p = (k % 100) / 100, pick = (N * 7) % 12 + Math.floor(k / 100), travel = cylinderTravel(griffe(p)), turn = pick + cylinderAngle(p) / 90
        c.update(turn, travel, 1 / 60, k === 0)
        const r = clearances(N, c, turn, travel)
        for (const n in r) { const v = n === 'lacing' ? -r[n] : r[n]; if (!worst[n] || v < worst[n][0]) worst[n] = [v, `${cards} cards, tread ${pick}, phase ${p}`] }
      }
    }
    const mm = Object.fromEntries(Object.entries(worst).map(([k, v]) => [k, `${(v[0] * 1000).toFixed(2)} mm at ${v[1]}`]))
    console.log(mm)
    expect(worst.prism[0], mm.prism).toBeGreaterThan(-0.0003)
    expect(worst['needle board'][0], mm['needle board']).toBeGreaterThan(0.001)
    expect(worst['needle points'][0], mm['needle points']).toBeGreaterThan(-0.0003)
    for (const [n] of TIMBER) expect(worst[n][0], `${n}: ${mm[n]}`).toBeGreaterThan(0)
    expect(-worst.lacing[0], mm.lacing).toBeLessThan(0.0066)
  }, 120_000)
})
