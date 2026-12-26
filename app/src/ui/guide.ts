/** The guided start: punch a hole, press the treadle, see your thread rise. */
import type { Deck, ViewName } from '../core/contract'
import { blankDeck } from '../core/deck'
import { HOLD } from '../core/runtime'
import { endsOfHook } from '../core/tie'
import type { Ctx, Signal, Spot } from './context'
import type { Editor } from './editor'
import { h } from './dom'
import type { Hud } from './hud'
import { isSmall, isTouch, press } from './layout'
import { iconButton } from './widgets'

export class Guide {
  readonly el = h('section.guide', { 'aria-label': 'Guided start', 'aria-live': 'polite', hidden: true })
  readonly ring = h('div.pulse', { hidden: true, 'aria-hidden': 'true' })
  onstep: () => void = () => {}
  private step = 0
  private round = 0
  private held = 0
  private spot: Spot | null = null
  private before: Deck | null = null
  private picks = 0
  constructor(private readonly ctx: Ctx, private readonly ed: Editor, private readonly hud: Hud, private readonly view: Signal<ViewName>, private readonly goOn: () => void) {}

  get active(): boolean { return this.step > 0 }
  start(): void {
    const d = this.ctx.store.deck
    if (this.active) return
    this.ctx.loom.pause()
    this.before = d
    this.ctx.store.load({ ...blankDeck(3, 8, 4), name: 'Practice cards', about: 'Eight empty cards to try things on.' }, 'the practice cards')
    this.ed.open.value = true; this.ed.tab.value = 'cards'
    this.view.value = 'cards'
    this.ed.cardsView.onedit = (s, hole) => { 
      if (this.step !== 1 || !hole) return
      if (s.card !== this.ctx.loom.cardIndex) { this.ctx.toast(`That was card ${s.card + 1}. Now one on the first card: it is the one at the needles.`); return }
      this.spot = s; this.go(2)
    }
    this.go(1)
  }
  private stop(back: boolean): void {
    this.step = 0
    clearTimeout(this.round)
    document.getElementById('app')!.classList.remove('guiding')
    this.el.hidden = this.ring.hidden = true
    this.ed.cardsView.onedit = null
    this.ctx.scene.highlightHook(null)
    if (back && this.before) { this.ctx.store.load(this.before, 'the practice cards'); this.ed.open.value = false; this.view.value = 'loom' }
    this.onstep()
  }
  private go(n: number): void {
    this.step = n
    document.getElementById('app')!.classList.add('guiding')
    const s = this.spot, d = this.ctx.store.deck
    const say = (title: string, text: string, ...acts: HTMLElement[]): void => {
      this.el.replaceChildren(h('p.step', null, `Step ${n} of 5`), h('h2', null, title), h('p', null, text), ...(acts.length ? [h('div.row', null, acts)] : []), iconButton('close', 'Leave the guide', () => this.stop(true)))
      this.el.hidden = false
    }
    if (n === 1) say('Punch a hole', `This is a card. Each ring is a place for a hole. ${press()} one on the first card.`)
    if (n === 2) {
      if (isSmall()) this.ed.open.value = false // make room to look
      this.view.value = 'hooks'; this.ctx.scene.highlightHook(s!.hook)
      this.picks = this.ctx.loom.pickCount
      say('The needles read your card', `You are inside the machine. Red: no hole there, so the card pushes the needle back, and the needle tilts its hook off the blade. One needle went into your hole and did not move. Now hold down the ${isTouch() ? 'treadle' : 'space bar, or the treadle'} below.`)
    }
    if (n === 3) {
      this.held = performance.now()
      say('Gold: your hook goes up', 'The blades rise. Your hook was left on its blade, so it is lifted. The hooks that were red had been pushed off theirs, so they stay down. Keep holding.')
    }
    if (n === 4) {
      this.view.value = 'shed'
      say('Your thread is up', `Hook ${s!.hook + 1} holds ${endsOfHook(d, s!.hook).length} threads, one in each repeat. Look: they stand above all the others, and the shuttle has passed under them. Now let go.`)
    }
    if (n === 5) {
      this.view.value = 'cloth'
      this.ctx.scene.highlightHook(null)
      // one line hides behind the resting reed: let the chain go round three times, so that the thread comes back
      this.round = window.setTimeout(() => { if (this.step === 5) this.ctx.loom.weave(d.cards.length * 3 - this.ctx.loom.pickCount) }, 1100)
      say('One hole, one thread on top', `Your line is blue, with your thread on top once in each repeat. The other cards have no holes, so their lines are all blue. After card ${d.cards.length} the chain begins again, and your thread comes back.`,
        h('button.btn.primary', { type: 'button', onclick: () => this.stop(true) }, h('span', null, `Back to ${this.before?.name ?? 'the pattern'}`)),
        h('button.btn', { type: 'button', onclick: () => { this.stop(false); this.goOn() } }, h('span', null, 'Go on punching')))
    }
    this.onstep()
  }
  frame(): void {
    if (!this.active) return
    const l = this.ctx.loom
    if (this.step >= 2 && this.step <= 4 && l.pickCount > this.picks) this.go(5)
    else if (this.step === 2 && l.phase >= 0.3 && l.footDownNow) this.go(3)
    else if (this.step === 3 && l.footDownNow && l.phase >= HOLD && performance.now() - this.held > 5500) this.go(4)
    let at: { x: number; y: number; r: number } | null = null
    if (this.step === 1) { const c = this.ed.cardsView; at = { ...c.place({ card: 0, hook: 11 }), r: Math.max(14, c.holeSize) } }
    if (this.step === 2) { const b = this.hud.treadle.getBoundingClientRect(); at = { x: b.left + b.width / 2, y: b.top + b.height / 2, r: b.width / 2 + 8 } }
    this.ring.hidden = !at
    if (at) this.ring.style.cssText = `left:${at.x - at.r}px;top:${at.y - at.r}px;width:${at.r * 2}px;height:${at.r * 2}px`
  }
}
