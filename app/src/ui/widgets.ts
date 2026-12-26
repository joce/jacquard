import { h } from './dom'
import { icon } from './icons'

/** Button with a drawn icon; the label is always there for screen readers and as a tooltip. */
export function iconButton(name: string, label: string, onclick: (e: MouseEvent) => void, o: { text?: string; cls?: string; key?: string } = {}): HTMLButtonElement {
  return h('button', { type: 'button', class: o.cls ?? (o.text ? 'btn' : 'ibtn'), title: o.key ? `${label} (${o.key})` : o.text === label ? undefined : label, 'aria-label': o.text ? undefined : label, onclick },
    icon(name), o.text ? h('span', null, o.text) : null)
}

/** A row of choices of which one is on. */
export function choices<T extends string | number>(label: string, items: { value: T; text?: string; icon?: string; title: string }[], now: T, onpick: (v: T) => void, cls = 'choices'): { el: HTMLElement; set(v: T): void } {
  const buttons = items.map(i => h('button', { type: 'button', title: i.title, 'aria-label': i.text ? undefined : i.title, onclick: () => onpick(i.value) }, i.icon ? icon(i.icon) : null, i.text ? h('span', null, i.text) : null))
  const el = h('div', { role: 'group', 'aria-label': label, class: cls }, buttons)
  const set = (v: T): void => items.forEach((i, k) => buttons[k].setAttribute('aria-pressed', String(i.value === v)))
  set(now)
  return { el, set }
}

/** Number field with minus and plus. Calls back only with a valid number. */
export function numberField(label: string, o: { min: number; max: number; value: number; step?: number; onset(v: number): void }): { el: HTMLElement; set(v: number): void; setMax(v: number): void } {
  const id = `n${Math.random().toString(36).slice(2, 8)}`
  let value = o.value, max = o.max
  const input = h('input', { type: 'text', inputMode: 'numeric', id, value: String(value), autocomplete: 'off' })
  const wrong = h('p.wrong', { role: 'alert', hidden: true })
  const no = (text: string): void => { wrong.textContent = text; wrong.hidden = false; input.setAttribute('aria-invalid', 'true') }
  /** typed by hand: never guess what was meant */
  const typed = (): void => {
    const t = input.value.trim()
    if (!/^(\d+|\d{1,3}([ .,'’\u00a0\u202f]\d{3})+)$/.test(t)) { no(`“${t.slice(0, 20)}” is not a whole number. Write it in digits, such as ${Math.min(max, 48)}.`); return }
    const v = +t.replace(/\D/g, '')
    if (v < o.min || v > max) { no(`Choose a number from ${o.min.toLocaleString('en-GB')} to ${max.toLocaleString('en-GB')}.`); return }
    go(v)
  }
  const go = (v: number): void => {
    v = Math.min(max, Math.max(o.min, Math.round(v)))
    wrong.hidden = true; input.removeAttribute('aria-invalid')
    input.value = String(v)
    if (v !== value) { value = v; o.onset(v) }
  }
  input.addEventListener('change', typed)
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowUp') { e.preventDefault(); go(value + (o.step ?? 1)) }
    if (e.key === 'ArrowDown') { e.preventDefault(); go(value - (o.step ?? 1)) }
    if (e.key === 'Enter') input.blur()
  })
  const bump = (d: number, sign: string): HTMLElement => h('button', { type: 'button', 'aria-label': `${label}: ${d < 0 ? 'fewer' : 'more'}`, onclick: () => go(value + d * (o.step ?? 1)) }, sign)
  const el = h('div.num', null, h('label', { htmlFor: id }, label), h('div.num-box', null, bump(-1, '−'), input, bump(1, '+')), wrong)
  return { el, set(v) { if (v !== value) { wrong.hidden = true; input.removeAttribute('aria-invalid') } value = v; if (document.activeElement !== input && wrong.hidden) input.value = String(v) }, setMax(v) { max = v } }
}

export function slider(label: string, o: { min: number; max: number; value: number; step?: number; show?: (v: number) => string; oninput(v: number): void; onend?(): void }): { el: HTMLElement; input: HTMLInputElement; set(v: number): void } {
  const id = `s${Math.random().toString(36).slice(2, 8)}`
  const out = h('output', { for: id })
  const input = h('input', { type: 'range', id, min: String(o.min), max: String(o.max), step: String(o.step ?? 1), value: String(o.value) })
  const show = (): void => { const s = o.show?.(+input.value) ?? input.value; out.textContent = s; input.setAttribute('aria-valuetext', s) }
  input.addEventListener('input', () => { show(); o.oninput(+input.value) })
  input.addEventListener('change', () => o.onend?.())
  show()
  return { el: h('div.slide', null, h('label', { htmlFor: id }, label), input, out), input, set(v) { input.value = String(v); show() } }
}

/** Modal sheet built on <dialog>: focus, Escape and backdrop come from the browser. */
export function sheet(title: string, cls: string, ...body: (Node | string | null)[]): HTMLDialogElement & { close(): void } {
  const d = h('dialog', { class: `sheet ${cls}`, 'aria-label': title, tabIndex: -1, autofocus: true },
    h('header.sheet-head', null, h('h2', null, title), iconButton('close', 'Close', () => d.close())),
    h('div.sheet-body', null, ...body))
  d.addEventListener('pointerdown', e => { if (e.target === d) { const b = d.getBoundingClientRect(); if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) d.close() } })
  d.addEventListener('close', () => d.remove())
  document.body.append(d)
  d.showModal()
  d.focus() // not the close button: a ring around it on every opening looks like an alarm
  return d
}

/** Dyes that a Lyon silk weaver could have had on the shelf. */
export const DYES: [name: string, color: string][] = [
  ['Weld gold', '#E3A93B'], ['Raymond blue', '#1D3E73'], ['Raw silk', '#EFE4C8'], ['Madder', '#A8322A'], ['Cochineal rose', '#C75B74'],
  ['Verdigris', '#3E7F6B'], ['Bronze green', '#5B6236'], ['Violet', '#5A3F73'], ['Tobacco', '#7A4E2B'], ['Silver grey', '#A9ABA6'], ['Black', '#1C1A1E'],
]
export function colorField(label: string, value: string, onset: (c: string) => void, onend: () => void): { el: HTMLElement; set(c: string): void } {
  const input = h('input', { type: 'color', value: value.toLowerCase(), 'aria-label': `${label}: any colour` })
  input.addEventListener('input', () => { onset(input.value.toUpperCase()) })
  input.addEventListener('change', onend)
  const dots = DYES.map(([n, c]) => h('button.dye', { type: 'button', title: n, 'aria-label': `${label}: ${n}`, style: `--c:${c}`, onclick: () => { onset(c); onend() } }))
  const set = (c: string): void => { input.value = c.toLowerCase(); dots.forEach((d, i) => d.setAttribute('aria-pressed', String(DYES[i][1].toLowerCase() === c.toLowerCase()))) }
  set(value)
  return { el: h('div.dyes', null, input, dots), set }
}
