/** Where the names go, and what the pointer touches. Everything is worked out in screen space from the same geometry the shaders use. */
import * as THREE from 'three'
import type { LoomRuntime } from '../core/contract'
import { cylinderTravel, griffe, hookState, reed as reedAt, shuttle as shuttleAt } from '../core/cycle'
import { reedBehind } from './beat'
import type { Cards } from './cards'
import type { Named } from './cameras'
import { CLOTH_Y, colOffset, COL_SPAN, colZ, COMBER_Y, CYL, eyeY, HOOK_DZ, layout, LINGO_Y, MACH, MAIL_Y, mailZ, MM, MX, MY, MZ, rowX } from './dims'
import type { Harness } from './harness'
import type { Model } from './model'

export type Hit = { hook: number; card?: number } | { part: string; card?: number } | null
export interface PickContext { cam: THREE.PerspectiveCamera; w: number; h: number; loom: LoomRuntime; view: Named; cutCol: number; harness: Harness; cards: Cards; model: Model; phase: number; /** of the pattern, without the selvage */ width: number; /** of the selvage at one side */ edge: number; ins: { left: number; right: number; top: number; bottom: number } }

const v = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3()
const project = (c: PickContext, p: THREE.Vector3): { x: number; y: number; z: number } => { v.copy(p).project(c.cam); return { x: (v.x * 0.5 + 0.5) * c.w, y: (0.5 - v.y * 0.5) * c.h, z: v.z } }

/** anchor of every named part at this moment, world space */
function anchors(c: PickContext): Record<string, [number, number, number]> {
  const sh = c.model.parts.Shuttle, sp = sh ? sh.getWorldPosition(new THREE.Vector3()) : new THREE.Vector3(0, CLOTH_Y, -0.2)
  const p = c.phase, h = griffe(p), s = cylinderTravel(h) * MM, col = c.view === 'hooks' ? c.cutCol : 0, z = colZ(col)
  const bits = Array.from({ length: 8 }, (_, r) => c.loom.raised(col * 8 + r))
  const up = Math.max(0, bits.indexOf(true)), hs = hookState(p, up + 1, bits[up], false)
  const cx = CYL.x - s, hw = c.width / 2, rd = reedBehind(c.loom.dry ? 0 : reedAt(p))
  const front = c.view === 'hooks' ? z : MZ + 0.2
  const J = c.cards.joints, k = Math.min(9, c.cards.slots - 2) * 4 // a card on the strand that comes in over the top
  return {
    card: c.view === 'hooks' ? [CYL.x - s + 0.03, CYL.y + 0.028, z] : [(J[k] + J[k + 2]) / 2, (J[k + 1] + J[k + 3]) / 2, MZ + 0.1], cylinder: [cx - 0.02, CYL.y - 0.02, front], batten: [cx + 0.01, CYL.y + 0.22, MZ + 0.262],
    catch: [cx - 0.05, CYL.y + 0.06, MZ + 0.22], hammer: [cx + 0.01, CYL.y + 0.07, MZ + 0.22],
    needle: [MX + 0.262, eyeY(0) + 0.001, z], 'needle-board': [MX + 0.006, c.view === 'hooks' ? MY + 0.229 : MY + 0.292, front], 'spring-box': [MX + 0.32, MY + 0.292, front],
    hook: [rowX(up), MY + (c.view === 'hooks' ? 0.312 : 0.105) + hs.lift * MM, z + HOOK_DZ], knife: [rowX(7) - 0.006, MY + 0.325 + h * MM, front], griffe: [MX + 0.1375, MY + 0.40 + h * MM, front],
    'rest-board': [MX + 0.24, MY - 0.01, front], cord: [0.12, 1.9, mailZ(0)], 'comber-board': [-0.45, COMBER_Y, mailZ(0) + 0.02],
    mail: [-hw * (c.view === 'shed' ? 0.99 : -0.6), MAIL_Y, mailZ(0)], weight: [c.view === 'shed' ? -hw : hw * 0.7, LINGO_Y - 0.12, mailZ(0)],
    warp: [c.view === 'shed' ? -hw : hw * 0.4, CLOTH_Y, -0.55], 'warp-beam': [0.30, layout.warpBeam.y + 0.08, layout.warpBeam.z + 0.06], 'lease-rods': [0.40, 1.0, -0.8],
    shed: [c.view === 'shed' ? -hw : -hw * 0.3, CLOTH_Y, -0.12], reed: [c.view === 'shed' ? -hw : hw * 0.75, CLOTH_Y + 0.045, -rd], shuttle: [sp.x, sp.y + 0.02, sp.z],
    fell: [hw * 0.25, CLOTH_Y, 0], cloth: [hw * (c.view === 'cloth' ? 0.12 : 0.35), CLOTH_Y, 0.2], 'cloth-beam': [hw * 0.6, layout.clothBeam.y + 0.03, layout.clothBeam.z + 0.07],
    treadle: [0.2, 0.12, 0.2], rope: [0.43, 1.5, 0.05],
  }
}
/** the shuttle's name only while the shuttle itself can be seen: in the shed view that is while it flies through the shed */
const shuttleShown = (c: PickContext): boolean => c.view !== 'shed' || (!c.loom.dry && c.phase > 0.385 && c.phase < 0.545 && Math.abs(0.525 * (2 * shuttleAt(c.phase) - 1)) < c.width / 2)
const SHOW: Record<Named, string[]> = {
  loom: ['card', 'griffe', 'cord', 'comber-board', 'cloth', 'treadle', 'rope', 'cylinder', 'reed'],
  weaver: ['fell', 'cloth', 'reed', 'shuttle', 'shed', 'mail', 'warp'],
  cards: ['card', 'cylinder', 'batten', 'griffe', 'needle-board', 'hammer'],
  hooks: ['card', 'cylinder', 'needle', 'needle-board', 'spring-box', 'hook', 'knife', 'rest-board'],
  shed: ['warp', 'shed', 'reed', 'fell', 'shuttle', 'cloth'],
  cloth: ['cloth', 'fell', 'reed'],
}
export function labelAnchors(c: PickContext): { id: string; x: number; y: number; visible: boolean }[] {
  const an = anchors(c), show = SHOW[c.view]
  return Object.keys(an).map((id) => { const q = project(c, a.set(...an[id])); return { id, x: q.x, y: q.y, visible: show.includes(id) && (id !== 'shuttle' || shuttleShown(c)) && q.z > -1 && q.z < 1 && q.x > c.ins.left + 6 && q.y > c.ins.top + 6 && q.x < c.w - c.ins.right - 6 && q.y < c.h - c.ins.bottom - 6 } })
}

const segD = (px: number, py: number, p: { x: number; y: number }, q: { x: number; y: number }): number => {
  const dx = q.x - p.x, dy = q.y - p.y, t = Math.max(0, Math.min(1, ((px - p.x) * dx + (py - p.y) * dy) / (dx * dx + dy * dy || 1)))
  return Math.hypot(px - p.x - dx * t, py - p.y - dy * t)
}
const ray = new THREE.Raycaster()
const NAMES: [RegExp, string][] = [[/^Cylinder/, 'cylinder'], [/^Catch/, 'catch'], [/^Hammer/, 'hammer'], [/^CardBatten/, 'batten'], [/^NeedleBoard/, 'needle-board'], [/^SpringBox/, 'spring-box'], [/^Griffe/, 'griffe'], [/^RestBoard/, 'rest-board'],
  [/^ComberBoard/, 'comber-board'], [/^WarpBeam/, 'warp-beam'], [/^LeaseRods/, 'lease-rods'], [/^Sley/, 'reed'], [/^Shuttle/, 'shuttle'], [/^ClothBeam|^Ratchet/, 'cloth-beam'], [/^Treadle/, 'treadle']]

export function pickAt(c: PickContext, x: number, y: number): Hit {
  const L = c.loom, near = 9
  ray.setFromCamera(new THREE.Vector2((x / c.w) * 2 - 1, 1 - (y / c.h) * 2), c.cam)
  const o = ray.ray.origin, d = ray.ray.direction
  if (c.view === 'hooks') {
    // hooks and needles of the front column
    let best = near, hook = -1; const p = c.phase, h0 = c.cutCol * 8
    for (let r = 0; r < 8; r++) {
      const s = hookState(p, r + 1, L.raised(h0 + r), L.hole(L.nextCardIndex, h0 + r)), z = colZ(c.cutCol)
      const f = project(c, a.set(rowX(r), MY + s.lift * MM, z)), t = project(c, a.set(rowX(r) + s.head * MM, MY + (345 + s.lift) * MM, z))
      const n0 = project(c, a.set(MX + (MACH.needlePointU + s.needle) * MM, eyeY(r), z)), n1 = project(c, a.set(MX + 0.30, eyeY(r), z))
      const k = Math.min(segD(x, y, f, t), segD(x, y, n0, n1)); if (k < best) { best = k; hook = h0 + r }
    }
    if (hook >= 0) return { hook }
  }
  if (c.view === 'cards' || c.view === 'loom' || c.view === 'hooks') {
    const J = c.cards.joints; let bt = 1e9, hit: Hit = null
    for (let j = 0; j < c.cards.slots; j++) {
      const x0 = J[j * 4], y0 = J[j * 4 + 1], x1 = J[j * 4 + 2], y1 = J[j * 4 + 3], l = Math.hypot(x1 - x0, y1 - y0) || 1, ux = (x1 - x0) / l, uy = (y1 - y0) / l
      const dn = d.x * uy - d.y * ux; if (Math.abs(dn) < 1e-5) continue
      const t = ((x0 - o.x) * uy - (y0 - o.y) * ux) / dn; if (t < 0 || t > bt) continue
      const hx = o.x + d.x * t, hy = o.y + d.y * t, hz = o.z + d.z * t, q = (hx - (x0 + x1) / 2) * ux + (hy - (y0 + y1) / 2) * uy, k = MZ - hz
      if (Math.abs(q) > 0.0298 || Math.abs(k) > 0.208) continue
      bt = t
      const row = Math.round((23.975 - q * 1000) / 6.85); let col = -1, bd = 3.4
      for (let i = 0; i < 50; i++) { const e = Math.abs(k * 1000 + COL_SPAN / 2 - colOffset(i)); if (e < bd) { bd = e; col = i } }
      hit = c.view !== 'loom' && col >= 0 && col < L.deck.columns && row >= 0 && row < 8 && Math.abs(23.975 - row * 6.85 - q * 1000) < 3.4 ? { hook: col * 8 + row, card: c.cards.cardOf[j] } : { part: 'card', card: c.cards.cardOf[j] }
    }
    if (hit) return hit
  }
  // cloth and warp: the plane of the fell
  if (Math.abs(d.y) > 1e-4 && c.view !== 'hooks' && c.view !== 'cards') {
    const t = (CLOTH_Y - o.y) / d.y, hx = o.x + d.x * t, hz = o.z + d.z * t, hw = c.width / 2
    // the selvage belongs to no hook
    if (t > 0 && Math.abs(hx) >= hw && Math.abs(hx) < hw + c.edge && hz > -1.75 && hz < layout.breast.z && c.view !== 'loom') return { part: hz >= 0 ? 'cloth' : hz > -0.35 ? 'shed' : 'warp' }
    if (t > 0 && Math.abs(hx) < hw && hz > -1.75 && hz < layout.breast.z) {
      const pitch = c.width / L.ends, px = project(c, a.set(hx, CLOTH_Y, hz)), qx = project(c, b.set(hx + pitch, CLOTH_Y, hz)), wide = Math.hypot(px.x - qx.x, px.y - qx.y)
      const end = Math.min(L.ends - 1, Math.max(0, Math.floor((hx + hw) / pitch)))
      if (hz < -0.0 && (c.view === 'weaver' || c.view === 'cloth')) return { hook: L.hookOfEnd(end) }
      if (hz >= 0) return wide > 5 ? { hook: L.hookOfEnd(end) } : { part: 'cloth' }
      if (c.view !== 'loom' && hz < -0.02) return { part: hz > -0.35 ? 'shed' : 'warp' }
    }
  }
  if (c.view === 'loom') {
    // cords between machine and comber board
    const t = (MZ - o.z) / d.z, hx = o.x + d.x * t, hy = o.y + d.y * t
    if (t > 0 && hy > COMBER_Y && hy < MY - 0.1) { const k = (MY - 0.1 - hy) / (MY - 0.1 - COMBER_Y); if (Math.abs(hx) < 0.09 + (c.width / 2 - 0.09) * k) return { part: 'cord' } }
    if (t > 0 && hy > LINGO_Y - 0.3 && hy < LINGO_Y + 0.05 && Math.abs(hx) < c.width / 2) return { part: 'weight' }
    if (t > 0 && hy > MAIL_Y - 0.03 && hy < MAIL_Y + 0.12 && Math.abs(hx) < c.width / 2) return { part: 'mail' }
  }
  const hits = ray.intersectObject(c.model.group, true)
  for (const h of hits) {
    if (!h.object.visible) continue
    for (let n: THREE.Object3D | null = h.object; n; n = n.parent) for (const [re, id] of NAMES) if (re.test(n.name)) return { part: id }
    return null
  }
  return null
}
