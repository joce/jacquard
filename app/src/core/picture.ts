/** Pictures and letters to cards. Input is plain grey values, so this runs without a browser. */
import type { Card } from './contract'
import { gridToCards, type Grid } from './ops'
import { damask, shaded, limitFloats, type Tie } from './binding'

export interface Gray { w: number; h: number; data: Float64Array }

/** RGBA pixels, top line first -> grey 0 (dark) .. 1 (light), first card = bottom line. Transparent = `paper`. */
export function grayFromRgba(rgba: Uint8ClampedArray | Uint8Array, w: number, h: number, paper = 1): Gray {
  const data = new Float64Array(w * h)
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = ((h - 1 - y) * w + x) * 4
    const a = rgba[i + 3] / 255
    data[y * w + x] = a * ((0.2126 * rgba[i] + 0.7152 * rgba[i + 1] + 0.0722 * rgba[i + 2]) / 255) + (1 - a) * paper
  }
  return { w, h, data }
}

/** Otsu: the grey that best separates the picture into two groups. */
export function autoThreshold(g: Gray): number {
  const hist = new Float64Array(64)
  for (const v of g.data) hist[Math.min(63, Math.floor(v * 64))]++
  const total = g.data.length
  let sum = 0
  for (let i = 0; i < 64; i++) sum += i * hist[i]
  let w0 = 0, s0 = 0, best = -1, lo = 32, hi = 32
  for (let i = 0; i < 63; i++) {
    w0 += hist[i]; s0 += i * hist[i]
    if (!w0 || w0 === total) continue
    const m0 = s0 / w0, m1 = (sum - s0) / (total - w0)
    const v = w0 * (total - w0) * (m0 - m1) ** 2
    if (v > best * (1 + 1e-12)) { best = v; lo = hi = i + 1 } else if (Math.abs(v - best) <= best * 1e-12) hi = i + 1
  }
  return (lo + hi) / 2 / 64
}

export interface PictureOptions {
  mode: 'two' | 'shaded'
  /** two tones: darker than this becomes warp */
  threshold: number
  /** shaded: -1..1 and 0.25..4 */
  brightness: number; contrast: number
  /** dark parts of the picture show the warp colour; false = light parts do */
  darkIsWarp: boolean
  /** hold long threads down with a satin weave */
  bind: boolean
  tie: Tie
}

export function pictureToGrid(g: Gray, o: PictureOptions): Grid {
  if (o.mode === 'shaded') {
    const data = g.data.map(v => {
      const t = Math.min(1, Math.max(0, (v - 0.5) * o.contrast + 0.5 + o.brightness))
      return o.darkIsWarp ? 1 - t : t
    })
    return shaded({ w: g.w, h: g.h, data }, { tie: o.tie })
  }
  const mask: Grid = { w: g.w, h: g.h, data: Uint8Array.from(g.data, v => (v < o.threshold === o.darkIsWarp ? 1 : 0)) }
  return o.bind ? damask(mask, { tie: o.tie }) : mask
}
export const pictureToCards = (g: Gray, o: PictureOptions, columns: number): Card[] => gridToCards(pictureToGrid(g, o), columns)

/** Can this be an unbound drawing? If most squares sit in solid areas, tie it down as damask; otherwise only cut the long floats. */
export function tieDown(g: Grid, tie: Tie): Grid {
  let solid = 0
  for (let y = 0; y < g.h; y++) for (let x = 0; x < g.w; x++) {
    const i = y * g.w + x, v = g.data[i]
    if (g.data[y * g.w + ((x + 1) % g.w)] === v && g.data[((y + 1) % g.h) * g.w + x] === v) solid++
  }
  return solid > g.data.length * 0.7 ? damask(g, { tie }) : limitFloats(g, MAX, tie)
}
const MAX = 9
