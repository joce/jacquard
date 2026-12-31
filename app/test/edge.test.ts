/** The selvage holds every turn of the weft, for any deck, and the weft is one thread that never jumps. */
/// <reference types="node" />
import { readdirSync, readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import type { Deck } from '../src/core/contract'
import { deckFromJson } from '../src/core/deck'
import { edgeRow, edgeThreads, edgeUp, pickDir, SPARE_COLUMN, spareUp } from '../src/core/edge'
import { reed as reedLaw } from '../src/core/cycle'
import { Loom } from '../src/core/runtime'
import { DeckStore } from '../src/core/store'
import { BLADE, bowOut, reedBehind, reedLayout, sleyAngle, TURN, warpRadius, WEFT_POINTS, weftPath, xInReed, type V3 } from '../src/scene/beat'
import { CLOTH_Y } from '../src/scene/dims'
import { randomDeck, rnd } from './helpers'

const DIR = new URL('../../shared/decks/', import.meta.url)
const READY: [string, Deck][] = readdirSync(DIR).filter((f) => f.endsWith('.deck.json')).map((f) => { const r = deckFromJson(readFileSync(new URL(f, DIR), 'utf8')) as unknown as Deck & { deck?: Deck }; return [f, r.deck ?? r] })
const r = rnd(5)
const MADE: [string, Deck][] = [1, 2, 3, 4, 5, 7, 8, 9, 15, 31, 48, 101].flatMap((cards) => [1, 2, 7, 50].map((columns, i): [string, Deck] => {
  const tie = i % 2 ? 'point' as const : 'straight' as const
  return [`${cards} cards of ${columns} columns, ${tie}`, randomDeck(columns, cards, 1 + Math.floor(r() * 1e6), { tie, repeats: columns === 50 ? 1 : 2 })]
}))

/** weaves some lines and looks at what lay on the loom in each: the edge threads as the spare hooks lift them, the side where the shuttle left */
function weave(loom: Loom, lines: number, seen: (k: number, dir: number, up: (edge: number) => boolean) => void): void {
  loom.run()
  let last = -1
  for (let guard = 0; guard < lines * 200 && last < lines; guard++) {
    loom.tick(0.02)
    if (loom.phase > 0.4 && loom.phase < 0.7 && loom.pickCount !== last && !loom.dry) { last = loom.pickCount; const k = last, end = loom.hookOfEnd(loom.ends - 1), ends = loom.ends; seen(k, loom.shuttleDir, (i) => spareUp(edgeRow(i, ends, end), k)) }
  }
  loom.pause()
}

describe('selvage', () => {
  it('has two thick threads or a narrow band of fine ones at each side, inside the reed', () => {
    for (let ends = 8; ends <= 2401; ends++) {
      const pitch = Math.min(720 / ends, 6), e = edgeThreads(pitch), what = `${ends} ends`
      expect(e % 2, what).toBe(0); if (pitch >= 2.5) expect(e, what).toBe(2); if (pitch <= 1) { expect(e, what).toBeGreaterThanOrEqual(8); expect(e, what).toBeLessThanOrEqual(12) }
      const p = pitch / 1000, l = reedLayout(ends, p), hw = (ends / 2 + e) * p, lastBlade = -l.first
      expect(hw, what).toBeLessThan(BLADE.reach)
      let before = -Infinity
      for (const i of [...Array.from({ length: e + 1 }, (_, j) => -e + j), ...Array.from({ length: e + 1 }, (_, j) => ends - 1 + j)]) {
        const x = xInReed((i - (ends - 1) / 2) * p, l), near = Array.from({ length: l.count }, (_, n) => Math.abs(l.first + n * l.spacing - x)).reduce((a, b) => Math.min(a, b))
        expect(near - BLADE.halfThick - warpRadius(p), `${what}, thread ${i}`).toBeGreaterThan(0); expect(Math.abs(x), what).toBeLessThan(lastBlade + l.spacing)
        if (before > -Infinity && i !== ends - 1) expect(x - before, `${what}, thread ${i}`).toBeGreaterThan(2 * warpRadius(p)); before = x
      }
    }
  }, 60_000)
  it('hangs from spare hooks, beyond every hook that a card can reach, each row lifted as its threads need', () => {
    expect(SPARE_COLUMN * 8).toBeGreaterThanOrEqual(400)
    for (const [name, d] of [...READY, ...MADE]) {
      const loom = new Loom(new DeckStore(d)), n = loom.ends, e = edgeThreads(loom.threadPitch), last = loom.hookOfEnd(n - 1)
      for (let j = 0; j < e; j++) for (const i of [-1 - j, n + j]) for (let k = -5; k < 6; k++) expect(spareUp(edgeRow(i, n, last), k), `${name}, thread ${i}, line ${k}`).toBe(edgeUp(i, k))
    }
  })
  it('holds every turn, for every ready-made deck and for any deck made by the visitor', () => {
    let turns = 0, loose = 0
    for (const [name, d] of [...READY, ...MADE]) {
      const loom = new Loom(new DeckStore(d)), n = loom.ends, e = edgeThreads(loom.threadPitch), lines = Math.min(260, 2 * d.cards.length + 5)
      loom.setSpeed(240)
      let old: { k: number; dir: number; up: boolean[]; bare: boolean[] } | null = null
      weave(loom, lines, (k, dir, up) => {
        const at = (side: number): boolean[] => Array.from({ length: e }, (_, j) => up(side > 0 ? n + j : -1 - j))
        const bare = [loom.raised(loom.hookOfEnd(0)), loom.raised(loom.hookOfEnd(n - 1))]
        const now = { k, dir, up: [...at(-1), ...at(1)], bare }
        // neighbours never go the same way, on either side
        for (const s of [now.up.slice(0, e), now.up.slice(e)]) for (let j = 1; j < e; j++) expect(s[j], `${name}, line ${k}`).toBe(!s[j - 1])
        if (old) {
          expect(k, name).toBe(old.k + 1); expect(dir, name).toBe(-old.dir); expect(old.dir, name).toBe(pickDir(old.k))
          // the weft turned where the last line ended: the outermost thread there must have changed
          now.up.forEach((v, j) => expect(v, `${name}, line ${k}, edge thread ${j}`).toBe(!old!.up[j]))
          turns++; if (bare[old.dir > 0 ? 1 : 0] === old.bare[old.dir > 0 ? 1 : 0]) loose++
        }
        old = now
      })
      expect(old!.k, name).toBeGreaterThanOrEqual(lines)
    }
    console.log(`${turns} turns, all held; by the pattern alone ${loose} would have been loose`)
    expect(loose).toBeGreaterThan(0)
  }, 60_000)
  it('goes on without a break when the cards change under the running loom', () => {
    const store = new DeckStore(randomDeck(4, 7, 3)), loom = new Loom(store), q = rnd(9)
    loom.setSpeed(600); let old = -1, up0 = false
    for (let i = 0; i < 40; i++) {
      weave(loom, loom.pickCount + 3, (k, _d, up) => { if (old >= 0) { expect(k).toBeGreaterThan(old); expect(up(-2)).toBe((k - old) % 2 ? !up0 : up0) } old = k; up0 = up(-2) })
      const n = 1 + Math.floor(q() * 12), cards = randomDeck(4, n, i + 20).cards
      store.commit({ ...store.deck, cards }, 'cards')
      if (i % 5 === 0) { loom.goToCard(Math.floor(q() * n)); for (let j = 0; j < 400 && loom.pickCount === old; j++) loom.tick(0.02) }
    }
    expect(old).toBeGreaterThan(80)
  })
})

const WARPS = [8, 23, 40, 112, 119, 120, 160, 200, 239, 300, 480, 800, 1200, 1201, 2401]
const size = (ends: number): { pitch: number; hw: number } => { const mm = Math.min(720 / ends, 6); return { pitch: mm / 1000, hw: ((ends / 2 + edgeThreads(mm)) * mm) / 1000 } }
const dist = (p: V3, a: V3, b: V3): number => { const d = a.map((v, i) => b[i] - v), l = d[0] ** 2 + d[1] ** 2 + d[2] ** 2, t = l ? Math.min(1, Math.max(0, d.reduce((s, v, i) => s + v * (p[i] - a[i]), 0) / l)) : 0; return Math.hypot(...p.map((v, i) => v - a[i] - d[i] * t)) }
const toWay = (p: V3, w: V3[]): number => { let m = 1; for (let i = 1; i < w.length; i++) m = Math.min(m, dist(p, w[i - 1], w[i])); return m }
/** largest distance from a point of one line to the other line, both ways */
const apart = (a: V3[], b: V3[]): number => Math.max(...a.map((p) => toWay(p, b)), ...b.map((p) => toWay(p, a)))
/** what cloth.ts draws of a line and of the turn before it, `up` = take-up of the pick in progress */
const line = (hw: number, pitch: number, z: number): V3[] => [[-hw, CLOTH_Y, z], [hw, CLOTH_Y, z]]
const turn = (side: number, hw: number, pitch: number, z: number): V3[] => Array.from({ length: 25 }, (_, i) => { const a = (i / 24) * Math.PI; return [side * (hw + Math.sin(a) * TURN.out * pitch), CLOTH_Y, z + (Math.cos(a) * pitch) / 2] })

describe('weft: one thread', () => {
  it('begins where the last line ends and leaves it in its own direction', () => {
    for (const ends of WARPS) for (const dir of [1, -1]) for (let p = 0; p < 0.75; p += 0.01) {
      const { pitch, hw } = size(ends), w = weftPath(p, dir, hw, pitch), what = `${ends} ends, phase ${p.toFixed(2)}`
      expect(w.length).toBe(WEFT_POINTS); expect(w[0][0], what).toBeCloseTo(-dir * hw, 9)
      const u = [0, 1, 2].map((i) => w[1][i] - w[0][i]); expect((-dir * u[0]) / Math.hypot(...u), what).toBeGreaterThan(0.75)
      // through the open shed it goes round the outermost thread, not through it: it comes back behind the edge of the cloth
      if (p > 0.38 && p < 0.7 && -dir * w[WEFT_POINTS - 1][0] < hw - 0.03) { const out = Math.max(...w.slice(0, 20).map((q) => -dir * q[0])) - hw; expect(out, what).toBeGreaterThan(0.6 * bowOut(pitch)); expect(out, what).toBeLessThan(1.3 * bowOut(pitch)) }
    }
  })
  it('is at the beat exactly the turn and the line of the cloth, and at the change of pick the same thread', () => {
    const worst = { beat: 0, tail: 0, change: 0 }
    for (const ends of WARPS) for (const dir of [1, -1]) {
      const { pitch, hw } = size(ends), e = 1e-7
      const before = weftPath(0.75 - e, dir, hw, pitch), after = weftPath(0.75 + e, dir, hw, pitch), home = pitch / 2
      const cloth = [...turn(-dir, hw, pitch, pitch), ...line(hw, pitch, home).sort((a, b) => dir * (a[0] - b[0])), ...after]
      worst.beat = Math.max(worst.beat, apart(before, cloth) / pitch)
      worst.tail = Math.max(worst.tail, ...after.map((q) => toWay(q, before)))
      worst.change = Math.max(worst.change, apart(weftPath(1 - e, dir, hw, pitch), weftPath(0, -dir, hw, pitch)))
    }
    console.log('beat, in pitches; tail and change of pick, in metres', worst)
    expect(worst.beat).toBeLessThan(0.12); /* of a hair: 0.04 mm on the finest silk */ expect(worst.tail).toBeLessThan(5e-5); expect(worst.change).toBeLessThan(1e-5)
  })
  it('never jumps in between: however short the step in time, no point moves faster than a thrown shuttle can pull it', () => {
    let fast = 0, where = ''
    // every point against the few pieces of the other line around it is an upper bound, and quick
    const move = (a: V3[], b: V3[]): number => { let m = 0; for (let i = 0; i < a.length; i++) { let d = 1; for (let j = 1; j < b.length; j++) d = Math.min(d, dist(a[i], b[j - 1], b[j])); m = Math.max(m, d) } return m }
    for (const ends of [8, 112, 300, 1200]) for (const dir of ends === 8 ? [1, -1] : [1]) {
      const { pitch, hw } = size(ends)
      for (const N of [1000, 4000]) { let old: V3[] | null = null; for (let i = 0; i < N; i++) {
        const p = i / N, w = weftPath(p, dir, hw, pitch)
        if (old && !(p >= 0.75 && (i - 1) / N < 0.75)) { const v = Math.max(move(old, w), move(w, old)) * N; if (v > fast) { fast = v; where = `${ends} ends, dir ${dir}, phase ${p}, ${N} steps` } }
        old = w
      } }
    }
    console.log(`fastest point ${fast.toFixed(1)} m per pick at ${where}; the shuttle itself ${((1.05 * 1.5) / 0.17).toFixed(1)}`)
    expect(fast).toBeLessThan(20) // on the narrowest warp the bend at the far edge slides along it twice as fast as the shuttle flies
  }, 120_000)
  it('stays in front of the reed, bow and all', () => {
    for (const ends of WARPS) for (let i = 0; i < 400; i++) {
      const p = i / 400, { pitch, hw } = size(ends), a = sleyAngle(reedBehind(reedLaw(p)))
      for (const q of weftPath(p, 1, hw, pitch)) if (Math.abs(q[0]) < BLADE.reach + 0.02) { const y = q[1] - 1.95, z = q[2] + 0.04; expect(-y * Math.sin(a) + z * Math.cos(a) - BLADE.halfDepth, `${ends} ends, phase ${p}`).toBeGreaterThan(-1e-4) }
    }
  })
})
