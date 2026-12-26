/** Deck model: making, reading, writing and checking decks. Cards and decks are immutable. */
import type { Card, Deck } from './contract'
import { endCount, maxRepeats, MAX_ENDS } from './tie'
import LOOM from '../../../shared/loom.json'

export const MAX_COLUMNS = LOOM.columns
export const DEFAULT_WARP = LOOM.palette.warpGold
export const DEFAULT_WEFT = LOOM.palette.weftBlue
export const MAX_SHUTTLES = 8

export const hasHole = (c: Card, hook: number): boolean => ((c.holes[hook >> 3] ?? 0) & (0x80 >> (hook & 7))) !== 0
export const isBlank = (c: Card): boolean => c.holes.every(b => b === 0)

export function blankCard(columns: number, shuttle = 0): Card {
  return { holes: new Uint8Array(columns), shuttle }
}

export function blankDeck(columns = MAX_COLUMNS, cards = 48, repeats?: number): Deck {
  const blank = blankCard(columns)
  return {
    name: 'New pattern', about: '', columns, tie: 'straight', repeats: repeats ?? Math.min(3, maxRepeats(columns, 'straight')),
    warp: DEFAULT_WARP, shuttles: [{ name: 'Raymond blue', color: DEFAULT_WEFT }],
    cards: Array.from({ length: Math.max(1, cards) }, () => blank),
  }
}

export function withHole(c: Card, hook: number, hole: boolean): Card {
  if (hasHole(c, hook) === hole) return c
  const holes = c.holes.slice()
  if (hole) holes[hook >> 3] |= 0x80 >> (hook & 7)
  else holes[hook >> 3] &= ~(0x80 >> (hook & 7))
  return { holes, shuttle: c.shuttle }
}

/** Is the cloth on the loom still valid after this change? A new harness means a new warp. */
export const sameHarness = (a: Deck, b: Deck): boolean =>
  a.columns === b.columns && a.tie === b.tie && a.repeats === b.repeats

const HEX = Array.from({ length: 256 }, (_, i) => i.toString(16).padStart(2, '0'))
export function toHex(b: Uint8Array): string {
  let s = ''
  for (let i = 0; i < b.length; i++) s += HEX[b[i]]
  return s
}

export function deckToJson(d: Deck): string {
  const head = {
    format: 'jacquard-deck', version: 1, name: d.name, about: d.about, columns: d.columns, tie: d.tie,
    repeats: d.repeats, warp: d.warp, shuttles: d.shuttles,
  }
  const cards = d.cards.map(c => (c.shuttle ? `{"holes":"${toHex(c.holes)}","shuttle":${c.shuttle}}` : `{"holes":"${toHex(c.holes)}"}`))
  return `${JSON.stringify(head, null, 1).slice(0, -2)},\n "cards": [\n${cards.join(',\n')}\n]\n}\n`
}

/** A message a person can act on. */
export class DeckError extends Error {}
const fail = (msg: string): never => { throw new DeckError(msg) }

function hexDigit(code: number): number {
  if (code >= 48 && code <= 57) return code - 48
  if (code >= 97 && code <= 102) return code - 87
  if (code >= 65 && code <= 70) return code - 55
  return -1
}

export function deckFromJson(text: string): Deck {
  let raw: unknown
  try { raw = JSON.parse(text) } catch { fail('This file is damaged or is not a card set: it could not be read as JSON.') }
  return deckFromObject(raw)
}

export function deckFromObject(raw: unknown): Deck {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) fail('This file does not contain a card set.')
  const o = raw as Record<string, unknown>
  if (o.format !== 'jacquard-deck') fail('This file is not a Jacquard card set. Its "format" should be "jacquard-deck".')
  if (o.version !== 1) fail(`This card set has version ${JSON.stringify(o.version)}. This loom reads version 1.`)
  const text = (k: string, max: number): string => {
    const v = o[k] ?? ''
    if (typeof v !== 'string') fail(`"${k}" should be text.`)
    return (v as string).slice(0, max)
  }
  const int = (v: unknown, what: string, lo: number, hi: number): number => {
    if (typeof v !== 'number' || !Number.isInteger(v) || v < lo || v > hi) fail(`${what} should be a whole number from ${lo} to ${hi}, but it is ${JSON.stringify(v)}.`)
    return v as number
  }
  const color = (v: unknown, what: string): string => {
    if (typeof v !== 'string' || !/^#[0-9a-f]{6}$/i.test(v)) fail(`${what} should be a colour such as #E3A93B, but it is ${JSON.stringify(v)}.`)
    return v as string
  }
  const columns = int(o.columns, 'The number of columns', 1, MAX_COLUMNS)
  if (o.tie !== 'straight' && o.tie !== 'point') fail(`"tie" should be "straight" or "point", but it is ${JSON.stringify(o.tie)}.`)
  const tie = o.tie as Deck['tie']
  const repeats = int(o.repeats, 'The number of repeats', 1, 9999)
  if (endCount({ columns, tie, repeats }) > MAX_ENDS)
    fail(`${repeats} repeats need ${endCount({ columns, tie, repeats })} threads across the cloth. This loom holds ${MAX_ENDS}; use ${maxRepeats(columns, tie)} repeats or fewer.`)
  const warp = color(o.warp, 'The warp colour')
  if (!Array.isArray(o.shuttles) || o.shuttles.length < 1 || o.shuttles.length > MAX_SHUTTLES) fail(`A card set needs 1 to ${MAX_SHUTTLES} shuttles.`)
  const shuttles = (o.shuttles as unknown[]).map((s, i) => {
    if (typeof s !== 'object' || s === null) fail(`Shuttle ${i + 1} should have a name and a colour.`)
    const q = s as Record<string, unknown>
    return { name: typeof q.name === 'string' && q.name ? q.name.slice(0, 60) : `Shuttle ${i + 1}`, color: color(q.color, `The colour of shuttle ${i + 1}`) }
  })
  if (!Array.isArray(o.cards) || o.cards.length < 1) fail('This card set has no cards. It needs at least one.')
  const known = new Map<string, Card>() // equal cards share memory
  const cards = (o.cards as unknown[]).map((c, i) => {
    if (typeof c !== 'object' || c === null) fail(`Card ${i + 1} is not readable.`)
    const q = c as Record<string, unknown>
    const shuttle = q.shuttle === undefined ? 0 : q.shuttle
    if (typeof shuttle !== 'number' || !Number.isInteger(shuttle) || shuttle < 0 || shuttle >= shuttles.length)
      fail(`Card ${i + 1} asks for shuttle number ${JSON.stringify(shuttle)}, but the set has shuttles 0 to ${shuttles.length - 1}.`)
    if (typeof q.holes !== 'string') fail(`Card ${i + 1} has no "holes".`)
    const h = q.holes as string
    if (h.length !== columns * 2) fail(`Card ${i + 1} describes ${h.length / 2} columns, but this set uses ${columns}.`)
    const key = `${shuttle}:${h}`
    let card = known.get(key)
    if (!card) {
      const holes = new Uint8Array(columns)
      for (let k = 0; k < columns; k++) {
        const a = hexDigit(h.charCodeAt(2 * k)), b = hexDigit(h.charCodeAt(2 * k + 1))
        if (a < 0 || b < 0) fail(`Card ${i + 1}, column ${k + 1}: "${h.slice(2 * k, 2 * k + 2)}" is not a pair of hex digits (0-9, a-f).`)
        holes[k] = a * 16 + b
      }
      card = { holes, shuttle: shuttle as number }
      known.set(key, card)
    }
    return card
  })
  const deck: Deck = { name: text('name', 80) || 'Untitled', about: text('about', 400), columns, tie, repeats, warp, shuttles, cards }
  if (typeof o.preset === 'string') deck.preset = o.preset.slice(0, 80)
  return deck
}
