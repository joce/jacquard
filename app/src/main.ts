import './styles/main.css'
import type { Deck, SceneApi } from './core/contract'
import { damask } from './core/binding'
import { blankDeck } from './core/deck'
import { gridFrom, gridToCards } from './core/ops'
import { Loom } from './core/runtime'
import { DeckStore } from './core/store'
import { Sound } from './ui/audio'
import { makeSignals, prefs, type Ctx } from './ui/context'
import { clothSheet, helpSheet, makerSheet, openDeck, patternsSheet } from './ui/dialogs'
import type { Tool } from './ui/designView'
import { h } from './ui/dom'
import { Editor } from './ui/editor'
import { autosave, deckFromLink, keepCloth, lastCloth, lastDeck, watchOtherWindows, messageOf, pickFile, readDeckFile, saveDeck } from './ui/files'
import { Guide } from './ui/guide'
import { Hud } from './ui/hud'
import { icon } from './ui/icons'
import { isLow, isPhone, isSmall } from './ui/layout'
import { Labels } from './ui/labels'
import { loadPreset, presets } from './ui/presets'
import { Tryout } from './ui/tryout'
import { createStub } from './ui/sceneStub'
import { VIEWS } from './ui/words'

/** used only when no pattern file can be loaded */
function spareDeck(): Deck {
  const g = damask(gridFrom(80, 80, (x, y) => {
    const a = Math.atan2(y - 39.5, x - 39.5), r = Math.hypot(x - 39.5, y - 39.5)
    return (r < 22 + 12 * Math.cos(8 * a) && r > 6) || Math.hypot(Math.abs(x - 39.5) - 39.5, Math.abs(y - 39.5) - 39.5) < 9
  }))
  return { ...blankDeck(10, 1, 5), name: 'Eight petals', about: 'A small tied-down flower.', cards: gridToCards(g, 10) }
}

async function main(): Promise<void> {
  const query = new URLSearchParams(location.search)
  const app = document.getElementById('app')!
  let canvas = document.querySelector<HTMLCanvasElement>('#loom')!
  const curtain = document.getElementById('curtain')!, thread = curtain.querySelector<HTMLElement>('.thread i')!

  // ---- which cards are on the loom
  let trouble = ''
  let deck: Deck | null = null
  try { deck = await deckFromLink() } catch (e) { trouble = messageOf(e) }
  const returning = !deck && (deck = await lastDeck()) !== null
  const first = presets.find(p => p.file === 'flowers-and-leaves.deck.json') ?? presets[0]
  if (!deck && first) deck = await loadPreset(first.file).catch(() => null)
  const store = new DeckStore(deck ?? spareDeck())
  const loom = new Loom(store, undefined, true)
  const cloth = returning ? await lastCloth(store.deck) : null
  if (cloth) loom.restoreCloth(cloth.picks, cloth.mine, cloth.card)
  loom.instantWind = matchMedia('(prefers-reduced-motion: reduce)').matches

  // ---- shared context
  const toasts = h('div.toasts', { role: 'status', 'aria-live': 'polite' })
  const live = h('div.sr', { 'aria-live': 'assertive' })
  const sound = new Sound(loom)
  let scene: SceneApi = createStub()
  const ctx: Ctx = {
    store, loom, ...makeSignals(),
    get scene() { return scene }, set scene(s) { scene = s },
    toast(text, action) {
      const t: HTMLElement = h('div.toast', null, h('span', null, text), action ? h('button.link', { type: 'button', onclick: () => { action.run(); t.remove() } }, action.label) : null)
      while (toasts.childElementCount > 1) toasts.firstChild!.remove()
      const host = [...document.querySelectorAll('dialog[open]')].at(-1) ?? app
      if (toasts.parentElement !== host) host.append(toasts)
      toasts.append(t)
      setTimeout(() => t.remove(), action ? 7000 : 4200)
    },
    say(text) { live.textContent = text },
    sound(n) { sound.play(n) },
  }

  // ---- interface
  const patterns = (): void => patternsSheet(ctx, () => tryout.start(), () => { editor.open.value = true; editor.tab.value = isSmall() ? 'cards' : 'both' })
  const editor = new Editor(ctx, { onPatterns: patterns })
  const hud = new Hud(ctx, sound, {
    onPatterns: patterns, onEditor: () => { editor.open.value = !editor.open.value }, onCloth: () => clothSheet(ctx),
    onHelp: () => helpSheet(() => guide.start()), onHide: () => bare(!app.classList.contains('bare')), editorOpen: editor.open,
  })
  const tryout = new Tryout(ctx, editor, hud.view)
  const guide = new Guide(ctx, editor, hud, hud.view, () => tryout.start(true))
  const labels = new Labels(ctx, hud.showLabels, canvas)
  const back = h('button.unhide', { type: 'button', onclick: () => bare(false) }, 'Show the controls')
  const bare = (on: boolean): void => { app.classList.toggle('bare', on); layout(); if (on) ctx.say('Controls hidden. Press H to bring them back.') }
  app.append(labels.el, hud.plate, hud.corner, hud.views, hud.caption, hud.legend, editor.el, hud.bench, guide.el, tryout.el, guide.ring, labels.tip, back, toasts, live)
  autosave(ctx, () => guide.active); keepCloth(ctx, () => guide.active); watchOtherWindows(ctx)

  ctx.hover.on(s => { if (!guide.active) scene.highlightHook(s ? s.hook : null) })

  // ---- size, and how much of the window the panels cover
  const layout = (): void => {
    const W = innerWidth, H = innerHeight
    scene.resize(W, H, Math.min(2, devicePixelRatio || 1))
    const hidden = app.classList.contains('bare'), phone = isPhone()
    const rect = (e: Element): DOMRect => e.getBoundingClientRect()
    const benchTop = hidden ? H : rect(hud.bench).top
    if (!hidden) document.documentElement.style.setProperty('--bench-h', `${Math.round(H - benchTop - (isSmall() ? 0 : 12))}px`)
    const cap = rect(hud.caption), capTop = cap.height ? Math.min(benchTop, cap.top) : benchTop // no height = not shown
    const open = !hidden && editor.open.value, v = rect(hud.views), flat = v.width > v.height // a row along the top, or a column at the side
    scene.setInsets({
      left: hidden || flat ? 0 : rect(hud.views).right + 8,
      right: !open || phone ? 0 : isLow() ? W - rect(editor.el).left : editor.width.value + 20,
      top: hidden ? 0 : isLow() ? 52 : guide.active || !tryout.el.hidden ? Math.max(rect(guide.el).bottom, rect(tryout.el).bottom) : flat ? rect(hud.views).bottom : 0,
      bottom: H - (open && phone ? Math.min(rect(editor.el).top, benchTop) : capTop),
    })
    app.classList.toggle('table-open', editor.open.value)
  }
  let settle = 0
  const relayout = (): void => { layout(); clearTimeout(settle); settle = window.setTimeout(layout, 320) }
  addEventListener('resize', relayout)
  hud.view.on(relayout); editor.open.on(relayout); editor.width.on(relayout); hud.showCaption.on(relayout)
  new ResizeObserver(relayout).observe(hud.bench)
  guide.onstep = tryout.onnote = relayout

  // ---- the graphics card gave up: hold the loom still, say so, and go on when it is back
  let wasRunning = false, patience = 0
  const again = h('button.link', { type: 'button', hidden: true, onclick: () => location.reload() }, 'Load again')
  const lost = h('p.lost', { role: 'status', hidden: true }, 'The picture was lost for a moment. The loom waits until it is back. ', again)
  app.append(lost)
  const onContext = (state: 'lost' | 'restored'): void => {
    clearTimeout(patience)
    if (state === 'lost') {
      if (lost.hidden) wasRunning = loom.running && !loom.byFoot
      loom.pause()
      patience = window.setTimeout(() => { again.hidden = false }, 5000)
    } else if (wasRunning) { wasRunning = false; loom.run() }
    lost.hidden = state !== 'lost'; again.hidden = true
  }

  // ---- the 3D loom, or the plain one if that fails
  const attach = (): void => { labels.attach(); scene.setClothFace(hud.under.value ? 'under' : 'upper'); scene.setView(hud.view.value); layout() }
  const modules = import.meta.glob<{ createScene(): SceneApi }>('./scene/index.ts')
  const progress = (f: number): void => { thread.style.transform = `scaleX(${f})` }
  const load = modules['./scene/index.ts']
  let plain = query.has('stub') || !load
  if (!plain) {
    try {
      const made = (await load()).createScene()
      made.resize(innerWidth, innerHeight, Math.min(2, devicePixelRatio || 1))
      made.onContext?.(onContext)
      await made.load(canvas, loom, progress)
      scene = made
    } catch (e) {
      console.error('The 3D loom could not start:', e)
      plain = true
      const fresh = canvas.cloneNode() as HTMLCanvasElement // the old one may already belong to WebGL
      canvas.replaceWith(fresh); canvas = fresh
      ctx.toast('The 3D loom could not start here, so you see a plain drawing. Everything else works.')
    }
  }
  if (plain) await scene.load(canvas, loom, progress)
  attach()

  // ---- time
  let last = performance.now()
  const stats = { frames: 0, worst: 0, ui: 0, tick: 0 }
  const frame = (now: number): void => {
    const real = Math.max(0, (now - last) / 1000), dt = Math.min(0.1, real) // after a pause of the page, do not jump
    stats.worst = Math.max(stats.worst, now - last); stats.frames++
    last = now
    const a = performance.now()
    loom.tick(dt)
    const b = performance.now()
    scene.render(real)
    if (scene.view !== hud.view.value) hud.view.value = scene.view // the person took hold of the camera
    const c = performance.now()
    hud.frame(dt); editor.frame(dt); labels.frame(); guide.frame()
    stats.tick += b - a; stats.ui += performance.now() - c
    requestAnimationFrame(frame)
  }
  requestAnimationFrame(frame)
  curtain.classList.add('up')
  setTimeout(() => curtain.remove(), 1200)
  if (trouble) ctx.toast(trouble)

  // ---- first visit
  if (!returning && !prefs.get('seen', false) && !query.has('quiet')) {
    const leave = (): void => { prefs.set('seen', true); hello.remove(); app.classList.remove('greeting'); relayout() }
    const way = (ic: string, title: string, text: string, go: () => void): HTMLElement =>
      h('button.make', { type: 'button', onclick: () => { leave(); go() } }, icon(ic), h('span', null, h('b', null, title), h('small', null, text)))
    const hello = h('section.hello', { 'aria-label': 'Welcome' },
      h('h2', null, 'The loom is ready'),
      h('p', null, `${store.deck.cards.length} cards hang beside it. Each hole lifts a thread. Each card weaves one line.`),
      h('div.ways', null,
        way('run', 'Watch it weave', 'The flowers are set up. Just start.', () => loom.run()),
        way('cards', 'Punch my own cards', 'A small empty set. See each hole in the cloth at once.', () => tryout.start()),
        way('help', 'Show me how', 'One hole, one thread, in one minute.', () => guide.start())))
    app.append(hello); app.classList.add('greeting'); relayout()
    hello.querySelector<HTMLElement>('.make')!.focus({ preventScroll: true })
    // the machine is alive while one chooses; taking the treadle or a control is a choice too
    const alive = !matchMedia('(prefers-reduced-motion: reduce)').matches
    if (alive) loom.run()
    scene.opening()
    const off = loom.on('change', () => { if (loom.byFoot || loom.hurrying || loom.running !== alive) { off(); leave() } })
    let woven = 0
    const off2 = loom.on('pick', () => {
      if (hello.isConnected || ++woven > 4) return
      if (woven === 4 && !guide.active && !tryout.active && !loom.byFoot && !loom.hurrying && loom.speed < 60) ctx.toast('To see the pattern grow, turn the speed up.', { label: 'Faster', run: () => loom.setSpeed(600) })
      if (woven >= 4) off2()
    })
  }

  // ---- small sounds of the interface
  hud.under.on(() => sound.play('turn-over'))
  document.addEventListener('click', e => {
    const b = (e.target as Element).closest?.('button')
    if (b && !b.closest('.treadle, .run')) sound.play('click')
  })

  // ---- keyboard
  let tabbed = false
  const byTab = (on: boolean): void => { tabbed = on; app.classList.toggle('tabbed', on) }
  addEventListener('keydown', e => { if (e.key === 'Tab') byTab(true) }, true)
  addEventListener('pointerdown', () => byTab(false), true)
  const typing = (t: EventTarget | null): boolean => t instanceof HTMLElement && (t.isContentEditable || t instanceof HTMLTextAreaElement || (t instanceof HTMLInputElement && !['range', 'checkbox', 'color'].includes(t.type)))
  const tools: Record<string, Tool> = { b: 'pencil', i: 'line', u: 'rectfill', o: 'ovalfill', f: 'fill', v: 'select', g: 'hand' }
  /** these belong to a slider that has the focus */
  const slides = (e: KeyboardEvent): boolean => e.target instanceof HTMLInputElement && e.target.type === 'range' && /^(Arrow|Home$|End$|Page)/.test(e.key)
  addEventListener('keydown', e => {
    if (document.querySelector('dialog[open]') || typing(e.target) || slides(e)) return
    const k = e.key.toLowerCase(), d = editor.design, table = editor.open.value && editor.tab.value !== 'setup'
    if (e.ctrlKey || e.metaKey) {
      const run: Record<string, () => void | boolean> = {
        z: () => (e.shiftKey ? editor.redo() : editor.undo()), y: () => editor.redo(),
        s: () => { saveDeck(store.deck); ctx.toast('Card set saved to your downloads.') },
        o: () => void pickFile('.json,application/json').then(f => f && openFile(f)),
        a: () => (table && editor.tab.value !== 'cards' ? d.selectAll() : false),
        c: () => (table ? d.copy() : false), x: () => (table ? d.cut() : false), v: () => (table ? d.paste() : false),
      }
      if (run[k] && run[k]() !== false) e.preventDefault()
      return
    }
    if (e.altKey) return
    if (k === ' ') {
      // Space belongs to the weaver's foot, except on a control reached with the keyboard
      const t = e.target as HTMLElement
      if (tabbed && t.matches?.('button, input') && !t.closest('.pane')) return
      e.preventDefault()
      if (!e.repeat) hud.press()
      return
    }
    if (e.repeat && !['[', ']'].includes(k)) return
    const view = /^[1-8]$/.test(k) ? VIEWS[+k - 1] : null
    const run: Record<string, () => void> = {
      r: () => loom.toggle(), n: () => loom.onePick(), end: () => loom.finishSet(), '[': () => loom.setSpeed(loom.speed / 1.25), ']': () => loom.setSpeed(loom.speed * 1.25),
      t: () => { hud.under.value = !hud.under.value }, c: () => clothSheet(ctx), e: () => { editor.open.value = !editor.open.value }, p: patterns,
      l: () => { hud.showLabels.value = !hud.showLabels.value }, m: () => { sound.on.value = !sound.on.value }, h: () => bare(!app.classList.contains('bare')),
      '?': () => helpSheet(() => guide.start()),
      delete: () => { if (!d.erase()) editor.deleteSelected() },
      escape: () => { if (app.classList.contains('bare')) bare(false); else if (d.sel.value) d.sel.value = null; else ctx.cards.value = null },
    }
    if (view) { hud.view.value = view.id; e.preventDefault() }
    else if (run[k]) { run[k](); e.preventDefault() }
    else if (table && tools[k]) { d.tool.value = tools[k]; e.preventDefault() }
  })
  addEventListener('keyup', e => { if (e.key === ' ') { if (loom.footDownNow) e.preventDefault(); hud.release() } })
  addEventListener('blur', () => hud.release())

  // ---- a link pasted into the same window
  addEventListener('hashchange', () => { deckFromLink().then(d => { if (d) openDeck(ctx, d, 'opening a link') }, e => ctx.toast(messageOf(e))) })

  // ---- files dropped or pasted anywhere
  addEventListener('paste', e => { const f = e.clipboardData?.files[0]; if (f && !document.querySelector('dialog[open]')) void openFile(f) })
  const openFile = async (f: File): Promise<void> => {
    if (f.type.startsWith('image/')) { makerSheet(ctx, 'image', f); return }
    try { openDeck(ctx, await readDeckFile(f), 'opening a file') } catch (e) { ctx.toast(messageOf(e)) }
  }
  addEventListener('dragover', e => e.preventDefault())
  addEventListener('drop', e => { e.preventDefault(); const f = e.dataTransfer?.files[0]; if (f) void openFile(f) })

  // for the end-to-end checks
  Object.assign(window, { jacquard: { store, loom, editor, hud, ctx, stats, guide, tryout, onContext } })
}

void main()
