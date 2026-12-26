/** Patterns, text and pictures to cards, the whole cloth, help. */
import type { Deck } from '../core/contract'
import { clothImage } from '../core/cloth'
import { DEFAULT_WARP, blankDeck } from '../core/deck'
import { damask } from '../core/binding'
import { gridFrom, gridToCards } from '../core/ops'
import type { MakeDone, MakeJob } from '../core/maker.worker'
import type { PictureOptions } from '../core/picture'
import { encodePng } from '../core/png'
import { endTable, maxRepeats } from '../core/tie'
import type { Ctx } from './context'
import { clear, debounce, fmt, h, plural, setText } from './dom'
import { copyLink, download, messageOf, pickFile, readDeckFile, saveDeck, slug } from './files'
import { lengthWords } from './hud'
import { icon } from './icons'
import { Pane } from './pane'
import { loadPreset, presets } from './presets'
import { drawCloth } from './thumb'
import { HAND_WORK } from './words'
import { SquarePainter, pixel } from './weavePaint'
import { choices, iconButton, numberField, sheet, slider } from './widgets'

export function openDeck(ctx: Ctx, d: Deck, label: string, note = true): void {
  ctx.store.load(d, label)
  if (note) ctx.toast(`${d.name} is on the loom.`, { label: 'Undo', run: () => ctx.store.undo() })
}

// ---------------------------------------------------------------- patterns
export function patternsSheet(ctx: Ctx, onOwn: () => void, onNew: () => void): void {
  const done = (): void => d.close()
  const use = async (get: () => Promise<Deck> | Deck, label: string): Promise<void> => {
    try { const deck = await get(); openDeck(ctx, deck, label); done() } catch (e) { ctx.toast(messageOf(e)) }
  }
  const make = (ic: string, title: string, text: string, run: () => void): HTMLElement =>
    h('button.make', { type: 'button', onclick: run }, icon(ic), h('span', null, h('b', null, title), h('small', null, text)))
  const seen = new IntersectionObserver(es => {
    for (const e of es) if (e.isIntersecting) {
      seen.unobserve(e.target)
      const c = e.target as HTMLCanvasElement
      loadPreset(c.dataset.file!).then(deck => drawCloth(c, deck, c.clientWidth, c.clientHeight, { loop: true })).catch(() => { c.parentElement?.classList.add('broken') })
    }
  })
  const gallery = h('div.gallery', null, presets.map(p => {
    const c = h('canvas', { 'aria-hidden': 'true' })
    c.dataset.file = p.file
    seen.observe(c)
    return h('button.swatch', { type: 'button', onclick: () => void use(() => loadPreset(p.file), 'opening a pattern') }, c,
      h('b', null, p.name), h('small', null, p.about), p.cards ? h('small.facts', null, `${plural(p.cards, 'card')}, ${plural(p.columns, 'column')}`) : null)
  }))
  const d = sheet('Patterns', 'patterns',
    h('div.makes', null,
      make('cards', 'Punch my own cards', 'A small empty set on a running loom.', () => { done(); onOwn() }),
      make('pencil', 'Empty cards', 'Choose the size, then punch.', () => { done(); blankSheet(ctx, onNew) }),
      make('text', 'Weave words', 'Letters become cards.', () => { done(); makerSheet(ctx, 'text') }),
      make('image', 'Weave a picture', 'A photo or drawing becomes cards.', () => { done(); makerSheet(ctx, 'image') }),
      make('open', 'Open a file', 'A card set you saved before.', async () => { const f = await pickFile('.json,application/json'); if (f) void use(() => readDeckFile(f), 'opening a file') })),
    h('h3', null, 'Ready to weave'), presets.length ? gallery : h('p', null, 'No ready-made patterns were found.'),
    h('h3', null, 'Keep your own'),
    h('div.row', null, iconButton('save', 'Save this card set as a file', () => { saveDeck(ctx.store.deck); ctx.toast('Card set saved to your downloads.') }, { text: 'Save as a file', key: 'Ctrl+S' }),
      iconButton('link', 'Copy a link that holds the whole card set', () => void copyLink(ctx), { text: 'Copy a link' })),
    h('p.note', null, 'Your cards also stay in this browser until you change them. Nothing is sent anywhere.'))
}

function blankSheet(ctx: Ctx, onNew: () => void): void {
  let cols = 6, cards = 32
  const go = (): void => {
    openDeck(ctx, { ...blankDeck(cols, cards, Math.min(maxRepeats(cols, 'straight'), Math.max(1, Math.round(120 / (cols * 8))))), warp: ctx.store.deck.warp, shuttles: ctx.store.deck.shuttles.slice(0, 1) }, 'starting with empty cards', false)
    d.close(); onNew()
  }
  const size = (c: number, n: number, name: string, text: string): HTMLElement => h('button.make', { type: 'button', onclick: () => { cols = c; cards = n; go() } }, h('span', null, h('b', null, name), h('small', null, text)))
  const d = sheet('Empty cards', 'small',
    h('div.makes', null, size(2, 16, 'Tiny', '16 threads wide, 16 cards. Good for a first try.'), size(6, 48, 'Small', '48 threads wide, 48 cards.'), size(50, 400, 'Full', '400 threads wide, 400 cards. Every hook at work.')),
    h('h3', null, 'Or choose'),
    numberField('Number of cards', { min: 1, max: 1_000_000, value: cards, onset: v => { cards = v } }).el,
    numberField('Columns, 8 threads each', { min: 1, max: 50, value: cols, onset: v => { cols = v } }).el,
    h('div.row', null, h('button.btn.primary', { type: 'button', onclick: go }, h('span', null, 'Start'))))
}

// ---------------------------------------------------------------- text and pictures
type Source = CanvasImageSource & { width: number; height: number }
/** more than anyone would weave in one go, and still quick to work out */
const MAKE_LIMIT = 20_000
/** letters lower than this many threads lose their shape in the weave */
const READABLE = 28

/** Decode a picture no larger than the loom can show. A photo of 50 megapixels is never held in full. */
async function smallBitmap(f: File): Promise<ImageBitmap> {
  const url = URL.createObjectURL(f), i = new Image()
  try {
    const size = await new Promise<[number, number]>((ok, no) => { i.onload = () => ok([i.naturalWidth, i.naturalHeight]); i.onerror = no; i.src = url })
    const w = Math.min(size[0], 1000)
    if (!size[0]) throw new Error('no size')
    return w === size[0] ? await createImageBitmap(f) : await createImageBitmap(f, { resizeWidth: w, resizeHeight: Math.max(1, Math.round((size[1] * w) / size[0])), resizeQuality: 'high' })
  } finally { URL.revokeObjectURL(url) }
}
export function makerSheet(ctx: Ctx, kind: 'text' | 'image', file?: File): void {
  const now = ctx.store.deck
  const warp = now.warp ?? DEFAULT_WARP, shuttles = now.shuttles.slice(0, 1)
  let source: Source | null = null, result: Deck | null = null, trouble = ''
  let columns = 50, title = 'Words'
  const o: PictureOptions & { along: boolean; font: string; words: string; long: number; mirror: boolean } = {
    mode: 'two', threshold: 0.5, brightness: 0, contrast: 1.2, darkIsWarp: true, bind: true, tie: 'straight', along: false, font: 'bodoni', words: 'Hello', long: 100, mirror: false,
  }
  const canvas = h('canvas', { 'aria-label': 'Preview of the cloth', role: 'img' })
  const facts = h('p.note', { role: 'status' })
  const okBtn = h('button.btn.primary', { type: 'button', disabled: true, onclick: () => { if (result) { openDeck(ctx, result, 'making new cards'); d.close() } } }, h('span', null, 'Make the cards'))
  const width = (): number => columns * 8

  /** letters, dark on light, as large as the width allows */
  const drawText = (): void => {
    const lines = o.words.split('\n').map(s => s.trim()).filter(Boolean)
    source = null; hint = ''
    if (!lines.length) return
    const c = document.createElement('canvas'), g = c.getContext('2d')!
    const face = o.font === 'bodoni' ? '700 100px "Bodoni Moda Variable"' : o.font === 'italic' ? 'italic 600 100px "Bodoni Moda Variable"' : '800 100px "Atkinson Hyperlegible Next Variable"'
    g.font = face
    const widest = Math.max(...lines.map(l => g.measureText(l).width)) || 1
    const across = width(), pad = 0.06
    // along the cloth the width sets the height of the letters, and any length fits
    const size = o.along ? (across * (1 - 2 * pad)) / (lines.length * 1.1) : Math.min(across * (1 - 2 * pad) / widest * 100, 400)
    const w = o.along ? Math.ceil(widest * size / 100 + size * 0.7) : across, hh = o.along ? across : Math.ceil(lines.length * size * 1.1 + across * pad * 2)
    planned = o.along ? w : hh
    if (planned > MAKE_LIMIT) return
    if (size < READABLE) hint = `These letters are only ${Math.max(1, Math.round(size * 0.7))} threads high and will be hard to read. ${o.along ? 'Use fewer lines.' : 'Break the line, or weave it along the cloth.'}`
    c.width = w; c.height = hh
    g.fillStyle = '#fff'; g.fillRect(0, 0, w, hh)
    g.fillStyle = '#000'; g.font = face.replace('100px', `${size}px`); g.textAlign = 'center'; g.textBaseline = 'alphabetic'
    // thin strokes would vanish between the tie points of the weave, so all letters are drawn a little fatter
    g.strokeStyle = '#000'; g.lineJoin = 'round'; g.lineWidth = Math.min(5.5, size * 0.06)
    lines.forEach((l, i) => { const y = hh / 2 + (i - (lines.length - 1) / 2) * size * 1.1 + size * 0.34; g.fillText(l, w / 2, y); g.strokeText(l, w / 2, y) })
    if (!o.along) { source = c; return }
    const r = document.createElement('canvas'); r.width = hh; r.height = w
    const q = r.getContext('2d')!; q.translate(0, w); q.rotate(-Math.PI / 2); q.drawImage(c, 0, 0)
    source = r
  }
  let planned = 0, hint = '', fresh = true
  const stop = (text: string): void => { okBtn.disabled = true; result = null; want++; canvas.getContext('2d')!.clearRect(0, 0, canvas.width, canvas.height); setText(facts, text) }
  // the weaving-in is done by a worker; only the newest wish counts
  const worker = new Worker(new URL('../core/maker.worker.ts', import.meta.url), { type: 'module' })
  let want = 0, busy = false, next: (() => void) | null = null
  const work = debounce(60, () => {
    if (kind === 'text') drawText()
    if (!source) {
      stop(trouble || (planned > MAKE_LIMIT ? `This would need ${fmt(planned)} cards. The maker stops at ${fmt(MAKE_LIMIT)}. Use fewer lines, longer lines or fewer columns.` : kind === 'text' ? 'Write something.' : 'Choose a picture first.'))
      return
    }
    const W = width(), H = Math.max(8, Math.round((source.height / source.width) * W * (kind === 'image' ? o.long / 100 : 1)))
    if (H > MAKE_LIMIT) { stop(`This picture is so tall that it would need ${fmt(H)} cards. The maker stops at ${fmt(MAKE_LIMIT)}. Lower the height or use fewer columns.`); return }
    const id = ++want, src = source
    okBtn.disabled = true
    setText(facts, `Working out ${plural(H, 'card')} …`)
    const run = (): void => {
      if (id !== want) return
      busy = true
      const c = document.createElement('canvas'); c.width = W; c.height = H
      const g = c.getContext('2d', { willReadFrequently: true })!
      g.imageSmoothingQuality = 'high'; g.fillStyle = '#fff'; g.fillRect(0, 0, W, H)
      // shrink in halves, so fine detail is averaged and not skipped
      let from: Source = src
      while (from.width > W * 2 && from.height > H * 2) {
        const s = document.createElement('canvas'); s.width = Math.ceil(from.width / 2); s.height = Math.ceil(from.height / 2)
        s.getContext('2d')!.drawImage(from, 0, 0, s.width, s.height); from = s
      }
      g.drawImage(from, 0, 0, W, H)
      const rgba = g.getImageData(0, 0, W, H).data.buffer as ArrayBuffer, tie = o.mirror ? 'point' as const : 'straight' as const
      const { mode, threshold, brightness, contrast, darkIsWarp, bind } = o, cols = columns
      worker.onmessage = (e: MessageEvent<MakeDone>) => {
        busy = false
        if (e.data.id !== want) { next?.(); return }
        if (fresh) { fresh = false; o.threshold = e.data.threshold; thr.set(Math.round(o.threshold * 100)) }
        const all = new Uint8Array(e.data.holes)
        result = {
          name: title, about: '', columns: cols, tie, repeats: Math.min(tie === 'point' ? 1 : 2, maxRepeats(cols, tie)), warp, shuttles,
          cards: Array.from({ length: e.data.cards }, (_, i) => ({ holes: all.subarray(i * cols, (i + 1) * cols), shuttle: 0 })),
        }
        okBtn.disabled = false
        const b = canvas.parentElement!
        // a very long cloth is shown from its beginning, not as a hair line
        drawCloth(canvas, result, b.clientWidth, b.clientHeight, H > W * 3 ? { loop: true, repeats: 1 } : { contain: true, repeats: 1 })
        setText(facts, `${hint ? `${hint} ` : ''}${plural(H, 'card')} of ${plural(cols, 'column')}. ${mode === 'shaded' || bind ? 'Every thread is tied down.' : 'Not tied down: long threads will lie loose.'}`)
      }
      worker.postMessage({ id, rgba, w: W, h: H, columns: cols, findThreshold: fresh, options: { mode, threshold, brightness, contrast, darkIsWarp, bind, tie } } satisfies MakeJob, [rgba])
    }
    next = run
    if (!busy) run()
  })
  /** from the first key stroke on, the old result can no longer be taken by mistake */
  const rebuild = Object.assign((): void => { okBtn.disabled = true; work() }, { now: work.now })
  const thr = slider('Dark from', { min: 2, max: 98, value: 50, show: v => `${v} %`, oninput: v => { o.threshold = v / 100; rebuild() } })
  const bri = slider('Brightness', { min: -50, max: 50, value: 0, oninput: v => { o.brightness = v / 100; rebuild() } })
  const con = slider('Contrast', { min: 25, max: 400, value: 120, show: v => `${v} %`, oninput: v => { o.contrast = v / 100; rebuild() } })
  const mode = choices<'two' | 'shaded'>('Tones', [{ value: 'two', text: 'Two colours', title: 'Clear shapes in two colours' }, { value: 'shaded', text: 'Shaded', title: 'Many tones, as in woven portraits' }], o.mode, v => { o.mode = v; mode.set(v); sync(); rebuild() })
  const check = (label: string, on: boolean, f: (v: boolean) => void): HTMLElement => { const i = h('input', { type: 'checkbox', checked: on, onchange: () => { f(i.checked); rebuild() } }); return h('label.check', null, i, h('span', null, label)) }
  const bind = check('Tie long threads down', true, v => { o.bind = v })
  const load = async (f: File): Promise<void> => {
    setText(facts, 'Opening the picture …')
    try {
      const b = await smallBitmap(f)
      title = f.name.replace(/\.[^.]+$/, '').slice(0, 60) || 'Picture'; fresh = true
      const t = document.createElement('canvas'); t.width = t.height = 48
      const g = t.getContext('2d', { willReadFrequently: true })!; g.drawImage(b, 0, 0, 48, 48)
      const px = g.getImageData(0, 0, 48, 48).data
      let seen = false; for (let i = 3; i < px.length; i += 4) if (px[i] > 8) { seen = true; break }
      trouble = seen ? '' : 'This picture is completely transparent, so there is nothing to weave.'
      source = seen ? b as Source : null
      rebuild.now()
    } catch { trouble = 'This file could not be read as a picture. Try a JPEG or PNG.'; source = null; rebuild.now() }
  }
  const words = h('textarea', { rows: 2, value: o.words, id: 'mk-words', maxLength: 20_000 })
  words.addEventListener('input', () => { o.words = words.value; title = words.value.trim().split('\n')[0].slice(0, 60) || 'Words'; rebuild() })
  title = kind === 'text' ? 'Hello' : 'Picture'
  const along = choices<string>('Direction', [{ value: 'across', text: 'Across', title: 'Read across the cloth' }, { value: 'along', text: 'Along', title: 'Read along the cloth: any length fits' }], 'across', v => { o.along = v === 'along'; along.set(v); rebuild() })
  const font = choices<string>('Letters', [{ value: 'bodoni', text: 'Book', title: 'Upright letters' }, { value: 'italic', text: 'Italic', title: 'Slanted letters' }, { value: 'sans', text: 'Plain', title: 'Plain letters, best when small' }], 'bodoni', v => { o.font = v; font.set(v); rebuild() })
  const side = h('div.mk-side', null,
    kind === 'text'
      ? [h('div.field', null, h('label', { htmlFor: 'mk-words' }, 'Your words'), words), font.el, along.el]
      : [h('button.btn', { type: 'button', onclick: async () => { const f = await pickFile('image/*'); if (f) void load(f) } }, icon('image'), h('span', null, 'Choose a picture')), h('p.note', null, 'Or drop one here, or paste it. It stays on your computer.'), mode.el, thr.el, bri.el, con.el,
        slider('Height', { min: 50, max: 200, value: 100, show: v => `${v} %`, oninput: v => { o.long = v; rebuild() } }).el],
    numberField('Columns, 8 threads each', { min: 2, max: 50, value: columns, onset: v => { columns = v; rebuild() } }).el,
    check('Dark parts in the warp colour', true, v => { o.darkIsWarp = v }), bind,
    check('Mirror it: the picture is one half', false, v => { o.mirror = v }), facts, h('div.row', null, okBtn))
  const sync = (): void => { thr.el.hidden = o.mode !== 'two'; bri.el.hidden = con.el.hidden = o.mode !== 'shaded'; bind.hidden = o.mode === 'shaded' }
  sync()
  const d = sheet(kind === 'text' ? 'Weave words' : 'Weave a picture', 'maker', h('div.mk', null, h('div.mk-view', null, canvas), side))
  if (kind === 'image') {
    d.addEventListener('dragover', e => e.preventDefault())
    d.addEventListener('drop', e => { e.preventDefault(); e.stopPropagation(); const f = e.dataTransfer?.files[0]; if (f) void load(f) })
    const paste = (e: ClipboardEvent): void => { const f = e.clipboardData?.files[0]; if (f) void load(f) }
    document.addEventListener('paste', paste)
    d.addEventListener('close', () => document.removeEventListener('paste', paste))
  } else words.select()
  d.addEventListener('close', () => worker.terminate())
  if (file) void load(file)
  void document.fonts.load('700 20px "Bodoni Moda Variable"').then(() => rebuild())
  rebuild()
}

// ---------------------------------------------------------------- the whole cloth
export function clothSheet(ctx: Ctx): void {
  const { loom } = ctx
  const table = endTable(loom.deck), E = table.length, flipped = table.slice().reverse()
  let cell = 1, under = false
  const squares = new SquarePainter()
  const pane = new Pane({
    draw(g, W, H, X, Y) {
      const n = loom.cloth.length
      g.fillStyle = '#2b1c11'; g.fillRect(0, 0, W, H)
      if (!n) return
      const ox = Math.max(0, (W - E * cell) / 2)
      const x0 = Math.max(0, Math.floor(X / cell)), x1 = Math.min(E, Math.ceil((X + W) / cell))
      const j0 = Math.max(0, Math.floor(Y / cell)), j1 = Math.min(n, Math.ceil((Y + H) / cell))
      const warp = pixel(loom.deck.warp), at = (j: number) => loom.cloth.at(n - 1 - j0 - j)
      squares.paint(g, x0, x1 - x0, j1 - j0, at, under ? j => pixel(at(j).color) : () => warp, under ? () => warp : j => pixel(at(j).color), ox + x0 * cell - X, j0 * cell - Y, cell, under ? flipped : table)
      // where the visitor's own cloth begins
      const y0 = loom.pickCount * cell - Y
      if (loom.pickCount && loom.clothStart < 0 && y0 > 0 && y0 < H) for (const x of [ox - X - 9, ox - X + E * cell + 1]) { g.fillStyle = '#f1ecdd'; g.fillRect(Math.min(W - 9, Math.max(1, x)), y0 - 1.5, 8, 3) }
      if (cell >= 4) { // thread shading
        const a = Math.min(1, (cell - 3) / 5)
        g.fillStyle = `rgba(20,10,0,${0.2 * a})`
        for (let x = x0; x <= x1; x++) g.fillRect(ox + x * cell - X - cell * 0.09, 0, cell * 0.18, Math.min(H, n * cell - Y))
        for (let j = j0; j <= j1; j++) g.fillRect(ox - X, j * cell - Y - cell * 0.09, E * cell, cell * 0.18)
      }
    },
    down: () => false,
    zoom(f, vx, vy) {
      const c = Math.min(24, Math.max(Math.min(1, pane.w / E), cell * f)), u = (pane.x + vx) / cell, v = (pane.y + vy) / cell
      cell = c; layout(); pane.scrollTo(u * c - vx, v * c - vy)
    },
    resized() { if (!sized) { sized = true; cell = Math.min(8, Math.max(pane.w / E, 0.3)) } layout() },
  }, 'The whole cloth. Newest line on top.')
  let sized = false
  const facts = h('p.note')
  const layout = (): void => {
    const n = loom.cloth.length
    pane.setContent(E * cell, n * cell); pane.invalidate(); which.el.hidden = !hasBoth()
    const mine = loom.pickCount, before = Math.max(0, -loom.clothStart)
    setText(facts, !n ? 'Nothing is woven yet. Press Weave, or hold the space bar.'
      : `${mine ? `You wove ${plural(mine, 'line')}, ${lengthWords(mine * loom.threadPitch)}. The newest is on top.` : 'You have not woven a line yet.'}${before ? ` ${mine ? 'Below the mark is cloth that' : 'This cloth'} was on the loom before.` : ''}${loom.clothStart > 0 ? ` The first ${fmt(loom.clothStart)} are rolled away and no longer kept.` : ''}`)
  }
  const turn = iconButton('turn', 'Turn over', () => { under = !under; turn.setAttribute('aria-pressed', String(under)); pane.invalidate() }, { text: 'Turn over' })
  turn.setAttribute('aria-pressed', 'false')
  const save = iconButton('save', 'Save as a picture', async () => {
    if (!loom.cloth.length) { ctx.toast('There is no cloth to save yet.'); return }
    save.disabled = true
    const label = save.querySelector('span')!
    try {
      // whole pixels per thread: large enough to see the threads, within reason for a long cloth
      const skip = onlyMine && hasBoth() ? -loom.clothStart : 0, n = loom.cloth.length - skip
      const picks = Array.from({ length: n }, (_, i) => loom.cloth.at(skip + i))
      const scale = Math.max(1, Math.min(6, Math.floor(Math.sqrt(60e6 / (E * n)))))
      const img = clothImage(loom.deck, { length: n, at: i => picks[i] }, { scale, face: under ? 'under' : 'upper' })
      const blob = await encodePng(img, f => setText(label, `Saving, ${Math.round(f * 100)} %`))
      download(blob, `${slug(loom.deck.name)}-cloth.png`)
      ctx.toast(`Picture saved: ${fmt(img.width)} by ${fmt(img.height)} dots.`)
    } catch (e) { ctx.toast(`The picture could not be saved. ${messageOf(e)}`) }
    setText(label, 'Save as a picture'); save.disabled = false
  }, { text: 'Save as a picture' })
  // the visitor's own lines are what they will want to keep; the older cloth only on request
  const hasBoth = (): boolean => loom.pickCount > 0 && loom.clothStart < 0
  let onlyMine = true
  const which = choices<'mine' | 'all'>('What to save', [{ value: 'mine', text: 'Only what I wove', title: 'Leaves out the cloth that was on the loom before' }, { value: 'all', text: 'All of it', title: 'With the cloth that was on the loom before' }], 'mine', v => { onlyMine = v === 'mine'; which.set(v) })
  const cut = iconButton('cut', 'Cut it off and begin again', () => { loom.clearCloth(); layout() }, { text: 'Cut it off' })
  const d = sheet('Your cloth', 'cloth', pane.el, h('div.row', null, facts, h('span.spring'), iconButton('zoomout', 'Smaller', () => pane.scroller && zoom(1 / 1.5)), iconButton('zoomin', 'Larger', () => zoom(1.5)), turn, cut, h('span.group', null, which.el, save)))
  const zoom = (f: number): void => { const c = Math.min(24, Math.max(Math.min(1, pane.w / E), cell * f)); const v = pane.y / cell; cell = c; layout(); pane.scrollTo((E * c - pane.w) / 2, v * c) }
  const off = [loom.on('pick', layout), loom.on('cloth-cleared', layout)]
  let raf = 0
  const loop = (): void => { pane.frame(1 / 60); raf = requestAnimationFrame(loop) }
  loop(); layout()
  d.addEventListener('close', () => { cancelAnimationFrame(raf); off.forEach(f => f()) })
}

// ---------------------------------------------------------------- help
export const KEYS: [string, string][] = [
  ['Space (hold)', 'Press the treadle; let go to beat'], ['R', 'Weave or stop'], ['N', 'Weave one line'], ['End', 'Weave to the last card'],
  ['[  ]', 'Slower, faster'], ['1 to 8', 'Change the view'], ['T', 'Turn the cloth over'], ['C', 'See the whole cloth'],
  ['E', 'Open or close the drafting table'], ['P', 'Patterns'], ['L', 'Names of the parts'], ['M', 'Sound'], ['H', 'Only the loom'],
  ['Ctrl+Z, Ctrl+Y', 'Undo, do again'], ['Ctrl+S, Ctrl+O', 'Save, open a file'], ['Ctrl+C, X, V', 'Copy, cut, paste selected squares'],
  ['B I U O F V G', 'Pencil, line, box, oval, fill, select, move paper'], ['Arrows, Enter', 'On the cards or the paper: move, punch'],
]
export function helpSheet(onGuide: () => void): void {
  const art = h('canvas', { 'aria-hidden': 'true' })
  const d = sheet('How it works', 'help',
    h('div.help-top', null,
      h('ol', null,
        h('li', null, h('b', null, 'A hole means up. '), 'Each place on a card belongs to one hook, and each hook holds the same thread in every repeat of the pattern. Hole: the thread is lifted. No hole: it stays down.'),
        h('li', null, h('b', null, 'One card is one line. '), 'The weaver presses the treadle, the chosen threads rise, and the shuttle passes under them.'),
        h('li', null, h('b', null, 'The next card turns into place by itself. '), 'The chain is endless, so the pattern comes back again and again.'),
        h('li', null, h('b', null, 'What you see. '), 'On this side of the cloth a hole shows the warp colour, and a blank shows the shuttle’s colour. Turn the cloth over and they change places.'),
        h('li', null, h('b', null, 'What the machine does not do. '), HAND_WORK)), art),
    h('div.row', null, h('button.btn.primary', { type: 'button', onclick: () => { d.close(); onGuide() } }, h('span', null, 'Show me, in one minute'))),
    h('h3', null, 'Keys'), h('dl.keys', null, KEYS.flatMap(([k, t]) => [h('dt', null, k), h('dd', null, t)])),
    h('p.note', null, 'The loom is a Jacquard machine of the type used in Lyon in the 19th century, with 400 hooks. Letters: Bodoni Moda and Atkinson Hyperlegible Next, both under the SIL Open Font License.'))
  requestAnimationFrame(() => {
    const g = damask(gridFrom(48, 48, (x, y) => { const a = Math.atan2(y - 23.5, x - 23.5), r = Math.hypot(x - 23.5, y - 23.5); return r < 13 + 7 * Math.cos(6 * a) && r > 3.5 }))
    drawCloth(art, { ...blankDeck(6, 1), cards: gridToCards(g, 6) }, art.clientWidth, art.clientHeight, { loop: true })
  })
  void clear
}
