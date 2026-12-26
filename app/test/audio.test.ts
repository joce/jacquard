/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { expect, test } from 'vitest'
import { LANDING, plan } from '../src/ui/audio'

test('at hand speed every sound is played, untouched', () => {
  for (const c of ['treadle', 'griffe-up', 'cylinder-turn', 'shuttle', 'beat', 'card-press']) expect(plan(c, 36, 10, 9)).toEqual({ gain: 1, rate: 1, offset: 0, delay: 0 })
})
test('the loudest moment of griffe-down really is where the plan expects it', () => {
  for (const k of [1, 2, 3, 4]) {
    const b = readFileSync(`public/audio/griffe-down-${k}.wav`), v = new DataView(b.buffer, b.byteOffset, b.length)
    const rate = v.getUint32(24, true), at = b.indexOf('data') + 8, n = (b.length - at) >> 1, w = Math.round(rate * 0.01)
    let best = 0, where = 0
    for (let i = 0; i + w < n; i += w >> 1) { let e = 0; for (let j = 0; j < w; j++) e += v.getInt16(at + 2 * (i + j), true) ** 2; if (e > best) { best = e; where = (i + w / 2) / rate } }
    expect(Math.abs(where - LANDING), `file ${k}: ${where}`).toBeLessThan(0.03)
  }
})
test.each([5, 12, 24, 36, 48, 72, 90, 120, 200, 300])('at %i lines a minute the hooks are heard to land at phase 0.90', rate => {
  const p = plan('griffe-down', rate, 1, 0)!
  expect(p.delay + (LANDING - p.offset) / p.rate).toBeCloseTo((0.3 * 60) / rate, 9)
  expect(p.offset).toBeLessThan(LANDING)
})
test('time lapse is thinned: at 2400 a minute at most nine of a kind a second', () => {
  let last = -1, n = 0
  for (let k = 0; k < 400; k++) { const t = k / 40; if (plan('beat', 2400, t, last)) { n++; last = t } }
  expect(n / 10).toBeLessThanOrEqual(9.1)
  expect(plan('griffe-up', 2400, 5, 0)).toBeNull()
})
