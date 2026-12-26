/** Name tags for the parts, placed where the scene says; and a word about the part under the pointer. */
import type { Ctx } from './context'
import type { Signal } from './context'
import { h, plural } from './dom'
import { hasHole } from '../core/deck'
import { endsOfHook } from '../core/tie'
import { PARTS } from './words'

export class Labels {
  readonly el = h('div.tags', { 'aria-hidden': 'true' })
  readonly tip = h('div.tip', { role: 'status', hidden: true })
  private tags = new Map<string, { el: HTMLElement; w: number }>()
  private mouse = { x: 0, y: 0 }
  constructor(private readonly ctx: Ctx, private readonly on: Signal<boolean>, canvas: HTMLCanvasElement) {
    canvas.addEventListener('pointermove', e => { this.mouse = { x: e.clientX, y: e.clientY }; this.place() })
    canvas.addEventListener('pointerleave', () => { this.tip.hidden = true })
    on.on(v => { this.el.hidden = !v }); this.el.hidden = !on.value
  }
  attach(): void {
    this.ctx.scene.onPick(hit => {
      const d = this.ctx.store.deck, card = hit && hit.card !== undefined ? d.cards[hit.card] : undefined
      if (hit && 'hook' in hit) {
        const used = hit.hook < d.columns * 8
        this.ctx.hover.value = used ? { hook: hit.hook, card: card ? hit.card! : -1 } : null
        if (!used) this.say(card ? `Card ${hit.card! + 1}` : `Hook ${hit.hook + 1}`, 'This place is not used by this pattern.')
        else if (card) {
          const hole = hasHole(card, hit.hook)
          this.say(`Card ${hit.card! + 1}: ${hole ? 'a hole' : 'no hole'}`, hole ? `It lifts hook ${hit.hook + 1}.` : `Hook ${hit.hook + 1} stays down.`)
        } else this.say(`Hook ${hit.hook + 1}`, `Works ${plural(endsOfHook(d, hit.hook).length, 'thread')}. It is ${this.ctx.loom.raised(hit.hook) ? 'chosen: up it goes.' : 'not chosen: it stays down.'}`)
        return
      }
      this.ctx.hover.value = null
      const p = hit && PARTS[hit.part]
      if (p) this.say(card ? `Card ${hit.card! + 1}` : p[0], p[1]); else this.tip.hidden = true
    })
  }
  private say(name: string, what: string): void { this.tip.replaceChildren(h('b', null, name), what); this.tip.hidden = false; this.place() }
  private place(): void {
    const { x, y } = this.mouse, table = document.querySelector('.editor[data-open]')?.getBoundingClientRect().left ?? 0
    const edge = table > 280 ? table : innerWidth
    this.tip.style.transform = `translate(${Math.min(edge - 270, Math.max(8, x + 16))}px, ${Math.max(8, y > innerHeight * 0.6 ? y - 84 : y + 18)}px)`
  }
  frame(): void {
    if (!this.on.value) return
    const seen = new Set<string>(), boxes: [number, number, number][] = []
    for (const l of this.ctx.scene.labels()) {
      const p = PARTS[l.id]
      if (!p || seen.has(l.id)) continue
      let t = this.tags.get(l.id)
      if (!t) { const el = h('span.tag', null, p[0]); this.el.append(el); t = { el, w: el.offsetWidth || 80 }; this.tags.set(l.id, t) }
      const free = l.visible && !boxes.some(([x, y, w]) => Math.abs(x - l.x) < (w + t.w) / 2 + 6 && Math.abs(y - l.y) < 26)
      seen.add(l.id)
      t.el.classList.toggle('show', free)
      if (free) { boxes.push([l.x, l.y, t.w]); t.el.style.transform = `translate(${Math.round(l.x)}px, ${Math.round(l.y)}px) translate(-50%, calc(-100% - 10px))` }
    }
    for (const [id, t] of this.tags) if (!seen.has(id)) t.el.classList.remove('show')
  }
}
