/** A plain drawing of the loom seen from above, behind the same interface as the 3D scene. Used until that loads, or without WebGL. */
import type { LoomRuntime, SceneApi, ViewName } from '../core/contract'
import { frame } from '../core/cycle'
import { endTable } from '../core/tie'
import { SquarePainter, pixel } from './weavePaint'
import LOOM from '../../../shared/loom.json'

export function createStub(): SceneApi {
  let ctx!: CanvasRenderingContext2D, loom: LoomRuntime
  const squares = new SquarePainter()
  let W = 1, H = 1, dpr = 1, view: ViewName = 'loom', glow: number | null = null, face: 'upper' | 'under' = 'upper'
  let inset = { left: 0, right: 0, top: 0, bottom: 0 }
  let table: Uint16Array = new Uint16Array(), tableFor: unknown = null
  return {
    async load(canvas, l, onProgress) { ctx = canvas.getContext('2d')!; loom = l; onProgress(1) },
    resize(w, h, d) { W = w; H = h; dpr = d; if (ctx) { ctx.canvas.width = w * d; ctx.canvas.height = h * d } },
    setView(v) { view = v },
    get view() { return view },
    setInsets(i) { inset = i },
    highlightHook(h) { glow = h },
    onPick() {}, labels: () => [], setQuality() {},
    setClothFace(f) { face = f }, onContext() {}, opening() {}, dispose() {},
    render() {
      const d = loom.deck
      if (tableFor !== d) { table = endTable(d); tableFor = d }
      const f = frame(loom.phase), E = table.length
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      const bg = ctx.createLinearGradient(0, 0, 0, H)
      bg.addColorStop(0, LOOM.palette.night); bg.addColorStop(1, '#2a1c14')
      ctx.fillStyle = bg; ctx.fillRect(0, 0, W, H)
      const w = Math.max(80, W - inset.left - inset.right - 60), px = Math.min(w / E, 9), cw = px * E
      const x0 = inset.left + (W - inset.left - inset.right - cw) / 2, top = inset.top + 10, bottom = H - inset.bottom
      const fell = top + (bottom - top) * 0.42
      ctx.lineWidth = Math.max(0.6, px * 0.7)
      for (let e = 0; e < E; e++) {
        const up = loom.raised(table[e]) && f.griffe > 6
        ctx.strokeStyle = table[e] === glow ? '#fff4c8' : up ? d.warp : '#7a6335'
        ctx.beginPath(); ctx.moveTo(x0 + (e + 0.5) * px, top); ctx.lineTo(x0 + (e + 0.5) * px, fell); ctx.stroke()
      }
      const under = face === 'under', n = loom.cloth.length, rows = Math.min(n, Math.ceil((bottom - fell) / px))
      const at = (j: number) => loom.cloth.at(n - 1 - j), warp = pixel(d.warp), weft = (j: number): number => pixel(at(j).color)
      squares.paint(ctx, 0, E, rows, at, under ? weft : () => warp, under ? () => warp : weft, x0, fell, px, under ? table.slice().reverse() : table)
      const reedY = fell - (f.reed / 230) * (fell - top) * 0.6
      ctx.fillStyle = LOOM.palette.walnut; ctx.fillRect(x0 - 14, reedY - 14, cw + 28, 12)
      if (f.shuttle > 0 && f.shuttle < 1) {
        const s = loom.shuttleDir > 0 ? f.shuttle : 1 - f.shuttle
        ctx.fillStyle = LOOM.palette.brass; ctx.beginPath(); ctx.ellipse(x0 + s * cw, (reedY + fell) / 2, 46, 8, 0, 0, 7); ctx.fill()
      }
    },
  }
}
