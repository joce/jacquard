/** The deck as real pasteboard cards. */
import LOOM from '../../../shared/loom.json'
import { hasHole } from '../core/deck'
import { moveCards, setCell, setCells, lineCells, type Cell } from '../core/ops'
import type { Card, Deck } from '../core/contract'
import type { DeckChange } from '../core/store'
import { reducedMotion } from './dom'
import { isTouch } from './layout'
import type { Ctx, Range, Spot } from './context'
import { Pane, type PointerInfo } from './pane'

const M = LOOM.machine, C = LOOM.card, PAL = LOOM.palette
const PITCH = M.columnPitch
const PATTERN = 50 * PITCH + LOOM.columnGap
const SIDE = (C.length - PATTERN) / 2
const TOP = (C.width - 8 * PITCH) / 2
const GAP = 7 // mm between cards, spanned by the lacing
const STEP = C.width + GAP
const GUTTER = 62
const RULER = 20
const PEG_U = 17, LACE_U = 7.5
/** a card that uses few columns is shown torn off a little after them, so that its places can be large */
const WHOLE_FROM = 42, STUB = 11
/** size of one place in px that a hand can hit with ease, and the most that is useful */
const EASY = 22, EASY_TOUCH = 28, MOST = 28, MOST_TOUCH = 34
const FX_MS = 340

const colU = (c: number): number => SIDE + (c + 0.5) * PITCH + (c >= LOOM.columnGapAfter ? LOOM.columnGap : 0)
const rowV = (r: number): number => TOP + (r + 0.5) * PITCH

let board: HTMLCanvasElement | null = null
/** pasteboard: pressed paper pulp with small fibres */
function pasteboard(): HTMLCanvasElement {
  if (board) return board
  board = document.createElement('canvas'); board.width = board.height = 256
  const g = board.getContext('2d')!
  g.fillStyle = PAL.pasteboard; g.fillRect(0, 0, 256, 256)
  let s = 7
  const r = (): number => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 2 ** 32)
  for (let i = 0; i < 900; i++) {
    g.strokeStyle = r() < 0.5 ? `rgba(92,66,34,${0.05 + r() * 0.1})` : `rgba(255,248,226,${0.08 + r() * 0.14})`
    g.lineWidth = 0.5 + r() * 0.6
    const x = r() * 256, y = r() * 256, a = r() * 6.3, l = 2 + r() * 7
    g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.cos(a) * l, y + Math.sin(a) * l); g.stroke()
  }
  return board
}

export class CardsView {
  readonly pane: Pane
  /** px per mm */
  private k = 1.3
  private fitted = true
  private stroke: { hole: boolean; key: string; last: Spot } | null = null
  private drag: { mode: 'select' | 'move'; anchor: number; range: Range; before: number } | null = null
  private last: PointerInfo | null = null
  cursor: Spot | null = null
  private keyed = false
  private strokes = 0
  /** holes just made or closed, for the little punch */
  private fx: { card: number; hook: number; hole: boolean; t0: number }[] = []
  /** called with the place under the hand whenever a hole changes here */
  ontouch: ((s: Spot) => void) | null = null
  onedit: ((s: Spot, hole: boolean) => void) | null = null

  constructor(private readonly ctx: Ctx) {
    this.pane = new Pane({
      draw: (g, w, hh, x, y) => this.draw(g, w, hh, x, y),
      down: p => this.down(p), move: p => this.move(p), up: (p, c) => this.up(p, c),
      hover: p => { this.last = p; ctx.hover.value = p && p.vx > GUTTER && p.vy > RULER ? this.hit(p) : null; this.pane.canvas.style.cursor = !p ? '' : p.vx < GUTTER ? (this.inSelection(this.cardAt(p.y)) ? 'grab' : 'pointer') : ctx.hover.value ? 'crosshair' : 'default' },
      tap: p => { if (p.vx < GUTTER) this.pick(this.cardAt(p.y), false); else { const s = this.hit(p); if (s) this.toggle(s) } },
      zoom: (f, vx, vy) => this.zoom(f, vx, vy),
      resized: () => { if (this.fitted) this.fit(); else this.layout() },
    }, 'Cards. Arrow keys move, Enter punches or covers a hole, Page Up and Page Down change the card.')
    this.pane.canvas.addEventListener('keydown', e => this.key(e))
    this.pane.canvas.addEventListener('blur', () => { this.keyed = false; this.pane.invalidate() })
    for (const s of [ctx.hover, ctx.cards, ctx.preview]) (s as { on(f: () => void): void }).on(() => this.pane.invalidate())
    ctx.store.on(c => this.punched(c))
    ctx.store.on(c => { if (c.kind === 'load' || c.prev.columns !== c.next.columns) { this.fitted = true; this.fit(); if (c.kind === 'load') this.pane.scrollTo(0, 0) } this.layout() })
    ctx.loom.on('pick', () => this.pane.invalidate())
    ctx.loom.on('change', () => this.pane.invalidate())
  }

  private get deck(): Deck { return this.ctx.preview.value ?? this.ctx.store.deck }
  private get step(): number { return STEP * this.k }
  private get torn(): boolean { return this.deck.columns < WHOLE_FROM }
  /** length of a card as drawn, mm */
  private get length(): number { return this.torn ? colU(this.deck.columns - 1) + PITCH / 2 + STUB : C.length }
  /** px per place that suits a window of this height: two whole cards if they stay easy to hit */
  private suits(hgt: number): number {
    const touch = isTouch(), easy = touch ? EASY_TOUCH : EASY, two = ((hgt - RULER - 4) / (2 * STEP - GAP)) * PITCH
    return two >= easy * 0.83 ? Math.min(two, touch ? MOST_TOUCH : MOST) : easy
  }
  /** width in px that the cards would like to have at this height; null if they are not torn */
  wish(hgt: number): number | null { return this.torn ? GUTTER + ((this.length + 5) * this.suits(hgt)) / PITCH : null }
  private punched(c: DeckChange): void {
    if (c.kind === 'load' || reducedMotion() || c.next.cards.length !== c.prev.cards.length || c.next.columns !== c.prev.columns || !this.pane.w) return
    const y = this.pane.y, lo = Math.max(c.from, Math.floor((y - RULER) / this.step)), hi = Math.min(c.to, Math.ceil((y + this.pane.hgt) / this.step)), t0 = performance.now()
    for (let i = lo; i < hi && this.fx.length < 240; i++) for (let k = 0; k < c.next.columns; k++) {
      let x = c.prev.cards[i].holes[k] ^ c.next.cards[i].holes[k]
      for (let r = 0; x; r++, x = (x << 1) & 255) if (x & 128) this.fx.push({ card: i, hook: k * 8 + r, hole: (c.next.cards[i].holes[k] & (128 >> r)) !== 0, t0 })
    }
  }
  private layout(): void {
    this.pane.setContent(GUTTER + (this.length + 6) * this.k, RULER + this.deck.cards.length * this.step + 52)
    this.pane.invalidate()
  }
  /** Fill the width with the columns in use. */
  fit(): void {
    const wide = (this.pane.w - GUTTER) / (this.length + 5), touch = isTouch() ? EASY_TOUCH / PITCH : 0
    // a full card fills the width; on a touch screen it is larger and can be pushed sideways
    this.k = this.torn ? Math.max(0.5, Math.min(Math.max(wide, touch), this.suits(this.pane.hgt) / PITCH)) : Math.min(5, Math.max(touch * 0.72, 0.5, wide))
    this.fitted = true
    this.layout()
  }
  zoom(f: number, vx = this.pane.w / 2, vy = this.pane.hgt / 2): void {
    const k = Math.min(7, Math.max(0.4, this.k * f))
    const u = (this.pane.x + vx - GUTTER) / this.k, v = (this.pane.y + vy - RULER) / this.k
    this.k = k; this.fitted = false
    this.layout()
    this.pane.scrollTo(u * k + GUTTER - vx, v * k + RULER - vy)
  }

  private cardAt(y: number): number { return Math.min(this.deck.cards.length - 1, Math.max(0, Math.floor((y - RULER) / this.step))) }
  private hit(p: PointerInfo): Spot | null {
    const card = Math.floor((p.y - RULER) / this.step)
    if (card < 0 || card >= this.deck.cards.length) return null
    const v = (p.y - RULER) / this.k - card * STEP, u = (p.x - GUTTER) / this.k
    const row = Math.floor((v - TOP) / PITCH)
    let w = u - SIDE
    if (w > LOOM.columnGapAfter * PITCH) { w -= LOOM.columnGap; if (w < LOOM.columnGapAfter * PITCH) return null }
    const col = Math.floor(w / PITCH)
    return row < 0 || row > 7 || col < 0 || col >= this.deck.columns ? null : { card, hook: col * 8 + row }
  }
  private inSelection(card: number): boolean { const s = this.ctx.cards.value; return !!s && card >= s.from && card < s.to }

  // ---- pointer
  private down(p: PointerInfo): boolean {
    const touch = p.ev.pointerType === 'touch'
    if (p.vx < GUTTER) {
      const card = this.cardAt(p.y), sel = this.ctx.cards.value
      if (touch && !this.inSelection(card)) return false
      if (p.ev.shiftKey && sel) { this.ctx.cards.value = { from: Math.min(sel.from, card), to: Math.max(sel.to, card + 1) }; return false }
      if (this.inSelection(card)) this.drag = { mode: 'move', anchor: card, range: sel!, before: -1 }
      else { this.drag = { mode: 'select', anchor: card, range: { from: card, to: card + 1 }, before: -1 }; this.ctx.cards.value = this.drag.range }
      return true
    }
    if (touch || p.vy < RULER) return false
    const s = this.hit(p)
    if (!s) { this.ctx.cards.value = null; return false }
    this.keyed = false
    const hole = p.ev.button === 2 ? false : !hasHole(this.deck.cards[s.card], s.hook)
    this.stroke = { hole, key: `cards${++this.strokes}`, last: s }
    this.paint([[s.hook, s.card]])
    this.onedit?.(s, hole)
    return true
  }
  private paint(cells: Cell[]): void {
    const st = this.stroke!, before = this.ctx.store.deck
    this.ctx.store.commit(setCells(before, cells, st.hole), st.hole ? 'punching' : 'covering holes', st.key)
    if (this.ctx.store.deck !== before) { this.ctx.sound('punch'); const [hook, card] = cells.at(-1)!; this.ontouch?.({ hook, card }) }
  }
  private move(p: PointerInfo): void {
    this.last = p
    this.pane.edgeScroll(p)
    if (this.drag) {
      const card = this.cardAt(p.y), d = this.drag
      if (d.mode === 'select') this.ctx.cards.value = { from: Math.min(d.anchor, card), to: Math.max(d.anchor, card) + 1 }
      else { d.before = Math.max(0, Math.min(this.deck.cards.length, Math.round((p.y - RULER) / this.step))); this.pane.canvas.style.cursor = 'grabbing' }
      this.pane.invalidate()
      return
    }
    const s = this.hit(p), st = this.stroke
    if (!s || !st || (s.card === st.last.card && s.hook === st.last.hook)) return
    this.ctx.hover.value = s
    // walk over the squares between, in column and row steps
    const cells: Cell[] = s.card === st.last.card
      ? lineCells(st.last.hook >> 3, st.last.hook & 7, s.hook >> 3, s.hook & 7).map(([c, r]) => [c * 8 + r, s.card] as Cell)
      : [[s.hook, s.card]]
    this.paint(cells)
    st.last = s
  }
  private up(p: PointerInfo, cancelled: boolean): void {
    const d = this.drag
    this.drag = null
    if (this.stroke) { this.stroke = null; this.ctx.store.endMerge(); if (cancelled) this.ctx.store.undo() }
    if (d?.mode === 'move') {
      if (d.before < 0) { this.pick(d.anchor, false); return }
      if (!cancelled && (d.before < d.range.from || d.before > d.range.to)) {
        const n = d.range.to - d.range.from, at = d.before > d.range.to ? d.before - n : d.before
        this.ctx.store.commit(moveCards(this.ctx.store.deck, d.range.from, d.range.to, d.before), 'moving cards')
        this.ctx.cards.value = { from: at, to: at + n }
      }
    }
    this.pane.invalidate()
    void p
  }
  private pick(card: number, extend: boolean): void {
    const s = this.ctx.cards.value
    this.ctx.cards.value = extend && s ? { from: Math.min(s.from, card), to: Math.max(s.to, card + 1) }
      : s && s.to - s.from === 1 && s.from === card ? null : { from: card, to: card + 1 }
  }
  toggle(s: Spot): void {
    const hole = !hasHole(this.deck.cards[s.card], s.hook)
    this.ctx.store.commit(setCell(this.ctx.store.deck, s.hook, s.card, hole), hole ? 'punching' : 'covering holes')
    this.ctx.sound('punch')
    this.ontouch?.(s)
    this.onedit?.(s, hole)
  }

  // ---- keyboard
  private key(e: KeyboardEvent): void {
    if (e.ctrlKey || e.metaKey || e.altKey) return
    const d = this.deck, n = d.cards.length
    const c = this.cursor ??= { card: this.ctx.loom.cardIndex, hook: 0 }
    let col = c.hook >> 3, row = c.hook & 7, card = c.card
    switch (e.key) {
      case 'ArrowLeft': col--; break
      case 'ArrowRight': col++; break
      case 'ArrowUp': if (--row < 0) { row = 7; card-- } break
      case 'ArrowDown': if (++row > 7) { row = 0; card++ } break
      case 'PageUp': card--; break
      case 'PageDown': card++; break
      case 'Home': card = 0; break
      case 'End': card = n - 1; break
      case 'Enter': e.preventDefault(); e.stopPropagation(); this.keyed = true; this.toggle(this.clamp({ card, hook: c.hook })); this.tell(); return
      default: return
    }
    e.preventDefault(); e.stopPropagation()
    if (card < 0 || card >= n) { card = c.card; row = c.hook & 7 }
    col = Math.min(d.columns - 1, Math.max(0, col))
    this.cursor = { card, hook: col * 8 + row }
    this.keyed = true
    this.ctx.hover.value = this.cursor
    this.reveal(card, col)
    this.tell()
  }
  private clamp(s: Spot): Spot { return { card: Math.min(this.deck.cards.length - 1, s.card), hook: Math.min(this.deck.columns * 8 - 1, s.hook) } }
  private tell(): void {
    const c = this.cursor = this.clamp(this.cursor!)
    this.ctx.say(`Card ${c.card + 1}, column ${(c.hook >> 3) + 1}, row ${(c.hook & 7) + 1}: ${hasHole(this.deck.cards[c.card], c.hook) ? 'hole' : 'no hole'}`)
  }

  /** Bring a card (and column) into the window. */
  reveal(card: number, col?: number, centre = false): void {
    const y = RULER + card * this.step, p = this.pane
    let x = p.x, top = p.y
    if (centre) top = y - (p.hgt - RULER - this.step) / 2 - RULER
    else if (y - RULER < top) top = y - RULER - 6
    else if (y + this.step > top + p.hgt) top = y + this.step - p.hgt + 6
    if (col !== undefined) {
      const u = colU(col) * this.k
      if (u < x + 20) x = u - 60
      else if (u > x + p.w - GUTTER - 20) x = u - p.w + GUTTER + 60
    }
    if (top !== p.y || x !== p.x) p.scrollTo(x, top)
  }
  /** Where a hole is on the page, for the guided start. */
  place(s: Spot): { x: number; y: number } {
    const b = this.pane.canvas.getBoundingClientRect()
    return { x: b.left + GUTTER + colU(s.hook >> 3) * this.k - this.pane.x, y: b.top + RULER + (s.card * STEP + rowV(s.hook & 7)) * this.k - this.pane.y }
  }
  get holeSize(): number { return PITCH * this.k }
  frame(dt: number): void { if (this.fx.length) this.pane.invalidate(); this.pane.frame(dt) }

  // ---- drawing
  private draw(g: CanvasRenderingContext2D, W: number, H: number, X: number, Y: number): void {
    const d = this.deck, k = this.k, step = this.step, loom = this.ctx.loom
    g.clearRect(0, 0, W, H)
    const i0 = Math.max(0, Math.floor((Y - RULER) / step)), i1 = Math.min(d.cards.length, Math.ceil((Y + H - RULER) / step))
    const x0 = GUTTER - X, now = loom.cardIndex, next = loom.nextCardIndex
    const hover = this.ctx.hover.value, sel = this.ctx.cards.value
    g.save()
    g.beginPath(); g.rect(GUTTER - 4, RULER, W, H); g.clip()
    // lacing: two cords that cross between each pair of cards
    g.lineWidth = Math.max(1, 1.5 * k); g.strokeStyle = '#efe6cf'; g.lineCap = 'round'
    for (let i = Math.max(0, i0 - 1); i < i1 && i < d.cards.length - 1; i++) {
      const a = RULER + i * step - Y + (C.width - 6) * k, b = RULER + (i + 1) * step - Y + 6 * k
      for (const u of [LACE_U, SIDE + LOOM.columnGapAfter * PITCH + LOOM.columnGap / 2, C.length - LACE_U]) {
        if (this.torn && u > this.length - STUB) continue
        const x = x0 + u * k, q = 1.6 * k
        if (x < GUTTER - 20 || x > W + 20) continue
        g.beginPath(); g.moveTo(x - q, a); g.lineTo(x + q, b); g.moveTo(x + q, a); g.lineTo(x - q, b); g.stroke()
      }
    }
    for (let i = i0; i < i1; i++) this.drawCard(g, d, d.cards[i], i, x0, RULER + i * step - Y, W, i === now)
    if (hover && hover.card >= i0 && hover.card < i1) this.mark(g, d, x0, Y, hover)
    this.drawPunches(g, x0, Y)
    if (hover && hover.card >= i0 && hover.card < i1) this.ring(g, x0, Y, hover, this.keyed)
    else if (hover && hover.card < 0) for (let i = i0; i < i1; i++) this.ring(g, x0, Y, { hook: hover.hook, card: i }, false)
    g.restore()

    // margin: number, shuttle colour, which card is being read
    g.textBaseline = 'middle'
    for (let i = i0; i < i1; i++) {
      const y = RULER + i * step - Y, hh = C.width * k, mid = y + hh / 2
      const chosen = sel && i >= sel.from && i < sel.to
      if (chosen) { g.fillStyle = PAL.night; g.fillRect(4, y, GUTTER - 12, hh) }
      g.fillStyle = chosen ? PAL.paper : '#2a2118'
      const label = String(i + 1)
      g.font = `${label.length > 6 ? 10 : label.length > 5 ? 11 : label.length > 4 ? 13 : label.length > 3 ? 15 : 18}px "Bodoni Moda Variable", serif`
      g.textAlign = 'center'
      g.fillText(label, GUTTER / 2 - 4, mid - (hh > 40 ? 6 : 0))
      if (d.shuttles.length > 1 || hh > 40) {
        g.fillStyle = d.shuttles[d.cards[i].shuttle].color
        const yy = hh > 40 ? mid + 9 : y + hh - 5
        g.beginPath(); g.ellipse(GUTTER / 2 - 4, yy, 12, 3.2, 0, 0, 7); g.fill()
        if (chosen) { g.strokeStyle = PAL.paper; g.lineWidth = 0.8; g.stroke() }
      }
      if (i === now || (i === next && loom.phase > 0.24)) {
        g.fillStyle = i === now ? PAL.brass : 'rgba(181,138,60,.45)'
        g.beginPath(); g.moveTo(GUTTER - 11, mid - 8); g.lineTo(GUTTER - 1, mid); g.lineTo(GUTTER - 11, mid + 8); g.fill()
      }
    }
    if (this.drag?.mode === 'move' && this.drag.before >= 0) {
      const y = RULER + this.drag.before * step - Y - (GAP * k) / 2
      g.fillStyle = PAL.night; g.fillRect(2, y - 2, W, 4)
    }
    // column numbers
    g.fillStyle = 'rgba(241,236,221,.96)'; g.fillRect(0, 0, W, RULER)
    g.fillStyle = '#5a4a38'; g.font = '11px "Atkinson Hyperlegible Next Variable", sans-serif'; g.textAlign = 'center'
    const every = PITCH * k > 22 ? 1 : PITCH * k > 7 ? 5 : 10
    for (let c = 0; c < d.columns; c++) {
      if (c && (c + 1) % every) continue
      const x = x0 + colU(c) * k
      if (x > GUTTER + 4 && x < W) g.fillText(String(c + 1), x, RULER / 2 + 1)
    }
    g.textAlign = 'left'; g.fillText('column', 8, RULER / 2 + 1)
    void this.last
  }

  /** the column under the pointer: these eight places are eight squares side by side on the paper */
  private mark(g: CanvasRenderingContext2D, d: Deck, x0: number, Y: number, s: Spot): void {
    const k = this.k, x = x0 + colU(s.hook >> 3) * k, y = RULER + s.card * this.step - Y
    g.fillStyle = 'rgba(255,252,238,.42)'; g.strokeStyle = 'rgba(33,26,20,.38)'; g.lineWidth = 1
    g.beginPath(); g.roundRect(x - (PITCH / 2) * k, y + (TOP - 0.8) * k, PITCH * k, (8 * PITCH + 1.6) * k, 3); g.fill(); g.stroke()
    // drawn again over the band
    const b = d.cards[s.card].holes[s.hook >> 3], r = (C.hole / 2) * k * 1.12
    for (let q = 0; q < 8; q++) { g.beginPath(); g.arc(x, y + rowV(q) * k, r, 0, 7); if (b & (128 >> q)) { g.fillStyle = '#1a120b'; g.fill() } else { g.strokeStyle = 'rgba(84,58,28,.5)'; g.stroke() } }
  }
  /** a small disc of pasteboard drops out, or a hole closes */
  private drawPunches(g: CanvasRenderingContext2D, x0: number, Y: number): void {
    const now = performance.now(), k = this.k, r = (C.hole / 2) * k * 1.12
    this.fx = this.fx.filter(f => now - f.t0 < FX_MS && f.hook < this.deck.columns * 8)
    for (const f of this.fx) {
      const t = (now - f.t0) / FX_MS, x = x0 + colU(f.hook >> 3) * k, y = RULER + f.card * this.step - Y + rowV(f.hook & 7) * k
      const disc = (px: number, py: number, q: number, style: string): void => { g.fillStyle = style; g.beginPath(); g.arc(px, py, Math.max(0, q), 0, 7); g.fill() }
      if (f.hole) {
        const s = Math.min(1, t * 3), back = 1 + 0.28 * Math.sin(Math.min(1, t * 2.2) * Math.PI)
        if (s < 1) disc(x, y, r * 1.08, PAL.pasteboard)
        disc(x, y, r * s * back, '#1a120b')
        g.globalAlpha = 1 - t * t
        g.save(); g.translate(x + r * 1.5 * t * (f.hook % 2 ? 1 : -1), y + r * (0.4 * t + 7 * t * t)); g.scale(1, Math.abs(Math.cos(t * 7)) * 0.75 + 0.25); disc(0, 0, r, '#e8d6ae'); g.strokeStyle = 'rgba(84,58,28,.6)'; g.lineWidth = 1; g.stroke(); g.restore()
        g.globalAlpha = 1
      } else { disc(x, y, r * (1 - t), '#1a120b') }
    }
  }
  private ring(g: CanvasRenderingContext2D, x0: number, Y: number, s: Spot, keyed: boolean): void {
    const k = this.k, x = x0 + colU(s.hook >> 3) * k, y = RULER + s.card * this.step - Y + rowV(s.hook & 7) * k
    if (!keyed && PITCH * k >= 12) { // a pencil mark, gone round twice by hand
      const q = PITCH * k * 0.45
      g.strokeStyle = 'rgba(28,30,40,.9)'; g.lineWidth = 1.7; g.lineCap = 'round'
      g.beginPath(); g.ellipse(x, y, q, q * 0.94, 0.5, 0.2, 6.1); g.stroke()
      g.lineWidth = 1.1; g.beginPath(); g.ellipse(x + 0.7, y - 0.6, q * 1.09, q, -0.6, 1.1, 6.6); g.stroke()
      return
    }
    const r = Math.max(5, PITCH * k * (keyed ? 0.62 : 0.52))
    g.lineWidth = keyed ? 3 : 2
    g.strokeStyle = PAL.night; g.beginPath(); g.arc(x, y, r, 0, 7); g.stroke()
    g.lineWidth = 1; g.strokeStyle = '#fff'; g.beginPath(); g.arc(x, y, r + 1.8, 0, 7); g.stroke()
  }

  private drawCard(g: CanvasRenderingContext2D, d: Deck, card: Card, i: number, x: number, y: number, W: number, now: boolean): void {
    const k = this.k, torn = this.torn, w = this.length * k, hh = C.width * k
    /** outline: a clean card, or one torn across a little beyond the last column in use */
    const outline = (out = 0): void => {
      g.beginPath()
      if (!torn) { g.roundRect(x, y, w, hh, 1.6 * k); return }
      const n = 13, q = (j: number): number => Math.sin((j + i * 5) * 12.9898) * 0.5 + Math.sin((j + i * 3) * 4.17) * 0.5
      g.moveTo(x + 1.6 * k, y); g.lineTo(x + w + (q(0) * 1.6 + out) * k, y)
      for (let j = 1; j <= n; j++) g.lineTo(x + w + (q(j) * 1.9 + out) * k, y + (hh * j) / n)
      g.lineTo(x + 1.6 * k, y + hh); g.quadraticCurveTo(x, y + hh, x, y + hh - 1.6 * k); g.lineTo(x, y + 1.6 * k); g.quadraticCurveTo(x, y, x + 1.6 * k, y); g.closePath()
    }
    g.save()
    g.shadowColor = 'rgba(30,16,6,.45)'; g.shadowBlur = 5; g.shadowOffsetY = 2
    g.fillStyle = torn ? '#f3e8cb' : PAL.pasteboard // the torn edge shows the paler inside of the board
    outline(torn ? 1.5 : 0); g.fill()
    g.restore()
    g.save()
    outline(); g.clip()
    g.translate(x - ((i * 53) % 200), y - ((i * 91) % 200))
    g.fillStyle = g.createPattern(pasteboard(), 'repeat')!
    g.fillRect(0, 0, w + 200, hh + 200)
    g.restore()
    g.fillStyle = 'rgba(255,250,232,.55)'; g.fillRect(x + k, y, w - 2 * k, 1)
    // places the pattern does not use
    if (d.columns < 50 && !torn) {
      const from = x + (colU(d.columns - 1) + PITCH * 0.8) * k, to = x + (C.length - SIDE + 2) * k
      if (from < W) {
        g.fillStyle = 'rgba(120,92,56,.17)'; g.fillRect(from, y + 3 * k, to - from, hh - 6 * k)
        if (hh > 34) {
          g.fillStyle = 'rgba(66,44,20,.62)'; g.font = 'italic 13px "Atkinson Hyperlegible Next Variable", sans-serif'; g.textAlign = 'left'; g.textBaseline = 'middle'
          const s = 'not used', tw = g.measureText(s).width
          if (Math.min(to, W) - from > tw + 16) g.fillText(s, from + 8, y + hh / 2)
        }
      }
    }
    const dark = '#1a120b'
    g.fillStyle = dark
    const dot = (u: number, v: number, r: number): void => { g.beginPath(); g.arc(x + u * k, y + v * k, r * k, 0, 7); g.fill() }
    const end = torn ? this.length - STUB : C.length
    for (const u of [PEG_U, C.length - PEG_U]) if (u < end) dot(u, C.width / 2, C.pegHole / 2)
    for (const u of [LACE_U, C.length - LACE_U, SIDE + LOOM.columnGapAfter * PITCH + LOOM.columnGap / 2]) if (u < end)
      for (const v of [6, C.width - 6]) for (const o of u > 50 && u < 350 ? [0] : [-1.6, 1.6]) dot(u + o, v, C.lacingHole / 2 * 0.8)
    // pattern holes and unpunched places
    const r = (C.hole / 2) * k * 1.12, small = r < 2.2
    const lift = now && this.ctx.loom.phase < 0.6
    g.fillStyle = 'rgba(84,58,28,.42)'
    const pr = Math.max(0.55, 0.42 * k), rings = PITCH * k >= 13 // large enough to show each place as a ring to be punched
    if (rings) { g.strokeStyle = 'rgba(84,58,28,.4)'; g.lineWidth = 1; g.beginPath() }
    for (let c = 0; c < d.columns; c++) {
      const cx = x + colU(c) * k
      if (cx < GUTTER - 12 || cx > W + 12) continue
      const b = card.holes[c]
      for (let q = 0; q < 8; q++) if (!(b & (0x80 >> q))) {
        const cy = y + rowV(q) * k
        if (rings) { g.moveTo(cx + r, cy); g.arc(cx, cy, r, 0, 7) } else g.fillRect(cx - pr, cy - pr, pr * 2, pr * 2)
      }
    }
    if (rings) { g.fillStyle = 'rgba(120,86,44,.1)'; g.fill(); g.stroke() }
    g.fillStyle = dark
    g.beginPath()
    for (let c = 0; c < d.columns; c++) {
      const cx = x + colU(c) * k, b = card.holes[c]
      if (!b || cx < GUTTER - 12 || cx > W + 12) continue
      for (let q = 0; q < 8; q++) if (b & (0x80 >> q)) { const cy = y + rowV(q) * k; g.moveTo(cx + r, cy); g.arc(cx, cy, r, 0, 7) }
    }
    g.fill()
    // gold = this thread goes up
    if (now) { g.strokeStyle = PAL.warpGold; g.lineWidth = small ? 0.8 : Math.max(1.2, 0.5 * k); g.stroke(); if (lift) { g.fillStyle = 'rgba(227,169,59,.55)'; g.fill() } }
    else if (!small) { g.strokeStyle = 'rgba(255,246,220,.5)'; g.lineWidth = Math.max(0.5, 0.18 * k); g.stroke() }
  }
}
