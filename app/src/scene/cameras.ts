/** Composed views, eased moves that go round the loom instead of through it, and the user's orbit on top. */
import * as THREE from 'three'
import type { ViewName } from '../core/contract'

export interface Shot {
  /** what the camera looks at */
  t: [number, number, number]
  /** degrees: 0 = from the weaver's side, 90 = from the weaver's right; elevation */
  az: number; el: number
  /** size of the subject that has to fit, metres */
  w: number; h: number
  fov: number
  /** limits for the user */
  minD: number; maxD: number; azR: number; elR: [number, number]
  /** depth of field strength and light shafts */
  ap: number; shafts: number
  life: number
  /** the room falls off behind the subject: amount, start and end behind the focus in metres */
  stage: [number, number, number]
  /** exposure */
  ev: number
  /** the camera stays below and behind these (y, z): under the front rail of the loom, or outside the room, whose front wall is only seen from within */
  max?: [number, number]
}
export type Named = Exclude<ViewName, 'free' | 'tour'>

export const SHOTS: Record<Named, Shot> = {
  loom: { t: [-0.20, 2.02, -0.45], az: 16, el: 1.5, w: 2.2, h: 2.98, fov: 32, minD: 1.2, maxD: 6.5, azR: 80, elR: [-6, 40], ap: 0.10, shafts: 0.13, life: 1, stage: [0.35, 0.9, 3.0], ev: 1.12, max: [3.6, 4.3] },
  weaver: { t: [0, 1.0, -0.10], az: -7, el: 36, w: 0.98, h: 0.62, fov: 38, minD: 0.35, maxD: 1.5, azR: 45, elR: [12, 75], ap: 0.55, shafts: 0.05, life: 0.8, stage: [0.4, 0.8, 2.0], ev: 0.80 },
  cards: { t: [-0.55, 2.70, -0.32], az: -34, el: 13, w: 1.40, h: 0.84, fov: 32, minD: 0.5, maxD: 3.2, azR: 60, elR: [-15, 55], ap: 0.45, shafts: 0.045, life: 0.9, stage: [0.55, 0.9, 2.2], ev: 0.70 },
  hooks: { t: [-0.070, 2.945, -0.175], az: -9, el: 6, w: 0.51, h: 0.30, fov: 17, minD: 0.45, maxD: 2.6, azR: 38, elR: [-14, 34], ap: 0.35, shafts: 0.02, life: 0.35, stage: [0.88, 0.28, 0.83], ev: 0.80 },
  shed: { t: [-0.22, 0.998, -0.13], az: -77, el: 2.5, w: 0.32, h: 0.165, fov: 34, minD: 0.2, maxD: 1.2, azR: 28, elR: [-4, 40], ap: 0.38, shafts: 0.03, life: 0.6, stage: [0.55, 0.7, 1.8], ev: 0.74 },
  cloth: { t: [0.02, 1.0, 0.17], az: -16, el: 50, w: 0.27, h: 0.17, fov: 30, minD: 0.045, maxD: 1.2, azR: 100, elR: [14, 86], ap: 0.55, shafts: 0, life: 0.5, stage: [0, 1, 2], ev: 0.80, max: [1.5, 0.5] },
}
/** fine silk: low, straight into the open shed. Few thick threads: from a little higher, with the whole way of the shuttle in the picture. */
const SHED_FINE = { t: [-0.22, 0.998, -0.13], az: -77, el: 2.5, w: 0.32, h: 0.165 }
const SHED_COARSE = { t: [-0.05, 0.985, -0.15], az: -70, el: 13, w: 0.5, h: 0.26 }
const TOUR: Named[] = ['loom', 'cards', 'hooks', 'shed', 'weaver', 'cloth']

/** solid things a gliding camera must not pass through: min xyz, max xyz */
const SOLID: [number, number, number, number, number, number][] = [
  [-0.70, 0, 0.54, -0.50, 2.02, 0.72], [0.50, 0, 0.54, 0.70, 2.02, 0.72], [-0.70, 0, -1.96, -0.50, 2.02, -1.80], [0.50, 0, -1.96, 0.70, 2.02, -1.80],
  [-0.70, 1.82, -1.96, -0.50, 2.05, 0.75], [0.50, 1.82, -1.96, 0.70, 2.05, 0.75],
  [-0.30, 1.98, -0.70, 0.32, 3.5, 0.0], [-1.25, 2.15, -0.68, -0.30, 3.05, -0.02], [-0.45, 0.4, -0.45, 0.45, 2.2, -0.25],
  [-0.62, 0.70, 0.27, 0.62, 1.05, 0.50], [-0.62, 0.92, -1.85, 0.62, 1.06, 0.36], [-9, -1, -9, 9, 0.12, 9],
]
const hits = (p: THREE.Vector3, m = 0.05) => p.x < -2.35 || p.x > 3.0 || p.z > 6.5 || p.z < -3.0 || p.y > 3.85 || SOLID.some((b) => p.x > b[0] - m && p.y > b[1] - m && p.z > b[2] - m && p.x < b[3] + m && p.y < b[4] + m && p.z < b[5] + m)

const ease = (t: number) => t * t * t * (t * (t * 6 - 15) + 10)
const angDiff = (a: number, b: number) => ((b - a + 540) % 360) - 180

export class Director {
  readonly cam = new THREE.PerspectiveCamera(35, 1.6, 0.02, 40)
  view: ViewName = 'loom'
  shotName: Named = 'loom'
  reduced = matchMedia('(prefers-reduced-motion: reduce)').matches
  /** current pose */
  private d = 4; private fov = 34
  /** user offsets, damped */
  private uAz = 0; private uEl = 0; private uZoom = 1; private uPan = new THREE.Vector3()
  private gAz = 0; private gEl = 0; private gZoom = 1; private gPan = new THREE.Vector3()
  private move: { t: number; dur: number; curve: THREE.CatmullRomCurve3; from: { q: THREE.Vector3; fov: number }; } | null = null
  private fovNow = 34
  private pos = new THREE.Vector3(); private look = new THREE.Vector3()
  private w = 1440; private h = 900
  private ins = { left: 0, right: 0, top: 0, bottom: 0 }; private insNow = { left: 0, right: 0, top: 0, bottom: 0 }
  private tourT = 0; private tourI = 0
  ap = 0.2; shafts = 0.1; time = 0
  readonly stage = [0.5, 1, 3]; ev = 1
  /** changes the target of a view, e.g. the column shown in the cutaway */
  readonly shift = new THREE.Vector3()
  /** 'cloth' looks at what is woven: a few lines fill the picture as well as a long piece does */
  setWoven(length: number, fresh: number, pitch: number, dt: number): void {
    // Fine silk: a close piece. Coarse threads: the fell in the upper third with a hand's breadth or two of new lines below it.
    const c = THREE.MathUtils.smoothstep(pitch, 0.0015, 0.004), a = SHED_FINE, b = SHED_COARSE, d = SHOTS.shed
    for (const k of ['az', 'el', 'w', 'h'] as const) d[k] = THREE.MathUtils.lerp(a[k], b[k], c)
    for (let i = 0; i < 3; i++) d.t[i] = THREE.MathUtils.lerp(a.t[i], b.t[i], c)
    const s = SHOTS.cloth, coarse = THREE.MathUtils.smoothstep(pitch, 0.0015, 0.004), k = dt > 0.5 ? 1 : 1 - Math.exp(-dt * 1.5)
    // the very first coarse lines are looked at from near by, right in the middle
    const few = coarse * (1 - THREE.MathUtils.smoothstep(fresh, 0.03, 0.12))
    const w = THREE.MathUtils.clamp(Math.max(length * 1.25, pitch * 26), 0.10, 0.27 + 0.19 * coarse - 0.20 * few), z = THREE.MathUtils.lerp(Math.min(0.115 - 0.05 * coarse, length * 0.5), fresh * 0.5, few)
    s.w += (w - s.w) * k; s.h = s.w * 0.63; s.t[2] += (z - s.t[2]) * k
  }
  get insets(): { left: number; right: number; top: number; bottom: number } { return this.insNow }
  private lastInput = -100

  constructor() { const s = SHOTS.loom; this.jump(s) }

  private fit(s: Shot): number {
    const i = this.insNow, vw = Math.max(80, this.w - i.left - i.right), vh = Math.max(80, this.h - i.top - i.bottom)
    const th = Math.tan((s.fov * Math.PI) / 360), px = (2 * th) / this.h // metres per CSS px at distance 1
    return Math.max(s.w / (px * vw), s.h / (px * vh))
  }
  private place(s: Shot, az: number, el: number, zoom: number, pan: THREE.Vector3, out: THREE.Vector3, look: THREE.Vector3): number {
    const a = (az * Math.PI) / 180, e = (el * Math.PI) / 180, d = THREE.MathUtils.clamp(this.fit(s) * zoom, s.minD, Math.max(s.maxD, this.fit(s)))
    look.set(...s.t).add(pan); if (s === SHOTS.hooks) look.add(this.shift)
    out.set(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e))
    // stay inside the room: where the wall stops us, a wider lens takes over
    let room = 99
    const lo = [-2.3, 0.15, -2.95], hi = [2.95, s.max?.[0] ?? 3.75, s.max?.[1] ?? 3.3], o = [look.x, look.y, look.z], r = [out.x, out.y, out.z]
    for (let i = 0; i < 3; i++) if (Math.abs(r[i]) > 1e-4) room = Math.min(room, Math.max(0.2, ((r[i] > 0 ? hi[i] : lo[i]) - o[i]) / r[i]))
    const D = Math.min(d, room)
    this.fovNow = D < d ? Math.min(66, (Math.atan((Math.tan((s.fov * Math.PI) / 360) * d) / D) * 360) / Math.PI) : s.fov
    out.multiplyScalar(D).add(look)
    return D
  }
  private jump(s: Shot): void { this.move = null; this.d = this.place(s, s.az, s.el, 1, this.uPan, this.pos, this.look); this.fov = this.fovNow; for (let i = 0; i < 3; i++) this.stage[i] = s.stage[i]; this.ev = s.ev; this.ap = s.ap; this.shafts = s.shafts }

  resize(w: number, h: number): void { this.w = w; this.h = h; this.cam.aspect = w / h }
  setInsets(i: { left: number; right: number; top: number; bottom: number }): void { this.ins = { ...i } }

  /** go there at once */
  warp(v: Named): void { this.shotName = v; this.uAz = this.uEl = this.gAz = this.gEl = 0; this.uZoom = this.gZoom = 1; this.uPan.set(0, 0, 0); this.gPan.set(0, 0, 0); this.jump(SHOTS[v]) }

  setView(v: ViewName): void {
    if (v === 'free') { this.view = v; return }
    if (v === 'tour') { this.view = v; this.tourT = 0; this.tourI = Math.max(0, TOUR.indexOf(this.shotName)); return }
    const again = v === this.shotName && this.view === v
    this.view = v; this.go(v, again ? 0.9 : undefined)
  }
  private go(v: Named, dur?: number, cut = false): void {
    this.intro = null
    const s = SHOTS[v]
    const from = this.pos.clone(), q = this.look.clone(), fov = this.fov
    this.shotName = v
    this.uAz = this.uEl = this.gAz = this.gEl = 0; this.uZoom = this.gZoom = 1; this.uPan.set(0, 0, 0); this.gPan.set(0, 0, 0)
    if (this.reduced || cut) { this.jump(s); return }
    const to = new THREE.Vector3(), look = new THREE.Vector3(); this.place(s, s.az, s.el, 1, this.uPan, to, look)
    if (from.distanceTo(to) < 0.03) return
    const curve = this.route(from, to)
    this.move = { t: 0, dur: dur ?? THREE.MathUtils.clamp(0.9 + curve.getLength() * 0.12, 1.0, 1.35), curve, from: { q, fov } }
  }
  /** try the straight line first, then wider and higher detours round the loom */
  private route(a: THREE.Vector3, b: THREE.Vector3): THREE.CatmullRomCurve3 {
    const mk = (out: number, up: number) => {
      const c = new THREE.Vector3(0, 0, -0.5), pts = [a.clone()]
      const aa = Math.atan2(a.x - c.x, a.z - c.z), ab = Math.atan2(b.x - c.x, b.z - c.z), ra = Math.hypot(a.x - c.x, a.z - c.z), rb = Math.hypot(b.x - c.x, b.z - c.z)
      const da = (angDiff((aa * 180) / Math.PI, (ab * 180) / Math.PI) * Math.PI) / 180
      for (let i = 1; i < 6; i++) {
        const t = i / 6, k = Math.sin(t * Math.PI), an = aa + da * t, r = THREE.MathUtils.lerp(ra, rb, t) + out * Math.pow(k, 0.7)
        pts.push(new THREE.Vector3(c.x + Math.sin(an) * r, THREE.MathUtils.lerp(a.y, b.y, t) + up * k, c.z + Math.cos(an) * r))
      }
      pts.push(b.clone()); return new THREE.CatmullRomCurve3(pts, false, 'centripetal')
    }
    let best = mk(0.1, 0), score = 1e9
    for (const [o, u] of [[0.05, 0], [0.35, 0], [0.35, 0.25], [0.7, 0], [0.7, 0.4], [1.1, 0], [1.1, 0.5], [1.6, 0.2], [2.2, 0]]) {
      const c = mk(o, u); let n = 0
      for (let i = 2; i < 47; i++) { const p = c.getPoint(i / 48); if (hits(p)) n++ }
      if (n < score) { score = n; best = c; if (!n) break }
    }
    return best
  }

  /** first impression: from the cards and the machine down the cords to the cloth, then the whole loom */
  opening(): void {
    if (this.reduced) return
    const s = SHOTS.loom, to = new THREE.Vector3(), look = new THREE.Vector3()
    this.shotName = 'loom'; this.view = 'loom'; this.move = null
    this.place(s, s.az, s.el, 1, this.uPan, to, look)
    const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z)
    this.intro = {
      t: 0, dur: 8.5,
      pos: new THREE.CatmullRomCurve3([V(-1.02, 3.02, 0.62), V(-0.86, 2.86, 0.98), V(-0.62, 2.15, 1.42), V(-0.30, 1.52, 1.18), V(0.05, 1.62, 1.75), to], false, 'centripetal'),
      look: new THREE.CatmullRomCurve3([V(-0.44, 2.86, -0.30), V(-0.22, 2.80, -0.32), V(-0.02, 1.95, -0.34), V(0.0, 1.02, -0.06), V(-0.02, 1.15, -0.15), look], false, 'centripetal'),
    }
  }
  private intro: { t: number; dur: number; pos: THREE.CatmullRomCurve3; look: THREE.CatmullRomCurve3 } | null = null
  /** the person takes over: glide on to the view from wherever the camera is */
  private endIntro(): void { if (this.intro) { this.intro = null; this.go(this.shotName) } }

  orbit(dx: number, dy: number): void { this.endIntro(); const s = SHOTS[this.shotName]; this.lastInput = this.time; this.gAz = THREE.MathUtils.clamp(this.gAz - dx * 0.28, -s.azR, s.azR); this.gEl = THREE.MathUtils.clamp(this.gEl + dy * 0.22, s.elR[0] - s.el, s.elR[1] - s.el) }
  zoom(f: number): void { this.endIntro(); const s = SHOTS[this.shotName], d0 = this.fit(s); this.lastInput = this.time; this.gZoom = THREE.MathUtils.clamp(this.gZoom * f, s.minD / d0, Math.max(1.05, s.maxD / d0)) }
  pan(dx: number, dy: number): void {
    const s = SHOTS[this.shotName], k = (2 * Math.tan((this.fov * Math.PI) / 360) * this.d) / this.h; this.lastInput = this.time
    const r = new THREE.Vector3().setFromMatrixColumn(this.cam.matrixWorld, 0), u = new THREE.Vector3().setFromMatrixColumn(this.cam.matrixWorld, 1)
    this.gPan.addScaledVector(r, -dx * k).addScaledVector(u, dy * k).clampLength(0, Math.max(0.12, s.w * 0.6))
  }
  get busy(): boolean { return this.move !== null || this.intro !== null }
  get distance(): number { return this.d }
  get extent(): number { return Math.tan((this.fov * Math.PI) / 360) * this.d }
  get lookAt(): THREE.Vector3 { return this.look }

  update(dt: number, shake: number): void {
    this.time += dt
    const e = 1 - Math.exp(-dt * 7)
    for (const k of ['left', 'right', 'top', 'bottom'] as const) this.insNow[k] += (this.ins[k] - this.insNow[k]) * (this.reduced ? 1 : e)
    if (this.view === 'tour') { this.tourT += dt; if (this.tourT > 11 && this.time - this.lastInput > 6) { this.tourT = 0; this.tourI = (this.tourI + 1) % TOUR.length; this.go(TOUR[this.tourI], 4.2) } }
    const s = SHOTS[this.shotName], u = 1 - Math.exp(-dt * 11)
    this.uAz += (this.gAz - this.uAz) * u; this.uEl += (this.gEl - this.uEl) * u; this.uZoom += (this.gZoom - this.uZoom) * u; this.uPan.lerp(this.gPan, u)
    const to = new THREE.Vector3(), look = new THREE.Vector3()
    const life = this.reduced ? 0 : s.life
    const slow = this.view === 'tour' && !this.reduced ? Math.sin(this.tourT * 0.16) * 7 : 0
    const az = s.az + this.uAz + slow + life * 0.55 * Math.sin(this.time * 0.17), el = s.el + this.uEl + life * 0.32 * Math.sin(this.time * 0.13 + 1)
    this.d = this.place(s, az, el, this.uZoom, this.uPan, to, look)
    const m = this.move, n = this.intro
    if (n) {
      n.t += dt / n.dur
      const k = THREE.MathUtils.smoothstep(n.t, 0, 1) * 0.55 + Math.min(1, n.t) * 0.45, end = THREE.MathUtils.smoothstep(n.t, 0.72, 1)
      this.pos.copy(n.pos.getPoint(k)).lerp(to, end); this.look.copy(n.look.getPoint(k)).lerp(look, end)
      this.fov = THREE.MathUtils.lerp(38, this.fovNow, THREE.MathUtils.smoothstep(n.t, 0.35, 1)); this.d = this.pos.distanceTo(this.look)
      if (n.t >= 1) this.intro = null
    } else if (m) {
      m.t += dt / m.dur
      if (m.t >= 1) { this.move = null; this.pos.copy(to); this.look.copy(look); this.fov = this.fovNow }
      else {
        const k = ease(m.t)
        this.pos.copy(m.curve.getPoint(k)); if (k > 0.8) this.pos.lerp(to, (k - 0.8) * 5 * ((k - 0.8) * 5))
        this.look.copy(m.from.q).lerp(look, ease(Math.min(1, m.t * 1.12))); this.fov = THREE.MathUtils.lerp(m.from.fov, this.fovNow, k); this.d = this.pos.distanceTo(this.look)
      }
    } else { this.pos.copy(to); this.look.copy(look); this.fov = this.fovNow }
    const f = 1 - Math.exp(-dt * 3); this.ap += (s.ap - this.ap) * f; this.shafts += (s.shafts - this.shafts) * f
    for (let i = 0; i < 3; i++) this.stage[i] += (s.stage[i] - this.stage[i]) * f
    this.ev += (s.ev - this.ev) * f
    const c = this.cam
    c.position.copy(this.pos); c.fov = this.fov
    if (shake > 0 && life) { c.position.y += Math.sin(this.time * 71) * shake * 0.0009 * Math.min(1, this.d); c.position.x += Math.sin(this.time * 57 + 1) * shake * 0.0006 * Math.min(1, this.d) }
    c.near = THREE.MathUtils.clamp(this.d * 0.06, 0.008, 0.1); c.far = 14
    c.lookAt(this.look)
    const i = this.insNow
    c.setViewOffset(this.w, this.h, (i.right - i.left) / 2, (i.bottom - i.top) / 2, this.w, this.h)
    c.updateMatrixWorld()
  }
}
