/** Round parts get more sides without coming apart. */
import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { newRods, pegPlates, roundOff } from '../src/scene/round'

/** every edge in space must belong to exactly two triangles */
function open(g: THREE.BufferGeometry): number {
  const p = g.attributes.position, n = new Map<string, number>(), k = (i: number): string => [p.getX(i), p.getY(i), p.getZ(i)].map((v) => Math.round(v * 1e6)).join()
  const ix = g.index!
  for (let t = 0; t < ix.count; t += 3) { const v = [0, 1, 2].map((c) => k(ix.getX(t + c))); if (new Set(v).size < 3) continue; for (let c = 0; c < 3; c++) { const e = [v[c], v[(c + 1) % 3]].sort().join('|'); n.set(e, (n.get(e) ?? 0) + 1) } }
  return [...n.values()].filter((q) => q !== 2).length
}
const volume = (g: THREE.BufferGeometry): number => { const p = g.attributes.position, ix = g.index!, v = [0, 1, 2].map(() => new THREE.Vector3()); let s = 0; for (let t = 0; t < ix.count; t += 3) { v.forEach((q, c) => q.fromBufferAttribute(p, ix.getX(t + c))); s += v[0].dot(v[1].clone().cross(v[2])) / 6 } return s }

describe('round parts', () => {
  for (const [what, top, bottom] of [['rod', 0.012, 0.012], ['pin', 0.004, 0.006]] as const) it(`${what}: all points on the curve, closed, no facet left to see`, () => {
    const g = new THREE.CylinderGeometry(top, bottom, 0.03, 12), r = roundOff(g, 0.00005), p = r.attributes.position, n = r.attributes.normal, h = 0.03
    expect(open(r)).toBe(0); expect(r.index!.count).toBeGreaterThan(g.index!.count)
    for (let i = 0; i < p.count; i++) if (Math.abs(n.getY(i)) < 0.5) expect(Math.hypot(p.getX(i), p.getZ(i))).toBeCloseTo(bottom + (top - bottom) * (p.getY(i) / h + 0.5), 5)
    const exact = (Math.PI * h * (top * top + top * bottom + bottom * bottom)) / 3
    expect(volume(r) / exact).toBeGreaterThan(0.98); expect(volume(r) / exact).toBeLessThan(1.0001)
  })
  it('a rod pushed on to a grid of 2 mm is turned anew in the same place', () => {
    const g = new THREE.CylinderGeometry(0.012, 0.012, 0.05, 20, 4), p = g.attributes.position, grid = (v: number): number => Math.round(v / 0.00195) * 0.00195
    for (let i = 0; i < p.count; i++) p.setXYZ(i, grid(p.getX(i) + 2.6), grid(p.getY(i) + 0.3), grid(p.getZ(i) + 2.1))
    const r = newRods(g), q = r.attributes.position, ix = r.index!; expect(r).not.toBe(g); expect(open(r)).toBe(0)
    const seen = new Set(Array.from({ length: ix.count }, (_, i) => ix.getX(i))), far = [...seen].map((i) => Math.hypot(q.getX(i) - 2.6, q.getZ(i) - 2.1))
    expect(Math.max(...far)).toBeLessThan(0.0136); expect(Math.max(...far)).toBeGreaterThan(0.0119)
    expect(volume(r) / (Math.PI * 0.012 ** 2 * 0.05)).toBeGreaterThan(0.9)
  })
  it('the peg plates look towards the cards', () => { const n = pegPlates().attributes.normal; expect(Array.from({ length: n.count }, (_, i) => n.getX(i)).filter((x) => x > 0.01)).toEqual([]) })
  it('a ball stays a ball', () => {
    const r = roundOff(new THREE.SphereGeometry(0.01, 14, 10)), p = r.attributes.position
    for (let i = 0; i < p.count; i++) expect(Math.hypot(p.getX(i), p.getY(i), p.getZ(i))).toBeCloseTo(0.01, 4)
  })
  it('leaves boxes and square or six-sided pieces alone', () => {
    for (const g of [new THREE.BoxGeometry(0.1, 0.1, 0.1), new THREE.CylinderGeometry(0.01, 0.01, 0.01, 6)]) expect(roundOff(g)).toBe(g)
  })
})
