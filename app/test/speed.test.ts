import { expect, test } from 'vitest'
import * as ops from '../src/core/ops'
import { DeckStore } from '../src/core/store'
import { Loom } from '../src/core/runtime'
import { Checker } from '../src/core/floats'
import { packDeck, unpackDeck } from '../src/core/pack'
import { deckFromJson, deckToJson } from '../src/core/deck'
import { damask } from '../src/core/binding'
import { randomDeck } from './helpers'

test('20 000 cards of 50 columns', async () => {
  const out: Record<string, number> = {}
  const time = async <T>(k: string, f: () => T | Promise<T>, times = 1): Promise<T> => {
    const t = performance.now(); let r!: T
    for (let i = 0; i < times; i++) r = await f()
    out[k] = +((performance.now() - t) / times).toFixed(3); return r
  }
  const src = randomDeck(50, 20_000)
  // a realistic deck: a tied-down figure rather than noise
  const g = await time('tie down 400x20000 as damask', () => damask(ops.gridFrom(400, 20_000, (x, y) => ((x - 200) ** 2 + ((y % 400) - 200) ** 2) < 120 ** 2)))
  const d = { ...src, cards: ops.gridToCards(g, 50) }
  const store = new DeckStore(d), loom = new Loom(store)
  const json = await time('write file', () => deckToJson(d))
  await time('read file', () => deckFromJson(json))
  const packed = await time('pack for autosave', () => packDeck(d))
  await time('unpack', () => unpackDeck(packed))
  const ck = new Checker()
  await time('check floats, first time', () => ck.check(d))
  let x = 0
  await time('punch one hole, with undo step', () => store.commit(ops.setCell(store.deck, x++ % 400, 9000, x % 3 !== 0), 'p'), 500)
  await time('check floats after an edit', () => ck.check(store.deck), 5)
  await time('undo', () => store.undo(), 200)
  await time('insert a card at 10', () => store.commit(ops.insertBlank(store.deck, 10), 'i'), 100)
  await time('invert everything', () => store.commit(ops.editRegion(store.deck, ops.wholeDeck(store.deck), ops.invertGrid), 'v'))
  loom.setSpeed(2400); loom.run()
  await time('tick at 2400 a minute', () => loom.tick(1 / 60), 6000)
  loom.finishSet()
  await time('tick while weaving to the end', () => { if (loom.running) loom.tick(1 / 60) }, 230)
  console.log(JSON.stringify({ ...out, 'file MB': json.length / 1e6, 'autosave characters': packed.length }, null, 1))
  expect(out['punch one hole, with undo step']).toBeLessThan(2)
  expect(out['tick at 2400 a minute']).toBeLessThan(0.5)
  expect(out['check floats after an edit']).toBeLessThan(60)
}, 60_000)
