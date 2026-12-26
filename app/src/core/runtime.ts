/** The simulation of the loom: time, cards, cloth. Knows nothing of the screen. */
import type { Deck, LoomRuntime, SoundCue, WovenPick } from './contract'
import { sameHarness } from './deck'
import type { DeckChange, DeckStore } from './store'
import { endCount, hookOfEnd, threadPitch } from './tie'
import { TURNED_AT, cylinderTravel, griffe } from './cycle'

export const MIN_SPEED = 5
export const MAX_SPEED = 2400
/** the knives touch the chosen crooks here: the choice is made */
export const LATCH = 0.05
/** the shed is open and the shuttle has crossed: where the loom waits while the foot is held down */
export const HOLD = 0.59
/** The prism can be wound by hand only while it is out. Not with the shuttle in the air: before the throw, or after the catch. */
export const WIND_EARLY = 0.36
export const WIND_LATE = HOLD
export const windSeconds = (turns: number): number => Math.min(1, 0.2 + 0.05 * Math.abs(turns))
/** from here on nobody could follow it: the chain is simply at the chosen card */
const WIND_UNSEEN = 300
/** mm of cloth already on the loom when a pattern is put on: enough to reach the cloth beam and go round it */
export const EARLIER_CLOTH = 1150
/** finished picks kept in memory. They share the holes of their card, so this is about 6 MB. */
export const CLOTH_LIMIT = 120_000

function phaseWhen(test: (p: number) => boolean, a: number, b: number): number {
  for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (test(m)) b = m; else a = m }
  return b
}
/** When each sound is made, in phase order. */
export const CUES: readonly { cue: SoundCue; at: number }[] = [
  { cue: 'treadle', at: 0.004 },
  { cue: 'griffe-up', at: LATCH },
  { cue: 'cylinder-turn', at: phaseWhen(p => cylinderTravel(griffe(p)) >= TURNED_AT, 0.1, 0.34) },
  { cue: 'shuttle', at: 0.38 },
  { cue: 'griffe-down', at: 0.6 },
  { cue: 'beat', at: 0.75 },
  { cue: 'card-press', at: phaseWhen(p => cylinderTravel(griffe(p)) <= 0.5, 0.6, 0.9) },
]

class Ring {
  private buf: WovenPick[] = []
  private head = 0
  constructor(private readonly cap: number) {}
  get length(): number { return this.buf.length }
  at(i: number): WovenPick { return this.buf[(this.head + i) % this.buf.length] }
  push(p: WovenPick): void {
    if (this.buf.length < this.cap) this.buf.push(p)
    else { this.buf[this.head] = p; this.head = (this.head + 1) % this.cap }
  }
  clear(): void { this.buf = []; this.head = 0 }
}

type Mode = 'rest' | 'run' | 'foot'
type Plain = 'pick' | 'change' | 'deck' | 'cloth-cleared'

export class Loom implements LoomRuntime {
  private _phase = 0
  private _card = 0
  /** card the weaver asked for, not yet wound to */
  private chosen: number | null = null
  private _wound = 0
  private _chain = 0
  private _dry = false
  private wind: { from: number; to: number; t: number; secs: number } | null = null
  /** where the hand slider wants to be once the winding is done */
  private scrubTo: number | null = null
  /** no slow winding (reduced motion) */
  instantWind = false
  private _picks = 0
  private _speed = 36
  private mode: Mode = 'rest'
  /** picks still to do before stopping by itself; Infinity while simply running */
  private left = Infinity
  /** picks per minute while weaving to the end */
  private turbo = 0
  private footIsDown = false
  private queued = 0
  private latched: Uint8Array | null = null
  private latchedShuttle = 0
  private latchedColor = ''
  private change = { from: 0, to: 0 }
  private readonly ring: Ring
  private readonly plain: Record<Plain, Set<() => void>> = { pick: new Set(), change: new Set(), deck: new Set(), 'cloth-cleared': new Set() }
  private readonly cueFns = new Set<(c: SoundCue) => void>()

  /** `earlier`: a pattern comes with the cloth that its chain would have woven before card 1, so it can be seen at once */
  constructor(readonly store: DeckStore, private readonly clothLimit = CLOTH_LIMIT, private readonly earlier = false) {
    this.ring = new Ring(clothLimit)
    if (earlier) this.layEarlierCloth()
    store.on(c => this.deckChanged(c))
  }

  // ---- reading
  get deck(): Deck { return this.store.deck }
  get cardIndex(): number { return this._card }
  /** the card that faces the needles once the prism has turned, as the chain stands now */
  private get facing(): number { const n = this.deck.cards.length; return (((this._card + 1 + (this.wind ? this.wind.to : this._wound)) % n) + n) % n }
  get nextCardIndex(): number { return this.chosen !== null && this._phase <= WIND_LATE ? this.chosen : this.facing }
  get wound(): number { return this._wound }
  get chain(): number { return this._chain }
  get dry(): boolean { return this._dry }
  get winding(): boolean { return this.wind !== null }
  /** a chosen card that has to wait for the next tread */
  get waitingCard(): number | null { return this.chosen !== null && this._phase > WIND_LATE ? this.chosen : null }
  /** lines a minute at this moment, whoever sets the pace */
  get pace(): number { return this.mode === 'foot' ? (this.queued ? 90 : 48) : this.turbo || (this._dry ? Math.max(90, this._speed) : this._speed) }
  get pickCount(): number { return this._picks }
  get phase(): number { return this._phase }
  get running(): boolean { return this.mode !== 'rest' }
  get speed(): number { return this._speed }
  get cloth(): { length: number; at(i: number): WovenPick } { return this.ring }
  get clothStart(): number { return this._picks - this.ring.length }
  get shuttleDir(): 1 | -1 { return this._picks % 2 ? -1 : 1 }
  get ends(): number { return endCount(this.deck) }
  get threadPitch(): number { return threadPitch(this.deck) }
  get deckChange(): { from: number; to: number } { return this.change }
  get weftColor(): string { return this.latched ? this.latchedColor : this.colorOf(this.deck.cards[this._card].shuttle) }
  /** weaving a known number of picks as fast as it takes */
  get hurrying(): boolean { return this.turbo > 0 }
  get picksLeft(): number { return this.left }
  get footDownNow(): boolean { return this.footIsDown }
  get byFoot(): boolean { return this.mode === 'foot' }

  hole(cardIndex: number, hook: number): boolean {
    const c = this.deck.cards[cardIndex]
    return c !== undefined && ((c.holes[hook >> 3] ?? 0) & (0x80 >> (hook & 7))) !== 0
  }
  hookOfEnd(end: number): number { return hookOfEnd(this.deck, end) }
  raised(hook: number): boolean {
    const h = this.latched ?? this.deck.cards[this._card].holes
    return ((h[hook >> 3] ?? 0) & (0x80 >> (hook & 7))) !== 0
  }

  on(event: 'cue', fn: (cue: SoundCue) => void): () => void
  on(event: Plain, fn: () => void): () => void
  on(event: Plain | 'cue', fn: any): () => void {
    const set: Set<any> = event === 'cue' ? this.cueFns : this.plain[event]
    set.add(fn)
    return () => set.delete(fn)
  }
  private emit(e: Plain): void { for (const fn of [...this.plain[e]]) fn() }

  // ---- controls
  run(): void { this.mode = 'run'; this.left = Infinity; this.turbo = 0; this.emit('change') }
  /** Stops where it is, so the mechanism can be studied. */
  pause(): void { this.mode = 'rest'; this.turbo = 0; this.left = Infinity; this.queued = 0; this.footIsDown = false; this.emit('change') }
  toggle(): void { if (this.running) this.pause(); else this.run() }
  /** Finish the pick in progress, or do one whole pick from rest; then stop. */
  onePick(): void { this.mode = 'run'; this.left = 1; this.turbo = 0; this.emit('change') }
  /** Weave n picks, quickly: within about `seconds`, but never slower than now. */
  weave(n: number, seconds = 4): void {
    if (n <= 0) return
    this.mode = 'run'
    this.left = n
    this.turbo = Math.max(this._speed, Math.min(240, n * 30), (n / seconds) * 60)
    this.emit('change')
  }
  /** Weave on until the last card of the set has been used. */
  finishSet(): void { this.weave(this.deck.cards.length - this._card) }
  setSpeed(ppm: number): void { this._speed = Math.min(MAX_SPEED, Math.max(MIN_SPEED, ppm)); this.emit('change') }
  /** Move by hand inside the current pick. Silent, and never completes the pick. */
  scrub(p: number): void {
    this.mode = 'rest'; this.turbo = 0; this.left = Infinity
    p = Math.min(0.999, Math.max(0, p))
    if (this.wind) this.scrubTo = p
    else if (this.mustWind() && this._phase <= WIND_LATE && p >= WIND_EARLY) {
      this._phase = this._phase <= WIND_EARLY ? WIND_EARLY : WIND_LATE
      this.scrubTo = p
      this.startWinding()
    } else this._phase = p
    if (this._phase < LATCH) this.latched = null
    else if (!this.latched) this.latch()
    this.emit('change')
  }
  footDown(): void {
    if (this.footIsDown) return
    this.footIsDown = true
    // pressing again before the reed has come home: remember it, so a quick rhythm is never lost
    if (this.mode === 'foot' || this._dry) this.queued = 1
    this.mode = 'foot'; this.turbo = 0; this.left = Infinity
    this.emit('change')
  }
  footUp(): void {
    if (!this.footIsDown) return
    this.footIsDown = false
    this.emit('change')
  }
  /** What is on the loom before the first pick: for a ready-made pattern the lines that come just before card 1 in the endless chain. They are not counted as picks: their numbers are negative. */
  private layEarlierCloth(): void {
    const { cards, columns } = this.deck, n = Math.min(this.clothLimit, Math.ceil(EARLIER_CLOTH / this.threadPitch))
    // the visitor's own set follows on plain weave, over one and under one: its pattern is theirs to see appear
    const plain = this.deck.preset === undefined ? [new Uint8Array(columns).fill(0xaa), new Uint8Array(columns).fill(0x55)] : null
    for (let k = -n; k < 0; k++) {
      const cardIndex = ((k % cards.length) + cards.length) % cards.length, c = cards[cardIndex]
      this.ring.push({ holes: plain ? plain[k & 1] : c.holes, shuttle: c.shuttle, color: this.colorOf(c.shuttle), cardIndex })
    }
  }
  /** Cut everything off: a bare warp. */
  clearCloth(): void {
    this.ring.clear(); this._picks = 0; this.restart()
    this.emit('cloth-cleared'); this.emit('change')
  }
  /** Put back cloth from an earlier visit. Newest last; `mine` of them were woven by the visitor. */
  restoreCloth(picks: readonly WovenPick[], mine: number, card: number): void {
    this.ring.clear()
    for (const p of picks) this.ring.push(p)
    this._picks = mine
    this._card = Math.min(this.deck.cards.length - 1, Math.max(0, card))
    this._chain = this._card
    this.restart()
    this.emit('cloth-cleared'); this.emit('change')
  }
  /**
   * Turn the prism by hand to another card. It must be out for that, so the winding happens in the middle of a tread;
   * at rest the weaver treads once without throwing the shuttle. A card already pressed on the needles is never swapped.
   */
  goToCard(i: number): void {
    const n = this.deck.cards.length
    i = ((Math.trunc(i) % n) + n) % n
    this.chosen = i
    if (this.mode === 'rest' && this._phase < LATCH) this.treadDry()
    else if (this._phase <= WIND_LATE && !this.wind) this.mustWind()
    this.emit('change')
  }
  private treadDry(): void {
    if (this.chosen === null) return
    if (this.chosen === this._card) { this.chosen = null; return }
    this._dry = true; this.mode = 'run'; this.left = 0; this.turbo = 0
  }
  /** is a chosen card waiting that does not face the needles yet? */
  private mustWind(): boolean {
    if (this.chosen !== null && this.chosen === this.facing) this.chosen = null
    return this.chosen !== null
  }
  private startWinding(): void {
    const n = this.deck.cards.length
    let d = (((this.chosen! - this.facing) % n) + n) % n
    if (d > n / 2) d -= n
    this.chosen = null
    const from = this._wound, to = Math.round(from) + d
    if (this.instantWind || this.turbo || this._speed > WIND_UNSEEN && this.mode === 'run') { this._wound = to; this.endWinding(); return }
    this.wind = { from, to, t: 0, secs: windSeconds(d) }
  }
  private endWinding(): void {
    if (this.wind) this._wound = this.wind.to
    this.wind = null
    if (this.scrubTo !== null) { this._phase = this.scrubTo; this.scrubTo = null; if (this._phase < LATCH) this.latched = null }
  }
  private restart(): void { this._phase = 0; this.latched = null; this.wind = null; this.scrubTo = null; this.chosen = null; this._wound = 0; this._dry = false; this.queued = 0 }

  // ---- time
  /** Advance time. 'pick' fires once per call when any pick was finished; cues fire for every pick, in order. */
  tick(dt: number): void {
    if (!(dt > 0)) return
    if (this.wind) {
      if (!this.running && this.scrubTo === null) return // paused
      const w = this.wind, before = Math.floor(Math.abs(this._wound - w.from) + 1e-9)
      w.t = Math.min(1, w.t + dt / w.secs)
      this._wound = w.from + (w.to - w.from) * w.t * w.t * (3 - 2 * w.t)
      if (Math.floor(Math.abs(this._wound - w.from) + 1e-9) > before) for (const fn of this.cueFns) fn('cylinder-turn')
      if (w.t >= 1) { this.endWinding(); this.emit('change') }
      return
    }
    if (!this.running) return
    const before = this._picks
    let budget = (dt * this.pace) / 60
    while (budget > 1e-12 && this.running) {
      const stop = this.nextStop()
      const room = stop - this._phase
      if (budget < room - 1e-12) { this.advance(this._phase + budget); break }
      budget -= Math.max(0, room)
      this.advance(stop)
      if (stop === 1) { this.finishTread(); continue }
      if (this.mustWind()) { this.startWinding(); this.emit('change'); if (this.wind) break; continue }
      break // the foot is held down
    }
    if (this._picks !== before) this.emit('pick')
    if (!this.running) this.emit('change')
  }

  /** the phase to run to without a halt: a place to wind, the held foot, or the end of the tread */
  private nextStop(): number {
    if (this._phase <= WIND_LATE && this.mustWind()) return this._phase <= WIND_EARLY ? WIND_EARLY : WIND_LATE
    if (this.mode === 'foot' && this.footIsDown && !this.queued && !this._dry && this._phase <= HOLD) return HOLD
    return 1
  }

  private advance(to: number): void {
    const from = this._phase
    for (const c of CUES) {
      if (c.at > from && c.at <= to && !(this._dry && (c.cue === 'shuttle' || c.cue === 'beat'))) for (const fn of this.cueFns) fn(c.cue)
    }
    this._phase = to
    if (to >= LATCH && !this.latched) this.latch()
  }

  private latch(): void {
    const c = this.deck.cards[this._card]
    this.latched = c.holes
    this.latchedShuttle = c.shuttle
    this.latchedColor = this.colorOf(c.shuttle)
  }

  /** The prism presses the next card. A tread with the shuttle has added a line of cloth. */
  private finishTread(): void {
    const wasDry = this._dry
    if (!wasDry) {
      this.ring.push({ holes: this.latched!, shuttle: this.latchedShuttle, color: this.latchedColor, cardIndex: this._card })
      this._picks++
    }
    this._card = this.facing
    this._chain += 1 + this._wound
    this._wound = 0
    this._phase = 0
    this.latched = null
    this._dry = false
    if (this.mode === 'foot') {
      if (this.queued) this.queued = 0
      else if (!this.footIsDown) this.mode = 'rest'
    } else if (wasDry ? this.left <= 0 : --this.left <= 0) { this.mode = 'rest'; this.turbo = 0; this.left = Infinity }
    if (this.mode === 'rest') this.treadDry() // a card chosen too late for this tread
  }

  private colorOf(shuttle: number): string { return (this.deck.shuttles[shuttle] ?? this.deck.shuttles[0]).color }

  // ---- the deck changed under a running loom
  private deckChanged(c: DeckChange): void {
    this.change = { from: c.from, to: c.to }
    const n = c.next.cards.length
    const cut = c.kind === 'load' || !sameHarness(c.prev, c.next)
    if (c.kind === 'load') { this._card = 0; this.restart() } else if (c.prev.cards !== c.next.cards) {
      if (c.prev.cards.length !== n && this.wind) this.endWinding()
      const was = this.facing, sum = this._wound
      this._card = this.follow(c, this._card, this.latched !== null) % n
      if (this._wound !== 0 && !this.wind) {
        // the cards wound to stay where they are; only the counting changes
        let d = (((this.follow(c, was, false) - this._card - 1) % n) + n) % n
        if (d > n / 2) d -= n
        this._wound = d
        this._chain += sum - d
      }
      if (this.chosen !== null) this.chosen = this.follow(c, this.chosen, false) % n
    }
    if (cut) {
      this.restart()
      // tying up the loom anew does not stop a weaver who is at work; a new pattern waits to be started
      if (c.kind !== 'edit' || this.mode !== 'run' || this.left !== Infinity) { this.mode = 'rest'; this.turbo = 0; this.left = Infinity; this.footIsDown = false }
      this.ring.clear(); this._picks = 0
      if (this.earlier) this.layEarlierCloth()
      this.emit('cloth-cleared')
    }
    this.emit('deck')
    this.emit('change')
  }

  /** Where card i went. `used`: its pick is already under way, so if it was removed, step back and let its successor come next. */
  private follow(c: DeckChange, i: number, used: boolean): number {
    if (i < c.from) return i
    if (i >= c.oldTo) return i + (c.to - c.oldTo)
    const card = c.prev.cards[i]
    let best = -1
    for (let k = c.from; k < c.to; k++) if (c.next.cards[k] === card && (best < 0 || Math.abs(k - i) < Math.abs(best - i))) best = k
    if (best >= 0) return best
    if (c.to - c.from === c.oldTo - c.from) return i // edited in place
    const at = Math.min(i, c.to)
    return used ? (at - 1 + c.next.cards.length) % c.next.cards.length : at
  }
}
