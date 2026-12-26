/** The drafting table: cards, point paper and loom set-up, with tools, card operations and warnings. */
import type { Deck } from '../core/contract'
import { MAX_COLUMNS, MAX_SHUTTLES } from '../core/deck'
import { isSmall, isTouch, press } from './layout'
import { Checker, type Report } from '../core/floats'
import * as ops from '../core/ops'
import { tieDown } from '../core/picture'
import { endCount, endsOfHook, maxRepeats, repeatEnds } from '../core/tie'
import { CardsView } from './cardsView'
import { Signal, prefs, type Ctx, type Range } from './context'
import { DesignView, type Ink, type Tool } from './designView'
import { clear, debounce, fmt, h, plural, setText } from './dom'
import { icon } from './icons'
import { DYES, choices, colorField, iconButton, numberField } from './widgets'

export type Tab = 'both' | 'cards' | 'design' | 'setup'
const TOOLS: { value: Tool; icon: string; title: string }[] = [
  { value: 'pencil', icon: 'pencil', title: 'Pencil: click or drag to make holes, or to close them (B)' },
  { value: 'line', icon: 'line', title: 'Line (I)' },
  { value: 'rect', icon: 'rect', title: 'Box outline' }, { value: 'rectfill', icon: 'rectfill', title: 'Full box (U)' },
  { value: 'oval', icon: 'oval', title: 'Oval outline' }, { value: 'ovalfill', icon: 'ovalfill', title: 'Full oval (O)' },
  { value: 'fill', icon: 'fill', title: 'Fill an area (F)' },
  { value: 'select', icon: 'select', title: 'Select squares, then drag to move them (V)' },
  { value: 'hand', icon: 'hand', title: 'Move the paper (G)' },
]

export class Editor {
  readonly el: HTMLElement
  readonly cardsView: CardsView
  readonly design: DesignView
  readonly tab: Signal<Tab>
  readonly open = new Signal<boolean>(false)
  readonly width = new Signal<number>(prefs.get('panelWidth', 600))
  report: Report | null = null
  /** keep the card being woven in sight */
  follow = true
  private readonly checker = new Checker()
  private readonly warnings = h('div.warnings', { role: 'status' })
  private readonly readout = h('p.readout')
  private readonly body: HTMLElement
  private readonly toolbox: HTMLElement
  private readonly setup = h('div.setup')
  private readonly undoBtn: HTMLButtonElement
  private readonly redoBtn: HTMLButtonElement
  private readonly selBar = h('div.selbar')
  private refreshSetup: () => void = () => {}
  private readonly split = h('div.split', { role: 'separator', tabIndex: 0, 'aria-label': 'Border between cards and design', title: 'Drag to give the cards more or less room. Double click: as before.' })
  /** share of the room given to the cards, chosen by hand; null = what suits the cards */
  private share: Record<'side' | 'stack', number | null> = { side: prefs.get('shareSide', null), stack: prefs.get('shareStack', null) }
  private times = 2
  private moreWarnings = false
  readonly check: { (): void; now(): void }

  constructor(private readonly ctx: Ctx, o: { onPatterns(): void }) {
    this.tab = new Signal<Tab>(isSmall() ? 'cards' : prefs.get<Tab>('tab', 'both'))
    this.cardsView = new CardsView(ctx)
    this.design = new DesignView(ctx)
    const tabs = choices<Tab>('What to show', [
      { value: 'both', text: 'Both', title: 'Cards above, point paper below' },
      { value: 'cards', text: 'Cards', title: 'The cards, hole by hole' },
      { value: 'design', text: 'Design', title: 'The design on squared paper, one line for each card' },
      { value: 'setup', text: 'Set-up', title: 'Number of cards, width, repeats and colours' },
    ], this.tab.value, v => { this.tab.value = v }, 'tabs')
    this.undoBtn = iconButton('undo', 'Undo', () => this.undo(), { key: 'Ctrl+Z' })
    this.redoBtn = iconButton('redo', 'Redo', () => this.redo(), { key: 'Ctrl+Y' })

    const cardsPart = h('section.part.part-cards', { 'aria-label': 'Cards' }, this.cardsView.pane.el)
    this.cardsView.pane.el.append(h('div.zooms', null, this.zoomButtons(() => this.cardsView)))
    this.toolbox = this.toolbar()
    const designPart = h('section.part.part-design', { 'aria-label': 'Design on point paper' }, this.toolbox, this.design.pane.el)
    this.body = h('div.ed-body', null, cardsPart, this.split, designPart, this.setup)
    this.dragSplit()
    new ResizeObserver(() => this.arrange()).observe(this.body)
    // the two sheets show the same thing: what is touched on one comes into sight on the other
    this.cardsView.ontouch = s => this.design.revealSpot(s)
    this.design.ontouch = s => this.cardsView.reveal(s.card, s.hook >> 3)
    const grip = h('div.grip', { role: 'separator', 'aria-label': 'Width of the table', 'aria-orientation': 'vertical', tabIndex: 0, title: 'Drag to change the width' })
    this.el = h('aside.editor', { 'aria-label': 'Drafting table' }, grip,
      h('header.ed-head', null, tabs.el, h('span.spring'), this.undoBtn, this.redoBtn,
        iconButton('open', 'Patterns: start from another pattern, text, picture or file', o.onPatterns, { key: 'P' }),
        iconButton('close', 'Put the table away', () => { this.open.value = false }, { key: 'E' })),
      this.warnings, this.body, this.selBar, h('footer.ed-foot', null, this.readout))
    this.resizeBy(grip)

    this.tab.on(t => { tabs.set(t); prefs.set('tab', t); this.show() })
    this.open.on(() => this.show())
    this.buildSetup()
    this.check = debounce(250, () => { this.report = this.checker.check(ctx.store.deck); this.drawWarnings() })
    ctx.store.on(c => { if (c.kind === 'load' || c.prev.columns !== c.next.columns) this.arrange() })
    ctx.store.on(() => { this.check(); this.updateHistory(); this.refreshSetup(); const s = ctx.cards.value; if (s) { const n = ctx.store.deck.cards.length; ctx.cards.value = s.from >= n ? null : { from: s.from, to: Math.min(n, s.to) } } this.drawSelBar(); this.drawReadout() })
    ctx.cards.on(() => this.drawSelBar())
    ctx.hover.on(() => this.drawReadout())
    this.updateHistory(); this.drawSelBar(); this.drawReadout(); this.show(); this.check.now()
  }

  /** Side by side when the cards are narrow, else cards above and paper below. */
  private arrange(): void {
    const W = this.body.clientWidth, H = this.body.clientHeight
    if (this.tab.value !== 'both' || !W || !H) return
    const bar = this.toolbox.offsetHeight || 84, wish = this.cardsView.wish(H - bar)
    // side by side as long as the squares on the paper stay large enough too
    const side = wish !== null && (W - wish - 64) / (this.ctx.store.deck.columns * 8) >= 6.5
    this.body.classList.toggle('abreast', side)
    const auto = side ? Math.max(0.3, wish / W) : wish !== null ? 0.58 : 0.38
    const s = this.share[side ? 'side' : 'stack'] ?? auto
    this.body.style.setProperty('--share', `${(Math.min(0.78, Math.max(0.2, s)) * 100).toFixed(2)}%`)
    this.split.setAttribute('aria-orientation', side ? 'vertical' : 'horizontal'); this.split.setAttribute('aria-valuenow', String(Math.round(s * 100)))
  }
  private dragSplit(): void {
    const set = (v: number | null): void => { const side = this.body.classList.contains('abreast'); this.share[side ? 'side' : 'stack'] = v; prefs.set(side ? 'shareSide' : 'shareStack', v); this.arrange() }
    const now = (): number => +(this.split.getAttribute('aria-valuenow') ?? 40) / 100
    this.split.addEventListener('pointerdown', e => {
      e.preventDefault(); this.split.setPointerCapture(e.pointerId)
      const grab = this.split.getBoundingClientRect(), dx = e.clientX - grab.left, dy = e.clientY - grab.top // it stays under the hand where it was taken
      const move = (m: PointerEvent): void => { const b = this.body.getBoundingClientRect(); set(this.body.classList.contains('abreast') ? (m.clientX - dx - b.left) / b.width : (m.clientY - dy - b.top) / b.height) }
      const end = (): void => this.split.removeEventListener('pointermove', move)
      this.split.addEventListener('pointermove', move); this.split.addEventListener('pointerup', end, { once: true }); this.split.addEventListener('pointercancel', end, { once: true })
    })
    this.split.addEventListener('dblclick', () => set(null))
    this.split.addEventListener('keydown', e => { const d = e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -0.04 : e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 0.04 : 0; if (d) { e.preventDefault(); e.stopPropagation(); set(Math.min(0.78, Math.max(0.2, now() + d))) } })
  }
  private show(): void {
    this.body.dataset.tab = this.tab.value
    if (this.tab.value !== 'both') this.body.classList.remove('abreast')
    requestAnimationFrame(() => this.arrange())
    this.el.dataset.tab = this.tab.value
    this.el.toggleAttribute('data-open', this.open.value)
    this.el.inert = !this.open.value
    if (this.tab.value === 'setup') this.refreshSetup()
    this.cardsView.pane.invalidate(); this.design.pane.invalidate()
  }
  frame(dt: number): void {
    if (!this.open.value) return
    const l = this.ctx.loom
    // while the loom runs, keep its card in sight, unless the person has just scrolled
    if (l.running && this.follow && this.tab.value !== 'setup' && !this.ctx.preview.value) {
      const now = performance.now()
      if (!this.cardsView.pane.inside && now - this.cardsView.pane.touched > 5000) this.cardsView.reveal(l.cardIndex)
      if (!this.design.pane.inside && now - this.design.pane.touched > 5000) this.design.revealSpot({ hook: 0, card: l.cardIndex })
    }
    this.cardsView.frame(dt); this.design.frame(dt)
  }

  undo(): void { const l = this.ctx.store.undo(); if (l) this.ctx.say(`Undone: ${l}`) }
  redo(): void { const l = this.ctx.store.redo(); if (l) this.ctx.say(`Done again: ${l}`) }
  private updateHistory(): void {
    const s = this.ctx.store
    this.undoBtn.disabled = !s.canUndo; this.redoBtn.disabled = !s.canRedo
    this.undoBtn.title = s.canUndo ? `Undo ${s.undoLabel} (Ctrl+Z)` : 'Nothing to undo'
    this.redoBtn.title = s.canRedo ? `Do again: ${s.redoLabel} (Ctrl+Y)` : 'Nothing to do again'
  }

  private zoomButtons(v: () => { zoom(f: number): void; fit(): void }): HTMLElement[] {
    return [iconButton('zoomout', 'Smaller', () => v().zoom(1 / 1.4)), iconButton('zoomin', 'Larger', () => v().zoom(1.4)), iconButton('fit', 'Fit the width', () => v().fit())]
  }
  private toolbar(): HTMLElement {
    const d = this.design
    const tools = choices<Tool>('Tools', TOOLS, d.tool.value, v => { d.tool.value = v }, 'choices tools')
    d.tool.on(v => { tools.set(v); if (v !== 'select' && v !== 'hand' && d.sel.value) d.pane.invalidate() })
    const ink = choices<Ink>('What the tools do', [
      { value: 'auto', text: 'Swap', title: 'The first square decides: an empty square becomes a hole, a hole is closed' },
      { value: 'punch', text: 'Punch', title: 'Always make holes: the thread goes up' },
      { value: 'cover', text: 'Cover', title: 'Always close holes: the thread stays down' },
    ], d.ink.value, v => { d.ink.value = v })
    d.ink.on(ink.set)
    const brush = choices<number>('Pencil width', [1, 2, 4].map(n => ({ value: n, text: String(n), title: `Pencil ${plural(n, 'square')} wide` })), 1, v => { d.brush.value = v })
    d.brush.on(brush.set)
    const brushRow = h('div.brushes', null, h('span.lab', null, 'Line width'), brush.el)
    const wide = (): void => { brushRow.hidden = !['pencil', 'line', 'rect', 'oval'].includes(d.tool.value) }
    d.tool.on(wide); wide()
    d.pane.el.append(brushRow)
    const paper = iconButton('grid', 'Show as squared paper instead of cloth colours', () => { d.paper.value = !d.paper.value })
    d.paper.on(v => paper.setAttribute('aria-pressed', String(v)))
    paper.setAttribute('aria-pressed', 'false')
    const by = (name: string, title: string, label: string, f: (g: ops.Grid) => ops.Grid): HTMLElement => iconButton(name, title, () => d.apply(label, f))
    const copy = iconButton('copy', 'Copy the selected squares', () => d.copy(), { key: 'Ctrl+C' })
    const cut = iconButton('cut', 'Cut the selected squares', () => d.cut(), { key: 'Ctrl+X' })
    const paste = iconButton('paste', 'Paste', () => d.paste(), { key: 'Ctrl+V' })
    const what = h('span.what')
    const sync = (): void => {
      const s = d.sel.value
      copy.disabled = cut.disabled = !s; paste.disabled = !d.clip.value
      what.hidden = !s
      if (s) setText(what, `${s.x1 - s.x0} × ${s.y1 - s.y0} squares selected. Tools work inside.`)
    }
    d.sel.on(sync); d.clip.on(sync); sync()
    const small = isSmall() // on a phone the second row can be swiped sideways
    const here = ' (the selected squares, or the whole design)'
    d.pane.el.append(what, h('div.zooms', null, paper, ...this.zoomButtons(() => d)))
    return h('div.toolbox', null,
      h('div.bar', null, tools.el, small ? null : h('span.spring'), small ? null : ink.el),
      h('div.bar.bar2', null, small ? ink.el : null,
        by('flipx', `Mirror left and right${here}`, 'mirroring', ops.mirrorX), by('flipy', `Mirror top and bottom${here}`, 'mirroring', ops.mirrorY),
        by('invert', `Swap holes and blanks${here}`, 'swapping holes and blanks', ops.invertGrid),
        by('left', `Shift left; what falls off comes back on the right${here}`, 'shifting', g => ops.shiftGrid(g, -1, 0)),
        by('right', `Shift right; what falls off comes back on the left${here}`, 'shifting', g => ops.shiftGrid(g, 1, 0)),
        by('up', `Shift up; what falls off comes back at the bottom${here}`, 'shifting', g => ops.shiftGrid(g, 0, 1)),
        by('down', `Shift down; what falls off comes back at the top${here}`, 'shifting', g => ops.shiftGrid(g, 0, -1)),
        h('span.sep'), copy, cut, paste, h('span.spring'),
        iconButton('knot', 'Tie down: hold long threads with small, scattered crossings', () => this.tieDown(), { text: 'Tie down' })))
  }

  /** Bind long threads in the selected squares, or everywhere. */
  tieDown(): void {
    const { store } = this.ctx, d = store.deck, whole = !this.design.sel.value
    const next = ops.editRegion(d, this.design.area(), g => tieDown(g, whole ? d.tie : 'straight'))
    if (next === d) { this.ctx.toast('There are no long threads to tie down.'); return }
    store.commit(next, 'tying down')
    this.check.now()
    this.ctx.toast('Tied down with a satin weave: small crossings hold every thread.', { label: 'Undo', run: () => this.undo() })
  }

  private drawWarnings(): void {
    const r = this.report, w = this.warnings
    clear(w)
    if (!r) return
    const d = this.ctx.store.deck, all = d.cards.length
    const lines: HTMLElement[] = []
    const line = (text: string, ...acts: (HTMLElement | null)[]): void => { lines.push(h('div.warn', null, icon('mark'), h('p', { title: text }, text), ...acts)) }
    const act = (label: string, run: () => void): HTMLElement => h('button.link', { type: 'button', onclick: run }, label)
    // always one line high, so that the paper never jumps under the pencil; the rest unfolds over it
    const show = (): void => {
      if (!lines.length) { w.append(h('div.warn.fine', null, icon('knot'), h('p', null, 'Every thread is held. This cloth would last.'))); return }
      if (lines.length > 1) {
        const more = h('button.link', { type: 'button', 'aria-expanded': String(this.moreWarnings), onclick: () => { this.moreWarnings = !this.moreWarnings; this.drawWarnings() } }, this.moreWarnings ? 'Less' : `${lines.length - 1} more`)
        lines[0].append(more)
      }
      w.append(lines[0])
      if (this.moreWarnings && lines.length > 1) w.append(h('div.more', null, lines.slice(1)))
    }
    if (r.blankCards === all) { line('No card has a hole yet, so no thread will rise. Punch some holes.'); show(); return }
    const n = r.warpFloats + r.weftFloats
    if (n && r.worst) {
      const q = r.worst
      const len = q.length === Infinity ? 'never crossed' : `up to ${fmt(q.length)} crossings long`
      line(`${plural(n, 'loose thread')}, ${len}. ${n === 1 ? 'It' : 'They'} would snag.`,
        act('Show', () => this.showWorst()), act('Tie down', () => { this.design.sel.value = null; this.tieDown() }))
    }
    if (r.blankCards) line(`${plural(r.blankCards, 'card')} without holes: nothing rises, so ${r.blankCards === 1 ? 'that line lies' : 'those lines lie'} loose on top.`, act('Show', () => this.goTo(r.firstBlank)))
    if (r.idleHooks) line(`${plural(r.idleHooks, 'hook')} never ${r.idleHooks === 1 ? 'rises' : 'rise'}: ${r.idleHooks === 1 ? 'its threads stay' : 'their threads stay'} under the cloth.`,
      act('Show', () => { this.tab.value = this.tab.value === 'cards' ? 'cards' : this.tab.value === 'setup' ? 'design' : this.tab.value; this.design.show({ x0: r.firstIdle, x1: r.firstIdle + 1, y0: 0, y1: Math.min(all, 40) }); this.ctx.scene.highlightHook(r.firstIdle) }))
    show()
  }
  private showWorst(): void {
    const q = this.report?.worst, d = this.ctx.store.deck
    if (!q) return
    if (this.tab.value === 'cards' || this.tab.value === 'setup') this.tab.value = 'design'
    const n = d.cards.length, H = d.columns * 8
    const r = q.kind === 'warp' ? { x0: q.hook, x1: q.hook + 1, y0: q.card, y1: Math.min(n, q.card + Math.min(q.length, n)) }
      : { x0: q.hook, x1: Math.min(H, q.hook + q.length), y0: q.card, y1: q.card + 1 }
    requestAnimationFrame(() => requestAnimationFrame(() => this.design.show(r)))
  }
  goTo(card: number): void {
    if (this.tab.value === 'setup') this.tab.value = 'both'
    this.ctx.cards.value = { from: card, to: card + 1 }
    requestAnimationFrame(() => { this.cardsView.reveal(card, undefined, true); this.design.revealSpot({ hook: 0, card }, true) })
  }

  private drawReadout(): void {
    const s = this.ctx.hover.value, d = this.ctx.store.deck
    if (!s) {
      setText(this.readout, `${plural(d.cards.length, 'card')}, ${plural(d.columns * 8, 'hook')}, ${fmt(endCount(d))} threads across. One line on the paper is one card, eight squares are one column.${d.columns < 42 ? ` The cards are shown torn off: only ${plural(d.columns, 'column')} of 50 ${d.columns === 1 ? 'is' : 'are'} used.` : ` ${press()}${isTouch() ? '' : ' or drag'} on a card: a hole lifts its thread.`}`)
      return
    }
    const ends = endsOfHook(d, s.hook).map(e => e + 1)
    const list = ends.length > 4 ? `${ends.slice(0, 3).join(', ')} and ${ends.length - 3} more` : ends.length > 1 ? `${ends.slice(0, -1).join(', ')} and ${ends.at(-1)}` : String(ends[0])
    const where = `column ${(s.hook >> 3) + 1}, row ${(s.hook & 7) + 1} works hook ${s.hook + 1}, which holds ${ends.length === 1 ? 'thread' : 'threads'} ${list}.`
    const card = d.cards[s.card]
    setText(this.readout, !card ? `Hook ${s.hook + 1}: ${where}` : `Card ${s.card + 1}, ${where} ${card.holes[s.hook >> 3] & (0x80 >> (s.hook & 7)) ? 'Hole: up.' : 'No hole: down.'}`)
  }

  // ---- card operations
  private range(): Range { return this.ctx.cards.value ?? { from: this.ctx.store.deck.cards.length - 1, to: this.ctx.store.deck.cards.length } }
  addCard(): void {
    const { store, cards } = this.ctx, n = store.deck.cards.length
    store.commit(ops.insertBlank(store.deck, n), 'adding a card')
    cards.value = { from: n, to: n + 1 }
    requestAnimationFrame(() => this.goTo(n))
  }
  private drawSelBar(): void {
    const { store, cards, loom } = this.ctx, d = store.deck, s = cards.value, bar = this.selBar
    clear(bar)
    if (!s) {
      bar.append(h('span.lab', null, 'Cards'), iconButton('add', 'Add a card at the end', () => this.addCard(), { text: 'Add' }),
        h('span.hint', null, isTouch() ? 'Tap a card’s number to select it.' : 'Click a card’s number to select it. Hold Shift for more. Drag to move.'))
      return
    }
    const n = s.to - s.from
    const change = (next: Deck, label: string, sel: Range | null): void => { store.commit(next, label); cards.value = sel }
    const times = h('input', { type: 'text', inputMode: 'numeric', value: String(this.times), 'aria-label': 'How many times', class: 'tiny' })
    times.addEventListener('change', () => { this.times = Math.min(999, Math.max(2, parseInt(times.value, 10) || 2)); times.value = String(this.times) })
    const doRepeat = (): void => {
      this.times = Math.min(999, Math.max(2, parseInt(times.value, 10) || 2))
      change(ops.repeatCards(store.deck, s.from, s.to, this.times), 'repeating cards', { from: s.from, to: s.from + n * this.times })
      this.ctx.toast(`${plural(n, 'card')} woven ${this.times} times: now ${plural(store.deck.cards.length, 'card')} in the set.`)
    }
    const parts: (HTMLElement | null)[] = [
      h('span.lab', null, n === 1 ? `Card ${fmt(s.from + 1)}` : `Cards ${fmt(s.from + 1)} to ${fmt(s.to)}`),
      iconButton('close', 'Clear the selection', () => { cards.value = null }),
      iconButton('insert', 'Put an empty card before', () => change(ops.insertBlank(store.deck, s.from), 'inserting a card', { from: s.from, to: s.from + 1 })),
      iconButton('duplicate', 'Duplicate', () => change(ops.repeatCards(store.deck, s.from, s.to, 2), 'duplicating cards', { from: s.to, to: s.to + n })),
      iconButton('reverse', 'Reverse the order', () => change(ops.reverseCards(store.deck, s.from, s.to), 'reversing cards', s)),
      iconButton('remove', 'Delete', () => { const at = Math.min(s.from, d.cards.length - n - 1); change(ops.deleteCards(store.deck, s.from, s.to), 'deleting cards', at >= 0 ? { from: at, to: at + 1 } : null) }, { key: 'Delete' }),
      h('span.group', null, iconButton('repeat', 'Repeat these cards this many times', doRepeat, { text: 'Repeat' }), times, h('span.lab', null, 'times')),
      d.shuttles.length > 1 ? h('span.group.shuts', { role: 'group', 'aria-label': 'Shuttle for these cards' }, d.shuttles.map((q, i) =>
        h('button.dye', { type: 'button', title: `Weave with ${q.name}`, 'aria-label': `Weave with ${q.name}`, 'aria-pressed': String(d.cards.slice(s.from, Math.min(s.to, s.from + 2000)).every(c => c.shuttle === i)), style: `--c:${q.color}`, onclick: () => change(ops.setShuttle(store.deck, s.from, s.to, i), 'changing the shuttle', s) }))) : iconButton('shuttle', 'Weave these cards in another colour: add a shuttle first', () => { this.tab.value = 'setup'; requestAnimationFrame(() => this.setup.querySelector('.shuttles')?.scrollIntoView({ block: 'center' })) }),
      iconButton('target', 'Weave this card next', () => {
        loom.goToCard(s.from)
        this.ctx.toast(loom.cardIndex === s.from && !loom.dry ? `Card ${s.from + 1} is at the needles now.` : loom.waitingCard === null ? `The weaver winds the chain to card ${s.from + 1}.` : `Card ${loom.nextCardIndex + 1} is already on its way in. Card ${s.from + 1} comes after it.`)
      })]
    bar.append(...parts.filter(x => x !== null))
  }
  deleteSelected(): boolean {
    const s = this.ctx.cards.value
    if (!s) return false
    const { store } = this.ctx
    store.commit(ops.deleteCards(store.deck, s.from, s.to), 'deleting cards')
    this.ctx.cards.value = null
    return true
  }

  // ---- set-up
  private buildSetup(): void {
    const { store } = this.ctx
    const edit = (f: (d: Deck) => Deck, label: string, key: string | null = null): void => store.commit(f(store.deck), label, key)
    const name = h('input', { type: 'text', maxLength: 80, id: 'su-name' })
    name.addEventListener('input', () => edit(d => ({ ...d, name: name.value }), 'renaming', 'name'))
    name.addEventListener('change', () => { if (!name.value.trim()) edit(d => ({ ...d, name: 'Untitled' }), 'renaming', 'name'); store.endMerge() })
    const count = numberField('Number of cards', { min: 1, max: 1_000_000, value: 1, onset: v => edit(d => ops.setCount(d, v), 'changing the number of cards') })
    const fitRepeats = (d: Deck): Deck => ({ ...d, repeats: Math.min(d.repeats, maxRepeats(d.columns, d.tie)) })
    const columns = numberField('Columns of holes in use', { min: 1, max: MAX_COLUMNS, value: 50, onset: v => edit(d => fitRepeats(ops.setColumns(d, v)), 'changing the width') })
    const repeats = numberField('Times across the cloth', { min: 1, max: 6, value: 3, onset: v => edit(d => ({ ...d, repeats: v }), 'changing the repeats') })
    const tie = choices<Deck['tie']>('How the pattern repeats', [
      { value: 'straight', text: 'Side by side', title: 'The figure stands side by side' }, { value: 'point', text: 'Mirrored', title: 'Every second figure is mirrored' },
    ], 'straight', v => edit(d => fitRepeats({ ...d, tie: v }), 'changing the harness'))
    const tieArt = h('div.tieart', { 'aria-hidden': 'true' })
    const width = h('p.note')
    const warp = colorField('Warp', store.deck.warp, c => edit(d => ({ ...d, warp: c }), 'changing the warp colour', 'warp'), () => store.endMerge())
    const list = h('div.shuttles')
    const every = numberField('Change shuttle every', { min: 1, max: 999, value: 8, onset: () => {} })
    const stripe = h('div.row', null, every.el, h('span.lab', null, 'cards'), h('button.btn', { type: 'button', onclick: () => {
      const n = +(every.el.querySelector('input') as HTMLInputElement).value || 8
      edit(d => ({ ...d, cards: d.cards.map((c, i) => { const q = Math.floor(i / n) % d.shuttles.length; return q === c.shuttle ? c : { holes: c.holes, shuttle: q } }) }), 'striping the colours')
    } }, h('span', null, 'Make stripes')))
    let drawn = ''
    const drawShuttles = (d: Deck): void => {
      const key = d.shuttles.map(s => s.name).join('|') + d.shuttles.length
      if (key === drawn && list.childElementCount) { d.shuttles.forEach((s, i) => (list.children[i] as any).setColor?.(s.color)); return }
      if (list.contains(document.activeElement) && document.activeElement instanceof HTMLInputElement && document.activeElement.type === 'text' && list.childElementCount === d.shuttles.length) return
      drawn = key
      clear(list)
      d.shuttles.forEach((s, i) => {
        const put = (p: Partial<{ name: string; color: string }>, key: string): void => edit(q => ({ ...q, shuttles: q.shuttles.map((x, k) => (k === i ? { ...x, ...p } : x)) }), 'changing a shuttle', key)
        const nm = h('input', { type: 'text', maxLength: 60, value: s.name, 'aria-label': `Name of shuttle ${i + 1}` })
        nm.addEventListener('input', () => put({ name: nm.value || `Shuttle ${i + 1}` }, `sn${i}`))
        nm.addEventListener('change', () => store.endMerge())
        const col = colorField(`Shuttle ${i + 1}`, s.color, c => { const dye = DYES.find(q => q[1] === c); put(dye ? { color: c, name: dye[0] } : { color: c }, `sc${i}`) }, () => store.endMerge())
        const row = h('div.shuttle', null, h('div.row', null, h('span.lab', null, `Shuttle ${i + 1}`), nm,
          d.shuttles.length > 1 ? iconButton('remove', `Remove shuttle ${i + 1}`, () => edit(q => ops.removeShuttle(q, i), 'removing a shuttle')) : null), col.el)
        ;(row as any).setColor = col.set
        list.append(row)
      })
    }
    const addShuttle = iconButton('add', 'Add a shuttle', () => edit(d => {
      const dye = DYES.find(q => q[1] !== d.warp && !d.shuttles.some(s => s.color === q[1])) ?? DYES[2]
      return { ...d, shuttles: [...d.shuttles, { name: dye[0], color: dye[1] }] }
    }, 'adding a shuttle'), { text: 'Add a shuttle' })
    this.setup.append(
      h('div.field', null, h('label', { htmlFor: 'su-name' }, 'Name of the pattern'), name),
      h('h3', null, 'Cards'), count.el,
      h('p.note', null, 'Any number works. The chain is endless: after the last card comes the first again.'),
      columns.el, h('p.note', null, 'A card has 50 columns of 8 places, so it can work 400 hooks. Use fewer columns for a small pattern.'),
      h('h3', null, 'Threads'), h('div.row', null, tie.el, tieArt), repeats.el, width,
      h('p.note.strong', null, 'Changing the columns, the repeats or the mirroring means tying up the loom again: the cloth is cut off and a new one begins. A running loom goes on.'),
      h('h3', null, 'Colours'), h('div.field', null, h('span.lab', null, 'Warp, the threads along the cloth'), warp.el), list,
      h('div.row', null, addShuttle), stripe)
    this.refreshSetup = () => {
      if (this.tab?.value !== 'setup' && this.setup.dataset.ready) return
      this.setup.dataset.ready = '1'
      const d = store.deck
      if (document.activeElement !== name) name.value = d.name
      count.set(d.cards.length); columns.set(d.columns); repeats.setMax(maxRepeats(d.columns, d.tie)); repeats.set(d.repeats); tie.set(d.tie)
      setText(width, `${plural(repeatEnds(d), 'thread')} in one figure, ${fmt(endCount(d))} across the cloth. At most ${maxRepeats(d.columns, d.tie)} repeats fit.`)
      clear(tieArt)
      for (let i = 0; i < Math.min(d.repeats * (d.tie === 'point' ? 2 : 1), 6); i++) tieArt.append(h('span', { class: d.tie === 'point' && i % 2 ? 'flip' : '' }))
      warp.set(d.warp); drawShuttles(d)
      addShuttle.disabled = d.shuttles.length >= MAX_SHUTTLES
      stripe.hidden = d.shuttles.length < 2
    }
    this.refreshSetup()
  }

  private resizeBy(grip: HTMLElement): void {
    const set = (w: number): void => { this.width.value = Math.round(Math.min(innerWidth - 260, Math.max(420, w))) }
    grip.addEventListener('pointerdown', e => {
      grip.setPointerCapture(e.pointerId)
      const move = (m: PointerEvent): void => set(innerWidth - 12 - m.clientX)
      grip.addEventListener('pointermove', move)
      grip.addEventListener('pointerup', () => { grip.removeEventListener('pointermove', move); prefs.set('panelWidth', this.width.value) }, { once: true })
    })
    grip.addEventListener('keydown', e => { if (e.key === 'ArrowLeft') set(this.width.value + 40); if (e.key === 'ArrowRight') set(this.width.value - 40) })
    const apply = (): void => document.documentElement.style.setProperty('--table', `${this.width.value}px`)
    this.width.on(apply); apply()
  }
}
