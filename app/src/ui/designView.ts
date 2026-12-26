/** Point paper: one line for each card, one square for each hook. Card 1 is the bottom line, because cloth grows away from the weaver. */
import LOOM from '../../../shared/loom.json'
import type { Deck } from '../core/contract'
import { hasHole } from '../core/deck'
import * as ops from '../core/ops'
import { Signal, type Ctx, type Spot } from './context'
import { Pane, type PointerInfo } from './pane'
import { SquarePainter, mix, pixel } from './weavePaint'

export type Tool = 'pencil' | 'line' | 'rect' | 'rectfill' | 'oval' | 'ovalfill' | 'fill' | 'select' | 'hand'
export type Ink = 'auto' | 'punch' | 'cover'
const PAL = LOOM.palette
/** room below the first line, so that nothing floats over it */
const LEFT = 46, TOP = 20, PAD = 56

export class DesignView {
  readonly pane: Pane
  readonly tool = new Signal<Tool>('pencil')
  readonly ink = new Signal<Ink>('auto')
  readonly brush = new Signal<number>(1)
  readonly paper = new Signal<boolean>(false)
  /** selected squares */
  readonly sel = new Signal<ops.Rect | null>(null)
  readonly clip = new Signal<ops.Grid | null>(null)
  /** px per square */
  private c = 4
  private fitted = true
  private act: { tool: Tool; hole: boolean; a: ops.Cell; last: ops.Cell; key: string; base: Deck; grab?: ops.Rect } | null = null
  /** squares that can still be moved without leaving a trace: they lie over `base` */
  private float: { base: Deck; grid: ops.Grid; deck: Deck } | null = null
  private rowDrag: { anchor: number } | null = null
  private panFrom: PointerInfo | null = null
  private count = 0
  private readonly squares = new SquarePainter()
  private cursor: Spot | null = null
  private keyed = false
  private flash: { rect: ops.Rect; until: number } | null = null
  onedit: (() => void) | null = null
  /** called with the square under the hand whenever something is drawn here */
  ontouch: ((s: Spot) => void) | null = null

  constructor(private readonly ctx: Ctx) {
    this.pane = new Pane({
      draw: (g, w, hh, x, y) => this.draw(g, w, hh, x, y),
      down: p => this.down(p), move: p => this.move(p), up: (p, c) => this.up(p, c),
      hover: p => { ctx.hover.value = p && p.vx > LEFT && p.vy > TOP ? this.at(p) : null; if (p) this.pane.canvas.style.cursor = this.cursorFor(p) },
      zoom: (f, vx, vy) => this.zoom(f, vx, vy),
      resized: () => { if (this.fitted) this.fit(); else this.layout() },
    }, 'Point paper. Arrow keys move, Enter fills or clears a square, Page Up and Page Down move eight lines.')
    this.pane.canvas.addEventListener('keydown', e => this.key(e))
    this.pane.canvas.addEventListener('blur', () => { this.keyed = false; this.pane.invalidate() })
    for (const s of [ctx.hover, ctx.cards, ctx.preview, this.sel, this.paper]) (s as { on(f: () => void): void }).on(() => this.pane.invalidate())
    ctx.store.on(c => {
      const grew = c.prev.cards.length !== c.next.cards.length
      if (this.float && c.next !== this.float.deck) this.float = null
      if (c.kind === 'load' || c.prev.columns !== c.next.columns) { this.sel.value = null; this.fit() }
      else {
        const s = this.sel.value
        if (s) { const q = ops.clipRect(c.next, s); this.sel.value = q.x1 > q.x0 && q.y1 > q.y0 ? q : null }
        const fromBottom = this.pane.y - (this.contentH() - this.pane.hgt)
        this.layout()
        if (grew) this.pane.scrollTo(this.pane.x, fromBottom + this.contentH() - this.pane.hgt)
      }
    })
    ctx.loom.on('pick', () => this.pane.invalidate())
    ctx.loom.on('change', () => this.pane.invalidate())
  }

  get deck(): Deck { return this.ctx.preview.value ?? this.ctx.store.deck }
  private get H(): number { return this.deck.columns * 8 }
  private get n(): number { return this.deck.cards.length }
  private contentH(): number { return Math.max(this.pane.hgt, TOP + this.n * this.c + PAD) }
  /** content y of the top edge of card i; short designs rest on the bottom of the window */
  private yOf(card: number): number { return this.contentH() - PAD - (card + 1) * this.c }
  private layout(): void { this.pane.setContent(LEFT + this.H * this.c + 6, this.contentH()); this.pane.invalidate() }
  fit(): void {
    const w = (this.pane.w - LEFT - 6) / this.H
    this.c = Math.min(30, Math.max(0.5, this.n * w < this.pane.hgt ? w : Math.max(w, Math.min(1, w))))
    // a small design should be seen whole
    if (this.n * this.c > this.pane.hgt - TOP - PAD && this.c > 9) this.c = Math.max(9, (this.pane.hgt - TOP - PAD) / this.n)
    this.fitted = true
    this.layout()
    this.pane.scrollTo(0, this.contentH())
  }
  zoom(f: number, vx = this.pane.w / 2, vy = this.pane.hgt / 2): void {
    const u = (this.pane.x + vx - LEFT) / this.c, v = (this.contentH() - PAD - this.pane.y - vy) / this.c
    this.c = Math.min(48, Math.max(0.5, this.c * f))
    this.fitted = false
    this.layout()
    this.pane.scrollTo(u * this.c + LEFT - vx, this.contentH() - PAD - v * this.c - vy)
  }
  private at(p: PointerInfo, clamp = false): Spot | null {
    let x = Math.floor((p.x - LEFT) / this.c), y = Math.floor((this.contentH() - PAD - p.y) / this.c)
    if (clamp) { x = Math.min(this.H - 1, Math.max(0, x)); y = Math.min(this.n - 1, Math.max(0, y)) }
    return x < 0 || y < 0 || x >= this.H || y >= this.n ? null : { hook: x, card: y }
  }
  private inside(s: Spot | null): boolean { const r = this.sel.value; return !!r && !!s && s.hook >= r.x0 && s.hook < r.x1 && s.card >= r.y0 && s.card < r.y1 }
  private cursorFor(p: PointerInfo): string {
    if (p.vx < LEFT) return 'pointer'
    if (this.tool.value === 'hand') return 'grab'
    return this.tool.value === 'select' && this.inside(this.at(p)) ? 'move' : 'crosshair'
  }

  // ---- pointer
  private down(p: PointerInfo): boolean {
    this.keyed = false
    if (p.vx < LEFT) {
      const s = this.at({ ...p, x: LEFT + 1 }, true)!, r = this.ctx.cards.value
      this.rowDrag = { anchor: s.card }
      this.ctx.cards.value = p.ev.shiftKey && r ? { from: Math.min(r.from, s.card), to: Math.max(r.to, s.card + 1) } : { from: s.card, to: s.card + 1 }
      return true
    }
    const tool = this.tool.value
    if (tool === 'hand') {
      if (p.ev.pointerType !== 'mouse') return false
      this.panFrom = p; this.pane.canvas.style.cursor = 'grabbing'; return true
    }
    const s = this.at(p, tool === 'select')
    if (!s) { this.sel.value = null; return false }
    const cell: ops.Cell = [s.hook, s.card]
    const ink = this.ink.value
    const hole = p.ev.button === 2 || ink === 'cover' ? false : ink === 'punch' || !hasHole(this.deck.cards[s.card], s.hook)
    const base = this.ctx.store.deck
    this.act = { tool, hole, a: cell, last: cell, key: `draw${++this.count}`, base }
    if (tool === 'fill') {
      const next = ops.floodFill(base, s.hook, s.card, hole, this.inside(s) ? this.sel.value! : undefined)
      this.act = null
      this.ctx.store.commit(next, 'filling an area'); this.edited(); this.ontouch?.(s)
      return false
    }
    if (tool === 'select') {
      if (this.inside(s)) this.act.grab = this.sel.value!
      else this.sel.value = null
      return true
    }
    if (tool === 'pencil') this.pencil(cell)
    else this.shape(cell, p.ev.shiftKey)
    return true
  }
  private limit(cells: ops.Cell[]): ops.Cell[] {
    const r = this.sel.value
    return r ? cells.filter(([x, y]) => x >= r.x0 && x < r.x1 && y >= r.y0 && y < r.y1) : cells
  }
  private pencil(to: ops.Cell): void {
    const a = this.act!
    const cells = ops.thicken(ops.lineCells(a.last[0], a.last[1], to[0], to[1]), this.brush.value)
    a.last = to
    this.ctx.store.commit(ops.setCells(this.ctx.store.deck, this.limit(cells), a.hole), a.hole ? 'drawing' : 'clearing', a.key)
    this.ontouch?.({ hook: to[0], card: to[1] })
  }
  private shape(to: ops.Cell, square: boolean): void {
    const a = this.act!
    let [x, y] = to
    if (square) {
      const dx = x - a.a[0], dy = y - a.a[1]
      if (a.tool === 'line') { if (Math.abs(dx) > 2 * Math.abs(dy)) y = a.a[1]; else if (Math.abs(dy) > 2 * Math.abs(dx)) x = a.a[0]; else { const m = Math.max(Math.abs(dx), Math.abs(dy)); x = a.a[0] + Math.sign(dx) * m; y = a.a[1] + Math.sign(dy) * m } }
      else { const m = Math.max(Math.abs(dx), Math.abs(dy)); x = a.a[0] + (Math.sign(dx) || 1) * m; y = a.a[1] + (Math.sign(dy) || 1) * m }
    }
    a.last = [x, y]
    const r = ops.rectOf(a.a[0], a.a[1], x, y)
    const cells = a.tool === 'line' ? ops.lineCells(a.a[0], a.a[1], x, y)
      : a.tool === 'rect' || a.tool === 'rectfill' ? ops.rectCells(r, a.tool === 'rectfill') : ops.ellipseCells(r, a.tool === 'ovalfill')
    const wide = a.tool === 'rectfill' || a.tool === 'ovalfill' ? cells : ops.thicken(cells, this.brush.value)
    this.ctx.preview.value = ops.setCells(a.base, this.limit(wide), a.hole)
  }
  private move(p: PointerInfo): void {
    if (this.panFrom) { this.pane.scrollBy(this.panFrom.vx - p.vx, this.panFrom.vy - p.vy); this.panFrom = p; return }
    this.pane.edgeScroll(p)
    const s = this.at(p, true)!
    if (this.rowDrag) { const a = this.rowDrag.anchor; this.ctx.cards.value = { from: Math.min(a, s.card), to: Math.max(a, s.card) + 1 }; return }
    this.ctx.hover.value = s
    const a = this.act
    if (!a) return
    const cell: ops.Cell = [s.hook, s.card]
    if (a.tool === 'pencil') { if (cell[0] !== a.last[0] || cell[1] !== a.last[1]) this.pencil(cell) }
    else if (a.tool === 'select') {
      const raw: ops.Cell = [Math.floor((p.x - LEFT) / this.c), Math.floor((this.contentH() - PAD - p.y) / this.c)]
      if (a.grab) { const dx = raw[0] - a.a[0], dy = raw[1] - a.a[1]; if (dx || dy || this.ctx.preview.value) this.shiftFloat(a.grab, dx, dy, false) }
      else this.sel.value = ops.rectOf(a.a[0], a.a[1], cell[0], cell[1])
    } else this.shape(cell, p.ev.shiftKey)
  }
  private up(p: PointerInfo, cancelled: boolean): void {
    if (this.panFrom) { this.panFrom = null; return }
    if (this.rowDrag) { this.rowDrag = null; return }
    const a = this.act
    this.act = null
    if (!a) return
    const store = this.ctx.store
    if (a.tool === 'pencil') { store.endMerge(); if (cancelled) store.undo(); else this.edited(); return }
    if (a.tool === 'select') {
      const pv = this.ctx.preview.value
      this.ctx.preview.value = null
      if (a.grab && pv && !cancelled) {
        const dx = Math.floor((p.x - LEFT) / this.c) - a.a[0], dy = Math.floor((this.contentH() - PAD - p.y) / this.c) - a.a[1]
        this.shiftFloat(a.grab, dx, dy, true)
      } else if (a.grab && !pv && !cancelled) this.sel.value = null
      return
    }
    const pv = this.ctx.preview.value
    this.ctx.preview.value = null
    if (pv && !cancelled) { store.commit(pv, 'drawing a shape'); this.edited(); this.ontouch?.({ hook: a.last[0], card: a.last[1] }) }
  }
  private edited(): void { this.ctx.sound('punch'); this.onedit?.() }

  // ---- selected squares
  /** the squares in hand, lifted off the sheet beneath them */
  private lift(r: ops.Rect): { base: Deck; grid: ops.Grid; deck: Deck } {
    const deck = this.ctx.store.deck
    if (this.float && this.float.deck === deck) return this.float
    const grid = ops.getRegion(deck, r)
    return { grid, deck, base: ops.putRegion(deck, r.x0, r.y0, { ...grid, data: new Uint8Array(grid.data.length) }) }
  }
  private shiftFloat(r: ops.Rect, dx: number, dy: number, commit: boolean): void {
    const f = this.lift(r)
    const next = ops.putRegion(f.base, r.x0 + dx, r.y0 + dy, f.grid)
    if (!commit) { this.ctx.preview.value = next; return }
    this.float = { base: f.base, grid: f.grid, deck: next }
    const float = this.float
    this.ctx.store.commit(next, 'moving squares')
    this.float = float
    this.sel.value = { x0: r.x0 + dx, y0: r.y0 + dy, x1: r.x1 + dx, y1: r.y1 + dy }
    this.onedit?.()
  }
  area(): ops.Rect { return ops.clipRect(this.ctx.store.deck, this.sel.value ?? ops.wholeDeck(this.ctx.store.deck)) }
  /** change the selected squares, or the whole design when nothing is selected */
  apply(label: string, f: (g: ops.Grid) => ops.Grid): void { this.ctx.store.commit(ops.editRegion(this.ctx.store.deck, this.area(), f), label); this.edited() }
  selectAll(): void { this.tool.value = 'select'; this.sel.value = ops.wholeDeck(this.ctx.store.deck) }
  copy(): boolean {
    const r = this.sel.value
    if (!r) return false
    this.clip.value = ops.getRegion(this.ctx.store.deck, this.area())
    this.ctx.toast(`Copied ${r.x1 - r.x0} by ${r.y1 - r.y0} squares.`)
    return true
  }
  cut(): boolean { if (!this.copy()) return false; this.erase('cutting squares'); return true }
  erase(label = 'clearing squares'): boolean {
    if (!this.sel.value) return false
    this.apply(label, g => ({ ...g, data: new Uint8Array(g.data.length) }))
    return true
  }
  paste(): boolean {
    const g = this.clip.value
    if (!g) return false
    const h = this.ctx.hover.value, r = this.sel.value, d = this.ctx.store.deck
    const mid = this.at({ x: this.pane.x + this.pane.w / 2, y: this.pane.y + this.pane.hgt / 2 } as PointerInfo, true)!
    const at = h && h.card >= 0 ? { x: h.hook, y: h.card } : r ? { x: r.x0, y: r.y0 } : { x: mid.hook - (g.w >> 1), y: mid.card - (g.h >> 1) }
    const x = Math.max(0, Math.min(at.x, Math.max(0, this.H - g.w))), y = Math.max(0, Math.min(at.y, Math.max(0, this.n - g.h)))
    const next = ops.putRegion(d, x, y, g)
    this.tool.value = 'select'
    this.float = { base: d, grid: g, deck: next }
    const f = this.float
    this.ctx.store.commit(next, 'pasting')
    this.float = next === d ? null : f
    this.sel.value = { x0: x, y0: y, x1: x + g.w, y1: y + g.h }
    this.edited()
    return true
  }

  // ---- keyboard
  private key(e: KeyboardEvent): void {
    if (e.ctrlKey || e.metaKey || e.altKey) return
    const step: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1], PageUp: [0, 8], PageDown: [0, -8], Home: [-9999, 0], End: [9999, 0] }
    const c = this.cursor ??= { hook: 0, card: this.ctx.loom.cardIndex }
    if (e.key === 'Enter') {
      e.preventDefault(); e.stopPropagation()
      this.keyed = true
      const s = { hook: Math.min(c.hook, this.H - 1), card: Math.min(c.card, this.n - 1) }
      this.ctx.store.commit(ops.setCell(this.ctx.store.deck, s.hook, s.card, !hasHole(this.deck.cards[s.card], s.hook)), 'changing a square')
      this.edited(); this.tell(s); return
    }
    if (e.key === 'Escape' && this.sel.value) { e.stopPropagation(); this.sel.value = null; return }
    if ((e.key === 'Delete' || e.key === 'Backspace') && this.erase()) { e.preventDefault(); return }
    const m = step[e.key]
    if (!m) return
    e.preventDefault(); e.stopPropagation()
    const r = this.sel.value
    if (r && this.tool.value === 'select' && Math.abs(m[0]) < 99) { this.shiftFloat(r, m[0], m[1], true); return }
    this.cursor = { hook: Math.min(this.H - 1, Math.max(0, c.hook + m[0])), card: Math.min(this.n - 1, Math.max(0, c.card + m[1])) }
    this.keyed = true
    this.ctx.hover.value = this.cursor
    this.revealSpot(this.cursor)
    this.tell(this.cursor)
  }
  private tell(s: Spot): void { this.ctx.say(`Line ${s.card + 1}, hook ${s.hook + 1}: ${hasHole(this.deck.cards[s.card], s.hook) ? 'hole' : 'no hole'}`) }

  revealSpot(s: Spot, centre = false): void {
    const p = this.pane, x = LEFT + s.hook * this.c, y = this.yOf(s.card)
    let X = p.x, Y = p.y
    if (centre) { X = x - p.w / 2; Y = y - p.hgt / 2 } else {
      if (x < X + LEFT) X = x - LEFT - 10; else if (x + this.c > X + p.w) X = x + this.c - p.w + 10
      if (y < Y + TOP) Y = y - TOP - 10; else if (y + this.c > Y + p.hgt) Y = y + this.c - p.hgt + 10
    }
    if (X !== p.x || Y !== p.y) p.scrollTo(X, Y)
  }
  /** Come close to a place and mark it for a few seconds. */
  show(r: ops.Rect): void {
    if (this.c < 5) { this.c = 7; this.fitted = false; this.layout() }
    this.revealSpot({ hook: (r.x0 + r.x1) >> 1, card: (r.y0 + r.y1) >> 1 }, true)
    this.flash = { rect: r, until: performance.now() + 4000 }
    this.pane.invalidate()
  }
  frame(dt: number): void {
    if (this.flash) { if (performance.now() > this.flash.until) this.flash = null; this.pane.invalidate() }
    this.pane.frame(dt)
  }

  // ---- drawing
  private draw(g: CanvasRenderingContext2D, W: number, HH: number, X: number, Y: number): void {
    const d = this.deck, c = this.c, H = this.H, n = this.n, base = this.contentH() - PAD
    g.fillStyle = PAL.paper; g.fillRect(0, 0, W, HH)
    const x0 = Math.max(0, Math.floor((X) / c)), x1 = Math.min(H, Math.ceil((X + W - LEFT) / c))
    const lo = Math.max(0, Math.floor((base - Y - HH) / c)), hi = Math.min(n, Math.ceil((base - Y - TOP) / c))
    const paper = this.paper.value
    const up = pixel(paper ? mix(d.warp, '#5a3c00', 0.28) : d.warp)
    const downs = d.shuttles.map(s => pixel(paper ? mix(PAL.paper, s.color, 0.1) : s.color))
    const sx = LEFT + x0 * c - X, top = base - hi * c - Y
    g.save()
    g.beginPath(); g.rect(LEFT, TOP, W, HH); g.clip()
    this.squares.paint(g, x0, x1 - x0, hi - lo, j => d.cards[hi - 1 - j], () => up, j => downs[d.cards[hi - 1 - j].shuttle], sx, top, c)
    // ruled lines, a heavy one every eight, as on printed point paper
    const xEnd = LEFT + H * c - X, yTop = base - n * c - Y
    const rule = (every: number, style: string, width: number): void => {
      g.strokeStyle = style; g.lineWidth = width; g.beginPath()
      for (let x = Math.ceil(x0 / every) * every; x <= x1; x += every) { const q = Math.round(LEFT + x * c - X) + 0.5; g.moveTo(q, Math.max(0, yTop)); g.lineTo(q, Math.min(HH, base - Y)) }
      for (let y = Math.ceil(lo / every) * every; y <= hi; y += every) { const q = Math.round(base - y * c - Y) + 0.5; g.moveTo(LEFT, q); g.lineTo(Math.min(W, xEnd), q) }
      g.stroke()
    }
    if (c >= 5) rule(1, paper ? 'rgba(40,62,110,.28)' : 'rgba(255,250,235,.2)', 1)
    if (c >= 2.2) rule(8, paper ? 'rgba(40,62,110,.6)' : 'rgba(255,250,235,.42)', 1)

    const box = (r: ops.Rect): [number, number, number, number] => [LEFT + r.x0 * c - X, base - r.y1 * c - Y, (r.x1 - r.x0) * c, (r.y1 - r.y0) * c]
    // the line being woven, and selected cards
    const line = (card: number, a: string, b: string): void => {
      const [x, y, w, hgt] = box({ x0: 0, x1: H, y0: card, y1: card + 1 })
      g.strokeStyle = a; g.lineWidth = 3; g.strokeRect(x, y - 1, w, hgt + 2); g.strokeStyle = b; g.lineWidth = 1.2; g.strokeRect(x, y - 1, w, hgt + 2)
    }
    const now = this.ctx.loom.cardIndex
    if (now >= lo && now < hi) line(now, 'rgba(20,14,8,.75)', '#fff3cf')
    const cs = this.ctx.cards.value
    if (cs) { const [x, y, w, hgt] = box({ x0: 0, x1: H, y0: cs.from, y1: cs.to }); g.fillStyle = 'rgba(255,255,255,.16)'; g.fillRect(x, y, w, hgt); ants(g, x, y, w, hgt) }
    const s = this.ctx.preview.value && this.act?.grab ? this.floatRect() : this.sel.value
    if (s) ants(g, ...box(s))
    const hv = this.ctx.hover.value
    if (hv && hv.card >= 0 && hv.card < n) {
      const [x, y, w] = box({ x0: hv.hook, x1: hv.hook + 1, y0: hv.card, y1: hv.card + 1 })
      const m = Math.max(w, 5), o = (m - w) / 2
      if (c >= 4) { // these eight squares are one column of the card
        const [ex, ey, ew, eh] = box({ x0: hv.hook & ~7, x1: (hv.hook & ~7) + 8, y0: hv.card, y1: hv.card + 1 })
        g.strokeStyle = PAL.night; g.lineWidth = 4; g.strokeRect(ex - 1, ey - 1, ew + 2, eh + 2); g.strokeStyle = PAL.paper; g.lineWidth = 2; g.strokeRect(ex - 1, ey - 1, ew + 2, eh + 2)
      }
      g.fillStyle = 'rgba(255,255,255,.13)'; g.fillRect(x, 0, w, HH)
      g.strokeStyle = PAL.night; g.lineWidth = this.keyed ? 4 : 3; g.strokeRect(x - o, y - o, m, m)
      g.strokeStyle = '#fff'; g.lineWidth = this.keyed ? 2 : 1.4; g.strokeRect(x - o, y - o, m, m)
    } else if (hv) { g.fillStyle = 'rgba(255,255,255,.4)'; g.fillRect(LEFT + hv.hook * c - X, 0, Math.max(2, c), HH) }
    if (this.flash) {
      const [x, y, w, hgt] = box(this.flash.rect), t = (performance.now() / 500) % 1, o = 3 + 4 * Math.abs(t - 0.5)
      g.strokeStyle = PAL.night; g.lineWidth = 5; g.strokeRect(x - o, y - o, w + 2 * o, hgt + 2 * o)
      g.strokeStyle = '#fff'; g.lineWidth = 2; g.strokeRect(x - o, y - o, w + 2 * o, hgt + 2 * o)
    }
    g.restore()

    // margins
    g.fillStyle = '#e6dcc0'; g.fillRect(0, 0, LEFT, HH); g.fillRect(0, 0, W, TOP)
    g.fillStyle = '#4f4232'; g.font = '11px "Atkinson Hyperlegible Next Variable", sans-serif'; g.textBaseline = 'middle'
    const nice = (px: number): number => { for (const s of [1, 2, 4, 8, 16, 40, 80, 200, 400, 1000, 2000]) if (s * c >= px) return s; return 4000 }
    const ey = nice(18), ex = nice(34)
    g.textAlign = 'right'
    if (cs) { const [, y, , hgt] = box({ x0: 0, x1: 1, y0: cs.from, y1: cs.to }); g.fillStyle = PAL.night; const t = Math.max(TOP, y); g.fillRect(0, t, LEFT - 3, Math.max(0, y + hgt - t)) }
    for (let i = Math.floor(lo / ey) * ey; i <= hi; i += ey) {
      const card = i === 0 ? 0 : i - 1
      if (card < lo || card >= hi) continue
      const y = base - (card + 0.5) * c - Y
      if (y < TOP + 7) continue
      g.fillStyle = cs && card >= cs.from && card < cs.to ? PAL.paper : '#4f4232'
      g.fillText(String(card + 1), LEFT - (card < 99_999 ? 13 : 3), y)
    }
    g.textAlign = 'center'; g.fillStyle = '#4f4232'
    for (let x = Math.floor(x0 / ex) * ex; x <= x1; x += ex) { const q = x === 0 ? 0 : x - 1; const px = LEFT + (q + 0.5) * c - X; if (q < H && px > LEFT + 6) g.fillText(String(q + 1), px, TOP / 2 + 1) }
    g.textAlign = 'left'; g.fillText('card', 6, TOP / 2 + 1)
    const ny = base - (now + 0.5) * c - Y
    if (ny > TOP) { g.fillStyle = PAL.brass; g.beginPath(); g.moveTo(LEFT - 9, ny - 6); g.lineTo(LEFT, ny); g.lineTo(LEFT - 9, ny + 6); g.fill() }
  }
  private floatRect(): ops.Rect {
    const r = this.act!.grab!, hv = this.ctx.hover.value!, dx = hv.hook - this.act!.a[0], dy = hv.card - this.act!.a[1]
    return { x0: r.x0 + dx, x1: r.x1 + dx, y0: r.y0 + dy, y1: r.y1 + dy }
  }
}

function ants(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number): void {
  g.lineWidth = 1.5
  g.strokeStyle = '#fff'; g.strokeRect(x, y, w, h)
  g.setLineDash([5, 4]); g.strokeStyle = PAL.night; g.strokeRect(x, y, w, h); g.setLineDash([])
}
