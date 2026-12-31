/** Nothing at the beat passes through anything else: reed against cloth, blades against warp, weft against everything around it. */
import { describe, expect, it } from 'vitest'
import { griffe, reed as reedLaw, shuttle as shuttleLaw } from '../src/core/cycle'
import { BLADE, BOX, lowerWarp, RACE, raceTop, reedBehind, reedLayout, sleyAngle, sleyToWorld, SHUTTLE, upperWarp, warpRadius, weftPath, weftRadius, bowOut, xInReed, type V3 } from '../src/scene/beat'
import { edgeThreads } from '../src/core/edge'
import { CLOTH_Y } from '../src/scene/dims'

const WARPS = [8, 16, 23, 40, 96, 112, 119, 120, 160, 192, 200, 239, 300, 400, 640, 800, 1200, 1201, 1600, 2400, 2401]
const pitchOf = (ends: number): number => Math.min(720 / ends, 6) / 1000
const PHASES = Array.from({ length: 201 }, (_, i) => Math.min(0.9999, i / 200))
/** back into sley coordinates */
const toSley = (p: V3, angle: number): V3 => { const y = p[1] - 1.95, z = p[2] + 0.04, c = Math.cos(angle), s = Math.sin(angle); return [p[0], y * c + z * s, -y * s + z * c] }

describe('reed', () => {
  it('stops with the front of its blades at the last weft and is fully drawn back in between', () => {
    let nearest = -1
    for (const p of PHASES) {
      const a = sleyAngle(reedBehind(reedLaw(p)))
      for (const ends of WARPS) { const thick = weftRadius(pitchOf(ends)); for (const dy of [-thick, 0, thick]) {
        // height of the cloth on the front of the blade
        const y = (CLOTH_Y + dy - 1.95 + BLADE.halfDepth * Math.sin(a)) / Math.cos(a), front = sleyToWorld([0, y, BLADE.halfDepth], a)
        expect(front[1]).toBeCloseTo(CLOTH_Y + dy, 6); expect(front[2], `phase ${p}, ${ends} ends`).toBeLessThanOrEqual(1e-5); nearest = Math.max(nearest, front[2])
      } }
    }
    expect(nearest).toBeGreaterThan(-0.0003)
    expect(reedBehind(reedLaw(0.45))).toBeCloseTo(0.23, 6)
  })
  it('has its blades in the gaps between the threads, for any number of ends', () => {
    for (const ends of WARPS) {
      const pitch = pitchOf(ends), r = warpRadius(pitch), l = reedLayout(ends, pitch), what = `${ends} ends, pitch ${(pitch * 1000).toFixed(3)} mm`
      expect(Math.abs(l.spacing / pitch - Math.round(l.spacing / pitch)), what).toBeLessThan(1e-9)
      expect(l.spacing, what).toBeGreaterThan(0.0027); expect(l.spacing, what).toBeLessThan(0.0061)
      if (pitch >= 0.0028) expect(l.spacing, what).toBeCloseTo(pitch, 9)
      const blades = Array.from({ length: l.count }, (_, i) => l.first + i * l.spacing)
      expect(blades[0], what).toBeLessThan(-0.36); expect(blades[blades.length - 1], what).toBeGreaterThan(0.36); expect(-blades[0], what).toBeLessThan(0.3751)
      let before = -Infinity
      for (let i = 0; i < ends; i++) {
        const x = (i - (ends - 1) / 2) * pitch, q = xInReed(x, l)
        const near = blades.reduce((m, b) => Math.min(m, Math.abs(b - q)), 1)
        expect(near - BLADE.halfThick - r, `${what}, thread ${i}`).toBeGreaterThan(0)
        expect(q - before, `${what}, thread ${i} beside its neighbour`).toBeGreaterThan(2 * r); before = q
        expect(Math.abs(q - x), what).toBeLessThan(0.0005)
      }
    }
  })
})

describe('weft in progress', () => {
  it('touches only its supports: never the reed, the race, the box, the shuttle or a raised thread', () => {
    const low: Record<string, [number, string]> = {}
    const need = (name: string, v: number, where: string): void => { if (!low[name] || v < low[name][0]) low[name] = [v, where] }
    for (const ends of WARPS) for (const dir of [1, -1]) for (const dry of [false, true]) for (const p of PHASES) {
      const pitch = pitchOf(ends), hw = (ends / 2 + edgeThreads(pitch * 1000)) * pitch, rf = weftRadius(pitch), rw = warpRadius(pitch), a = sleyAngle(reedBehind(dry ? 0 : reedLaw(p))), lift = Math.max(0, griffe(p) - 6) / 1000
      const way = weftPath(p, dir, hw, pitch, dry), where = `${ends} ends, dir ${dir}, phase ${p}${dry ? ', dry' : ''}`
      const sx = dir * SHUTTLE.park * (2 * (dry ? 0 : shuttleLaw(p)) - 1), open = !dry && p >= 0.38 && p < 0.7
      for (let i = 0; i + 1 < way.length; i++) for (let k = 0; k < 6; k++) {
        const t = k / 6, w = way[i].map((v, n) => v + (way[i + 1][n] - v) * t) as V3, q = toSley(w, a), inside = Math.abs(w[0]) < hw, mm = 1000
        need('finite', w.every(Number.isFinite) ? 1 : -1, where)
        if (Math.abs(w[0]) < BLADE.reach) need('blades', (q[2] - BLADE.halfDepth - rf) * mm, where)
        if (Math.abs(w[0]) < 0.68 && q[2] > RACE.z0 && q[2] < RACE.z1) need('race', (q[1] - raceTop(q[2]) - rf) * mm, where)
        if (Math.abs(w[0]) > BOX.x && q[2] > BOX.z0 - rf && q[2] < BOX.z1 + rf) need('box wall', (q[1] - BOX.top - rf) * mm, where)
        if (inside && w[2] < -0.005 && !dry && p >= 0.38) { if (lift * -w[2] / 0.35 > 2.5 * (rw + rf)) need('lower threads', (w[1] - rf - lowerWarp(w[2], pitch) - rw) * mm, where); const room = upperWarp(w[2], lift, pitch) - lowerWarp(w[2], pitch); if (open && room > 2 * (rw + rf)) need('raised threads', (upperWarp(w[2], lift, pitch) - rw - w[1] - rf) * mm, where) }
        if (inside && p >= 0.38 && p < 0.75 && !dry) need('last weft', (0.5 * pitch - w[2]) * mm + 1e-6, where)
        // the body of the shuttle, narrowing to its tips; the eye lies on its side
        const u = (q[0] - sx) / SHUTTLE.half; if (Math.abs(u) < 1 && i < way.length - 2) { const env = Math.pow(1 - Math.pow(Math.abs(u), 3.2), 0.575); need('shuttle', Math.hypot(Math.max(0, Math.abs(q[2] - 0.023) - 0.0175 * env), Math.max(0, Math.abs(q[1] + 0.978) - 0.0125 * env)) * mm, where) }
      }
      // it bends only where something holds it
      for (let i = 1; i + 1 < way.length; i++) {
        const A = way[i - 1], B = way[i], C = way[i + 1], u = B.map((v, n) => v - A[n]), v = C.map((q, n) => q - B[n]), lu = Math.hypot(...u), lv = Math.hypot(...v); if (lu < 2e-4 || lv < 2e-4) continue
        const turn = (Math.acos(Math.min(1, (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / lu / lv)) * 180) / Math.PI
        if (turn > 8 && !(Math.abs(B[0]) > hw - 0.001 && Math.abs(B[0]) < hw + 1.3 * bowOut(pitch))) { // the bow round the outermost thread is slack
          const held = Math.min(Math.abs(Math.abs(B[0]) - hw), Math.abs(Math.abs(B[0]) - BOX.x), Math.abs(B[0]) < hw ? Math.abs(B[1] - lowerWarp(B[2], pitch) - Math.min(1, -B[2] / 0.004) * (rw + rf)) : 1, Math.abs(B[0]) < hw ? Math.abs(upperWarp(B[2], lift, pitch) - rw - rf - B[1]) : 1); need('support at a bend, mm away (minus)', -held * 1000, where) }
      }
      const end = toSley(way[way.length - 1], a); need('starts at the cloth (minus mm)', -Math.abs(Math.abs(way[0][0]) - hw) * 1000, where); need('ends at the shuttle (minus mm)', -Math.abs(end[0] - sx) * 1000, where)
    }
    console.log(Object.fromEntries(Object.entries(low).map(([k, v]) => [k, `${v[0].toFixed(3)} at ${v[1]}`])))
    for (const n of ['finite', 'blades', 'race', 'raised threads', 'last weft']) expect(low[n][0], `${n}: ${low[n][1]}`).toBeGreaterThan(-0.02)
    if (low['box wall']) expect(low['box wall'][0], low['box wall'][1]).toBeGreaterThan(-0.02) // it normally never comes near
    expect(low['lower threads'][0], low['lower threads'][1]).toBeGreaterThan(-0.02); expect(low.shuttle[0], low.shuttle[1]).toBeGreaterThan(-0.01)
    expect(low['support at a bend, mm away (minus)']?.[0] ?? 0, low['support at a bend, mm away (minus)']?.[1]).toBeGreaterThan(-7) // inside the warp it rests on threads, which stand up to 6 mm apart
    expect(low['starts at the cloth (minus mm)'][0]).toBeGreaterThan(-1.7); expect(low['ends at the shuttle (minus mm)'][0]).toBeGreaterThan(-0.01)
  }, 60_000)
})
