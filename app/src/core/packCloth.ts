/** The cloth on the loom as short text, so that it survives a reload. Equal lines are stored once. */
import type { Deck, WovenPick } from './contract'
import { fromBase64Url, pipe, toBase64Url } from './pack'

/** lines kept: about 12 m of the finest cloth */
export const KEEP = 20_000
export interface SavedCloth { picks: WovenPick[]; mine: number; card: number }
const harness = (d: Deck): string => `${d.columns}/${d.tie}/${d.repeats}`

export async function packCloth(d: Deck, cloth: { length: number; at(i: number): WovenPick }, mine: number, card: number): Promise<string> {
  const n = Math.min(cloth.length, KEEP), from = cloth.length - n, C = d.columns
  const known = new Map<Uint8Array, number>(), lines: Uint8Array[] = [], colors: string[] = [], index = new Int32Array(n * 3)
  let lastLine = 0, lastCard = 0
  for (let i = 0; i < n; i++) {
    const p = cloth.at(from + i)
    let k = known.get(p.holes)
    if (k === undefined) { k = lines.length; known.set(p.holes, k); lines.push(p.holes) }
    let c = colors.indexOf(p.color)
    if (c < 0) { c = colors.length; colors.push(p.color) }
    index[i] = k - lastLine; index[n + i] = c * 256 + p.shuttle; index[2 * n + i] = p.cardIndex - lastCard // small steps pack well
    lastLine = k; lastCard = p.cardIndex
  }
  const head = new TextEncoder().encode(`${JSON.stringify({ v: 1, h: harness(d), n, lines: lines.length, colors, mine, card })}\n`)
  const at = head.length, all = new Uint8Array(at + index.byteLength + lines.length * C)
  all.set(head); all.set(new Uint8Array(index.buffer), at)
  lines.forEach((l, i) => all.set(l, at + index.byteLength + i * C))
  return toBase64Url(await pipe(all, new CompressionStream('deflate-raw')))
}

/** null when it does not belong to this loom, or is damaged: then the loom simply starts anew */
export async function unpackCloth(d: Deck, s: string): Promise<SavedCloth | null> {
  try {
    const all = await pipe(fromBase64Url(s), new DecompressionStream('deflate-raw')), at = all.indexOf(10) + 1
    const { v, h, n, lines, colors, mine, card } = JSON.parse(new TextDecoder().decode(all.subarray(0, at)))
    const C = d.columns
    if (v !== 1 || h !== harness(d) || all.length !== at + n * 12 + lines * C) return null
    const index = new Int32Array(all.slice(at, at + n * 12).buffer), body = at + n * 12
    const holes = Array.from({ length: lines }, (_, i) => all.slice(body + i * C, body + (i + 1) * C))
    const picks: WovenPick[] = []
    for (let i = 0, k = 0, c = 0; i < n; i++) {
      k += index[i]; c += index[2 * n + i]
      const q = index[n + i]
      if (!holes[k] || !colors[q >> 8]) return null
      picks.push({ holes: holes[k], shuttle: q & 255, color: colors[q >> 8], cardIndex: c })
    }
    return { picks, mine, card }
  } catch { return null }
}
