/** Test page for the scene alone. URL: ?view=hooks&phase=.2&deck=flower|small|two&run=1&speed=40&q=high&labels=1 */
import { damask } from '../core/binding'
import type { Card, Deck, ViewName } from '../core/contract'
import { Loom } from '../core/runtime'
import { DeckStore } from '../core/store'
import { createScene } from './index'

const Q = new URLSearchParams(location.search)
function flower(columns: number, n: number, o: Partial<Deck> = {}): Deck {
  const W = columns * 8, mask = new Uint8Array(W * n)
  for (let y = 0; y < n; y++) for (let x = 0; x < W; x++) {
    const f = (cx: number, cy: number, R: number, k: number) => { const dx = x - cx, dy = ((y - cy + n * 1.5) % n) - n / 2, r = Math.hypot(dx, dy), a = Math.atan2(dy, dx); const e = R * (0.62 + 0.38 * Math.cos(a * k)); return (r < e && !(Math.abs(r - e * 0.55) < R * 0.05)) || (Math.abs(r - R * 1.18) < R * 0.035) }
    if (f(W * 0.5, n * 0.5, W * 0.30, 6) || f(0, 0, W * 0.2, 5) || f(W, 0, W * 0.2, 5) || f(W * 0.08, n * 0.52, W * 0.07, 4) || f(W * 0.92, n * 0.48, W * 0.07, 4)) mask[y * W + x] = 1
  }
  const g = damask({ w: W, h: n, data: mask }, {})
  const cards: Card[] = []
  for (let y = 0; y < n; y++) { const holes = new Uint8Array(columns); for (let x = 0; x < W; x++) if (g.data[y * W + x]) holes[x >> 3] |= 128 >> (x & 7); cards.push({ holes, shuttle: o.shuttles && o.shuttles.length > 1 ? (y >> 5) % o.shuttles.length : 0 }) }
  return { name: 'dev', about: '', columns, tie: 'straight', repeats: 3, warp: '#E3A93B', shuttles: [{ name: 'Raymond blue', color: '#1D3E73' }], cards, ...o }
}
const decks: Record<string, () => Deck> = {
  flower: () => flower(50, 400), wide: () => flower(50, 400, { repeats: 6 }), small: () => flower(8, 64, { repeats: 3 }), tiny: () => ({ ...flower(2, 5), repeats: 5 }),
  two: () => flower(50, 400, { shuttles: [{ name: 'a', color: '#1D3E73' }, { name: 'b', color: '#7d1f2b' }, { name: 'c', color: '#2f5d43' }] }), point: () => flower(25, 200, { tie: 'point', repeats: 3 }),
}
decks.practice = () => { const d = flower(4, 8, { repeats: 3 }); return { ...d, cards: d.cards.map((c, i) => { const h = new Uint8Array(4); if (i % 2 === 0) h[1] = 8; else h[2] = 0x55; return { holes: h, shuttle: 0 } }) } }
decks.punch = () => { const d = flower(2, 16, { repeats: 7 }); return { ...d, cards: d.cards.map((_, i) => { const h = new Uint8Array(2); if (i === 3) h[0] = 0x24; if (i === 9) h[1] = 0x81; return { holes: h, shuttle: 0 } }) } }
for (const n of [1, 9, 14, 24, 40, 60, 100]) decks[`n${n}`] = () => flower(50, 400, { cards: flower(50, Math.max(n, 8)).cards.slice(0, n) })
const canvas = document.getElementById('c') as HTMLCanvasElement
const store = new DeckStore((decks[Q.get('deck') ?? 'flower'] ?? decks.flower)())
const loom = new Loom(store), scene = createScene()
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const W = window as any
Object.assign(W, { loom, scene, store, decks })
scene.resize(innerWidth, innerHeight, devicePixelRatio)
await scene.load(canvas, loom, (f) => { document.title = `load ${f.toFixed(2)}` })
if (Q.get('q')) scene.setQuality(Q.get('q') as 'low')
if (Q.get('ins')) { const [left, right, top, bottom] = Q.get('ins')!.split(',').map(Number); scene.setInsets({ left, right, top, bottom }) }
if (Q.get('hl')) scene.highlightHook(+Q.get('hl')!)
if (Q.get('view')) scene.setView(Q.get('view') as ViewName)
let last = performance.now(), hold = Q.get('hold') === '1'
W.setHold = (v: boolean) => { hold = v }
const lab = document.getElementById('l')!
addEventListener('resize', () => scene.resize(innerWidth, innerHeight, devicePixelRatio))
W.drawLabels = () => { lab.innerHTML = scene.labels().filter((q) => q.visible).map((q) => `<span style="left:${q.x}px;top:${q.y}px">${q.id}</span>`).join('') }
W.step = (dt: number) => { loom.tick(dt); scene.render(dt) }
const loop = (t: number) => {
  const dt = Math.min(0.1, (t - last) / 1000); last = t
  if (!hold) { loom.tick(dt); scene.render(dt)
    if (Q.get('labels')) W.drawLabels() }
  requestAnimationFrame(loop)
}
requestAnimationFrame(loop)
W.ready = true
