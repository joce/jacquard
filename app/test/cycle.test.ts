import { expect, test } from 'vitest'
import vectors from '../../shared/cycle-vectors.json'
import { frame, hookState } from '../src/core/cycle'

test('matches the Python cycle to 1e-9 at every vector', () => {
  let n = 0
  let worst = 0
  const cmp = (got: Record<string, number>, want: Record<string, number>, keys: string[], at: string) => {
    for (const k of keys) {
      const d = Math.abs(got[k] - want[k])
      worst = Math.max(worst, d)
      if (!(d <= 1e-9)) throw new Error(`${at} ${k}: got ${got[k]}, want ${want[k]}`)
      n++
    }
  }
  for (const v of vectors as any[]) {
    const { hooks, ...f } = v
    cmp(frame(v.p) as any, f, Object.keys(f), `p=${v.p}`)
    for (const h of hooks) cmp(hookState(v.p, h.row, h.hole, h.next) as any, h, ['lift', 'head', 'tilt', 'needle'], `p=${v.p} row ${h.row} ${h.hole} ${h.next}`)
  }
  expect(n).toBe(200 * (11 + 12 * 4))
  expect(worst).toBeLessThan(1e-9)
})
