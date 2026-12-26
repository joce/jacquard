/** Pure edits on decks. A Grid is a piece of point paper: x = hook, y = card, one byte per square. */
import type { Card, Deck } from './contract'
import { blankCard, hasHole, withHole } from './deck'

export interface Grid { w: number; h: number; data: Uint8Array }
/** x0,y0 inclusive; x1,y1 exclusive. x = hook, y = card. */
export interface Rect { x0: number; y0: number; x1: number; y1: number }
export type Cell = readonly [hook: number, card: number]

export const hooksOf = (d: Deck): number => d.columns * 8
export const wholeDeck = (d: Deck): Rect => ({ x0: 0, y0: 0, x1: hooksOf(d), y1: d.cards.length })
export const rectOf = (ax: number, ay: number, bx: number, by: number): Rect =>
  ({ x0: Math.min(ax, bx), y0: Math.min(ay, by), x1: Math.max(ax, bx) + 1, y1: Math.max(ay, by) + 1 })
export const clipRect = (d: Deck, r: Rect): Rect =>
  ({ x0: Math.max(0, r.x0), y0: Math.max(0, r.y0), x1: Math.min(hooksOf(d), r.x1), y1: Math.min(d.cards.length, r.y1) })

const withCards = (d: Deck, cards: Card[]): Deck => ({ ...d, cards })

/** Punch (or cover) many squares at once. Cards that do not change keep their identity. */
export function setCells(d: Deck, cells: Iterable<Cell>, hole: boolean): Deck {
  const H = hooksOf(d)
  const touched = new Map<number, Uint8Array>()
  for (const [x, y] of cells) {
    if (x < 0 || y < 0 || x >= H || y >= d.cards.length) continue
    let holes = touched.get(y)
    if (!holes) { holes = d.cards[y].holes.slice(); touched.set(y, holes) }
    if (hole) holes[x >> 3] |= 0x80 >> (x & 7)
    else holes[x >> 3] &= ~(0x80 >> (x & 7))
  }
  if (!touched.size) return d
  const cards = d.cards.slice()
  let changed = false
  for (const [y, holes] of touched) {
    if (sameBytes(holes, cards[y].holes)) continue
    cards[y] = { holes, shuttle: cards[y].shuttle }
    changed = true
  }
  return changed ? withCards(d, cards) : d
}

export function setCell(d: Deck, hook: number, card: number, hole: boolean): Deck {
  const next = withHole(d.cards[card], hook, hole)
  if (next === d.cards[card]) return d
  const cards = d.cards.slice()
  cards[card] = next
  return withCards(d, cards)
}

export function sameBytes(a: Uint8Array, b: Uint8Array): boolean {
  if (a.length !== b.length) return false
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return false
  return true
}

export function getRegion(d: Deck, r: Rect): Grid {
  const w = r.x1 - r.x0, h = r.y1 - r.y0
  const data = new Uint8Array(w * h)
  for (let y = 0, k = 0; y < h; y++) {
    const holes = d.cards[r.y0 + y].holes
    for (let x = r.x0; x < r.x1; x++) data[k++] = (holes[x >> 3] >> (7 - (x & 7))) & 1
  }
  return { w, h, data }
}

/** Lay a grid on the deck with its corner at (x, y). Parts outside are cut off. mode 'over' only adds holes. */
export function putRegion(d: Deck, x: number, y: number, g: Grid, mode: 'replace' | 'over' = 'replace'): Deck {
  const H = hooksOf(d)
  const cards = d.cards.slice()
  let changed = false
  const gx0 = Math.max(0, -x), gx1 = Math.min(g.w, H - x)
  for (let gy = Math.max(0, -y); gy < g.h && y + gy < cards.length; gy++) {
    const old = cards[y + gy]
    const holes = old.holes.slice()
    for (let gx = gx0; gx < gx1; gx++) {
      const c = x + gx, m = 0x80 >> (c & 7)
      if (g.data[gy * g.w + gx]) holes[c >> 3] |= m
      else if (mode === 'replace') holes[c >> 3] &= ~m
    }
    if (!sameBytes(holes, old.holes)) { cards[y + gy] = { holes, shuttle: old.shuttle }; changed = true }
  }
  return changed ? withCards(d, cards) : d
}

export function gridFrom(w: number, h: number, f: (x: number, y: number) => number | boolean): Grid {
  const data = new Uint8Array(w * h)
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) data[y * w + x] = f(x, y) ? 1 : 0
  return { w, h, data }
}
export function gridToCards(g: Grid, columns: number, shuttle = 0): Card[] {
  return Array.from({ length: g.h }, (_, y) => {
    const holes = new Uint8Array(columns)
    for (let x = 0; x < g.w && x < columns * 8; x++) if (g.data[y * g.w + x]) holes[x >> 3] |= 0x80 >> (x & 7)
    return { holes, shuttle }
  })
}

export const mirrorX = (g: Grid): Grid => gridFrom(g.w, g.h, (x, y) => g.data[y * g.w + (g.w - 1 - x)])
export const mirrorY = (g: Grid): Grid => gridFrom(g.w, g.h, (x, y) => g.data[(g.h - 1 - y) * g.w + x])
export const invertGrid = (g: Grid): Grid => ({ ...g, data: g.data.map(v => 1 - v) })
export const shiftGrid = (g: Grid, dx: number, dy: number): Grid => {
  const sx = ((-dx % g.w) + g.w) % g.w, sy = ((-dy % g.h) + g.h) % g.h
  return gridFrom(g.w, g.h, (x, y) => g.data[((y + sy) % g.h) * g.w + ((x + sx) % g.w)])
}
export const editRegion = (d: Deck, r: Rect, f: (g: Grid) => Grid): Deck => {
  r = clipRect(d, r)
  if (r.x1 <= r.x0 || r.y1 <= r.y0) return d
  return putRegion(d, r.x0, r.y0, f(getRegion(d, r)))
}

export function lineCells(ax: number, ay: number, bx: number, by: number): Cell[] {
  const out: Cell[] = []
  const dx = Math.abs(bx - ax), dy = -Math.abs(by - ay), sx = ax < bx ? 1 : -1, sy = ay < by ? 1 : -1
  let e = dx + dy
  for (;;) {
    out.push([ax, ay])
    if (ax === bx && ay === by) return out
    const e2 = 2 * e
    if (e2 >= dy) { e += dy; ax += sx }
    if (e2 <= dx) { e += dx; ay += sy }
  }
}
/** widen cells to a square brush */
export function thicken(cells: Cell[], size: number): Cell[] {
  if (size <= 1) return cells
  const o = (size - 1) >> 1
  const seen = new Set<number>()
  const out: Cell[] = []
  for (const [x, y] of cells) for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
    const cx = x - o + i, cy = y - o + j
    const key = (cy + 64) * 4096 + cx + 64
    if (!seen.has(key)) { seen.add(key); out.push([cx, cy]) }
  }
  return out
}
export function rectCells(r: Rect, filled: boolean): Cell[] {
  const out: Cell[] = []
  for (let y = r.y0; y < r.y1; y++) for (let x = r.x0; x < r.x1; x++)
    if (filled || x === r.x0 || x === r.x1 - 1 || y === r.y0 || y === r.y1 - 1) out.push([x, y])
  return out
}
export function ellipseCells(r: Rect, filled: boolean): Cell[] {
  const cx = (r.x0 + r.x1 - 1) / 2, cy = (r.y0 + r.y1 - 1) / 2, a = (r.x1 - r.x0) / 2, b = (r.y1 - r.y0) / 2
  const inside = (x: number, y: number): boolean => ((x - cx) / a) ** 2 + ((y - cy) / b) ** 2 <= 1
  const out: Cell[] = []
  for (let y = r.y0; y < r.y1; y++) for (let x = r.x0; x < r.x1; x++) {
    if (!inside(x, y)) continue
    if (filled || !inside(x - 1, y) || !inside(x + 1, y) || !inside(x, y - 1) || !inside(x, y + 1)) out.push([x, y])
  }
  return out
}

/** Flood fill of the connected area under (x, y), inside `within`. */
export function floodFill(d: Deck, x: number, y: number, hole: boolean, within: Rect = wholeDeck(d)): Deck {
  const r = clipRect(d, within)
  if (x < r.x0 || x >= r.x1 || y < r.y0 || y >= r.y1 || hasHole(d.cards[y], x) === hole) return d
  const g = getRegion(d, r)
  const to = hole ? 1 : 0, from = 1 - to
  const stack = [(y - r.y0) * g.w + (x - r.x0)]
  while (stack.length) {
    const at = stack.pop()!
    if (g.data[at] !== from) continue
    const row = at - (at % g.w)
    let a = at, b = at
    while (a > row && g.data[a - 1] === from) a--
    while (b < row + g.w - 1 && g.data[b + 1] === from) b++
    g.data.fill(to, a, b + 1)
    for (const off of [-g.w, g.w]) {
      if (row + off < 0 || row + off >= g.data.length) continue
      let open = false
      for (let k = a + off; k <= b + off; k++) {
        if (g.data[k] === from) { if (!open) { stack.push(k); open = true } } else open = false
      }
    }
  }
  return putRegion(d, r.x0, r.y0, g)
}

// ---- whole cards

export function spliceCards(d: Deck, at: number, remove: number, insert: readonly Card[]): Deck {
  const cards = d.cards.slice(0, at).concat(insert, d.cards.slice(at + remove))
  return withCards(d, cards.length ? cards : [blankCard(d.columns)])
}
export const insertBlank = (d: Deck, at: number, n = 1): Deck =>
  spliceCards(d, at, 0, new Array<Card>(n).fill(blankCard(d.columns, d.cards[Math.max(0, at - 1)]?.shuttle ?? 0)))
export const deleteCards = (d: Deck, from: number, to: number): Deck => spliceCards(d, from, to - from, [])
export function repeatCards(d: Deck, from: number, to: number, times: number): Deck {
  const piece = d.cards.slice(from, to)
  const extra: Card[] = []
  for (let i = 1; i < times; i++) for (const c of piece) extra.push(c)
  return spliceCards(d, to, 0, extra)
}
export const reverseCards = (d: Deck, from: number, to: number): Deck => spliceCards(d, from, to - from, d.cards.slice(from, to).reverse())
/** Move cards [from, to) so that they stand before the card that is now number `before`. */
export function moveCards(d: Deck, from: number, to: number, before: number): Deck {
  if (before >= from && before <= to) return d
  const piece = d.cards.slice(from, to)
  const rest = d.cards.slice(0, from).concat(d.cards.slice(to))
  const at = before > to ? before - (to - from) : before
  return withCards(d, rest.slice(0, at).concat(piece, rest.slice(at)))
}
export function setCount(d: Deck, n: number): Deck {
  n = Math.max(1, Math.trunc(n))
  const len = d.cards.length
  if (n === len) return d
  return n < len ? withCards(d, d.cards.slice(0, n)) : insertBlank(d, len, n - len)
}
export function setShuttle(d: Deck, from: number, to: number, shuttle: number): Deck {
  const cards = d.cards.slice()
  let changed = false
  for (let i = from; i < to; i++) if (cards[i].shuttle !== shuttle) { cards[i] = { holes: cards[i].holes, shuttle }; changed = true }
  return changed ? withCards(d, cards) : d
}
/** Use more or fewer columns. New places are blank; places beyond the edge are cut off. */
export function setColumns(d: Deck, columns: number): Deck {
  if (columns === d.columns) return d
  const map = new Map<Card, Card>()
  const cards = d.cards.map(c => {
    let n = map.get(c)
    if (!n) {
      const holes = new Uint8Array(columns)
      holes.set(c.holes.subarray(0, columns))
      n = { holes, shuttle: c.shuttle }
      map.set(c, n)
    }
    return n
  })
  return { ...d, columns, cards }
}
export function removeShuttle(d: Deck, i: number): Deck {
  if (d.shuttles.length < 2) return d
  return {
    ...d, shuttles: d.shuttles.filter((_, k) => k !== i),
    cards: d.cards.map(c => (c.shuttle < i ? c : { holes: c.holes, shuttle: c.shuttle === i ? 0 : c.shuttle - 1 })),
  }
}
