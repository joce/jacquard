/** Small, lossless text form of a deck, for links and autosave. */
import type { Card, Deck } from './contract'
import { DeckError, deckFromObject, toHex } from './deck'

export async function pipe(data: Uint8Array, t: CompressionStream | DecompressionStream): Promise<Uint8Array> {
  const s = new Blob([data as BlobPart]).stream().pipeThrough(t as unknown as ReadableWritablePair<Uint8Array, Uint8Array>)
  return new Uint8Array(await new Response(s).arrayBuffer())
}
export function toBase64Url(b: Uint8Array): string {
  let s = ''
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000))
  return btoa(s).replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '')
}
export function fromBase64Url(s: string): Uint8Array {
  const bin = atob(s.replaceAll('-', '+').replaceAll('_', '/'))
  const out = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i)
  return out
}

/** XOR each card with the one `back` cards before. Satin repeats every 8 cards, so this leaves mostly zeros. */
function filter(cards: readonly Card[], C: number, back: number): Uint8Array {
  const out = new Uint8Array(cards.length * C)
  for (let i = 0; i < cards.length; i++) {
    const a = cards[i].holes, b = back && i >= back ? cards[i - back].holes : null
    for (let k = 0; k < C; k++) out[i * C + k] = b ? a[k] ^ b[k] : a[k]
  }
  return out
}

export async function packDeck(d: Deck): Promise<string> {
  const { cards, ...head } = d
  const n = cards.length, C = d.columns
  const uniform = cards.every(c => c.shuttle === 0)
  let best: Uint8Array | null = null
  for (const back of n > 3000 ? [8] : [0, 1, 8]) {
    const h = new TextEncoder().encode(`${JSON.stringify({ ...head, n, back, uniform })}\n`)
    const body = filter(cards, C, back)
    const all = new Uint8Array(h.length + (uniform ? 0 : n) + body.length)
    all.set(h)
    if (!uniform) for (let i = 0; i < n; i++) all[h.length + i] = cards[i].shuttle
    all.set(body, all.length - body.length)
    const z = await pipe(all, new CompressionStream('deflate-raw'))
    if (!best || z.length < best.length) best = z
  }
  return `1${toBase64Url(best!)}`
}

export async function unpackDeck(s: string): Promise<Deck> {
  try {
    if (s[0] !== '1') throw 0
    const all = await pipe(fromBase64Url(s.slice(1)), new DecompressionStream('deflate-raw'))
    const nl = all.indexOf(10)
    const { n, back, uniform, ...head } = JSON.parse(new TextDecoder().decode(all.subarray(0, nl)))
    const C = head.columns, at = nl + 1 + (uniform ? 0 : n)
    if (!Number.isInteger(n) || n < 1 || all.length !== at + n * C) throw 0
    const cards: { holes: string; shuttle: number }[] = []
    for (let i = 0; i < n; i++) {
      const h = all.subarray(at + i * C, at + (i + 1) * C)
      if (back && i >= back) for (let k = 0; k < C; k++) h[k] ^= all[at + (i - back) * C + k]
      cards.push({ holes: toHex(h), shuttle: uniform ? 0 : all[nl + 1 + i] })
    }
    return deckFromObject({ format: 'jacquard-deck', version: 1, ...head, cards })
  } catch (e) {
    if (e instanceof DeckError) throw e
    throw new DeckError('This link or saved pattern is damaged or was cut short.')
  }
}
