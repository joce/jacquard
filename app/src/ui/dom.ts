/** Tiny helpers for building the interface. */
type Child = Node | string | null | undefined | false
type Props = Record<string, unknown>

/** h('button.big', { onclick }, 'Text'). Keys: on* = listener, others = property if it exists, else attribute. */
export function h<K extends keyof HTMLElementTagNameMap>(tag: K | `${K}.${string}`, props?: Props | null, ...kids: (Child | Child[])[]): HTMLElementTagNameMap[K] {
  const [name, ...classes] = (tag as string).split('.')
  const el = document.createElement(name) as HTMLElement
  if (classes.length) el.className = classes.join(' ')
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v === undefined || v === null) continue
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v as EventListener)
    else if (k === 'style') el.setAttribute('style', String(v))
    else if (k in el && !k.startsWith('aria') && k !== 'list') (el as any)[k] = v
    else if (v === false && !k.startsWith('aria')) continue
    else el.setAttribute(k, v === true && !k.startsWith('aria') ? '' : String(v))
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) el.append(c)
  return el as HTMLElementTagNameMap[K]
}

export const clear = (el: Element): void => { while (el.firstChild) el.firstChild.remove() }
export const fmt = (n: number): string => Math.round(n).toLocaleString('en-GB')
export const plural = (n: number, one: string, many = `${one}s`): string => `${fmt(n)} ${n === 1 ? one : many}`
export const reducedMotion = (): boolean => matchMedia('(prefers-reduced-motion: reduce)').matches

/** Only write to the page when something changed. */
export function setText(el: Element, s: string): void { if (el.textContent !== s) el.textContent = s }

export function debounce(ms: number, fn: () => void): { (): void; now(): void } {
  let t = 0
  const run = (() => { clearTimeout(t); t = window.setTimeout(fn, ms) }) as { (): void; now(): void }
  run.now = () => { clearTimeout(t); fn() }
  return run
}

/** Size a canvas to its box in device pixels. Returns the context, already scaled to CSS pixels. */
export function fitCanvas(c: HTMLCanvasElement, w: number, hgt: number): CanvasRenderingContext2D {
  const dpr = Math.min(3, window.devicePixelRatio || 1)
  const W = Math.max(1, Math.round(w * dpr)), H = Math.max(1, Math.round(hgt * dpr))
  if (c.width !== W || c.height !== H) { c.width = W; c.height = H; c.style.width = `${w}px`; c.style.height = `${hgt}px` }
  const ctx = c.getContext('2d')!
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  return ctx
}
