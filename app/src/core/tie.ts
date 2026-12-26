/** How hooks are tied to warp ends, and the size of the cloth that follows from it. */
import type { Deck } from './contract'
import LOOM from '../../../shared/loom.json'

export const MAX_ENDS = 2401
export const CLOTH_WIDTH = LOOM.loom.clothWidth
export type Harness = Pick<Deck, 'columns' | 'tie' | 'repeats'>

/** ends in one repeat: straight 1..H; point 1..H..2 (turning threads are not doubled) */
export const repeatEnds = (d: Harness): number => (d.tie === 'point' ? d.columns * 16 - 2 : d.columns * 8)
export const endCount = (d: Harness): number => repeatEnds(d) * d.repeats + (d.tie === 'point' ? 1 : 0)
export const maxRepeats = (columns: number, tie: Deck['tie']): number =>
  Math.max(1, Math.floor((MAX_ENDS - 1) / repeatEnds({ columns, tie, repeats: 1 })))
export const threadPitch = (d: Harness): number => Math.min(CLOTH_WIDTH / endCount(d), 6)

export function hookOfEnd(d: Harness, end: number): number {
  const period = repeatEnds(d)
  const e = end % period
  if (d.tie === 'straight') return e
  const top = d.columns * 8 - 1
  return e <= top ? e : 2 * top - e
}

/** table end -> hook, for tight loops */
export function endTable(d: Harness): Uint16Array {
  const t = new Uint16Array(endCount(d))
  for (let i = 0; i < t.length; i++) t[i] = hookOfEnd(d, i)
  return t
}

export function endsOfHook(d: Harness, hook: number): number[] {
  const out: number[] = []
  const n = endCount(d)
  for (let i = 0; i < n; i++) if (hookOfEnd(d, i) === hook) out.push(i)
  return out
}
