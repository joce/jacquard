import { expect, test } from 'vitest'
import file from '../../shared/decks/binding-vectors.json'
import { cleanEdges, damask, limitFloats, rankTable, shaded, weaveLevels } from '../src/core/binding'
import { gridFrom, type Grid } from '../src/core/ops'

const lines = (g: Grid): string[] => Array.from({ length: g.h }, (_, p) => [...g.data.subarray(p * g.w, (p + 1) * g.w)].join(''))

test('rank tables', () => {
  for (const [k, want] of Object.entries(file.rank_table)) {
    const [n, step] = k.split(',').map(Number)
    expect([...rankTable(n, step)]).toEqual(want)
  }
})
test.each(file.vectors as any[])('same holes as binding.py: $name', v => {
  const p = v.params, h = v.input.length, w = v.input[0].length
  const opt = { n: p.n, step: p.step, figure: p.figure, ground: p.ground, clean: p.clean, maxFloat: p.max_float, tie: p.tie, levels: p.levels }
  const mask = (): Grid => gridFrom(w, h, (x, y) => +v.input[y][x])
  const got = v.function === 'damask' ? damask(mask(), opt)
    : v.function === 'limit_floats' ? limitFloats(mask(), p.max_float, p.tie, p.passes)
    : v.function === 'clean_edges' ? cleanEdges(mask(), mask(), p.max_float, p.tie)
    : v.function === 'weave_levels' ? weaveLevels({ w, h, data: Uint8Array.from(v.input.flat()) }, p.n, p.step)
    : v.function === 'shaded' ? shaded({ w, h, data: Float64Array.from(v.input.flat()) }, opt) : null
  if (!got) throw new Error(`no port of ${v.function}`)
  expect(lines(got)).toEqual(v.holes)
})
