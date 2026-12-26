import { describe, expect, test } from 'vitest'
import { blankDeck, deckFromJson, deckToJson, hasHole } from '../src/core/deck'
import { endCount, endsOfHook, hookOfEnd, maxRepeats } from '../src/core/tie'
import * as ops from '../src/core/ops'
import { DeckStore } from '../src/core/store'
import { CUES, HOLD, Loom, windSeconds } from '../src/core/runtime'
import { Checker } from '../src/core/floats'
import { packDeck, unpackDeck } from '../src/core/pack'
import { packCloth, unpackCloth } from '../src/core/packCloth'
import type { Deck, SoundCue } from '../src/core/contract'
import { autoThreshold, grayFromRgba, pictureToGrid, tieDown } from '../src/core/picture'
import { randomDeck, rnd } from './helpers'

const make = (d: Deck, limit?: number) => { const store = new DeckStore(d); return { store, loom: new Loom(store, limit) } }

/** let it run until it stands still */
const rest = (loom: Loom) => { for (let i = 0; loom.running; i++) { loom.tick(0.01); if (i > 1e5) throw new Error('never stops') } }

describe('ties', () => {
  test('straight: hook n lifts n, n+H, n+2H', () => {
    const d = { columns: 50, tie: 'straight' as const, repeats: 3 }
    expect(endCount(d)).toBe(1200)
    expect(endsOfHook(d, 26)).toEqual([26, 426, 826])
  })
  test('point: 1 2 3 .. H .. 3 2 1 2 ..., turning threads not doubled', () => {
    const d = { columns: 1, tie: 'point' as const, repeats: 2 }
    expect(Array.from({ length: endCount(d) }, (_, e) => hookOfEnd(d, e) + 1)).toEqual(
      [1, 2, 3, 4, 5, 6, 7, 8, 7, 6, 5, 4, 3, 2, 1, 2, 3, 4, 5, 6, 7, 8, 7, 6, 5, 4, 3, 2, 1])
  })
  test('repeats never exceed what the loom holds', () => {
    for (const tie of ['straight', 'point'] as const) for (let c = 1; c <= 50; c++)
      expect(endCount({ columns: c, tie, repeats: maxRepeats(c, tie) })).toBeLessThanOrEqual(2401)
    expect(maxRepeats(50, 'straight')).toBe(6)
  })
})

describe('deck file', () => {
  test('high bit is row 1; hook n = (c-1)*8 + r', () => {
    const d = deckFromJson(deckToJson({ ...blankDeck(2, 1, 1), cards: [{ holes: Uint8Array.of(0x80, 0x01), shuttle: 0 }] }))
    expect(hasHole(d.cards[0], 0)).toBe(true)
    expect(hasHole(d.cards[0], 15)).toBe(true)
    expect(ops.getRegion(d, ops.wholeDeck(d)).data.reduce((a, b) => a + b, 0)).toBe(2)
  })
  test('round trip', () => {
    const d = randomDeck(50, 300, 3, { tie: 'point', repeats: 2, shuttles: [{ name: 'a', color: '#112233' }, { name: 'b', color: '#445566' }] })
    const e = ops.setShuttle(d, 7, 9, 1)
    expect(deckFromJson(deckToJson(e))).toEqual(e)
  })
  test('packed round trip', async () => {
    const d = ops.setShuttle(randomDeck(13, 77, 5, { name: 'Déjà vu', shuttles: [{ name: 'a', color: '#112233' }, { name: 'b', color: '#445566' }] }), 3, 4, 1)
    expect(await unpackDeck(await packDeck(d))).toEqual(d)
    await expect(unpackDeck((await packDeck(d)).slice(0, 60))).rejects.toThrow(/damaged/)
    await expect(unpackDeck('zzz')).rejects.toThrow(/damaged/)
  })
  const good = JSON.parse(deckToJson(blankDeck(2, 3, 1)))
  const bad: [string, (o: any) => void, RegExp][] = [
    ['not a deck', o => { o.format = 'x' }, /not a Jacquard card set/],
    ['version', o => { o.version = 2 }, /version 2/],
    ['columns', o => { o.columns = 51 }, /columns.*1 to 50/],
    ['columns text', o => { o.columns = '2' }, /columns/],
    ['tie', o => { o.tie = 'x' }, /straight/],
    ['repeats', o => { o.repeats = 2000 }, /threads across/],
    ['colour', o => { o.warp = 'gold' }, /colour/],
    ['no cards', o => { o.cards = [] }, /no cards/],
    ['short card', o => { o.cards[1].holes = '00' }, /Card 2 describes 1 columns/],
    ['bad hex', o => { o.cards[2].holes = '00zz' }, /Card 3, column 2/],
    ['shuttle', o => { o.cards[0].shuttle = 4 }, /shuttle number 4/],
  ]
  test.each(bad)('clear message: %s', (_n, f, re) => {
    const o = structuredClone(good); f(o)
    expect(() => deckFromJson(JSON.stringify(o))).toThrow(re)
  })
  test('clear message: not json', () => expect(() => deckFromJson('{')).toThrow(/damaged/))
})

describe('edits and undo', () => {
  test('unchanged cards keep identity, and undo gives back the very same deck', () => {
    const d = randomDeck(4, 20)
    const s = new DeckStore(d)
    s.commit(ops.setCells(d, [[3, 5], [4, 5], [99, 5], [3, -1]], true), 'punch')
    expect(s.deck.cards[4]).toBe(d.cards[4])
    expect(s.undo()).toBe('punch')
    expect(s.deck).toBe(d)
    s.redo()
    expect(hasHole(s.deck.cards[5], 3)).toBe(true)
  })
  test('one stroke is one undo step', () => {
    const s = new DeckStore(blankDeck(4, 4))
    const start = s.deck
    for (let x = 0; x < 9; x++) s.commit(ops.setCell(s.deck, x, 1, true), 'draw', 'stroke1')
    s.undo()
    expect(s.deck).toBe(start)
  })
  test('grid operations', () => {
    const d = randomDeck(3, 12)
    const all = ops.wholeDeck(d), g = ops.getRegion(d, all)
    const same = (x: Deck) => expect(ops.getRegion(x, all).data).toEqual(g.data)
    for (const f of [ops.mirrorX, ops.mirrorY, ops.invertGrid]) same(ops.editRegion(ops.editRegion(d, all, f), all, f))
    same(ops.editRegion(ops.editRegion(d, all, q => ops.shiftGrid(q, 5, -3)), all, q => ops.shiftGrid(q, -5, 3)))
    const sh = ops.shiftGrid(g, 1, 0)
    expect([sh.data[1], sh.data[0]]).toEqual([g.data[0], g.data[23]])
  })
  test('fill stays inside an outline', () => {
    let d = blankDeck(2, 10, 1)
    d = ops.setCells(d, ops.rectCells(ops.rectOf(2, 2, 7, 7), false), true)
    d = ops.floodFill(d, 4, 4, true)
    expect(ops.getRegion(d, ops.wholeDeck(d)).data.reduce((a, b) => a + b, 0)).toBe(36)
  })
  test('card operations', () => {
    const d = randomDeck(2, 6), [a, b, c, e, f, g] = d.cards
    expect(ops.moveCards(d, 1, 3, 5).cards).toEqual([a, e, f, b, c, g])
    expect(ops.moveCards(d, 4, 6, 0).cards).toEqual([f, g, a, b, c, e])
    expect(ops.repeatCards(d, 0, 2, 3).cards).toEqual([a, b, a, b, a, b, c, e, f, g])
    expect(ops.reverseCards(d, 0, 3).cards).toEqual([c, b, a, e, f, g])
    expect(ops.deleteCards(d, 0, 6).cards).toHaveLength(1)
    expect(ops.setCount(d, 8).cards).toHaveLength(8)
    expect(ops.setColumns(ops.setColumns(d, 5), 2).cards.map(x => x.holes)).toEqual(d.cards.map(x => x.holes))
  })
})

describe('the loom', () => {
  test.each([5, 36, 400, 2400])('cues come in order, none lost or doubled, at %i picks a minute', speed => {
    for (const dt of [1 / 240, 1 / 60, 0.1, 0.7]) {
      const { loom } = make(randomDeck(2, 5))
      const heard: SoundCue[] = []
      loom.on('cue', c => heard.push(c))
      loom.setSpeed(speed)
      loom.run()
      const picks = speed === 5 ? 3 : 40
      let guard = 0
      while (loom.pickCount < picks && guard++ < 1e6) loom.tick(dt)
      const order = CUES.map(c => c.cue)
      expect(heard).toEqual(heard.map((_, i) => order[i % order.length]))
      expect(heard.length).toBe(loom.pickCount * order.length + CUES.filter(c => c.at <= loom.phase).length)
    }
  })
  test('speed is true: 120 picks a minute for 10 s is 20 picks', () => {
    const { loom } = make(randomDeck(2, 5))
    loom.setSpeed(120); loom.run()
    for (let i = 0; i < 600; i++) loom.tick(1 / 60)
    expect(loom.pickCount + loom.phase).toBeCloseTo(20, 6)
  })
  test('cloth follows the cards: hole = warp up', () => {
    const { loom, store } = make(randomDeck(3, 7))
    loom.weave(20); while (loom.running) loom.tick(0.05)
    expect(loom.pickCount).toBe(20)
    for (let i = 0; i < 20; i++) {
      expect(loom.cloth.at(i).cardIndex).toBe(i % 7)
      expect(loom.cloth.at(i).holes).toEqual(store.deck.cards[i % 7].holes)
    }
    expect(loom.phase).toBe(0)
  })
  test('one pick from rest, and from the middle of a pick', () => {
    const { loom } = make(randomDeck(1, 3))
    loom.onePick(); while (loom.running) loom.tick(0.01)
    expect([loom.pickCount, loom.phase]).toEqual([1, 0])
    loom.scrub(0.5); loom.onePick(); while (loom.running) loom.tick(0.01)
    expect([loom.pickCount, loom.phase, loom.cardIndex]).toEqual([2, 0, 2])
  })
  test('by foot: hold keeps the shed open, release finishes, a quick second press is remembered', () => {
    const { loom } = make(randomDeck(1, 3))
    const go = (s: number) => { for (let t = 0; t < s; t += 1 / 60) loom.tick(1 / 60) }
    loom.footDown(); go(4)
    expect(loom.phase).toBeCloseTo(HOLD, 9)
    expect(loom.pickCount).toBe(0)
    loom.footUp(); go(0.2); loom.footDown(); loom.footUp(); go(4)
    expect(loom.pickCount).toBe(2)
    expect(loom.running).toBe(false)
    loom.footDown(); loom.footUp(); go(3)
    expect(loom.pickCount).toBe(3)
  })
  test('editing while running: a lifted hook stays up, finished cloth never changes', () => {
    const { loom, store } = make({ ...blankDeck(1, 4, 1) })
    store.commit(ops.setCell(store.deck, 2, 0, true), 'x')
    loom.run()
    while (loom.phase < 0.3) loom.tick(0.01)
    store.commit(ops.setCell(store.deck, 2, 0, false), 'x')
    expect(loom.raised(2)).toBe(true); expect(loom.hole(0, 2)).toBe(false)
    while (loom.pickCount < 5) loom.tick(0.01)
    expect(loom.cloth.at(0).holes[0]).toBe(0x20)
    expect(loom.cloth.at(4).holes[0]).toBe(0)
  })
  test('before the knives catch, an edit still counts', () => {
    const { loom, store } = make(blankDeck(1, 4, 1))
    store.commit(ops.setCell(store.deck, 0, 0, true), 'x')
    loom.onePick(); while (loom.running) loom.tick(0.01)
    expect(loom.cloth.at(0).holes[0]).toBe(0x80)
  })
  test('the same card stays on the cylinder when cards are added, removed or moved', () => {
    const { loom, store } = make(randomDeck(1, 10))
    loom.goToCard(5); rest(loom)
    const five = store.deck.cards[5]
    const still = () => expect(store.deck.cards[loom.cardIndex]).toBe(five)
    store.commit(ops.insertBlank(store.deck, 2, 3), 'x'); still()
    store.commit(ops.deleteCards(store.deck, 0, 4), 'x'); still()
    store.commit(ops.reverseCards(store.deck, 0, store.deck.cards.length), 'x'); still()
    store.commit(ops.moveCards(store.deck, loom.cardIndex, loom.cardIndex + 1, 0), 'x'); expect(loom.cardIndex).toBe(0)
    store.undo(); still()
  })
  test('deleting the card in use, even the last one, leaves the loom running', () => {
    const { loom, store } = make(randomDeck(1, 3))
    loom.goToCard(2); rest(loom); expect(loom.cardIndex).toBe(2); loom.run(); while (loom.phase < 0.3) loom.tick(0.01)
    store.commit(ops.deleteCards(store.deck, 2, 3), 'x')
    expect(loom.cardIndex).toBeLessThan(2)
    store.commit(ops.deleteCards(store.deck, 0, 2), 'x')
    for (let i = 0; i < 999; i++) loom.tick(0.02)
    expect(loom.pickCount).toBeGreaterThan(5)
  })
  test('a new harness means a new warp', () => {
    const { loom, store } = make(randomDeck(2, 3))
    loom.weave(9); while (loom.running) loom.tick(0.05)
    let cut = 0; loom.on('cloth-cleared', () => cut++)
    store.commit({ ...store.deck, warp: '#ffffff' }, 'x'); expect(cut).toBe(0)
    store.commit({ ...store.deck, repeats: 2 }, 'x'); expect([cut, loom.pickCount, loom.cloth.length]).toEqual([1, 0, 0])
  })
  test('a pattern comes with the cloth its chain wove before card 1, and the first pick continues it', () => {
    const store = new DeckStore({ ...randomDeck(10, 7), preset: 'x' }), loom = new Loom(store, undefined, true)
    const whole = () => { const c = store.deck.cards; for (let i = 0; i < loom.cloth.length; i++) { const k = (((i + loom.clothStart) % c.length) + c.length) % c.length; if (loom.cloth.at(i).holes !== c[k].holes) throw new Error(`line ${i}`) } }
    expect(loom.pickCount).toBe(0); expect(loom.clothStart).toBe(-loom.cloth.length)
    expect(loom.cloth.length * loom.threadPitch).toBeGreaterThanOrEqual(1150)
    whole(); loom.weave(9); while (loom.running) loom.tick(0.05)
    expect(loom.pickCount).toBe(9); whole()
    store.load({ ...randomDeck(10, 5, 8), preset: 'y' }); expect([loom.pickCount, loom.cloth.length > 0]).toEqual([0, true]); whole()
    store.commit({ ...store.deck, repeats: 2 }, 'x'); whole(); store.undo(); whole()
    store.commit(ops.setCell(store.deck, 0, 0, !hasHole(store.deck.cards[0], 0)), 'x'); expect(store.deck.preset).toBeUndefined()
    store.undo(); expect(store.deck.preset).toBe('y')
    loom.clearCloth(); expect([loom.cloth.length, loom.clothStart]).toEqual([0, 0])
  })
  test('at rest, another card is reached by one tread without the shuttle', () => {
    const { loom } = make(randomDeck(1, 16)), heard: SoundCue[] = []
    loom.on('cue', c => heard.push(c))
    loom.goToCard(4)
    expect([loom.cardIndex, loom.dry, loom.running]).toEqual([0, true, true])
    rest(loom)
    expect([loom.cardIndex, loom.phase, loom.pickCount, loom.cloth.length, loom.chain, loom.wound, loom.dry]).toEqual([4, 0, 0, 0, 4, 0, false])
    expect(heard).toEqual(['treadle', 'griffe-up', 'cylinder-turn', 'cylinder-turn', 'cylinder-turn', 'cylinder-turn', 'griffe-down', 'card-press'])
    loom.goToCard(4); expect(loom.running).toBe(false)
    loom.goToCard(15); rest(loom); expect([loom.cardIndex, loom.chain]).toEqual([15, -1]) // the short way, backwards
  })
  test('chosen while the prism is on its way in: this tread still brings its own card', () => {
    const { loom } = make(randomDeck(1, 9))
    loom.run(); while (loom.phase < 0.62) loom.tick(0.01)
    loom.goToCard(6)
    expect([loom.nextCardIndex, loom.waitingCard]).toEqual([1, 6])
    while (loom.pickCount < 1) loom.tick(0.01)
    expect([loom.cardIndex, loom.nextCardIndex]).toEqual([1, 6])
    while (loom.pickCount < 2) loom.tick(0.01)
    expect(loom.cardIndex).toBe(6)
  })
  test('the hooks always obey the card that faces the needles, whatever is done to the loom', () => {
    const r = rnd(77)
    for (let round = 0; round < 60; round++) {
      const n = 1 + Math.floor(r() * 20), { loom, store } = make(randomDeck(1, n, round + 1))
      const mod = (a: number) => ((a % n) + n) % n
      let last = 0, wasPhase = 0, wasCard = 0, held = 0
      for (let k = 0; k < 4000; k++) {
        const q = r()
        if (q < 0.01) loom.goToCard(Math.floor(r() * n)); else if (q < 0.015) loom.run(); else if (q < 0.018) loom.pause(); else if (q < 0.022) loom.onePick()
        else if (q < 0.026) loom.footDown(); else if (q < 0.032) loom.footUp(); else if (q < 0.034) loom.scrub(r()); else if (q < 0.036) loom.setSpeed([12, 36, 90, 500, 2400][Math.floor(r() * 5)]); else if (q < 0.037) loom.weave(5)
        loom.tick(r() * 0.05)
        const turned = loom.chain + loom.wound
        // the prism never skips: outside time lapse the chain moves only in small steps, or by the one turn of a finished tread
        if (loom.phase >= wasPhase && Math.abs(turned - last) > (1.5 * n / 2 / windSeconds(n / 2)) * 0.05 + 0.01 && loom.speed <= 300 && !loom.hurrying && loom.cardIndex === wasCard && n > 1) throw new Error(`round ${round}: chain jumped from ${last} to ${turned}`)
        // the pressed card is the one the chain has brought, and its holes are the ones that lift
        if (loom.cardIndex !== mod(loom.chain)) throw new Error(`round ${round}: card ${loom.cardIndex}, but the chain shows ${mod(loom.chain)}`)
        for (let h = 0; h < 8; h++) if (loom.raised(h) !== hasHole(store.deck.cards[loom.cardIndex], h)) throw new Error('a hook obeys another card')
        if (loom.phase >= 0.6 && !loom.winding && loom.nextCardIndex !== mod(loom.cardIndex + 1 + loom.wound)) throw new Error('nextCardIndex is not the card facing the needles')
        if (loom.wound % 1 !== 0) { held++; if (loom.phase !== 0.36 && loom.phase !== HOLD) throw new Error(`winding at phase ${loom.phase}`) }
        last = turned; wasPhase = loom.phase; wasCard = loom.cardIndex
      }
      if (n > 5 && round < 5) expect(held).toBeGreaterThan(0)
    }
  })
  test('winding takes at most a second, however long the chain', () => {
    const { loom } = make(randomDeck(1, 5000))
    loom.goToCard(2400); while (!loom.winding) loom.tick(0.001)
    let t = 0; while (loom.winding) { loom.tick(0.01); t += 0.01 }
    expect(t).toBeLessThanOrEqual(1.02); expect(loom.wound).toBe(2399)
  })
  test('cards added or removed while a wound tread is under way: the same card still comes next', () => {
    const { loom, store } = make(randomDeck(1, 12))
    loom.run(); while (loom.phase < 0.2) loom.tick(0.01)
    loom.goToCard(7); while (loom.phase < 0.7) loom.tick(0.01)
    const seven = store.deck.cards[7], sum = loom.chain + loom.wound
    store.commit(ops.insertBlank(store.deck, 3, 2), 'x')
    expect(store.deck.cards[loom.nextCardIndex]).toBe(seven); expect(loom.chain + loom.wound).toBe(sum)
    while (loom.pickCount < 1) loom.tick(0.01)
    expect(store.deck.cards[loom.cardIndex]).toBe(seven)
  })
  test('changing the harness does not stop a running loom', () => {
    const { loom, store } = make(randomDeck(2, 6))
    loom.run(); while (loom.pickCount < 2) loom.tick(0.01)
    store.commit({ ...store.deck, repeats: 3 }, 'x'); expect([loom.running, loom.pickCount]).toEqual([true, 0])
    while (loom.pickCount < 2) loom.tick(0.01)
    store.load(randomDeck(2, 6, 9)); expect(loom.running).toBe(false)
  })
  test('cloth survives being packed, with the visitor\'s share and place', async () => {
    const d = ops.setShuttle(randomDeck(5, 23, 3, { shuttles: [{ name: 'a', color: '#112233' }, { name: 'b', color: '#445566' }] }), 4, 9, 1)
    const a = new Loom(new DeckStore(d), undefined, true); a.weave(57); while (a.running) a.tick(0.05)
    const s = await packCloth(d, a.cloth, a.pickCount, a.cardIndex), got = (await unpackCloth(d, s))!
    const b = new Loom(new DeckStore(d)); b.restoreCloth(got.picks, got.mine, got.card)
    expect([b.pickCount, b.cardIndex, b.clothStart, b.cloth.length]).toEqual([57, 57 % 23, a.clothStart, a.cloth.length])
    for (let i = 0; i < a.cloth.length; i++) expect(b.cloth.at(i)).toEqual(a.cloth.at(i))
    expect(await unpackCloth({ ...d, repeats: 2 }, s)).toBeNull(); expect(await unpackCloth(d, s.slice(0, 40))).toBeNull()
  })
  test.each([blankDeck(2, 16, 7), randomDeck(2, 5)])('a set of one\'s own starts on plain weave, which holds together', d => {
    const loom = new Loom(new DeckStore(d), undefined, true), n = loom.cloth.length
    for (let i = 0; i < n; i++) expect(loom.cloth.at(i).holes[0]).toBe((i - n) & 1 ? 0x55 : 0xaa)
  })
  test('cloth history is bounded and keeps the newest', () => {
    const { loom } = make(randomDeck(1, 7), 50)
    loom.weave(230); while (loom.running) loom.tick(0.05)
    expect([loom.cloth.length, loom.clothStart]).toEqual([50, 180])
    expect(loom.cloth.at(49).cardIndex).toBe(229 % 7); expect(loom.cloth.at(0).cardIndex).toBe(180 % 7)
  })
})

describe('checker', () => {
  /** plain reference: write the cloth out and count */
  function slow(d: Deck, limit: number) {
    const E = endCount(d), n = d.cards.length
    let warp = 0, weft = 0
    const v = (h: number, i: number) => +hasHole(d.cards[i % n], h)
    for (let h = 0; h < d.columns * 8; h++) {
      const col = Array.from({ length: n }, (_, i) => v(h, i))
      if (col.every(x => !x)) continue
      if (col.every(x => x)) { warp++; continue }
      const s = col.findIndex((x, i) => x !== col[(i + n - 1) % n])
      let run = 1
      for (let k = 1; k <= n; k++) { if (k === n || col[(s + k) % n] !== col[(s + k - 1) % n]) { if (run > limit) warp++; run = 1 } else run++ }
    }
    for (let i = 0; i < n; i++) {
      if (d.cards[i].holes.every(b => !b)) continue
      let run = 0
      for (let e = 0; e < E; e++) { run = e && v(hookOfEnd(d, e), i) === v(hookOfEnd(d, e - 1), i) ? run + 1 : 1; weft = Math.max(weft, run) }
    }
    return { warp, weft }
  }
  test('agrees with counting thread by thread', () => {
    const r = rnd(9)
    for (let k = 0; k < 400; k++) {
      const C = 1 + Math.floor(r() * 4), tie = r() < 0.5 ? 'straight' as const : 'point' as const
      const p = r()
      const d: Deck = { ...blankDeck(C, 1, 1), tie, repeats: 1 + Math.floor(r() * 3), cards: ops.gridToCards(ops.gridFrom(C * 8, 1 + Math.floor(r() * 30), () => r() < p ** 3), C) }
      const a = new Checker().check(d, 5), b = slow(d, 5)
      expect(a.warpFloats).toBe(b.warp)
      expect(a.weftFloats > 0).toBe(b.weft > 5)
    }
  })
  test('empty cards and idle hooks', () => {
    const d = ops.setCells(blankDeck(2, 4, 1), [[0, 0], [1, 2]], true)
    expect(new Checker().check(d)).toMatchObject({ blankCards: 2, firstBlank: 1, idleHooks: 14, firstIdle: 2 })
  })
})

describe('pictures', () => {
  test('the bottom line of the picture is card 1', () => {
    const px = new Uint8ClampedArray(8 * 2 * 4).fill(255)
    for (let x = 0; x < 8; x++) px.set([0, 0, 0, 255], (8 + x) * 4)
    const g = grayFromRgba(px, 8, 2)
    expect([g.data[0], g.data[8]].map(Math.round)).toEqual([0, 1])
    expect(autoThreshold(g)).toBeCloseTo(0.5, 1)
    expect([...pictureToGrid(g, { mode: 'two', threshold: 0.5, brightness: 0, contrast: 1, darkIsWarp: true, bind: false, tie: 'straight' }).data]).toEqual([...Array(8).fill(1), ...Array(8).fill(0)])
  })
  test('tied-down pictures have no long floats, for any size and tie', () => {
    const r = rnd(4)
    for (let k = 0; k < 40; k++) {
      const C = 2 + Math.floor(r() * 6), tie = k % 2 ? 'point' as const : 'straight' as const
      const h = 16 + Math.floor(r() * 50), cx = r() * C * 8, cy = r() * h, R = 6 + r() * 14
      const g = tieDown(ops.gridFrom(C * 8, h, (x, y) => (x - cx) ** 2 + (y - cy) ** 2 < R * R), tie)
      const d: Deck = { ...blankDeck(C, 1, 1), tie, repeats: 2, cards: ops.gridToCards(g, C) }
      expect(new Checker().check(d, 9)).toMatchObject({ warpFloats: 0, weftFloats: 0, blankCards: 0, idleHooks: 0 })
    }
  })
})
