/** Sounds of the loom. Silent until the first gesture, and silent where a file is missing. */
import type { SoundCue } from '../core/contract'
import type { Loom } from '../core/runtime'
import { Signal, prefs } from './context'

export interface Shot { files: string[]; gain: number }
export interface Loop { file: string; gain: number; loopStart?: number; loopEnd?: number }
export interface Manifest { cues?: Partial<Record<SoundCue, Shot>>; ui?: Record<string, Shot>; ambience?: Loop; music?: Loop }
/** the music lies under the sounds of the loom, so that its quieter parts can be told apart */
export const MUSIC_TRIM = 0.75
const BASE = `${import.meta.env.BASE_URL}audio/`
/** in time lapse only these are kept: a steady clatter, not a wall of noise */
const FAST = ['beat', 'shuttle']

/** How to play a sound at this many lines a minute; null = leave it out. `last` = when the same sound was last played. */
export interface Plan { gain: number; rate: number; offset: number; delay: number }
/** seconds into griffe-down at which the hooks land on the board: the loudest moment of the file */
export const LANDING = 0.5
/** share of a pick from the cue (phase 0.60) to the hooks standing on the board (phase 0.90) */
const FALL = 0.3
export function plan(name: string, perMinute: number, now: number, last: number): Plan | null {
  const cue = !['punch', 'click', 'turn-over'].includes(name)
  if (!cue) return now - last < 0.03 ? null : { gain: 1, rate: 1, offset: 0, delay: 0 }
  const gap = perMinute > 300 ? 0.11 : perMinute > 120 ? 0.05 : name === 'cylinder-turn' ? 0.07 : 0
  if (now - last < gap || (perMinute > 300 && !FAST.includes(name))) return null
  const rate = perMinute > 120 ? Math.min(1.5, 1 + Math.log2(perMinute / 120) * 0.12) : 1
  // at every speed the hooks must be heard to land when they land: start later, or cut the beginning
  const early = name === 'griffe-down' ? (FALL * 60) / perMinute - LANDING / rate : 0
  return {
    // more lines a minute add up, so each sound is softer: the loom stays about as loud at every speed (test/loudness.ts)
    gain: perMinute > 300 ? 0.45 : Math.min(1, Math.sqrt(60 / perMinute)),
    rate,
    offset: Math.max(0, -early * rate),
    delay: Math.max(0, early),
  }
}

/** everything goes through one soft limiter */
export function mixer(ac: BaseAudioContext): GainNode {
  const out = ac.createGain(), limiter = ac.createDynamicsCompressor()
  limiter.threshold.value = -10; limiter.ratio.value = 6; limiter.attack.value = 0.002; limiter.release.value = 0.12
  out.connect(limiter).connect(ac.destination)
  return out
}
export function voice(ac: BaseAudioContext, out: AudioNode, buffer: AudioBuffer, gain: number, p: Plan, when = ac.currentTime): AudioBufferSourceNode {
  const node = ac.createBufferSource(), g = ac.createGain()
  node.buffer = buffer
  // a little different each time; not where a moment inside the sound has to be met
  node.playbackRate.value = p.rate * (p.offset || p.delay ? 1 : 0.97 + Math.random() * 0.06)
  g.gain.value = gain * p.gain * (0.88 + Math.random() * 0.12)
  node.connect(g).connect(out)
  node.start(when + p.delay, p.offset)
  return node
}

export class Sound {
  readonly on = new Signal<boolean>(prefs.get('sound', true))
  readonly music = new Signal<boolean>(prefs.get('music', false))
  /** false when there is nothing to play */
  readonly ready = new Signal<boolean>(false)
  hasMusic = false
  private ac: AudioContext | null = null
  private waiting: { node: AudioBufferSourceNode; at: number } | null = null
  private out!: GainNode
  private manifest: Promise<Manifest | null>
  private shots = new Map<string, { buffers: AudioBuffer[]; gain: number; last: number }>()
  private loops = new Map<string, { buffer: AudioBuffer; def: Loop; node?: AudioBufferSourceNode; gain?: GainNode }>()

  constructor(private readonly loom: Loom) {
    this.manifest = fetch(`${BASE}manifest.json`).then(r => (r.ok && r.headers.get('content-type')?.includes('json') ? r.json() : null)).catch(() => null)
    void this.manifest.then(m => { this.hasMusic = !!m?.music; this.ready.value = !!m })
    loom.on('cue', c => this.play(c))
    // stopped before the hooks have landed: then they must not be heard either
    loom.on('change', () => { if (!loom.running && this.waiting && this.ac && this.waiting.at > this.ac.currentTime) this.waiting.node.stop(); if (!loom.running) this.waiting = null })
    const start = (): void => { if (this.on.value || this.music.value) void this.start() }
    for (const e of ['pointerdown', 'keydown'] as const) addEventListener(e, start, { once: true, capture: true })
    this.on.on(v => { prefs.set('sound', v); if (v) void this.start(); this.mix() })
    this.music.on(v => { prefs.set('music', v); if (v) void this.start(); this.mix() })
    document.addEventListener('visibilitychange', () => { if (document.hidden) void this.ac?.suspend(); else void this.ac?.resume() })
  }

  private async start(): Promise<void> {
    if (this.ac) { void this.ac.resume(); return }
    const m = await this.manifest
    if (!m || this.ac) return
    const ac = this.ac = new AudioContext({ latencyHint: 'interactive' })
    this.out = mixer(ac)
    const get = async (f: string): Promise<AudioBuffer | null> => {
      try { const r = await fetch(BASE + f); return r.ok ? await ac.decodeAudioData(await r.arrayBuffer()) : null } catch { return null }
    }
    for (const [k, s] of Object.entries({ ...m.cues, ...m.ui })) {
      if (s) void Promise.all(s.files.map(get)).then(b => { this.shots.set(k, { buffers: b.filter(x => x !== null), gain: s.gain ?? 1, last: -1 }) })
    }
    for (const k of ['ambience', 'music'] as const) {
      const def = m[k]
      if (def) void get(def.file).then(buffer => { if (buffer) { this.loops.set(k, { buffer, def }); this.mix() } })
    }
  }

  private mix(): void {
    const ac = this.ac
    if (!ac) return
    for (const [k, l] of this.loops) {
      const want = k === 'music' ? this.music.value : this.on.value
      if (want && !l.node) {
        l.gain = ac.createGain(); l.gain.gain.value = 0; l.gain.connect(this.out)
        l.node = ac.createBufferSource(); l.node.buffer = l.buffer; l.node.loop = true
        if (l.def.loopEnd) { l.node.loopStart = l.def.loopStart ?? 0; l.node.loopEnd = l.def.loopEnd }
        l.node.connect(l.gain); l.node.start(0, l.def.loopStart ?? 0)
        l.gain.gain.linearRampToValueAtTime(l.def.gain * (k === 'music' ? MUSIC_TRIM : 1), ac.currentTime + 1.5)
      } else if (!want && l.node) {
        l.gain!.gain.setTargetAtTime(0, ac.currentTime, 0.15); l.node.stop(ac.currentTime + 0.8); l.node = undefined
      }
    }
  }

  play(name: string): void {
    const ac = this.ac, s = this.shots.get(name)
    if (!ac || !s?.buffers.length || !this.on.value || ac.state !== 'running') return
    const l = this.loom, now = ac.currentTime
    const p = plan(name, l.pace, now, s.last)
    if (!p) return
    s.last = now
    const node = voice(ac, this.out, s.buffers[Math.floor(Math.random() * s.buffers.length)], s.gain, p)
    if (p.delay) this.waiting = { node, at: now + p.delay }
  }
}
