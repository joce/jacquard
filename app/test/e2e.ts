/// <reference types="node" />
/**
 * End-to-end checks in the installed Chrome, against a real build. Run: npm run e2e  (add a word to run only matching checks)
 * Uses the plain drawing (?stub) for most checks, so that they test the app and not the graphics card.
 */
import assert from 'node:assert/strict'
import { mkdirSync, readFileSync } from 'node:fs'
import { inflateSync } from 'node:zlib'
import type { Page } from 'playwright-core'
import { build, preview } from 'vite'
import { launch, open } from './browser.ts'

// DIST=folder tests a build that is already there
const OUT = process.env.DIST ?? 'build/app/dist'
mkdirSync(OUT, { recursive: true })
if (!process.env.DIST) await build({ logLevel: 'error', build: { outDir: OUT, emptyOutDir: true } })
const server = await preview({ logLevel: 'error', build: { outDir: OUT }, preview: { port: Number(process.env.PORT ?? 5181), strictPort: true } })
process.env.APP_URL = `http://localhost:${process.env.PORT ?? 5181}/`
const browser = await launch()
const only = process.argv[2]
let bad = 0

type Opt = NonNullable<Parameters<typeof open>[1]>
async function check(name: string, f: (page: Page) => Promise<void>, o: Opt = {}): Promise<void> {
  if (only && !name.includes(only)) return
  const t = performance.now()
  const { page, errors } = await open(browser, { query: '?stub', ...o })
  try {
    await f(page)
    assert.deepEqual(errors, [], 'errors in the console')
    console.log(`ok    ${name} (${Math.round(performance.now() - t)} ms)`)
  } catch (e) {
    bad++
    await page.screenshot({ path: `build/app/fail-${name.replace(/\W+/g, '-')}.png` })
    console.log(`FAIL  ${name}\n      ${String((e as Error).stack).split('\n').slice(0, 6).join('\n      ')}`)
  }
  await page.context().close()
}
/** ask the running app */
const ask = <T>(p: Page, js: string): Promise<T> => p.evaluate(`(() => { const { store, loom, editor, hud, ctx, tryout } = jacquard; return (${js}) })()`) as Promise<T>
const until = (p: Page, js: string, timeout = 15_000): Promise<unknown> => p.waitForFunction(`(() => { const { store, loom, editor, hud, ctx, tryout } = jacquard; return (${js}) })()`, null, { timeout })
const holeAt = (p: Page, card: number, hook: number) => ask<{ x: number; y: number }>(p, `editor.cardsView.place({ card: ${card}, hook: ${hook} })`)
const isHole = (p: Page, card: number, hook: number) => ask<boolean>(p, `loom.hole(${card}, ${hook})`)

await check('first visit: ready within one click', async p => {
  await p.getByRole('button', { name: 'Watch it weave' }).click()
  assert.ok(await ask<number>(p, 'loom.cloth.length * loom.threadPitch') >= 1150, 'cloth is on the loom from the start')
  await until(p, 'loom.pickCount >= 1')
  assert.equal(await p.locator('.hello').count(), 0)
}, { seen: false })

await check('guided start: punch, press, see', async p => {
  await p.getByRole('button', { name: 'Show me how' }).click()
  await p.waitForTimeout(500)
  const at = await holeAt(p, 0, 9)
  await p.mouse.click(at.x, at.y)
  await p.getByRole('heading', { name: 'The needles read your card' }).waitFor()
  assert.equal(await ask(p, 'hud.view.value'), 'hooks')
  await p.keyboard.down(' ')
  await p.getByRole('heading', { name: 'Gold: your hook goes up' }).waitFor()
  assert.equal(await ask(p, 'hud.view.value'), 'hooks')
  await p.getByRole('heading', { name: 'Your thread is up' }).waitFor()
  assert.deepEqual(await ask(p, '[hud.view.value, loom.pickCount, loom.phase]'), ['shed', 0, 0.59], 'held down, the line waits')
  await p.keyboard.up(' ')
  await p.getByRole('heading', { name: 'One hole, one thread on top' }).waitFor()
  assert.deepEqual(await ask(p, '[...loom.cloth.at(-loom.clothStart).holes]'), [0, 0x40, 0])
  await p.getByRole('button', { name: /^Back to/ }).click()
  assert.notEqual(await ask(p, 'store.deck.name'), 'Practice cards')
}, { seen: false })

await check('punch my own cards: a hole is in the cloth within 2.5 seconds, and the chain is wound to it', async p => {
  await p.getByRole('button', { name: 'Punch my own cards' }).click()
  await p.waitForTimeout(700)
  assert.deepEqual(await ask(p, '[store.deck.columns, store.deck.cards.length, loom.threadPitch, loom.running, editor.open.value]'), [2, 16, 6, true, true])
  // look at every frame: the pressed card is the one the chain has brought, and it is the one whose holes lift
  await p.evaluate(() => { const w = window as any, { loom, store } = w.jacquard; w.wrong = 0; w.wound = 0; const f = () => { const n = store.deck.cards.length, at = ((loom.chain % n) + n) % n; if (loom.cardIndex !== at) w.wrong++; if (loom.phase > 0.06) for (let h = 0; h < 16; h++) if (loom.raised(h) !== loom.hole(at, h) && !w.busy) w.wrong++; if (loom.winding) w.wound++; requestAnimationFrame(f) }; f() })
  const slow: number[] = []
  for (let k = 0; k < 8; k++) {
    const card = (k * 7 + 3) % 16, hook = (k * 5 + 2) % 16
    await ask(p, `(editor.cardsView.reveal(${card}, 0, true), 1)`); await p.waitForTimeout(130 * k)
    const at = await holeAt(p, card, hook), t = Date.now()
    await p.mouse.click(at.x, at.y)
    await until(p, `(() => { const row = loom.phase >= 0.75 ? loom.deck.cards[loom.cardIndex].holes : loom.cloth.at(loom.cloth.length - 1).holes; return row[${hook >> 3}] & ${0x80 >> (hook & 7)} })()`)
    slow.push(Date.now() - t); await p.waitForTimeout(1300)
  }
  console.log(`      from punch to cloth: ${slow.join(', ')} ms`)
  assert.ok(Math.max(...slow) < 2500)
  assert.deepEqual(await p.evaluate(() => [(window as any).wrong, (window as any).wound > 10]), [0, true])
}, { seen: false })

await check('few columns: large places, two cards in sight, one line of paper = one card', async p => {
  await p.getByRole('button', { name: 'Punch my own cards' }).click(); await p.waitForTimeout(700); await ask(p, '(loom.pause(), tryout.stop?.(), 1)')
  const see = () => ask<{ place: number; whole: number; square: number }>(p, '({ place: editor.cardsView.holeSize, whole: (editor.cardsView.pane.hgt - 20 + 7 * editor.cardsView.k) / editor.cardsView.step, square: editor.design.c })')
  const s = await see(); assert.ok(s.place >= 22 && s.whole >= 2 && s.square >= 14, JSON.stringify(s))
  // drawing on the paper brings the card into sight and punches it
  const box = (await p.locator('.part-design canvas').boundingBox())!, H = await ask<number>(p, 'editor.design.contentH()'), Y = await ask<number>(p, 'editor.design.pane.y')
  const at = (hook: number, card: number): [number, number] => [box.x + 46 + (hook + 0.5) * s.square, box.y + H - 56 - (card + 0.5) * s.square - Y]
  await p.mouse.move(...at(8, 11)); await p.mouse.down(); await p.mouse.move(...at(15, 11), { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(150)
  assert.deepEqual(await ask(p, '[...store.deck.cards[11].holes]'), [0, 0xff], 'eight squares are column 2')
  const top = await holeAt(p, 11, 8), low = await holeAt(p, 11, 15), pane = (await p.locator('.part-cards canvas').boundingBox())!
  assert.ok(top.y > pane.y && low.y < pane.y + pane.height, 'card 12 has come into sight')
  // the border moves with mouse and keys, and goes back
  const wide = () => ask<number>(p, 'editor.cardsView.pane.w'), w0 = await wide(), b = (await p.locator('.split').boundingBox())!
  await p.mouse.move(b.x + 5, b.y + 100); await p.mouse.down(); await p.mouse.move(b.x + 65, b.y + 100, { steps: 4 }); await p.mouse.up(); await p.waitForTimeout(100)
  assert.ok(Math.abs(await wide() - w0 - 60) < 4); await p.locator('.split').press('ArrowLeft'); await p.waitForTimeout(100); assert.ok(await wide() < w0 + 50)
  await p.locator('.split').dblclick(); await p.waitForTimeout(100); assert.ok(Math.abs(await wide() - w0) < 3)
}, { seen: false })

await check('weave this card next: the chain is wound, the caption says so', async p => {
  await p.keyboard.press('e'); await p.waitForTimeout(400)
  await ask(p, '(editor.goTo(4), 1)'); await p.waitForTimeout(200)
  await p.getByRole('button', { name: 'Weave this card next' }).click()
  await p.getByText('The weaver turns the block by hand to the card you chose. Card 5 comes next.').waitFor()
  await until(p, '!loom.running'); assert.deepEqual(await ask(p, '[loom.cardIndex, loom.pickCount, loom.phase]'), [4, 0, 0])
  await p.keyboard.press('n'); await until(p, 'loom.pickCount === 1')
  assert.equal(await ask(p, 'loom.cloth.at(loom.cloth.length - 1).cardIndex'), 4)
})

await check('punch, drag, cover, undo', async p => {
  await p.keyboard.press('e'); await p.waitForTimeout(500)
  await ask(p, `store.load({ ...store.deck, columns: 4, repeats: 2, cards: Array.from({ length: 20 }, () => ({ holes: new Uint8Array(4), shuttle: 0 })) })`)
  await p.waitForTimeout(200)
  const a = await holeAt(p, 0, 3), b = await holeAt(p, 0, 27)
  await p.mouse.click(a.x, a.y)
  assert.equal(await isHole(p, 0, 3), true)
  await p.mouse.move(a.x, a.y); await p.mouse.click(a.x, a.y)
  assert.equal(await isHole(p, 0, 3), false)
  await p.mouse.move(a.x, a.y); await p.mouse.down(); await p.mouse.move(b.x, b.y, { steps: 3 }); await p.mouse.up()
  for (const h of [3, 11, 19, 27]) assert.equal(await isHole(p, 0, h), true, `hook ${h}`)
  await p.keyboard.press('Control+z')
  assert.equal(await ask(p, 'store.deck.cards[0].holes.every(x => !x)'), true, 'one stroke is one undo')
  await p.keyboard.press('Control+y')
  assert.equal(await isHole(p, 0, 19), true)
})

await check('hover links cards, paper and hook', async p => {
  await p.keyboard.press('e'); await p.waitForTimeout(500)
  await ask(p, '(window.lit = [], ctx.hover.on(s => window.lit.push(s && s.hook)), 1)')
  const a = await holeAt(p, 0, 26)
  await p.mouse.move(a.x, a.y); await p.waitForTimeout(80)
  assert.deepEqual(await ask(p, 'ctx.hover.value'), { card: 0, hook: 26 })
  assert.match((await p.locator('.readout').textContent())!, /column 4, row 3 works hook 27, which holds threads 27, 427 and 827/)
})

await check('design tools: line, box, fill, select, move, copy, paste', async p => {
  await p.keyboard.press('e')
  await ask(p, `(editor.tab.value = 'design', store.load({ ...store.deck, columns: 4, repeats: 2, cards: Array.from({ length: 32 }, () => ({ holes: new Uint8Array(4), shuttle: 0 })) }))`)
  await p.waitForTimeout(500)
  const box = (await p.locator('.part-design canvas').boundingBox())!
  const c = await ask<number>(p, 'editor.design.c'), H = await ask<number>(p, 'editor.design.contentH()'), Y = await ask<number>(p, 'editor.design.pane.y')
  const at = (hook: number, card: number): [number, number] => [box.x + 46 + (hook + 0.5) * c, box.y + H - 56 - (card + 0.5) * c - Y]
  const drag = async (x0: number, y0: number, x1: number, y1: number) => { await p.mouse.move(...at(x0, y0)); await p.mouse.down(); await p.mouse.move(...at(x1, y1), { steps: 4 }); await p.mouse.up() }
  const count = () => ask<number>(p, 'store.deck.cards.reduce((n, k) => n + [...k.holes].reduce((m, b) => m + b.toString(2).replaceAll("0", "").length, 0), 0)')
  await p.keyboard.press('i'); await drag(2, 2, 9, 9); assert.equal(await count(), 8)
  await p.keyboard.press('Control+z'); assert.equal(await count(), 0)
  await p.keyboard.press('u'); await drag(4, 4, 7, 9); assert.equal(await count(), 24)
  await p.keyboard.press('v'); await drag(4, 4, 7, 9)
  assert.deepEqual(await ask(p, 'editor.design.sel.value'), { x0: 4, y0: 4, x1: 8, y1: 10 })
  await drag(5, 5, 15, 8)
  assert.equal(await isHole(p, 7, 14), true); assert.equal(await isHole(p, 4, 4), false); assert.equal(await count(), 24)
  await drag(15, 8, 16, 8); assert.equal(await count(), 24, 'moving twice leaves nothing behind')
  await p.keyboard.press('Control+c'); await p.mouse.move(...at(24, 20)); await p.keyboard.press('Control+v')
  assert.equal(await count(), 48); assert.equal(await isHole(p, 20, 24), true)
  await p.keyboard.press('Escape'); await p.keyboard.press('f')
  await p.mouse.click(...at(0, 0)); assert.equal(await count(), 32 * 32, 'fill')
})

await check('card operations: select, repeat, reverse, delete, reorder by drag, any number', async p => {
  await p.keyboard.press('e')
  await ask(p, `(editor.tab.value = 'cards', store.load({ ...store.deck, columns: 2, repeats: 2, cards: [1, 2, 3, 4].map(i => ({ holes: Uint8Array.of(i, 0), shuttle: 0 })) }), ctx.loom.setSpeed(36))`)
  await p.waitForTimeout(500)
  const ids = () => ask<number[]>(p, 'store.deck.cards.map(c => c.holes[0])')
  const box = (await p.locator('.part-cards canvas').boundingBox())!, step = await ask<number>(p, 'editor.cardsView.step')
  // smaller, so that all four are in the window
  await p.locator('.part-cards').getByRole('button', { name: 'Smaller' }).click()
  await p.locator('.part-cards').getByRole('button', { name: 'Smaller' }).click()
  const s = await ask<number>(p, 'editor.cardsView.step'); assert.ok(s < step)
  const num = (i: number): [number, number] => [box.x + 28, box.y + 20 + (i + 0.45) * s]
  await p.mouse.click(...num(1)); await p.keyboard.down('Shift'); await p.mouse.click(...num(2)); await p.keyboard.up('Shift')
  assert.deepEqual(await ask(p, 'ctx.cards.value'), { from: 1, to: 3 })
  await p.mouse.move(...num(1)); await p.mouse.down(); await p.mouse.move(box.x + 28, box.y + 20 + 4 * s, { steps: 5 }); await p.mouse.up()
  assert.deepEqual(await ids(), [1, 4, 2, 3])
  await p.locator('.selbar input').fill('3'); await p.getByRole('button', { name: 'Repeat' }).click()
  assert.deepEqual(await ids(), [1, 4, 2, 3, 2, 3, 2, 3])
  await p.getByRole('button', { name: 'Reverse the order' }).click()
  assert.deepEqual(await ids(), [1, 4, 3, 2, 3, 2, 3, 2])
  await p.getByRole('button', { name: 'Delete' }).click()
  assert.deepEqual(await ids(), [1, 4])
  await p.getByRole('button', { name: 'Set-up' }).click()
  const n = p.getByLabel('Number of cards', { exact: true }); await n.fill('12345'); await n.press('Enter')
  assert.equal((await ids()).length, 12345)
  await p.keyboard.press('Control+z'); assert.equal((await ids()).length, 2)
})

await check('run, edit while running, finished cloth stays', async p => {
  await p.keyboard.press('e')
  await ask(p, `(editor.tab.value = 'cards', store.load({ ...store.deck, columns: 2, repeats: 2, cards: Array.from({ length: 4 }, () => ({ holes: Uint8Array.of(1, 1), shuttle: 0 })) }))`)
  await p.waitForTimeout(400)
  await ask(p, 'loom.setSpeed(400)'); await p.keyboard.press('r')
  await until(p, 'loom.pickCount >= 6')
  const a = await holeAt(p, 0, 0); await p.mouse.click(a.x, a.y)
  assert.equal(await isHole(p, 0, 0), true)
  const at = await ask<number>(p, 'loom.pickCount')
  await until(p, `loom.pickCount >= ${at + 6}`)
  assert.equal(await ask(p, 'loom.running'), true)
  const first = await ask<number[]>(p, 'Array.from({ length: loom.cloth.length }, (_, i) => loom.cloth.at(i)).slice(-loom.clothStart).filter(q => q.cardIndex === 0).map(q => q.holes[0])')
  assert.equal(first[0], 1); assert.equal(first.at(-1), 0x81)
})

await check('weave by foot with mouse, keyboard', async p => {
  const b = (await p.locator('.treadle').boundingBox())!
  await p.mouse.move(b.x + 20, b.y + 20); await p.mouse.down(); await p.waitForTimeout(1500)
  assert.equal(await ask(p, 'loom.pickCount'), 0); assert.ok(await ask<number>(p, 'loom.phase') > 0.58)
  await p.mouse.up(); await until(p, 'loom.pickCount === 1 && !loom.running')
  for (let i = 0; i < 3; i++) { await p.keyboard.down(' '); await p.waitForTimeout(700); await p.keyboard.up(' '); await p.waitForTimeout(300) }
  await until(p, 'loom.pickCount === 4 && !loom.running')
  await p.getByRole('button', { name: 'One line' }).click(); await until(p, 'loom.pickCount === 5 && !loom.running')
  await p.keyboard.down(' '); await p.waitForTimeout(200); assert.equal(await ask(p, 'loom.footDownNow'), true, 'space is the treadle even after a click'); await p.keyboard.up(' ')
  await until(p, 'loom.pickCount === 6 && !loom.running')
  await p.locator('.run').focus(); await p.keyboard.press('Tab'); await p.keyboard.press('Shift+Tab'); await p.keyboard.press(' ')
  assert.equal(await ask(p, 'loom.running && !loom.byFoot'), true, 'a button reached with Tab still works with space')
})

await check('5000 and 20 000 cards stay smooth', async p => {
  await p.keyboard.press('e'); await p.waitForTimeout(400)
  for (const n of [5000, 20000]) {
    await ask(p, `(store.commit({ ...store.deck, cards: Array.from({ length: ${n} }, (_, i) => ({ holes: store.deck.cards[i % store.deck.cards.length].holes.slice(), shuttle: 0 })) }, 'many'), 1)`)
    await p.waitForTimeout(700)
    const r = await p.evaluate(async () => {
      const { store, editor } = (window as any).jacquard
      const cell = (h: number, c: number) => { const d = store.deck, cards = d.cards.slice(), holes = cards[c].holes.slice(); holes[h >> 3] ^= 0x80 >> (h & 7); cards[c] = { holes, shuttle: 0 }; return { ...d, cards } }
      const gaps: number[] = []; let last = performance.now(), work = 0
      for (let i = 0; i < 120; i++) {
        const t = performance.now(); store.commit(cell(i % 400, i * 37), 'x', 's'); editor.cardsView.pane.scrollBy(0, 900); editor.design.pane.scrollBy(0, -60); work = Math.max(work, performance.now() - t)
        await new Promise(q => requestAnimationFrame(q)); const now = performance.now(); gaps.push(now - last); last = now
      }
      gaps.sort((a, b) => a - b)
      return { median: gaps[60], p95: gaps[114], work, cards: store.deck.cards.length }
    })
    console.log(`      ${n} cards, editing and scrolling: median frame ${r.median.toFixed(1)} ms, 95 % under ${r.p95.toFixed(1)} ms, longest edit ${r.work.toFixed(1)} ms`)
    assert.equal(r.cards, n); assert.ok(r.median < 25, `median ${r.median}`)
  }
  await p.keyboard.press('End')
  await until(p, 'loom.pickCount >= 20000 && !loom.running', 20_000)
})

await check('the longest preset: 3200 cards, six shuttles', async p => {
  await p.keyboard.press('p'); await p.waitForTimeout(600)
  assert.equal(await p.locator('.swatch.broken').count(), 0)
  await p.locator('.swatch', { has: p.locator('[data-file="long-ribbon.deck.json"]') }).click()
  await until(p, 'store.deck.cards.length === 3200 && store.deck.shuttles.length === 6')
  await p.keyboard.press('e'); await ask(p, '(loom.setSpeed(2400), loom.run(), 1)'); await p.waitForTimeout(500)
  const gaps = await p.evaluate(async () => { const g: number[] = []; let last = performance.now(); for (let i = 0; i < 150; i++) { await new Promise(q => requestAnimationFrame(q)); const n = performance.now(); g.push(n - last); last = n } return g.sort((a, b) => a - b) })
  const s = await p.evaluate(() => { const q = (window as any).jacquard.stats; return { ui: q.ui / q.frames, tick: q.tick / q.frames } })
  console.log(`      weaving 2400 a minute with both views open: median frame ${gaps[75].toFixed(1)} ms, 95 % under ${gaps[142].toFixed(1)} ms; interface ${s.ui.toFixed(2)} ms, simulation ${s.tick.toFixed(3)} ms a frame`)
  assert.ok(s.ui < 6 && s.tick < 0.5)
  await p.keyboard.press('End'); await until(p, 'loom.cardIndex === 0 && !loom.running', 20_000)
  assert.equal(await ask(p, 'new Set(Array.from({ length: loom.cloth.length }, (_, i) => loom.cloth.at(i).color)).size'), 6)
})

await check('save, reopen, damaged file, autosave, link', async p => {
  await p.keyboard.press('e'); await p.waitForTimeout(300)
  await ask(p, `(store.commit({ ...store.deck, name: 'Étoile & co' }, 'x'), store.commit({ ...store.deck, cards: store.deck.cards.slice(0, 40) }, 'x'), 1)`)
  const want = await ask(p, 'store.deck.cards.map(c => [...c.holes].join()).join("|")')
  const [dl] = await Promise.all([p.waitForEvent('download'), p.keyboard.press('Control+s')])
  assert.equal(dl.suggestedFilename(), 'etoile-co.deck.json')
  const text = readFileSync(await dl.path(), 'utf-8')
  assert.equal(JSON.parse(text).cards.length, 40)
  const drop = (name: string, body: string) => p.evaluate(([n, b]) => { const t = new DataTransfer(); t.items.add(new File([b], n, { type: 'application/json' })); window.dispatchEvent(new DragEvent('drop', { dataTransfer: t, bubbles: true, cancelable: true })) }, [name, body])
  await drop('bad.json', text.replace('"columns": 50', '"columns": 51'))
  await p.getByText(/number of columns should be a whole number/i).waitFor()
  await ask(p, `(store.commit({ ...store.deck, cards: store.deck.cards.slice(0, 3) }, 'x'), 1)`)
  await drop('good.json', text); await until(p, 'store.deck.cards.length === 40')
  assert.equal(await ask(p, 'store.deck.cards.map(c => [...c.holes].join()).join("|")'), want)
  await p.waitForTimeout(1200); await p.reload(); await p.waitForFunction(() => 'jacquard' in window)
  assert.equal(await ask(p, 'store.deck.name'), 'Étoile & co')
  assert.equal(await ask(p, 'store.deck.cards.map(c => [...c.holes].join()).join("|")'), want)
  await p.keyboard.press('p'); await p.getByRole('button', { name: 'Copy a link' }).click(); await p.getByText('Link copied').waitFor()
  const link = await p.evaluate(() => navigator.clipboard.readText())
  console.log(`      link for 40 cards: ${link.length} characters`)
  const q = await p.context().newPage(); await q.goto(link); await q.waitForFunction(() => 'jacquard' in window)
  assert.equal(await ask(q, 'store.deck.cards.map(c => [...c.holes].join()).join("|")'), want)
})

await check('leaving at once still keeps the last hole; a link in the same window opens', async p => {
  await ask(p, `(store.commit({ ...store.deck, name: 'Last moment' }, 'x'), 1)`)
  await p.reload(); await p.waitForFunction(() => 'jacquard' in window)
  assert.equal(await ask(p, 'store.deck.name'), 'Last moment')
  await p.evaluate(() => { location.hash = 'deck=1broken' }); await p.getByText(/damaged or was cut short/).waitFor()
})

await check('a million cards', async p => {
  await p.keyboard.press('e'); await p.getByRole('button', { name: 'Set-up' }).click()
  const n = p.getByLabel('Number of cards', { exact: true }); await n.fill('1000000'); await n.press('Enter')
  assert.equal(await ask(p, 'store.deck.cards.length'), 1_000_000)
  await p.getByRole('button', { name: 'Both', exact: true }).click()
  await ask(p, '(editor.goTo(999999), 1)'); await p.waitForTimeout(500)
  const a = await holeAt(p, 999_999, 0); const was = await isHole(p, 999_999, 0); await p.mouse.click(a.x, a.y)
  assert.equal(await isHole(p, 999_999, 0), !was)
  await p.screenshot({ path: 'build/app/million.png' })
})

await check('storage full: says so and goes on', async p => {
  await p.evaluate(() => { Storage.prototype.setItem = () => { throw new DOMException('full', 'QuotaExceededError') } })
  await ask(p, `(store.commit({ ...store.deck, name: 'x' }, 'x'), 1)`)
  await p.getByText(/too large for the browser to remember/).waitFor()
  await p.keyboard.press('n'); await until(p, 'loom.pickCount === 1')
})

await check('text and picture become cards; tie down; warnings', async p => {
  await p.keyboard.press('p'); await p.getByRole('button', { name: /Weave words/ }).click()
  await p.getByLabel('Your words').fill('Lyon'); await p.waitForTimeout(400)
  await p.getByText('Tie long threads down').click(); await p.waitForTimeout(300)
  await p.getByRole('button', { name: 'Make the cards' }).click()
  assert.equal(await ask(p, 'store.deck.name'), 'Lyon')
  await p.keyboard.press('e'); await p.getByText(/would snag/).waitFor()
  await p.locator('.warnings').getByRole('button', { name: 'Tie down' }).click()
  await until(p, 'editor.report.warpFloats + editor.report.weftFloats === 0')
  await p.evaluate(async () => {
    const c = document.createElement('canvas'); c.width = 300; c.height = 200
    const g = c.getContext('2d')!, q = g.createLinearGradient(0, 0, 300, 0); q.addColorStop(0, '#000'); q.addColorStop(1, '#fff'); g.fillStyle = q; g.fillRect(0, 0, 300, 200)
    const b = await new Promise<Blob>(r => c.toBlob(x => r(x!))); const t = new DataTransfer(); t.items.add(new File([b], 'ramp.png', { type: 'image/png' }))
    window.dispatchEvent(new DragEvent('drop', { dataTransfer: t, bubbles: true, cancelable: true }))
  })
  await p.getByRole('button', { name: 'Shaded' }).click(); await p.waitForTimeout(500)
  await p.screenshot({ path: 'build/app/ramp.png' })
  await p.getByRole('button', { name: 'Make the cards' }).click()
  assert.equal(await ask(p, 'store.deck.name'), 'ramp')
  assert.equal(await ask(p, 'store.deck.cards.length'), Math.round(400 * 200 / 300))
  const share = (from: number) => ask<number>(p, `store.deck.cards.reduce((n, c) => n + [...c.holes.slice(${from}, ${from} + 10)].reduce((m, b) => m + b.toString(2).replaceAll('0', '').length, 0), 0)`)
  assert.ok(await share(0) > 2 * await share(40), 'dark side has more warp on top')
})

await check('whole cloth: see and save as PNG', async p => {
  await ask(p, '(loom.weave(120), 1)'); await until(p, 'loom.pickCount === 120')
  const lines = await ask<number>(p, 'loom.cloth.length')
  await p.keyboard.press('c')
  await p.getByRole('button', { name: 'All of it' }).click()
  const [small] = await Promise.all([p.waitForEvent('download'), (async () => { await p.getByRole('button', { name: 'Only what I wove' }).click(); await p.getByRole('button', { name: 'Save as a picture' }).click() })()])
  const mine = readFileSync(await small.path()), mv = new DataView(mine.buffer, mine.byteOffset)
  assert.equal(mv.getUint32(20) / (mv.getUint32(16) / await ask<number>(p, 'loom.ends')), 120, 'only my own lines')
  await p.getByRole('button', { name: 'All of it' }).click()
  const [dl] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Save as a picture' }).click()])
  const png = readFileSync(await dl.path()), v = new DataView(png.buffer, png.byteOffset)
  const w = v.getUint32(16), ends = await ask<number>(p, 'loom.ends')
  assert.equal(w % ends, 0); assert.equal(v.getUint32(20), lines * w / ends)
  assert.ok(inflateSync(png.subarray(png.indexOf('IDAT') + 4, png.length - 16)).length > 0)
})

await check('sound: starts after a gesture, plays each cue once, can be turned off', async p => {
  const rate = 8000, wav = new Uint8Array(44 + 800), v = new DataView(wav.buffer), put = (o: number, s: string) => [...s].forEach((c, i) => { wav[o + i] = c.charCodeAt(0) })
  put(0, 'RIFF'); v.setUint32(4, 836, true); put(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate, true); v.setUint16(32, 1, true); v.setUint16(34, 8, true); put(36, 'data'); v.setUint32(40, 800, true); wav.fill(128, 44)
  const cues = Object.fromEntries(['treadle', 'griffe-up', 'cylinder-turn', 'shuttle', 'griffe-down', 'beat', 'card-press'].map(c => [c, { files: ['x.wav'], gain: 1 }]))
  await p.route('**/audio/manifest.json', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify({ cues, ui: { punch: { files: ['x.wav'], gain: 1 } }, ambience: { file: 'x.wav', gain: 0.1, loopStart: 0, loopEnd: 0.1 }, music: { file: 'x.wav', gain: 0.1 } }) }))
  await p.route('**/audio/x.wav', r => r.fulfill({ contentType: 'audio/wav', body: Buffer.from(wav) }))
  await p.addInitScript(() => { (window as any).played = 0; const s = AudioBufferSourceNode.prototype.start; AudioBufferSourceNode.prototype.start = function (...a: any[]) { if (!this.loop) (window as any).played++; return s.apply(this, a as any) } })
  await p.reload(); await p.waitForFunction(() => 'jacquard' in window); await p.waitForTimeout(300)
  await p.getByRole('button', { name: 'Names of the parts' }).click(); await p.waitForTimeout(600)
  await p.keyboard.press('n'); await until(p, 'loom.pickCount === 1')
  assert.equal(await p.evaluate(() => (window as any).played), 7)
  await p.getByRole('button', { name: 'Sound' }).click(); await p.keyboard.press('n'); await until(p, 'loom.pickCount === 2')
  assert.equal(await p.evaluate(() => (window as any).played), 7)
})

await check('a slider keeps its own keys', async p => {
  await p.getByRole('slider', { name: 'Speed' }).focus(); await p.keyboard.press('End')
  assert.deepEqual(await ask(p, '[Math.round(loom.speed), loom.running]'), [2400, false])
  await p.keyboard.press('Home'); assert.equal(await ask(p, 'loom.speed'), 5)
})

await check('numbers: nothing is guessed; a new harness does not stop the loom', async p => {
  await p.keyboard.press('e'); await p.getByRole('button', { name: 'Set-up' }).click()
  const n = p.getByLabel('Number of cards', { exact: true })
  for (const bad of ['1e9', '-5', '12.5', 'ten', '99999999']) { await n.fill(bad); await n.press('Enter'); assert.equal(await p.locator('.wrong:visible').count(), 1, bad); assert.equal(await ask(p, 'store.deck.cards.length'), 480) }
  await n.fill('1 200'); await n.press('Enter'); assert.equal(await ask(p, 'store.deck.cards.length'), 1200); assert.equal(await p.locator('.wrong:visible').count(), 0)
  await ask(p, '(loom.run(), 1)'); const r = p.getByLabel('Times across the cloth', { exact: true }); await r.fill('2'); await r.press('Enter')
  assert.deepEqual(await ask(p, '[store.deck.repeats, loom.running]'), [2, true])
})

/** longest time the page stood still while f ran */
const stillness = async (p: Page, f: () => Promise<void>): Promise<number> => {
  await p.evaluate(() => { const w = window as any; w.gap = 0; w.watch = true; let last = performance.now(); const t = () => { const n = performance.now(); w.gap = Math.max(w.gap, n - last); last = n; if (w.watch) setTimeout(t) }; t() })
  await f()
  return p.evaluate(() => { (window as any).watch = false; return Math.round((window as any).gap) })
}
await check('many words: counted, limited, explained; the page keeps moving', async p => {
  await p.keyboard.press('p'); await p.getByRole('button', { name: /Weave words/ }).click()
  const words = p.getByLabel('Your words'), make = p.getByRole('button', { name: 'Make the cards' })
  await words.fill(Array.from({ length: 300 }, (_, i) => `ab${i % 10}`).join('\n'))
  await p.getByText(/This would need [\d,]+ cards\. The maker stops at 20,000/).waitFor(); assert.equal(await make.isDisabled(), true)
  const gap = await stillness(p, async () => { await words.fill(Array.from({ length: 60 }, (_, i) => `line ${i % 10}`).join('\n')); await p.waitForFunction(() => /cards of 50 columns/.test(document.querySelector('.mk .note[role=status]')!.textContent!), null, { timeout: 20_000 }) })
  console.log(`      60 lines, ${await p.locator('.mk .note[role=status]').textContent()} Longest standstill ${gap} ms`); assert.ok(gap < 700, `${gap} ms`)
  await words.fill('a very long line that nobody could ever read when it is woven only four hundred threads wide'); await p.getByText(/will be hard to read/).waitFor()
  await words.fill('Lyon'); await p.waitForFunction(() => !(document.querySelector('.mk .btn.primary') as HTMLButtonElement).disabled); await make.click()
  assert.equal(await ask(p, 'store.deck.name'), 'Lyon'); assert.equal(await ask(p, 'store.deck.preset'), undefined)
  assert.deepEqual(await ask(p, '[loom.cloth.at(loom.cloth.length - 1).holes[0], loom.cloth.at(loom.cloth.length - 2).holes[0]]'), [0x55, 0xaa], 'own patterns start on plain weave')
})

await check('pictures: a huge one does not hold the page; an empty one is explained', async p => {
  const drop = (w: number, h: number, paint: boolean) => p.evaluate(async ([w, h, paint]) => {
    const c = new OffscreenCanvas(w as number, h as number), g = c.getContext('2d')!
    if (paint) { g.fillStyle = '#fff'; g.fillRect(0, 0, w as number, h as number); g.fillStyle = '#123'; for (let i = 0; i < 400; i++) g.fillRect((i * 733) % (w as number), (i * 397) % (h as number), 300, 200) }
    const t = new DataTransfer(); t.items.add(new File([await c.convertToBlob({ type: 'image/png' })], 'p.png', { type: 'image/png' })); (window as any).drag = () => window.dispatchEvent(new DragEvent('drop', { dataTransfer: t, bubbles: true, cancelable: true }))
  }, [w, h, paint])
  await drop(8000, 6000, true)
  const gap = await stillness(p, async () => { await p.evaluate(() => (window as any).drag()); await p.waitForFunction(() => /300 cards of 50/.test(document.querySelector('.mk .note[role=status]')?.textContent ?? ''), null, { timeout: 30_000 }) })
  console.log(`      48 megapixels: longest standstill ${gap} ms`); assert.ok(gap < 500, `${gap} ms`)
  await p.keyboard.press('Escape'); await drop(200, 200, false); await p.evaluate(() => (window as any).drag())
  await p.getByText('This picture is completely transparent, so there is nothing to weave.').waitFor()
})

await check('the cloth is still there after a reload; a second window warns', async p => {
  await ask(p, '(loom.weave(90), 1)'); await until(p, 'loom.pickCount === 90 && !loom.running'); await p.waitForTimeout(500)
  const want = await ask(p, '[loom.pickCount, loom.cardIndex, loom.clothStart, loom.cloth.length]')
  await ask(p, `(store.commit({ ...store.deck, name: 'Mine' }, 'x'), 1)`); await p.waitForTimeout(1000)
  await p.reload(); await p.waitForFunction(() => 'jacquard' in window)
  assert.deepEqual(await ask(p, '[loom.pickCount, loom.cardIndex, loom.clothStart, loom.cloth.length]'), want)
  const q = await p.context().newPage(); await q.goto(p.url()); await q.waitForFunction(() => 'jacquard' in window)
  await ask(q, `(store.commit({ ...store.deck, name: 'Other' }, 'x'), 1)`)
  await p.getByText(/also open in another window/).waitFor()
})

await check('graphics lost: the loom waits and goes on', async p => {
  await p.keyboard.press('r'); await until(p, 'loom.running')
  await p.evaluate(() => (window as any).jacquard.onContext('lost')); await p.getByText('The picture was lost for a moment').waitFor(); assert.equal(await ask(p, 'loom.running'), false)
  await p.evaluate(() => (window as any).jacquard.onContext('restored')); assert.equal(await ask(p, 'loom.running'), true); assert.equal(await p.locator('.lost').isVisible(), false)
})

for (const size of [[1440, 900], [1024, 768], [390, 844], [844, 390], [667, 375]] as [number, number][]) await check(`nothing overlaps or is cut at ${size.join(' x ')}`, async p => {
  const touch = size[0] < 1000
  for (const state of ['shut', 'open', 'design']) {
    if (state !== 'shut') await ask(p, `(editor.open.value = true, editor.tab.value = '${state === 'design' ? 'design' : 'cards'}', 1)`)
    await p.waitForTimeout(600)
    const bad = await p.evaluate(() => {
      const box = (s: string) => { const e = document.querySelector<HTMLElement>(s); if (!e) return null; const r = e.getBoundingClientRect(); return r.width && getComputedStyle(e).visibility !== 'hidden' ? { s, l: r.left, t: r.top, r: r.right, b: r.bottom } : null }
      const list = ['.plate', '.views', '.corner', '.caption', '.bench', '.editor[data-open]'].map(box).filter(x => x !== null), out: string[] = []
      for (const a of list) { if (a.l < -1 || a.t < -1 || a.r > innerWidth + 1 || a.b > innerHeight + 1) out.push(`${a.s} leaves the window`); for (const b of list) if (a.s < b.s && a.l < b.r - 1 && b.l < a.r - 1 && a.t < b.b - 1 && b.t < a.b - 1 && !(b.s === '.editor[data-open]' && a.s === '.corner') && !(a.s === '.editor[data-open]' || b.s === '.editor[data-open]' ? [a.s, b.s].includes('.corner') : false)) out.push(`${a.s} over ${b.s}`) }
      const tools = box('.tools'), table = box('.editor[data-open]'); if (tools && table && innerHeight > 500 && tools.r > table.r) out.push('tools run off the edge')
      for (const e of document.querySelectorAll<HTMLElement>('.stages button, .tabs button, .treadle b, .plate .btn, .side span')) if (e.offsetWidth && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow !== 'visible') out.push(`cut: ${e.textContent}`)
      return out
    })
    assert.deepEqual(bad, [], state)
  }
  void touch
}, { size, touch: size[0] < 1000 })

await check('phone: tap punches, drag scrolls', async p => {
  await p.getByRole('button', { name: 'Punch' }).first().tap(); await p.waitForTimeout(600)
  const a = await holeAt(p, 0, 1), was = await isHole(p, 0, 1)
  await p.touchscreen.tap(a.x, a.y)
  assert.equal(await isHole(p, 0, 1), !was)
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no sideways overflow')
  const cdp = await p.context().newCDPSession(p), touch = (type: string, ...pts: [number, number][]) => cdp.send('Input.dispatchTouchEvent', { type: type as 'touchStart', touchPoints: pts.map(([x, y], id) => ({ x, y, id })) })
  const n = await ask<number>(p, 'store.deck.cards.length'), before = await ask(p, 'store.deck')
  await touch('touchStart', [200, 600]); for (let i = 1; i <= 8; i++) await touch('touchMove', [200, 600 - i * 20]); await touch('touchEnd')
  assert.ok(await ask<number>(p, 'editor.cardsView.pane.y') > 100, 'one finger scrolls the cards')
  assert.deepEqual(await ask(p, 'store.deck'), before, 'and punches nothing')
  const k = await ask<number>(p, 'editor.cardsView.k')
  await touch('touchStart', [150, 500], [250, 500]); for (let i = 1; i <= 8; i++) await touch('touchMove', [150 - i * 6, 500], [250 + i * 6, 500]); await touch('touchEnd')
  assert.ok(await ask<number>(p, 'editor.cardsView.k') > k * 1.5, 'two fingers zoom'); assert.equal(await ask(p, 'store.deck.cards.length'), n)
  const t = (await p.locator('.treadle').boundingBox())!
  await touch('touchStart', [t.x + 30, t.y + 30]); await p.waitForTimeout(1400); assert.equal(await ask(p, 'loom.footDownNow'), true); await touch('touchEnd')
  await until(p, 'loom.pickCount === 1')
}, { size: [390, 844], touch: true })

await check('the 3D loom starts without errors', async p => {
  await p.keyboard.press('r'); await until(p, 'loom.pickCount >= 1', 30_000)
  for (let i = 1; i <= 8; i++) { await p.keyboard.press(String(i)); await p.waitForTimeout(400) }
}, { query: '' })

/** Looks straight down on the finished cloth in the real picture and compares the colour in the middle of every crossing with what was woven. -> [crossings, wrong ones] */
const LOOK = `(async threads => {
  const { loom, ctx } = jacquard, s = ctx.scene, D = s.debug, pitch = loom.threadPitch / 1000, n = loom.ends, edge = 2, T = D.THREE, cv = document.getElementById('loom'), dir = D.dir, was = dir.update.bind(dir)
  loom.pause(); loom.scrub(.45); D.threads.setQuality(threads ? 2 : 0)
  dir.update = (...a) => { was(...a); const c = dir.cam; c.up.set(0, 0, -1); c.position.set(window.LX, 1.26, .1); c.lookAt(window.LX, 1, .1); c.up.set(0, 1, 0); c.fov = 40; c.near = .05; c.clearViewOffset(); c.updateProjectionMatrix(); c.updateMatrixWorld(true); dir.ap = 0 }
  let all = 0, bad = 0; const flat = document.createElement('canvas'); flat.width = cv.width; flat.height = cv.height; const g = flat.getContext('2d', { willReadFrequently: true })
  for (const x of [-.27, -.1, .1, .27]) {
    window.LX = x; for (let i = 0; i < 3; i++) s.render(.016)
    g.drawImage(cv, 0, 0); const px = g.getImageData(0, 0, cv.width, cv.height)
    for (let k = loom.pickCount - 1; k > loom.pickCount - 24; k--) for (let i = -edge; i < n + edge; i++) {
      const v = new T.Vector3((i + .5 - n / 2) * pitch, 1, (loom.pickCount + 1 - k - .5) * pitch).project(dir.cam); if (Math.abs(v.x) > .9 || Math.abs(v.y) > .9) continue
      const q = 4 * (Math.round((.5 - v.y / 2) * cv.height) * cv.width + Math.round((.5 + v.x / 2) * cv.width)), h = i < 0 || i >= n ? -1 : loom.hookOfEnd(i)
      const up = h < 0 ? ((i + k) % 2 + 2) % 2 === 0 : (loom.cloth.at(k - loom.clothStart).holes[h >> 3] & (128 >> (h & 7))) !== 0
      all++; if (px.data[q] > px.data[q + 2] !== up) bad++
    }
  }
  dir.update = was; D.threads.setQuality(D.q); return [all, bad]
})`
const look = (p: Page, threads: boolean): Promise<[number, number]> => p.evaluate(`${LOOK}(${threads})`) as Promise<[number, number]>
await check('real threads and the sheet show what was woven, also after opening the page again', async p => {
  for (const n of [5, 8, 1]) {
    await ask(p, `(store.load({ ...store.deck, preset: undefined, columns: 2, tie: 'straight', repeats: 7, warp: '#E3A93B', shuttles: [{ name: 'blue', color: '#1D3E73' }], cards: Array.from({ length: ${n} }, (_, k) => ({ holes: Uint8Array.from([(k * 97 + 45) & 255, (k * 61 + 178) & 255]), shuttle: 0 })) }, 'x'), loom.weave(31, .5), 1)`)
    await until(p, 'loom.pickCount >= 31'); await p.waitForTimeout(2000) // until the blending of the quick weaving has died away
    for (const threads of [true, false]) { const [all, wrong] = await look(p, threads); assert.ok(all > 2500, `only ${all} crossings seen`); assert.ok(wrong <= all * 0.002, `${n} cards, ${threads ? 'threads' : 'sheet'}: ${wrong} of ${all} crossings wrong`) }
  }
  const woven = await ask<number>(p, 'loom.pickCount'); await p.waitForTimeout(3000); await p.reload(); await p.waitForFunction(() => 'jacquard' in window, null, { timeout: 90_000 }); await p.waitForFunction(() => !document.getElementById('curtain'), null, { timeout: 20_000 })
  assert.equal(await ask(p, 'loom.pickCount'), woven); const [all, wrong] = await look(p, true); assert.ok(all > 2500 && wrong <= all * 0.002, `after opening again: ${wrong} of ${all} crossings wrong`)
}, { query: '' })

await check('graphics lost for real, at every stage of a line: the cloth comes back', async p => {
  await ask(p, "(hud.view.value = 'weaver', 1)"); await p.waitForTimeout(2500)
  const bright = async (): Promise<number> => p.evaluate(async s => {
    const i = new Image(); i.src = `data:image/png;base64,${s}`; await i.decode()
    const c = document.createElement('canvas'); c.width = 200; c.height = 120; const g = c.getContext('2d')!; g.drawImage(i, 560, 460, 200, 120, 0, 0, 200, 120)
    const d = g.getImageData(0, 0, 200, 120).data; let r = 0; for (let k = 0; k < d.length; k += 4) r += d[k] + d[k + 1] + d[k + 2]; return r / d.length * 4 / 3
  }, (await p.screenshot()).toString('base64'))
  for (const phase of [0, 0.4, 0.78, 0.95]) {
    await ask(p, `(loom.scrub(${phase}), 1)`); await p.waitForTimeout(400); const before = await bright()
    await p.evaluate(async () => { const x = (document.getElementById('loom') as HTMLCanvasElement).getContext('webgl2')!.getExtension('WEBGL_lose_context')!; x.loseContext(); await new Promise(q => setTimeout(q, 500)); x.restoreContext() })
    await p.waitForFunction(() => (document.querySelector('.lost') as HTMLElement).hidden, null, { timeout: 15_000 }); await p.waitForTimeout(1000)
    const after = await bright(); assert.ok(Math.abs(after - before) < 12, `phase ${phase}: brightness ${before.toFixed(0)} before, ${after.toFixed(0)} after`)
  }
}, { query: '' })

await browser.close()
await new Promise(r => server.httpServer.close(r))
console.log(bad ? `${bad} failed` : 'all passed')
process.exit(bad ? 1 : 0)
