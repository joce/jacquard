import type { Deck } from '../core/contract'
import { endTable } from '../core/tie'
import { fitCanvas } from './dom'
import { SquarePainter, pixel } from './weavePaint'

/** Draw a deck as woven cloth, filling a box; first card at the bottom. */
export function drawCloth(c: HTMLCanvasElement, d: Deck, w: number, h: number, o: { repeats?: number; loop?: boolean; contain?: boolean } = {}): void {
  const g = fitCanvas(c, w, h)
  g.clearRect(0, 0, w, h)
  const table = endTable({ ...d, repeats: Math.min(d.repeats, o.repeats ?? 1) })
  const n = d.cards.length
  let cell = w / table.length
  if (o.contain) cell = Math.min(cell, h / n)
  const rows = Math.min(Math.ceil(h / cell), o.loop ? Infinity : n)
  // of a tall picture show the top: heads are there
  const skip = o.loop && rows < n ? n - rows : 0
  const downs = d.shuttles.map(s => pixel(s.color)), up = pixel(d.warp)
  const row = (j: number) => d.cards[(skip + rows - 1 - j) % n]
  new SquarePainter().paint(g, 0, table.length, rows, row, () => up, j => downs[row(j).shuttle], (w - table.length * cell) / 2, skip ? 0 : h - rows * cell - (o.contain ? (h - rows * cell) / 2 : 0), cell, table)
}
