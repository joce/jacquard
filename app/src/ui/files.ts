/** Opening, saving, links and autosave. */
import type { Deck } from '../core/contract'
import { DeckError, deckFromJson, deckToJson } from '../core/deck'
import { packDeck, unpackDeck } from '../core/pack'
import { packCloth, unpackCloth, type SavedCloth } from '../core/packCloth'
import type { Ctx } from './context'
import { debounce } from './dom'

export const LINK_LIMIT = 16_000
const KEY = 'jacquard.deck'

export function download(blob: Blob, name: string): void {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name
  document.body.append(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 60_000)
}
export const slug = (s: string): string => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'pattern'

export function saveDeck(d: Deck): void { download(new Blob([deckToJson(d)], { type: 'application/json' }), `${slug(d.name)}.deck.json`) }

export function pickFile(accept: string): Promise<File | null> {
  return new Promise(res => {
    const i = document.createElement('input')
    i.type = 'file'; i.accept = accept
    i.onchange = () => res(i.files?.[0] ?? null)
    i.oncancel = () => res(null)
    i.click()
  })
}
export const messageOf = (e: unknown): string => (e instanceof DeckError || e instanceof Error ? e.message : 'Something went wrong.')
export async function readDeckFile(f: File): Promise<Deck> {
  if (f.size > 200e6) throw new DeckError('This file is larger than 200 MB, too large to be a card set.')
  return deckFromJson(await f.text())
}

export async function copyLink(ctx: Ctx): Promise<void> {
  const packed = await packDeck(ctx.store.deck)
  if (packed.length > LINK_LIMIT) { ctx.toast('This set is too large for a link. Save it as a file and send that.', { label: 'Save file', run: () => saveDeck(ctx.store.deck) }); return }
  const url = `${location.href.split('#')[0]}#deck=${packed}`
  try { await navigator.clipboard.writeText(url); ctx.toast('Link copied. It holds the whole card set.') }
  catch { history.replaceState(null, '', url); ctx.toast('The link is now in the address bar. Copy it from there.') }
}
export async function deckFromLink(): Promise<Deck | null> {
  const m = /[#&]deck=([\w-]+)/.exec(location.hash)
  if (!m) return null
  try { return await unpackDeck(m[1]) } finally { history.replaceState(null, '', location.pathname + location.search) }
}

/** Keeps the present set in this browser. Large sets are compressed; when there is no room, says so once. */
export function autosave(ctx: Ctx, practising: () => boolean): void {
  let told = false, turn = 0, unsaved = false
  const tooLarge = (): void => {
    try { localStorage.removeItem(KEY) } catch { /* storage is off */ }
    if (!told) ctx.toast('This set is too large for the browser to remember. Save it as a file to keep it.', { label: 'Save file', run: () => saveDeck(ctx.store.deck) })
    told = true
  }
  const save = debounce(700, async () => {
    if (practising()) return // the practice cards are not the visitor's set
    const mine = ++turn
    if (ctx.store.deck.cards.length * ctx.store.deck.columns > 30e6) { tooLarge(); return }
    const s = await packDeck(ctx.store.deck)
    if (mine !== turn) return
    try { localStorage.setItem(KEY, s); told = unsaved = false } catch { tooLarge() }
  })
  ctx.store.on(() => { unsaved = true; save() })
  // leaving the page gives no time to compress: write it plainly if it is small
  addEventListener('pagehide', () => {
    if (!unsaved || practising() || ctx.store.deck.cards.length * ctx.store.deck.columns > 1e6) return
    try { localStorage.setItem(KEY, deckToJson(ctx.store.deck)) } catch { /* the last full save stays */ }
  })
  document.addEventListener('visibilitychange', () => { if (document.hidden && unsaved) save.now() })
}
/** The cloth too, when there is room for it. Written while the loom rests, now and then while it runs, and when the page is left. */
const CLOTH = 'jacquard.cloth'
export function keepCloth(ctx: Ctx, practising: () => boolean): void {
  const { loom, store } = ctx
  let saved = '', busy = false, piece = 0
  const save = async (): Promise<void> => {
    const key = `${loom.pickCount}/${loom.cardIndex}/${loom.clothStart}`
    if (practising() || busy || key === saved || loom.pickCount === 0) return
    busy = true
    const mine = piece
    try {
      const s = await packCloth(store.deck, loom.cloth, loom.pickCount, loom.cardIndex)
      if (mine === piece) { localStorage.setItem(CLOTH, s); saved = key } // else it was cut off meanwhile
    } catch { try { localStorage.removeItem(CLOTH) } catch { /* storage is off */ } }
    busy = false
  }
  loom.on('cloth-cleared', () => { piece++; saved = ''; try { localStorage.removeItem(CLOTH) } catch { /* storage is off */ } })
  loom.on('change', () => { if (!loom.running) void save() })
  setInterval(() => { if (loom.running) void save() }, 8000)
  document.addEventListener('visibilitychange', () => { if (document.hidden) void save() })
}
export async function lastCloth(d: Deck): Promise<SavedCloth | null> {
  try { const s = localStorage.getItem(CLOTH); return s ? await unpackCloth(d, s) : null } catch { return null }
}
/** Two windows with the same loom would overwrite each other's cards without a word. */
export function watchOtherWindows(ctx: Ctx): void {
  let told = false
  addEventListener('storage', e => {
    if (e.key !== KEY || told || !e.newValue) return
    told = true
    ctx.toast('This loom is also open in another window, and its cards were changed there. The window you change last is the one that is remembered.')
  })
}
export async function lastDeck(): Promise<Deck | null> {
  try { const s = localStorage.getItem(KEY); return !s ? null : s[0] === '{' ? deckFromJson(s) : await unpackDeck(s) } catch { return null }
}
