/** Ready-made patterns from shared/decks. New files appear by themselves; each is fetched only when needed. */
import type { Deck } from '../core/contract'
import { deckFromJson } from '../core/deck'

const urls = import.meta.glob('../../../shared/decks/*.deck.json', { query: '?url', import: 'default', eager: true }) as Record<string, string>
const index = import.meta.glob('../../../shared/decks/index.json', { import: 'default', eager: true }) as Record<string, Preset[]>

export interface Preset { file: string; name: string; about: string; cards: number; columns: number }
const base = (p: string): string => p.slice(p.lastIndexOf('/') + 1)
const urlOf = new Map(Object.entries(urls).map(([p, u]) => [base(p), u]))
const listed = (Object.values(index)[0] ?? []).filter(p => urlOf.has(p.file))
export const presets: Preset[] = [
  ...listed,
  ...[...urlOf.keys()].filter(f => !listed.some(p => p.file === f)).map(file => ({ file, name: file.replace('.deck.json', '').replaceAll('-', ' '), about: '', cards: 0, columns: 0 })),
]

const loaded = new Map<string, Promise<Deck>>()
export function loadPreset(file: string): Promise<Deck> {
  let p = loaded.get(file)
  if (!p) {
    p = fetch(urlOf.get(file)!).then(r => { if (!r.ok) throw new Error(`The pattern could not be loaded (${r.status}).`); return r.text() }).then(t => ({ ...deckFromJson(t), preset: file }))
    p.catch(() => loaded.delete(file))
    loaded.set(file, p)
  }
  return p
}
