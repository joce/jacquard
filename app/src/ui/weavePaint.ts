/** Paints squares of a deck or cloth into a canvas, one picture pixel per square, then enlarges it. */
import type { Card } from '../core/contract'

const cache = new Map<string, number>()
/** #rrggbb -> little-endian RGBA for a Uint32 view of ImageData */
export function pixel(hex: string): number {
  let v = cache.get(hex)
  if (v === undefined) {
    const n = parseInt(hex.slice(1), 16)
    v = (0xff000000 | ((n & 255) << 16) | (n & 0xff00) | (n >> 16)) >>> 0
    if (cache.size > 500) cache.clear()
    cache.set(hex, v)
  }
  return v
}
export const mix = (a: string, b: string, t: number): string =>
  `#${[1, 3, 5].map(i => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - t) + parseInt(b.slice(i, i + 2), 16) * t).toString(16).padStart(2, '0')).join('')}`

export class SquarePainter {
  private readonly canvas = document.createElement('canvas')
  private img: ImageData | null = null
  private px = new Uint32Array(0)
  /** rowOf(j) gives the line drawn at picture line j (top first), or null for nothing. table maps x to a hook. */
  paint(g: CanvasRenderingContext2D, x0: number, cols: number, rows: number, rowOf: (j: number) => Pick<Card, 'holes'> | null,
    up: (j: number) => number, down: (j: number) => number, dx: number, dy: number, cell: number, table?: Uint16Array): void {
    if (!(cols > 0 && rows > 0)) return
    if (!this.img || this.img.width !== cols || this.img.height !== rows) {
      this.canvas.width = cols; this.canvas.height = rows
      this.img = new ImageData(cols, rows)
      this.px = new Uint32Array(this.img.data.buffer)
    }
    const px = this.px
    for (let j = 0, k = 0; j < rows; j++) {
      const c = rowOf(j)
      if (!c) { px.fill(0, k, k + cols); k += cols; continue }
      const a = up(j), b = down(j), holes = c.holes
      if (table) for (let i = 0; i < cols; i++) { const h = table[x0 + i]; px[k++] = (holes[h >> 3] >> (7 - (h & 7))) & 1 ? a : b }
      else for (let h = x0; h < x0 + cols; h++) px[k++] = (holes[h >> 3] >> (7 - (h & 7))) & 1 ? a : b
    }
    this.canvas.getContext('2d')!.putImageData(this.img, 0, 0)
    g.imageSmoothingEnabled = cell * (window.devicePixelRatio || 1) < 1.5
    g.imageSmoothingQuality = 'high'
    g.drawImage(this.canvas, dx, dy, cols * cell, rows * cell)
  }
}
