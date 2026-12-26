/** Everything that floats over the loom outside the drafting table: name plate, views, bench with the controls, caption. */
import type { ViewName } from '../core/contract'
import { HOLD, MAX_SPEED, MIN_SPEED } from '../core/runtime'
import { endTable } from '../core/tie'
import type { Sound } from './audio'
import { Signal, prefs, type Ctx } from './context'
import { fmt, h, plural, reducedMotion, setText } from './dom'
import { icon } from './icons'
import { STAGES, VIEWS, WINDING, phaseToStage, stageOf, stageToPhase } from './words'
import { iconButton } from './widgets'

const toSpeed = (t: number): number => MIN_SPEED * (MAX_SPEED / MIN_SPEED) ** t
const fromSpeed = (s: number): number => Math.log(s / MIN_SPEED) / Math.log(MAX_SPEED / MIN_SPEED)
const speedWords = (s: number): string => (s < 14 ? 'slow motion' : s <= 80 ? 'by hand' : s < 240 ? 'fast' : 'time lapse')

export function lengthWords(mm: number): string { return mm < 10 ? `${mm.toFixed(1)} mm` : mm < 1000 ? `${(mm / 10).toFixed(1)} cm` : `${(mm / 1000).toFixed(2)} m` }

export class Hud {
  readonly plate: HTMLElement
  readonly corner: HTMLElement
  readonly views: HTMLElement
  readonly bench: HTMLElement
  readonly caption: HTMLElement
  /** what the colours in the hooks view mean */
  readonly legend = h('p.legend', { hidden: true }, h('span', null, h('i.gold'), h('b', null, 'Gold: '), 'a hole. The hook stays on its blade and goes up.'), h('span', null, h('i.red'), h('b', null, 'Red: '), 'no hole. The card pushes the hook off its blade.'))
  readonly showCaption = new Signal<boolean>(prefs.get('caption', true))
  readonly showLabels = new Signal<boolean>(prefs.get('labels', false))
  readonly under = new Signal<boolean>(false)
  readonly view = new Signal<ViewName>('loom')
  readonly treadle: HTMLButtonElement
  readonly runBtn: HTMLButtonElement
  private readonly scrub: HTMLInputElement
  private readonly stages: HTMLElement[]
  private readonly capText = h('p')
  private readonly capName = h('b')
  private readonly speed: HTMLInputElement
  private readonly speedOut = h('output')
  private readonly cardOut = h('b'); private readonly pickOut = h('b'); private readonly lenOut = h('b')
  private readonly pickLabel = h('span')
  private readonly steady = h('span.steady')
  private readonly name = h('h1')
  private readonly facts = h('p')
  private beats: number[] = []
  private streak = 0
  private table: Uint16Array = new Uint16Array(); private tableFor: unknown = null
  private counts = { key: '', up: 0, down: 0 }
  private lastPhase = -1; private lastCaption = ''; private lastRun = ''
  private kick = 0

  constructor(private readonly ctx: Ctx, sound: Sound, o: { onPatterns(): void; onEditor(): void; onCloth(): void; onHelp(): void; onHide(): void; editorOpen: Signal<boolean> }) {
    const { loom } = ctx

    // name plate
    const openTable = h('button.btn.primary', { type: 'button', onclick: o.onEditor }, icon('cards'), h('span', null, 'Punch', h('span.long', null, ' cards')))
    this.plate = h('section.plate', { 'aria-label': 'Pattern on the loom' }, this.name, this.facts,
      h('div.row', null, openTable, h('button.btn', { type: 'button', 'aria-label': 'Patterns', onclick: o.onPatterns }, icon('open'), h('span', null, 'Patterns'))))
    o.editorOpen.on(v => openTable.setAttribute('aria-expanded', String(v)))

    // corner buttons
    const toggle = (name: string, off: string, label: string, sig: Signal<boolean>, key?: string): HTMLButtonElement => {
      const b = iconButton(name, label, () => { sig.value = !sig.value }, { key })
      const set = (): void => { b.setAttribute('aria-pressed', String(sig.value)); b.replaceChildren(icon(sig.value ? name : off)) }
      sig.on(set); set()
      return b
    }
    const snd = toggle('sound', 'mute', 'Sound', sound.on, 'M'), mus = toggle('music', 'music', 'Music', sound.music)
    snd.hidden = mus.hidden = true
    const audible = (): void => { snd.hidden = !sound.ready.value; mus.hidden = !sound.hasMusic }
    sound.ready.on(audible); audible()
    this.corner = h('nav.corner', { 'aria-label': 'Options' }, snd, mus,
      toggle('labels', 'labels', 'Names of the parts', this.showLabels, 'L'),
      iconButton('hide', 'Only the loom', o.onHide, { key: 'H' }),
      iconButton('help', 'Help and keys', o.onHelp, { key: '?' }))
    this.showLabels.on(v => prefs.set('labels', v))
    this.showCaption.on(v => { prefs.set('caption', v); this.caption.hidden = !v })

    // views
    const vb = VIEWS.map((v, i) => h('button', { type: 'button', title: `${v.about} (${i + 1})`, onclick: () => { this.view.value = v.id } }, icon(v.id), h('span', null, v.name)))
    this.views = h('nav.views', { 'aria-label': 'Where to look from' }, vb)
    const markView = (): void => VIEWS.forEach((v, i) => {
      const on = v.id === this.view.value
      vb[i].setAttribute('aria-pressed', String(on))
      if (on) this.views.scrollTo({ left: vb[i].offsetLeft - 60, behavior: reducedMotion() ? 'auto' : 'smooth' })
    })
    this.view.on(v => { ctx.scene.setView(v); markView() }); markView()

    // bench
    this.treadle = h('button.treadle', { type: 'button', 'aria-label': 'Treadle. Hold to open the threads, let go to beat.' },
      h('span.tread', null, icon('foot')), h('span.tl', null, h('b', null, 'Treadle'), h('small', null, 'hold space')), this.steady)
    this.holdable(this.treadle)
    this.runBtn = h('button.run', { type: 'button', onclick: () => loom.toggle() })
    const onePick = h('button.side', { type: 'button', title: 'Weave one line (N)', onclick: () => loom.onePick() }, icon('one'), h('span', null, 'One line'))
    const finish = h('button.side', { type: 'button', title: 'Weave quickly to the last card (End)', onclick: () => loom.finishSet() }, icon('finish'), h('span', null, 'To the end'))

    this.scrub = h('input', { type: 'range', min: '0', max: '999', value: '0', 'aria-label': 'Slowly through one line. Drag to move the loom by hand.' })
    this.scrub.addEventListener('input', () => { loom.scrub(stageToPhase(+this.scrub.value / 1000)); this.lastPhase = -1 })
    // a click shows the stage at its most telling moment
    const best = [0.001, 0.2, 0.465, 0.73, 0.999]
    this.stages = STAGES.map((s, i) => h('button', { type: 'button', title: `Go to: ${s.name}`, onclick: () => loom.scrub(best[i]) }, s.name))
    this.speed = h('input', { type: 'range', min: '0', max: '1000', value: String(fromSpeed(loom.speed) * 1000), 'aria-label': 'Speed' })
    this.speed.addEventListener('input', () => loom.setSpeed(Math.round(toSpeed(+this.speed.value / 1000))))
    const ticks = h('div.ticks', { 'aria-hidden': 'true' }, [[5, 'slow'], [36, 'hand'], [240, 'fast'], [2400, 'time lapse']].map(([s, t]) => h('span', { style: `left:${fromSpeed(+s) * 100}%` }, String(t))))

    const count = (label: string | HTMLElement, out: HTMLElement, title: string): HTMLElement => h('div.count', { title }, out, typeof label === 'string' ? h('span', null, label) : label)
    this.bench = h('section.bench', { 'aria-label': 'Work the loom' },
      h('div.b-main', null, this.treadle, this.runBtn, h('div.sides', null, onePick, finish)),
      h('div.b-phase', null, h('div.stages', null, this.stages), this.scrub),
      h('div.b-speed', null, h('div.sp', null, h('span.lab', null, 'Speed'), this.speedOut), this.speed, ticks),
      h('div.b-count', null, count('card', this.cardOut, 'The card whose line is being woven, and how many there are'), count(this.pickLabel, this.pickOut, 'One card weaves one line'), count('of cloth', this.lenOut, 'Length of the cloth so far'),
        h('button.side', { type: 'button', title: 'See the whole cloth and save it (C)', onclick: o.onCloth }, icon('cloth'), h('span', null, 'See cloth')),
        (() => {
          const b = h('button.side', { type: 'button', title: 'Turn the cloth over: the colours change places (T)', onclick: () => { this.under.value = !this.under.value } }, icon('turn'), h('span', null, 'Turn over'))
          this.under.on(v => b.setAttribute('aria-pressed', String(v)))
          b.setAttribute('aria-pressed', 'false')
          return b
        })()))
    this.under.on(v => { ctx.scene.setClothFace(v ? 'under' : 'upper'); ctx.toast(v ? 'You see the underside: colours swap, left and right change places.' : 'You see the upper side, as on the loom: a hole shows the warp colour.') })

    // caption
    this.caption = h('section.caption', { 'aria-label': 'What is happening now', hidden: !this.showCaption.value }, h('div', null, this.capName, this.capText),
      iconButton('close', 'Hide this explanation', () => { this.showCaption.value = false; ctx.toast('Explanation hidden.', { label: 'Show again', run: () => { this.showCaption.value = true } }) }))

    const explain = (): void => {
      this.legend.hidden = this.view.value !== 'hooks'
      const inside = this.showCaption.value
      this.legend.classList.toggle('alone', !inside)
      if (inside) this.caption.firstElementChild!.append(this.legend); else document.getElementById('app')!.append(this.legend)
    }
    this.view.on(explain); this.showCaption.on(explain); queueMicrotask(explain)
    loom.on('pick', () => this.beat())
    loom.on('change', () => this.changed())
    ctx.store.on(() => this.title())
    this.title(); this.changed()
  }

  /** press and hold, with any pointer; keyboard goes through the space bar */
  private holdable(b: HTMLButtonElement): void {
    b.addEventListener('pointerdown', e => { if (e.button) return; e.preventDefault(); b.setPointerCapture(e.pointerId); this.press() })
    for (const n of ['pointerup', 'pointercancel', 'lostpointercapture'] as const) b.addEventListener(n, () => this.release())
    b.addEventListener('contextmenu', e => e.preventDefault())
    b.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.repeat) { e.preventDefault(); this.press() } })
    b.addEventListener('keyup', e => { if (e.key === 'Enter') this.release() })
    b.addEventListener('blur', () => this.release())
  }
  press(): void {
    const l = this.ctx.loom
    if (l.footDownNow) return
    const now = performance.now()
    // a steady foot makes even cloth: count presses that keep time with the last few
    const last = this.beats.at(-1)
    if (last !== undefined && now - last < 6000) {
      const gaps = this.beats.slice(-5).map((t, i, a) => (i ? t - a[i - 1] : 0)).slice(1)
      const mean = gaps.reduce((a, b) => a + b, 0) / (gaps.length || 1), gap = now - last
      this.streak = !gaps.length || Math.abs(gap - mean) < mean * 0.22 ? this.streak + 1 : 0
    } else { this.streak = 0; this.beats = [] }
    this.beats.push(now); if (this.beats.length > 8) this.beats.shift()
    setText(this.steady, this.streak >= 3 ? `steady × ${this.streak}` : '')
    l.footDown()
  }
  release(): void { this.ctx.loom.footUp() }
  private beat(): void {
    const l = this.ctx.loom
    if (l.byFoot && !reducedMotion()) this.kick = 1
  }

  private title(): void {
    const d = this.ctx.store.deck
    // room for the largest number this set can show, so that nothing moves while it runs
    this.cardOut.style.minWidth = `${2 * fmt(d.cards.length).length + 2.5}ch`; this.pickOut.style.minWidth = '5.5ch'; this.lenOut.style.minWidth = '7ch'
    setText(this.name, d.name)
    document.title = `${d.name} · The Jacquard loom`
    setText(this.facts, d.about || `${plural(d.cards.length, 'card')}, each one line of the cloth.`)
  }
  private changed(): void {
    const l = this.ctx.loom
    const s = l.hurrying ? 'hurry' : l.running && !l.byFoot ? 'run' : 'rest'
    if (s !== this.lastRun) {
      this.lastRun = s
      this.runBtn.replaceChildren(icon(s === 'rest' ? 'run' : 'pause'), h('span', null, s === 'rest' ? 'Weave' : 'Stop'))
      this.runBtn.title = s === 'rest' ? 'Weave (R)' : 'Stop here (R)'
      this.runBtn.setAttribute('aria-pressed', String(s !== 'rest'))
    }
    if (document.activeElement !== this.speed || Math.abs(toSpeed(+this.speed.value / 1000) - l.speed) > 1) this.speed.value = String(fromSpeed(l.speed) * 1000)
    const t = l.hurrying ? 'on to the end' : `${fmt(l.speed)} a minute`, w = l.hurrying ? '' : `, ${speedWords(l.speed)}`
    if (this.speedOut.textContent !== t + w) { this.speedOut.replaceChildren(t, h('span.long', null, w)); this.speed.setAttribute('aria-valuetext', l.hurrying ? t : `${fmt(l.speed)} lines a minute${w}`) }
  }

  frame(dt: number): void {
    const l = this.ctx.loom, d = l.deck
    setText(this.cardOut, `${fmt(l.cardIndex + 1)} / ${fmt(d.cards.length)}`)
    setText(this.pickOut, fmt(l.pickCount)); setText(this.pickLabel, l.pickCount === 1 ? 'line woven' : 'lines woven')
    setText(this.lenOut, lengthWords(l.pickCount * l.threadPitch))
    this.treadle.classList.toggle('down', l.footDownNow)
    if (this.kick > 0) { this.kick = Math.max(0, this.kick - dt * 5); this.bench.style.setProperty('--kick', String(this.kick)) }
    const p = l.phase
    const blur = l.running && (l.hurrying || l.speed > 200)
    this.bench.classList.toggle('blur', blur)
    const i = stageOf(p)
    if (p !== this.lastPhase) {
      this.lastPhase = p
      if (!blur) { this.scrub.value = String(Math.round(phaseToStage(p) * 1000)); this.scrub.setAttribute('aria-valuetext', STAGES[i].name) }
      this.stages.forEach((s, k) => { const on = !blur && k === i; if (s.classList.contains('on') !== on) s.classList.toggle('on', on) })
    }
    if (this.showCaption.value) this.say(i, blur || (l.running && l.speed > 100 && !l.byFoot))
  }
  private say(i: number, fast: boolean): void {
    const l = this.ctx.loom, d = l.deck
    if (this.ctx.preview.value) return
    const wound = l.winding || (l.wound !== 0 && l.phase <= HOLD)
    const key = wound ? `wind${l.nextCardIndex}` : fast ? `fast${Math.round(l.speed / 20)}${l.hurrying}` : `${l.pickCount}/${l.cardIndex}/${i}/${l.nextCardIndex}/${l.byFoot && l.footDownNow && l.phase > HOLD - 0.03}/${l.dry}/${i < 2 ? l.deck.cards[l.cardIndex] === this.saidCard : 1}`
    if (key === this.lastCaption) return
    this.lastCaption = key
    this.saidCard = d.cards[l.cardIndex]
    if (wound) { setText(this.capName, WINDING.name); setText(this.capText, WINDING.say(l.nextCardIndex + 1)); return }
    if (fast) {
      setText(this.capName, 'Too fast to follow')
      setText(this.capText, `Every line goes through the same steps: choose, lift, shuttle, beat. Lower the speed to see them one by one.`)
      return
    }
    if (this.tableFor !== d) { this.table = endTable(d); this.tableFor = d }
    let up = 0
    for (const hook of this.table) if (l.raised(hook)) up++
    this.counts = { key, up, down: this.table.length - up }
    setText(this.capName, STAGES[i].name)
    setText(this.capText, STAGES[i].say({ card: l.cardIndex + 1, next: l.nextCardIndex + 1, up, down: this.counts.down, hold: l.byFoot && l.footDownNow && l.phase > HOLD - 0.03, dry: l.dry }))
  }
  private saidCard: unknown = null
}
