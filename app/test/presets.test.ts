/// <reference types="node" />
import { readFileSync, readdirSync } from 'node:fs'
import { expect, test } from 'vitest'
import { deckFromJson, deckToJson } from '../src/core/deck'
import { Checker } from '../src/core/floats'
import { packDeck, unpackDeck } from '../src/core/pack'

const dir = '../shared/decks/'
const files = readdirSync(dir).filter(f => f.endsWith('.deck.json'))
const index = JSON.parse(readFileSync(`${dir}index.json`, 'utf-8')) as { file: string; cards: number; columns: number }[]

test('the index lists every preset', () => expect(index.map(p => p.file).sort()).toEqual(files.sort()))
test.each(files)('%s opens, holds together and survives saving', async f => {
  const d = deckFromJson(readFileSync(dir + f, 'utf-8'))
  expect(index.find(p => p.file === f)).toMatchObject({ cards: d.cards.length, columns: d.columns })
  expect(new Checker().check(d)).toMatchObject({ warpFloats: 0, weftFloats: 0, blankCards: 0, idleHooks: 0 })
  expect(deckFromJson(deckToJson(d))).toEqual(d)
  expect(await unpackDeck(await packDeck(d))).toEqual(d)
})
