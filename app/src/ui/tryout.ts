/** "Punch my own cards": a tiny empty set on a loom that is already running, so that each hole shows in the cloth at once. */
import type { Card, ViewName } from '../core/contract'
import { blankDeck } from '../core/deck'
import { LATCH } from '../core/runtime'
import type { Ctx, Signal } from './context'
import { h } from './dom'
import type { Editor } from './editor'
import { isSmall, press } from './layout'
import { iconButton } from './widgets'

/** lines a minute: slow enough to follow, and fast enough that a new hole is in the cloth within about 2 s, winding included */
export const TRYOUT_SPEED = 80

const holes = (c: Card): number => c.holes.reduce((n, b) => n + b.toString(2).replaceAll('0', '').length, 0)
const moreHoles = (a: Card, b: Card): boolean => holes(b) > holes(a)

export class Tryout {
  readonly el = h('section.guide', { 'aria-label': 'Your own cards', 'aria-live': 'polite', hidden: true })
  onnote: () => void = () => {}
  private on = false
  private loading = false
  private lastEdit = -Infinity
  private seen = false
  private timer = 0

  constructor(private readonly ctx: Ctx, private readonly ed: Editor, private readonly view: Signal<ViewName>) {
    ctx.store.on(c => {
      if (!this.on || this.loading) return
      if (c.kind === 'load') { this.stop(); return }
      if (c.kind !== 'edit' || c.to <= c.from || c.next.cards.length !== c.prev.cards.length) return
      this.bringForward(c.from)
      if (!this.seen && c.prev.columns === c.next.columns && moreHoles(c.prev.cards[c.from], c.next.cards[c.from])) { this.seen = true; this.secondNote() }
    })
  }
  get active(): boolean { return this.on }

  /** keep: go on with the cards that are there */
  start(keep = false): void {
    const { store, loom } = this.ctx
    this.loading = true
    if (!keep) store.load({ ...blankDeck(2, 16, 7), name: 'My own cards', about: 'Sixteen cards, each with room for sixteen holes. The figure comes seven times across the cloth.' }, 'starting my own cards')
    this.loading = false
    this.on = true
    this.ed.follow = false // the few cards stay where they are, ready for the hand
    this.seen = keep
    this.lastEdit = -Infinity
    this.ed.open.value = true
    this.ed.tab.value = isSmall() || innerHeight < 700 ? 'cards' : 'both'
    this.view.value = 'cloth'
    loom.setSpeed(TRYOUT_SPEED)
    loom.run()
    if (!keep) this.note('Punch a hole', press() + ' any ring on a card. The weaver winds the chain to that card, so your hole is in the cloth a moment later.')
    this.onnote()
  }
  private stop(): void { this.on = false; this.ed.follow = true; this.hide() }
  private hide(): void { clearTimeout(this.timer); if (!this.el.hidden) { this.el.hidden = true; document.getElementById('app')!.classList.remove('noted'); this.onnote() } }
  private note(title: string, text: string): void {
    this.el.replaceChildren(h('h2', null, title), h('p', null, text), iconButton('close', 'Hide this note', () => this.hide()))
    this.el.hidden = false
    document.getElementById('app')!.classList.add('noted')
    this.onnote()
  }
  private secondNote(): void {
    const { store } = this.ctx
    this.note('Watch the cloth', `Your hole lifts one thread in each of the ${store.deck.repeats} repeats. It comes back every ${store.deck.cards.length} lines, because the chain is endless.`)
    this.timer = window.setTimeout(() => this.hide(), isSmall() ? 6000 : 12_000)
  }
  /** Turn the chain to the card just punched, unless it is about to come anyway or the hand is still drawing. */
  private bringForward(card: number): void {
    const { loom } = this.ctx, now = performance.now(), drawing = now - this.lastEdit < 1200
    this.lastEdit = now
    if (drawing || !loom.running || loom.hurrying || loom.byFoot) return
    const read = loom.phase < LATCH && loom.cardIndex === card // at the needles at this moment: the new hole counts
    if (!read && loom.nextCardIndex !== card) loom.goToCard(card)
  }
}
