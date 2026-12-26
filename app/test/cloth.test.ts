/// <reference types="node" />
import { inflateSync } from 'node:zlib'
import { expect, test } from 'vitest'
import { clothImage, rgb } from '../src/core/cloth'
import { encodePng } from '../src/core/png'
import { blankDeck, hasHole } from '../src/core/deck'
import { hookOfEnd } from '../src/core/tie'
import { randomDeck } from './helpers'

test.each([1, 4])('saved PNG shows exactly the cards, scale %i', async s => {
  const d = randomDeck(2, 9, 2, { tie: 'point', repeats: 2 })
  const picks = d.cards.map((c, i) => ({ holes: c.holes, shuttle: 0, color: d.shuttles[0].color, cardIndex: i }))
  for (const face of ['upper', 'under'] as const) {
    const img = clothImage(d, { length: 9, at: i => picks[i] }, { scale: s, face })
    const png = new Uint8Array(await (await encodePng(img)).arrayBuffer())
    const v = new DataView(png.buffer)
    const w = v.getUint32(16), h = v.getUint32(20), bits = png[24]
    let at = 33, idat = new Uint8Array(), plte = new Uint8Array()
    while (at < png.length) {
      const n = v.getUint32(at), t = String.fromCharCode(...png.subarray(at + 4, at + 8))
      if (t === 'IDAT') idat = png.slice(at + 8, at + 8 + n)
      if (t === 'PLTE') plte = png.slice(at + 8, at + 8 + n)
      at += 12 + n
    }
    const raw = inflateSync(idat), line = Math.ceil((w * bits) / 8) + 1
    expect(raw.length).toBe(line * h)
    const E = w / s, m = Math.floor(s / 2), warp = rgb(d.warp)
    for (let e = 0; e < E; e++) for (let p = 0; p < 9; p++) {
      const x = e * s + m, y = h - 1 - (p * s + m)
      const byte = raw[y * line + 1 + Math.floor((x * bits) / 8)]
      const idx = (byte >> (8 - bits - ((x * bits) % 8))) & ((1 << bits) - 1)
      const isWarp = Math.abs(plte[idx * 3] - warp[0]) < 40
      const hole = hasHole(d.cards[p], hookOfEnd(d, face === 'under' ? E - 1 - e : e))
      if (isWarp !== (face === 'upper' ? hole : !hole)) throw new Error(`${face} thread ${e} pick ${p}`)
    }
  }
  expect(blankDeck().cards.length).toBe(48)
})
