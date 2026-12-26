/** Draws woven picks as an indexed picture: 4 palette entries per colour give thread shading. No DOM. */
import type { Deck, WovenPick } from './contract'
import { endTable } from './tie'

export interface PickList { length: number; at(i: number): WovenPick }
/** palette index = colour * 3 + shade; colour 0 = warp, then one per weft colour. shade 0 = middle, 1 = edge, 2 = dark edge */
export interface Indexed { width: number; height: number; palette: [number, number, number][]; row(y: number): Uint8Array }

export const rgb = (hex: string): [number, number, number] => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)) as [number, number, number]
const mul = (c: [number, number, number], f: number): [number, number, number] =>
  c.map(v => Math.max(0, Math.min(255, Math.round(f > 1 ? 255 - (255 - v) / f : v * f)))) as [number, number, number]

export interface ClothOptions {
  /** pixels per thread crossing */
  scale: number
  /** upper side as on the loom, or the cloth turned over: colours swap and left and right change places */
  face: 'upper' | 'under'
  from?: number; to?: number
}

/** Newest pick on top, first pick at the bottom, as the weaver sees it. */
export function clothImage(d: Deck, cloth: PickList, o: ClothOptions): Indexed {
  const from = o.from ?? 0, to = o.to ?? cloth.length
  const s = Math.max(1, Math.round(o.scale))
  const table = endTable(d)
  const E = table.length, under = o.face === 'under'
  const colors = new Map<string, number>([[d.warp, 0]])
  const palette: [number, number, number][] = []
  const add = (hex: string): void => { const c = rgb(hex); palette.push(mul(c, 1.12), c, mul(c, 0.72)) }
  add(d.warp)
  for (let i = from; i < to; i++) { const c = cloth.at(i).color; if (!colors.has(c)) { colors.set(c, palette.length / 3); add(c) } }
  // under the cloth, warp and weft may share a colour with index 0; that is fine
  const buf = new Uint8Array(E * s)
  let last = -1
  return {
    width: E * s, height: (to - from) * s, palette,
    row(y) {
      if (last === y) return buf
      last = y
      const p = cloth.at(to - 1 - Math.floor(y / s)), sy = y % s
      const weft = colors.get(p.color)! * 3
      const edgeY = s > 2 && (sy === 0 || sy === s - 1) ? (sy === 0 ? 1 : 2) : 0
      for (let e = 0; e < E; e++) {
        const h = table[under ? E - 1 - e : e]
        const up = ((p.holes[h >> 3] >> (7 - (h & 7))) & 1) !== (under ? 1 : 0)
        if (s < 3) { const v = up ? 1 : weft + 1; for (let k = 0; k < s; k++) buf[e * s + k] = v; continue }
        // a warp thread is shaded across its width, the weft along its height
        for (let k = 0; k < s; k++) buf[e * s + k] = up ? (k === 0 ? 1 : k === s - 1 ? 2 : 0) : weft + edgeY
      }
      return buf
    },
  }
}
