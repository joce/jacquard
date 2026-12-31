/** The cloth as real threads: over and under as the cards say, one weft without a jump, nothing passing through anything. The shader draws by the same formulas; test/e2e.ts looks at its picture. */
import { describe, expect, it } from 'vitest'
import { edgeThreads, edgeUp } from '../src/core/edge'
import { griffe } from '../src/core/cycle'
import { Loom } from '../src/core/runtime'
import { DeckStore } from '../src/core/store'
import { lowerWarp, upperWarp, warpRadius } from '../src/scene/beat'
import { CLOTH_Y, layout } from '../src/scene/dims'
import { alongTurn, clearOf, clothWay, ease, onWay, shedHeight, turnAtEdge, turnLength, TWIST, warpHeight, wave, weftHeight, weftOut, weftThread, YARN, type WeftIn } from '../src/scene/yarn'
import { randomDeck, rnd } from './helpers'

const S = (b: boolean): number => (b ? 1 : -1)
const WARPS = [16, 23, 112, 120, 239, 480, 1200]
const loomOf = (ends: number): { pitch: number; edge: number; hw: number } => { const mm = Math.min(720 / ends, 6), edge = edgeThreads(mm); return { pitch: mm / 1000, edge, hw: ((ends / 2 + edge) * mm) / 1000 } }
/** any weave, and the selvage */
const weave = (ends: number, k: number, seed: number) => { const r = rnd(seed * 7919 + ((k % 1000) + 1000) * 31), row = Array.from({ length: ends }, () => r() < 0.5); return (i: number): boolean => (i < 0 || i >= ends ? edgeUp(i, k) : row[i]) }
type P = [number, number, number, number, number, number]
const run = (o: Partial<WeftIn> & { ends: number; phase: number; dir: number }, k = 40): { pts: P[]; cross: Float32Array } => {
  const { pitch, edge } = loomOf(o.ends), beaten = o.phase >= 0.75, now = weave(o.ends, k, 1), old = weave(o.ends, k - 1, 1)
  const out = weftThread({ pitch, edge, dry: false, up: o.phase >= 0.38 ? now : null, before: beaten ? now : old, from: -edge, to: o.ends + edge - 1, per: 6, ...o }, weftOut())
  return { pts: Array.from({ length: out.count }, (_, i) => Array.from(out.points.subarray(i * 8, i * 8 + 6)) as P), cross: out.cross }
}
const seg = (p: number[], a: number[], b: number[]): number => { let l = 0, d = 0; for (let i = 0; i < 3; i++) { l += (b[i] - a[i]) ** 2; d += (p[i] - a[i]) * (b[i] - a[i]) } const t = l ? Math.min(1, Math.max(0, d / l)) : 0; return Math.hypot(p[0] - a[0] - (b[0] - a[0]) * t, p[1] - a[1] - (b[1] - a[1]) * t, p[2] - a[2] - (b[2] - a[2]) * t) }
const off = (a: number[][], b: number[][]): number => Math.max(...a.map((p) => { let m = 9; for (let i = 1; i < b.length; i++) if (Math.min(b[i][0], b[i - 1][0]) - 0.03 < p[0] && Math.max(b[i][0], b[i - 1][0]) + 0.03 > p[0]) m = Math.min(m, seg(p, b[i - 1], b[i])); return m }))

describe('threads of the cloth', () => {
  it('go over and under each other as the sheet has it, at every crossing of random decks, and never through each other', () => {
    let n = 0
    for (let s = 0; s < 12; s++) {
      const d = randomDeck(1 + (s % 5), 3 + s, s + 1, { tie: s % 2 ? 'point' : 'straight' }), loom = new Loom(new DeckStore(d))
      const up = (i: number, k: number): boolean => { const c = d.cards[k % d.cards.length], h = loom.hookOfEnd(i); return (c.holes[h >> 3] & (128 >> (h & 7))) !== 0 }
      for (let k = 0; k < 2 * d.cards.length; k++) for (let i = 0; i + 1 < loom.ends; i++) {
        // in the middle of the crossing the two just touch
        const w = warpHeight(1, S(up(i, k)), S(up(i, k + 1)), -1, 0), f = weftHeight(-1, S(up(i, k)), S(up(i + 1, k)), 1, 0); n++
        if (w > f !== up(i, k)) throw new Error(`thread ${i}, line ${k}`)
        expect(Math.abs(w - f)).toBeGreaterThan(2 * YARN.h - 1e-9)
        // and each runs on from one crossing to the next without a step
        expect(warpHeight(1, S(up(i, k)), S(up(i, k + 1)), 1, 1)).toBeCloseTo(warpHeight(1, S(up(i, k + 1)), 1, 1, 0), 12)
      }
    }
    console.log(`${n} crossings`)
  })
  it('bend without a step in direction or curvature, on floats too', () => {
    const h = 1e-4, d2 = (f: (t: number) => number, t: number): number => (f(t + h) - 2 * f(t) + f(t - h)) / h / h
    for (let bits = 0; bits < 64; bits++) { // three pieces after one another, all weaves
      const s = Array.from({ length: 6 }, (_, i) => (bits >> i & 1 ? 1 : -1)), f = (x: number): number => { const i = Math.min(2, Math.floor(x)); return wave(s[i], s[i + 1], s[i + 2], s[i + 3], x - i) }
      for (const x of [1, 2]) {
        expect(f(x)).toBeCloseTo(s[x + 1], 9); expect(Math.abs(f(x + 1e-6) - f(x - 1e-6)) / 2e-6, `slope ${bits}`).toBeLessThan(1e-3)
        expect(Math.abs(d2(f, x - 2 * h) - d2(f, x + 2 * h)), `curvature ${bits}`).toBeLessThan(0.1)
      }
    }
  })
  /** the weft over the last threads of a line, its turn and the first threads of the next, evenly spaced; e = distance of the outermost thread from the middle */
  const roundTheEdge = (inner: number): { p: number[][]; r: number[]; along: number[] } => {
    const p: number[][] = [], r: number[] = [], along: number[] = [], e = 57.5, l = turnLength(e), M = 160
    for (let j = 0; j < M; j++) { const t = j / M; p.push([-1.5 + t, 0, YARN.weft * wave(inner, -1, 1, 1, t)]); r.push(0); along.push(e - 1 + t) }
    for (let j = 0; j <= 4 * M; j++) { const u = j / 4 / M, q = turnAtEdge(u); p.push([q[0], q[1], YARN.weft * q[2]]); r.push(q[3]); along.push(e + alongTurn(u, l)) }
    for (let j = 1; j <= M; j++) { const t = j / M; p.push([-0.5 - t, 1, -YARN.weft * wave(1, 1, -1, -inner, t)]); r.push(0); along.push(e + l + t) }
    return { p, r, along }
  }
  const len = (a: number[]): number => Math.hypot(...a), dif = (a: number[], b: number[]): number[] => a.map((v, i) => v - b[i]), nor = (a: number[]): number[] => a.map((v) => v / len(a)), X = (a: number[], b: number[]): number[] => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], angle = (a: number[], b: number[]): number => (2 * Math.asin(Math.min(1, len(dif(a, b)) / 2)) * 180) / Math.PI
  it('turn at the edge in one round bend, over the outermost thread and back under it: no step, no pinch', () => {
    const out: Record<string, number> = { tangent: 0, frame: 0, bendStep: 0, inner: 9, narrow: 9 }
    for (const inner of [1, -1]) {
      const { p, r, along } = roundTheEdge(inner), n = p.length, T = p.map((_, i) => nor(dif(p[Math.min(n - 1, i + 1)], p[Math.max(0, i - 1)]))), up = T.map((t) => nor([0, 0, 1].map((v, i) => v - t[i] * t[2])))
      let old = [0, 0, 0]
      for (let i = 2; i < n - 2; i++) {
        const d = len(dif(p[i + 1], p[i - 1])) / 2, bend = dif(T[i + 1], T[i - 1]).map((v) => v / 2 / d), R = 1 / Math.max(1e-9, len(bend)), half = YARN.w + (YARN.tip - YARN.w) * r[i], high = YARN.h + (YARN.tip - YARN.h) * r[i]
        out.tangent = Math.max(out.tangent, angle(T[i], T[i - 1]) / len(dif(p[i], p[i - 1])))
        // the frame: turned about the thread against the one carried on without twist
        const t0 = T[i - 1], ax = X(t0, T[i]), c = 1 / (1 + t0[0] * T[i][0] + t0[1] * T[i][1] + t0[2] * T[i][2]), v = up[i - 1], w = X(ax, v), carried = v.map((q, k) => q + w[k] + c * X(ax, w)[k])
        out.frame = Math.max(out.frame, angle(nor(carried), up[i]) / d)
        if (i > 3) out.bendStep = Math.max(out.bendStep, len(dif(bend, old)) / d)
        // half the thickness towards the inside of the bend
        const side = X(T[i], up[i]), b = nor(bend), thick = Math.hypot(half * (b[0] * side[0] + b[1] * side[1] + b[2] * side[2]), high * (b[0] * up[i][0] + b[1] * up[i][1] + b[2] * up[i][2]))
        if (r[i] > 0.99) out.inner = Math.min(out.inner, (R - thick) / thick)
        out.narrow = Math.min(out.narrow, R - thick)
        expect(along[i]).toBeGreaterThan(along[i - 1]); old = bend
      }
    }
    console.log('weft, turn, weft: degrees per spacing of thread', { tangent: +out.tangent.toFixed(1), frame: +out.frame.toFixed(1) }, `change of the bend ${out.bendStep.toFixed(1)}; inner radius at least ${out.inner.toFixed(2)} of the thread's own; tightest anywhere ${out.narrow.toFixed(3)} spacings`)
    expect(out.tangent).toBeLessThan(160); expect(out.frame).toBeLessThan(90); expect(out.bendStep).toBeLessThan(40); expect(out.inner).toBeGreaterThan(0.99); expect(out.narrow).toBeGreaterThan(0.05)
    for (let e = 4; e < 700; e += 0.5) { const l = turnLength(e), back = (e + l) * TWIST + e * TWIST; expect(Math.abs(back - Math.round(back))).toBeLessThan(1e-6); expect(alongTurn(1, l)).toBeCloseTo(l, 9) }
  })
  it('the turn touches the outermost warp thread and does not cut it, and leaves room for the next turn', () => {
    // the warp thread: from under the first line to over the second; deepest any point of the weft lies in it, in shares of its half height
    const { p, r } = roundTheEdge(1), warp: number[][] = []; for (let j = -100; j <= 200; j++) { const t = j / 100; warp.push([-0.5, t, YARN.warp * (t < 0 ? wave(-1, 1, -1, 1, 1 + t) : t > 1 ? wave(-1, 1, -1, 1, t - 1) : wave(1, -1, 1, -1, t))]) }
    const T = p.map((_, i) => nor(dif(p[Math.min(p.length - 1, i + 1)], p[Math.max(0, i - 1)]))); let deep = 0, line = 0, close = 9, away = 0
    for (let i = 1; i < p.length - 1; i++) {
      const u = nor([0, 0, 1].map((v, k) => v - T[i][k] * T[i][2])), s = X(T[i], u), a = YARN.w + (YARN.tip - YARN.w) * r[i], b = YARN.h + (YARN.tip - YARN.h) * r[i]
      away = Math.max(away, Math.abs(p[i][1] - 0.5) + (p[i][0] > 0 ? a : 0))
      for (let q = 0; q < 24; q++) { const c = Math.cos((q * Math.PI) / 12), d = Math.sin((q * Math.PI) / 12), y = p[i].map((v, k) => v + u[k] * b * c + s[k] * a * d); let m = 9; for (const w of warp) if (Math.abs(w[1] - y[1]) < 0.3) m = Math.min(m, Math.hypot((y[0] - w[0]) / YARN.w, (y[2] - w[2]) / YARN.h, (y[1] - w[1]) / YARN.h)); const turning = i > 165 && i < p.length - 165; if (turning) { deep = Math.max(deep, 1 - m); close = Math.min(close, m - 1) } else line = Math.max(line, 1 - m) }
    }
    console.log(`the turn lies at most ${(100 * deep).toFixed(0)} % of half a thread's height in the outermost warp thread (soft yarn pressed together; inside the cloth, at every crossing: ${(100 * line).toFixed(0)} %); turns stand ${(2 - 2 * away).toFixed(2)} spacings apart`)
    expect(deep).toBeLessThanOrEqual(line); expect(close).toBeLessThan(0.05); expect(away).toBeLessThan(1.02)
  })
  it('follow the cloth round the breast beam and on to the cloth beam without a corner', () => {
    for (const R of [0.075, 0.09, 0.125]) {
      const w = clothWay(R), end = w.flat + layout.breast.r * w.phi + w.run + 2 * R; let o = onWay(w, 0)
      for (let s = 0.001; s < end; s += 0.001) { const q = onWay(w, s); expect(Math.hypot(q[0] - o[0], q[1] - o[1])).toBeLessThan(0.00101); expect(Math.hypot(q[0] - o[0], q[1] - o[1])).toBeGreaterThan(0.00098); expect(Math.hypot(q[2] - o[2], q[3] - o[3])).toBeLessThan(0.05); o = q }
    }
  })
})

describe('the weft in progress as a thread', () => {
  it('lies at the beat exactly where the woven line and its turn are drawn, as thick as they are', () => {
    let far = 0, wide = 0
    for (const ends of WARPS) for (const dir of [1, -1]) {
      const { pitch, edge, hw } = loomOf(ends), up = weave(ends, 40, 1), before = weave(ends, 39, 1), p = run({ ends, phase: 0.75 - 1e-7, dir }).pts, home = pitch / 2
      // the woven line as the shader has it
      const line: number[][] = []; for (let i = -edge; i < ends + edge - 1; i++) for (let j = 0; j < 12; j++) line.push([(i + 0.5 + j / 12 - ends / 2) * pitch, CLOTH_Y + weftHeight(S(up(Math.max(-edge, i - 1))), S(up(i)), S(up(i + 1)), S(up(Math.min(ends + edge - 1, i + 2))), j / 12) * pitch, home])
      const e = ends + edge - 1; line.push([(e + 0.5 - ends / 2) * pitch, CLOTH_Y + weftHeight(1, S(up(e)), 1, 1, 0) * pitch, home])
      const o = dir > 0 ? -edge : ends + edge - 1, turn = Array.from({ length: 241 }, (_, j) => { const q = turnAtEdge(j / 240); return [-dir * (hw + q[0] * pitch), CLOTH_Y - S(before(o)) * YARN.weft * q[2] * pitch, home + (1 - q[1]) * pitch] })
      const inside = p.filter((q) => dir * q[0] <= hw - pitch / 2 - 1e-9 && q[2] <= home + 1e-9 && Math.abs(q[0]) < hw - pitch / 2), bow = p.slice(1, 48).filter((q) => -dir * q[0] > hw - pitch / 2)
      far = Math.max(far, off(inside, line) / pitch, off(bow, turn) / pitch); for (const q of inside) wide = Math.max(wide, Math.abs(q[4] / pitch - YARN.w), Math.abs(q[5] / pitch - YARN.h))
      expect(Math.min(...bow.map((q) => q[4] / pitch))).toBeCloseTo(YARN.tip, 2)
      // what is left of it afterwards is the piece from the far edge on
      expect(off(run({ ends, phase: 0.75 + 1e-7, dir }).pts.filter((q) => Math.abs(q[0]) > hw), p)).toBeLessThan(1e-4)
    }
    console.log(`at the beat: ${far.toFixed(4)} thread spacings beside the woven line, thickness ${wide.toFixed(4)}`)
    expect(far).toBeLessThan(0.05); expect(wide).toBeLessThan(0.01)
  }, 60_000)
  it('is the same thread after the change of pick', () => {
    for (const ends of WARPS) for (const dir of [1, -1]) {
      const { pitch, edge } = loomOf(ends), w = weave(ends, 40, 1), a = run({ ends, phase: 1 - 1e-9, dir }).pts, b = run({ ends, phase: 0, dir: -dir, before: w }, 41).pts
      expect(off(a, b), `${ends} ends`).toBeLessThan(2e-5); expect(off(b, a), `${ends} ends`).toBeLessThan(2e-5)
      expect(Math.abs(a[a.length - 1][3] - b[b.length - 1][3])).toBeLessThan(0.05); // the twist too expect(edge * pitch).toBeGreaterThan(0)
    }
  })
  it('never jumps in between, neither in place nor in thickness', () => {
    let fast = 0, grow = 0, where = ''
    for (const ends of [23, 112, 239]) for (const dir of [1, -1]) for (const N of [600, 2400]) {
      const { pitch } = loomOf(ends); let old: P[] | null = null
      for (let i = 0; i < N; i++) {
        const phase = i / N, p = run({ ends, phase, dir, per: 2 }).pts
        if (old && !(phase >= 0.75 && (i - 1) / N < 0.75) && !(phase >= 0.38 && (i - 1) / N < 0.38)) { const v = off(p.filter((_, j) => j % 3 === 0), old) * N; if (v > fast) { fast = v; where = `${ends} ends, dir ${dir}, phase ${phase}` } if (p.length === old.length) grow = Math.max(grow, (Math.abs(p[28][4] - old[28][4]) * N) / pitch) }
        old = p
      }
    }
    console.log(`fastest ${fast.toFixed(1)} m per pick at ${where}; thickness changes by at most ${grow.toFixed(0)} spacings per pick`)
    expect(fast).toBeLessThan(16); expect(grow).toBeLessThan(100)
  }, 120_000)
  it('has the warp going round it, over or under as the cards say, all the way to the beat', () => {
    let least = 9, n = 0
    for (const ends of WARPS) for (const dir of [1, -1]) for (let phase = 0.4; phase < 0.75; phase += 0.0125) {
      const { pitch, edge } = loomOf(ends), up = weave(ends, 40, 1), before = weave(ends, 39, 1), { cross } = run({ ends, phase, dir }), lift = Math.max(0, griffe(phase) - 6) / 1000, z0 = 1.5 * pitch
      for (let i = -edge; i < ends + edge; i++) {
        const [z, y, k, there] = cross.subarray((i + edge) * 4); if (!there) continue
        const s = S(up(i)), base = (q: number): number => { const b = 0.5 * (Math.sqrt(q * q + pitch * pitch / 4) - q); return (s > 0 ? upperWarp(-1, lift, pitch) : lowerWarp(-1, pitch)) * b - CLOTH_Y * b }
        const h = shedHeight(z, pitch, z0, -S(before(i)), S(before(i)), base, z, clearOf(s, base(z), y, k, pitch), s, k); n++
        least = Math.min(least, (s * (h - y)) / pitch)
      }
    }
    console.log(`${n} crossings in the shed, the closest ${least.toFixed(3)} spacings from middle to middle; two yarns need ${(2 * YARN.h).toFixed(2)}`)
    expect(least).toBeGreaterThan(2 * YARN.h - 0.06)
  }, 60_000)
  it('and at the beat the warp stands exactly as in the woven cloth', () => {
    const pitch = 0.006, base = (z: number): number => -0.13 * 0.5 * (Math.sqrt(z * z + pitch * pitch / 4) - z)
    for (const s0 of [1, -1]) for (const s1 of [1, -1]) for (let t = 0; t <= 1.0001; t += 0.05) {
      const at = clearOf(s1, base(0.5 * pitch), -s1 * YARN.weft * pitch, 1, pitch), h = shedHeight((1.5 - t) * pitch, pitch, 1.5 * pitch, -s0, s0, base, 0.5 * pitch, at, s1, 1)
      expect(Math.abs(h - warpHeight(-s0, s0, s1, 0, t) * pitch)).toBeLessThan(0.03 * pitch)
    }
    expect(warpRadius(pitch)).toBeGreaterThan(0); expect(ease(0.5)).toBe(0.5)
  })
})
