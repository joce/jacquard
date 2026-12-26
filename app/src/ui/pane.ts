/** A canvas that shows a small window of a very large drawing. Native scroll bars, wheel, touch and keyboard; draws only when needed. */
import { fitCanvas, h, reducedMotion } from './dom'

export interface PointerInfo { x: number; y: number; vx: number; vy: number; ev: PointerEvent }
export interface PaneHooks {
  /** draw everything; (x, y) = content position of the window's corner */
  draw(ctx: CanvasRenderingContext2D, w: number, hgt: number, x: number, y: number): void
  /** return true to take the drag; false lets one finger pan */
  down?(p: PointerInfo): boolean
  move?(p: PointerInfo): void
  up?(p: PointerInfo, cancelled: boolean): void
  hover?(p: PointerInfo | null): void
  /** a touch that did not move */
  tap?(p: PointerInfo): void
  zoom?(factor: number, vx: number, vy: number): void
  resized?(): void
}
/** browsers lose precision or refuse to scroll beyond this */
const MAX_SPACER = 12_000_000

export class Pane {
  readonly canvas = h('canvas', { tabIndex: 0 })
  private readonly spacer = h('div.pane-spacer')
  readonly scroller = h('div.pane-scroll', { tabIndex: -1 }, this.canvas, this.spacer)
  readonly el = h('div.pane', null, this.scroller)
  w = 0; hgt = 0
  private cw = 0; private ch = 0
  private dirty = true
  private fingers = new Map<number, { x: number; y: number }>()
  private mode: 'none' | 'tool' | 'pan' | 'pinch' | 'maybe' | 'done' = 'none'
  private from = { x: 0, y: 0, dist: 0 }
  private speed = { x: 0, y: 0, t: 0 }
  private glide = 0
  private visible = false
  /** the pointer is over it: nothing may move under the hand */
  inside = false
  /** last time the user scrolled by hand */
  touched = 0

  constructor(private readonly hooks: PaneHooks, label: string) {
    this.canvas.setAttribute('aria-label', label)
    this.canvas.setAttribute('role', 'application')
    new ResizeObserver(() => this.measure()).observe(this.el)
    this.scroller.addEventListener('scroll', () => this.invalidate(), { passive: true })
    this.scroller.addEventListener('wheel', e => {
      this.touched = performance.now()
      if (!e.ctrlKey && !e.metaKey) return
      e.preventDefault()
      const b = this.canvas.getBoundingClientRect()
      hooks.zoom?.(Math.exp(-e.deltaY * 0.01 * (e.deltaMode ? 16 : 1) * 0.35), e.clientX - b.left, e.clientY - b.top)
    }, { passive: false })
    this.el.addEventListener('pointerenter', e => { this.inside = e.pointerType === 'mouse' })
    this.el.addEventListener('pointerleave', () => { this.inside = false })
    const c = this.canvas
    c.addEventListener('pointerdown', e => this.onDown(e))
    c.addEventListener('pointermove', e => this.onMove(e))
    c.addEventListener('pointerup', e => this.onUp(e, false))
    c.addEventListener('pointercancel', e => this.onUp(e, true))
    c.addEventListener('pointerleave', () => { if (this.mode === 'none') hooks.hover?.(null) })
    c.addEventListener('contextmenu', e => e.preventDefault())
  }

  private measure(): void {
    const w = this.scroller.clientWidth, hgt = this.scroller.clientHeight
    this.visible = w > 0 && hgt > 0
    if (w === this.w && hgt === this.hgt) return
    this.w = w; this.hgt = hgt
    if (this.visible) this.hooks.resized?.()
    this.invalidate()
  }
  invalidate(): void { this.dirty = true }
  /** called once per animation frame */
  frame(dt: number): void {
    if (this.glide && this.mode === 'none') {
      const k = Math.exp(-dt * 4)
      this.scrollBy(this.speed.x * dt, this.speed.y * dt)
      this.speed.x *= k; this.speed.y *= k
      if (Math.hypot(this.speed.x, this.speed.y) < 12) this.glide = 0
    }
    if (!this.dirty || !this.visible) return
    this.dirty = false
    const ctx = fitCanvas(this.canvas, this.w, this.hgt)
    this.hooks.draw(ctx, this.w, this.hgt, this.x, this.y)
  }

  setContent(w: number, hgt: number): void {
    if (w === this.cw && hgt === this.ch) return
    this.cw = w; this.ch = hgt
    this.spacer.style.width = `${Math.min(w, MAX_SPACER)}px`
    this.spacer.style.height = `${Math.min(hgt, MAX_SPACER)}px`
    this.invalidate()
  }
  private get ratio(): number { return this.ch > MAX_SPACER ? (this.ch - this.hgt) / (MAX_SPACER - this.hgt) : 1 }
  get x(): number { return this.scroller.scrollLeft }
  get y(): number { return this.scroller.scrollTop * this.ratio }
  scrollTo(x: number, y: number): void {
    this.scroller.scrollLeft = x
    this.scroller.scrollTop = y / this.ratio
    this.invalidate()
  }
  scrollBy(dx: number, dy: number): void { this.scrollTo(this.x + dx, this.y + dy) }
  /** near the edge while dragging: scroll along */
  edgeScroll(p: PointerInfo): void {
    const m = 28
    const dx = p.vx < m ? p.vx - m : p.vx > this.w - m ? p.vx - this.w + m : 0
    const dy = p.vy < m ? p.vy - m : p.vy > this.hgt - m ? p.vy - this.hgt + m : 0
    if (dx || dy) this.scrollBy(dx * 0.4, dy * 0.4)
  }

  private info(ev: PointerEvent): PointerInfo {
    const b = this.canvas.getBoundingClientRect()
    const vx = ev.clientX - b.left, vy = ev.clientY - b.top
    return { vx, vy, x: vx + this.x, y: vy + this.y, ev }
  }
  private onDown(e: PointerEvent): void {
    this.glide = 0
    this.touched = performance.now()
    this.canvas.focus({ preventScroll: true })
    this.canvas.setPointerCapture(e.pointerId)
    this.fingers.set(e.pointerId, { x: e.clientX, y: e.clientY })
    if (this.fingers.size === 2) {
      if (this.mode === 'tool') this.hooks.up?.(this.info(e), true)
      this.mode = 'pinch'
      this.from = this.spread()
      return
    }
    if (this.fingers.size > 2) return
    this.speed = { x: 0, y: 0, t: performance.now() }
    this.from = { x: e.clientX, y: e.clientY, dist: 0 }
    if (e.button === 1) { e.preventDefault(); this.mode = 'pan'; return }
    if (this.hooks.down?.(this.info(e))) this.mode = 'tool'
    else this.mode = e.pointerType === 'mouse' ? 'none' : 'maybe'
  }
  private spread(): { x: number; y: number; dist: number } {
    const [a, b] = [...this.fingers.values()]
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, dist: Math.hypot(a.x - b.x, a.y - b.y) }
  }
  private onMove(e: PointerEvent): void {
    const f = this.fingers.get(e.pointerId)
    if (!f) { this.hooks.hover?.(this.info(e)); return }
    const dx = e.clientX - f.x, dy = e.clientY - f.y
    f.x = e.clientX; f.y = e.clientY
    if (this.mode === 'tool') { this.hooks.move?.(this.info(e)); return }
    if (this.mode === 'pinch' && this.fingers.size === 2) {
      const s = this.spread(), b = this.canvas.getBoundingClientRect()
      this.scrollBy(this.from.x - s.x, this.from.y - s.y)
      if (this.from.dist > 0) this.hooks.zoom?.(s.dist / this.from.dist, s.x - b.left, s.y - b.top)
      this.from = s
      this.touched = performance.now()
      return
    }
    if (this.mode === 'maybe' && Math.hypot(e.clientX - this.from.x, e.clientY - this.from.y) > 8) this.mode = 'pan'
    if (this.mode === 'pan') {
      this.scrollBy(-dx, -dy)
      const now = performance.now(), dt = Math.max(1, now - this.speed.t) / 1000
      this.speed = { x: 0.6 * this.speed.x - 0.4 * (dx / dt), y: 0.6 * this.speed.y - 0.4 * (dy / dt), t: now }
      this.touched = now
    }
  }
  private onUp(e: PointerEvent, cancelled: boolean): void {
    if (!this.fingers.delete(e.pointerId)) return
    if (this.mode === 'tool') this.hooks.up?.(this.info(e), cancelled)
    else if (this.mode === 'maybe' && !cancelled) this.hooks.tap?.(this.info(e))
    else if (this.mode === 'pan' && performance.now() - this.speed.t < 60 && !reducedMotion()) this.glide = 1
    if (this.fingers.size === 0) { this.mode = 'none'; if (e.pointerType !== 'mouse') this.hooks.hover?.(null) }
    else this.mode = 'done'
  }
}
