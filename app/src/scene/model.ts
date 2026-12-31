/** The loom's frame and big moving parts: loaded from loom.glb, or built from plain boxes when the file is missing. Same names, same motion. */
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { installLightmaps } from './common'
import { newRods, pegPlates, roundOff } from './round'
import { CLOTH_Y, CYL, layout, LM, MACH, MM, MX, MY, MZ, PAL } from './dims'

export interface Model {
  group: THREE.Group
  parts: Record<string, THREE.Object3D | undefined>
  /** rest transforms, so that motion is added to them */
  rest: Map<THREE.Object3D, { p: THREE.Vector3; q: THREE.Quaternion }>
  greybox: boolean
  meshes: THREE.Mesh[]
}
/**
 * The walls run a little past the corners of the room so that no light leaks in. That hidden overhang is lit from outside, and in
 * the lightmap its light creeps round the corner as a bright line. So the walls are cut off at the corner, and the last few
 * centimetres take the light from just beside it.
 */
export function trimCorners(mesh: THREE.Mesh): void {
  const g = mesh.geometry, p = g.getAttribute('position'), n = g.getAttribute('normal'), uv = g.getAttribute('uv1'), ix = g.index
  if (!p || !n || !uv || !ix) return
  mesh.updateWorldMatrix(true, false)
  const W = Array.from({ length: p.count }, (_, i) => new THREE.Vector3().fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld))
  const back = new THREE.Matrix4().copy(mesh.matrixWorld).invert(), lim = { x: [-2.6, 3.2], z: [-3.2, 3.6] }, INSET = 0.07, LAP = 0.002
  const place = new Map<number, THREE.Vector3>(), light = new Map<number, THREE.Vector2>()
  for (let t = 0; t < ix.count; t += 3) {
    const id = [0, 1, 2].map((k) => ix.getX(t + k)), tri = id.map((i) => W[i]), axis = Math.abs(n.getZ(id[0])) > 0.9 ? 'x' : Math.abs(n.getX(id[0])) > 0.9 ? 'z' : null
    if (!axis) continue
    const [lo, hi] = lim[axis], uvs = id.map((i) => new THREE.Vector2(uv.getX(i), uv.getY(i)))
    for (const i of id) {
      const c = W[i][axis]; if (c > lo - 0.02 && c < hi + 0.02) continue
      const low = c < lo, at = W[i].clone(), from = W[i].clone()
      at[axis] = low ? lo - LAP : hi + LAP; from[axis] = low ? lo + INSET : hi - INSET
      const b = THREE.Triangle.getBarycoord(from, tri[0], tri[1], tri[2], new THREE.Vector3()); if (!b) continue
      place.set(i, at.applyMatrix4(back)); light.set(i, new THREE.Vector2().addScaledVector(uvs[0], b.x).addScaledVector(uvs[1], b.y).addScaledVector(uvs[2], b.z))
    }
  }
  // the model may be packed in small integers: unpack what is changed here
  const P = new Float32Array(p.count * 3), Q = new Float32Array(p.count * 2)
  for (let i = 0; i < p.count; i++) { const a = place.get(i), l = light.get(i); P.set(a ? a.toArray() : [p.getX(i), p.getY(i), p.getZ(i)], i * 3); Q.set(l ? l.toArray() : [uv.getX(i), uv.getY(i)], i * 2) }
  g.setAttribute('position', new THREE.BufferAttribute(P, 3)); g.setAttribute('uv1', new THREE.BufferAttribute(Q, 2)); g.computeBoundingSphere()
}

interface Bake { gain: number; encoding: 'srgb' | 'linear' | 'rgbm8'; nodes: Record<string, string> }
/** lightmaps.json next to the model says which node uses which image; without it the loom is lit by the room image alone */
export async function loadLightmaps(m: Model): Promise<boolean> {
  const base = `${import.meta.env.BASE_URL}models/`
  let b: Bake
  try { const r = await fetch(`${base}lightmaps.json`); if (!r.ok || !(r.headers.get('content-type') ?? '').includes('json')) return false; b = await r.json() as Bake } catch { return false }
  const files = [...new Set(Object.values(b.nodes))], tex = new Map<string, THREE.Texture>()
  await Promise.all(files.map(async (f) => {
    const t = await new THREE.TextureLoader().loadAsync(base + f)
    t.flipY = false; t.channel = 1; t.colorSpace = b.encoding === 'srgb' ? THREE.SRGBColorSpace : THREE.NoColorSpace
    t.generateMipmaps = b.encoding !== 'rgbm8'; t.minFilter = t.generateMipmaps ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter; t.anisotropy = 4
    tex.set(f, t)
  }))
  installLightmaps(b.encoding === 'rgbm8')
  const clones = new Map<string, THREE.Material>()
  for (const mesh of m.meshes) {
    if (mesh.name.startsWith('RoomWalls') || mesh.parent?.name === 'RoomWalls') trimCorners(mesh)
    let f: string | undefined
    for (let o: THREE.Object3D | null = mesh; o && !f; o = o.parent) f = b.nodes[o.name]
    if (!f || !mesh.geometry.getAttribute('uv1')) continue
    const src = mesh.material as THREE.MeshStandardMaterial, k = `${src.uuid}|${f}`
    let c = clones.get(k) as THREE.MeshStandardMaterial | undefined
    if (!c) { c = src.clone(); c.lightMap = tex.get(f)!; c.lightMapIntensity = (b.gain ?? 1) * Math.PI; clones.set(k, c) }
    mesh.material = c
  }
  return true
}
export const MOVING = ['Griffe', 'AntiTwistGrid', 'CardBatten', 'Cylinder', 'Catch', 'Hammer', 'TopShaft', 'Treadle', 'Sley', 'Shuttle', 'WarpBeam', 'ClothBeam', 'Ratchet'] as const

export async function loadModel(onProgress: (f: number) => void): Promise<Model> {
  let group: THREE.Group | null = null
  let greybox = false
  try {
    const url = `${import.meta.env.BASE_URL}models/loom.glb`
    const head = await fetch(url, { method: 'HEAD' })
    if (!head.ok || (head.headers.get('content-type') ?? '').includes('html')) throw new Error('no loom.glb')
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
    const gltf = await loader.loadAsync(url, (e) => { if (e.total) onProgress(e.loaded / e.total) })
    group = gltf.scene
  } catch (e) {
    console.info('scene: plain stand-in for the loom model:', (e as Error).message)
    group = standIn(); greybox = true
  }
  const parts: Model['parts'] = {}
  const rest: Model['rest'] = new Map()
  const meshes: THREE.Mesh[] = []
  group.updateMatrixWorld(true)
  group.traverse((o) => {
    if ((MOVING as readonly string[]).includes(o.name) || /^(NeedleBoard|SpringBox|RestBoard|ComberBoard|LeaseRods|CardCradle|Bench|BreastBeam|CardCradleHigh)$/.test(o.name)) parts[o.name] = o
    if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh)
    rest.set(o, { p: o.position.clone(), q: o.quaternion.clone() })
  })
  if (!greybox) for (const m of meshes) if (/^(LoomFrameStand|CardBatten|Cylinder|Hammer|Catch|CardCradle|Griffe|MachineFrame|NeedleBoard|NeedleRack|TopShaft|LeaseRods|WarpBeam|ClothBeam|BreastBeam)/.test(m.name) && m.geometry.attributes.position.count < 6000) {
    const g = m.name.startsWith('NeedleBoard') && (m.material as THREE.Material).name === 'brass' ? pegPlates() : roundOff(/^(CardCradle|MachineFrame|LoomFrameStand)/.test(m.name) ? newRods(m.geometry) : m.geometry); if (g !== m.geometry) { m.geometry.dispose(); m.geometry = g }
  }
  onProgress(1)
  return { group, parts, rest, greybox, meshes }
}

function standIn(): THREE.Group {
  const root = new THREE.Group()
  const mats: Record<string, THREE.MeshStandardMaterial> = {}
  const mat = (name: string, color: string, roughness: number, metalness = 0) => (mats[name] ??= new THREE.MeshStandardMaterial({ name, color, roughness, metalness }))
  const walnut = mat('walnut', '#6b4427', 0.55), iron = mat('iron', PAL.iron, 0.45, 0.8), knife = mat('knife', '#aab0b6', 0.28, 0.95)
  const light = mat('wood_light', '#a87a4a', 0.6), plaster = mat('plaster', PAL.limewash, 0.95), floor = mat('floor', '#6a4a30', 0.7)
  const node = (name: string, x = 0, y = 0, z = 0, parent: THREE.Object3D = root) => { const g = new THREE.Group(); g.name = name; g.position.set(x, y, z); parent.add(g); return g }
  const box = (p: THREE.Object3D, w: number, h: number, d: number, x: number, y: number, z: number, m: THREE.Material) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = b.receiveShadow = true; p.add(b); return b
  }
  const rod = (p: THREE.Object3D, r: number, len: number, x: number, y: number, z: number, axis: 'x' | 'y' | 'z', m: THREE.Material) => {
    const c = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 24), m); if (axis === 'x') c.rotation.z = Math.PI / 2; if (axis === 'z') c.rotation.x = Math.PI / 2
    c.position.set(x, y, z); c.castShadow = c.receiveShadow = true; p.add(c); return c
  }
  // Room
  const room = node('Room')
  box(room, 6, 0.05, 7, 0.4, -0.025, -0.4, floor)
  box(room, 6, 4.2, 0.1, 0.4, 2.1, -3.2, plaster)
  box(room, 0.1, 4.2, 7, 3.0, 2.1, -0.4, plaster)
  const w = layout.window
  const wall = (y0: number, y1: number, z0: number, z1: number) => box(room, 0.2, y1 - y0, z1 - z0, w.x - 0.1, (y0 + y1) / 2, (z0 + z1) / 2, plaster).castShadow = false
  wall(0, w.y0, -3.2, 3.2); wall(w.y1, 4.2, -3.2, 3.2); wall(w.y0, w.y1, -3.2, w.z0); wall(w.y0, w.y1, w.z1, 3.2)
  // Loom frame
  const fr = node('LoomFrame')
  for (const x of [-0.6, 0.6]) {
    for (const z of [0.62, -1.88]) box(fr, 0.1, 1.86, 0.1, x, 0.93, z, walnut)
    box(fr, 0.1, 0.14, 2.7, x, 1.93, -0.63, walnut)
  }
  for (const z of [0.62, -1.88]) box(fr, 1.1, 0.1, 0.08, 0, 0.42, z, walnut)
  box(fr, 1.1, 0.12, 0.09, 0, 1.93, -1.88, walnut)
  // Machine frame on its stand
  const mf = node('MachineFrame'), ff = node('MachineFrameFront')
  for (const [g, z] of [[ff, -0.10], [mf, -0.60]] as const) {
    box(g, 0.06, 1.45, 0.045, -0.105, 2.725, z, walnut); box(g, 0.06, 1.45, 0.045, 0.235, 2.725, z, walnut)
    box(g, 0.42, 0.06, 0.045, 0.065, 3.42, z, walnut); box(g, 1.3, 0.09, 0.07, 0, 2.045, z, walnut)
  }
  const nb = MACH.needleBoard
  box(node('NeedleBoard'), nb.thick * MM, nb.high * MM, 0.42, MX + 0.006, MY + 0.264, MZ, walnut)
  box(node('SpringBox'), 0.05, 0.07, 0.42, MX + 0.32, MY + 0.264, MZ, light)
  box(node('RestBoard'), 0.23, 0.019, 0.4, MX + 0.1375, MY - 0.0095, MZ, walnut)
  // Griffe
  const gr = node('Griffe')
  const lean = (MACH.knife.leanDeg * Math.PI) / 180
  for (let r = 0; r < 8; r++) {
    const top = MX + (50 + r * 25 - 1.1 - 1) * MM
    const b = box(gr, 0.0025, 0.026, 0.40, top - 0.013 * Math.sin(lean) - 0.00125, MY + 0.339 - 0.013 * Math.cos(lean), MZ, knife); b.rotation.z = -lean
  }
  for (const z of [MZ + 0.21, MZ - 0.21]) box(gr, 0.235, 0.05, 0.02, MX + 0.13, MY + 0.335, z, iron)
  box(gr, 0.03, 0.03, 0.44, MX + 0.1375, MY + 0.43, MZ, iron)
  for (const z of [MZ + 0.21, MZ - 0.21]) box(gr, 0.03, 0.10, 0.02, MX + 0.1375, MY + 0.39, z, iron)
  const at = node('AntiTwistGrid')
  for (let r = 0; r < 8; r++) box(at, 0.006, 0.004, 0.4, MX + (45 + 25 * r) * MM, MY + 0.013, MZ, light)
  // Card batten with its prism
  const cb = node('CardBatten', CYL.x, CYL.y + CYL.pivot, MZ)
  for (const s of [-1, 1]) box(cb, 0.035, 0.46, 0.022, 0, -0.21, s * 0.262, walnut)
  box(cb, 0.035, 0.04, 0.52, 0, 0, 0, walnut)
  const cy = node('Cylinder', 0, -CYL.pivot, 0, cb)
  box(cy, 0.0596, 0.0596, 0.43, 0, 0, 0, light)
  for (const s of [-1, 1]) { box(cy, 0.05, 0.05, 0.02, 0, 0, s * 0.226, iron); rod(cy, 0.008, 0.03, 0, 0, s * 0.245, 'z', iron) }
  // Shaft
  const ts = node('TopShaft', 0, 3.395, -0.29)
  rod(ts, 0.014, 0.8, 0.12, 0, 0, 'x', iron); rod(ts, 0.06, 0.05, 0, 0, 0, 'x', light); rod(ts, 0.15, 0.03, 0.43, 0, 0, 'x', walnut)
  // Harness boards
  box(node('ComberBoard'), 0.8, 0.01, 0.11, 0, 1.185, -0.35, light)
  const lr = node('LeaseRods'); for (const l of layout.lease) rod(lr, layout.leaseR, 0.95, 0, l.y, l.z, 'x', light)
  const wb = node('WarpBeam', 0, layout.warpBeam.y, layout.warpBeam.z); rod(wb, layout.warpBeam.r - 0.004, 1.14, 0, 0, 0, 'x', walnut)
  const bb = node('BreastBeam', 0, layout.breast.y, layout.breast.z); rod(bb, layout.breast.r - 0.0005, 1.14, 0, 0, 0, 'x', light)
  const cl = node('ClothBeam', 0, layout.clothBeam.y, layout.clothBeam.z); rod(cl, layout.clothBeam.r - 0.002, 1.14, 0, 0, 0, 'x', walnut)
  // Sley: swords, cap, reed, race
  const sl = node('Sley', 0, LM.sleyPivotZ * MM, -0.04)
  const Y = CLOTH_Y - LM.sleyPivotZ * MM
  for (const x of [-0.53, 0.53]) box(sl, 0.035, 1.0, 0.03, x, Y / 2, 0.02, walnut)
  box(sl, 1.3, 0.05, 0.035, 0, Y + 0.075, 0.02, walnut); box(sl, 1.3, 0.09, 0.075, 0, Y - 0.082, 0.035, walnut)
  const sh = node('Shuttle', -0.525, -0.986, 0.0275, sl); box(sh, 0.25, 0.025, 0.035, 0, 0.0125, 0, light)
  const tr = node('Treadle', 0.12, 0.09, -1.6); box(tr, 0.09, 0.035, 1.9, 0, 0, 0.95, walnut); box(tr, 0.5, 0.03, 0.09, 0.15, 0.03, 1.84, walnut)
  const cc = node('CardCradle')
  for (const z of layout.railZ) { box(cc, 0.68, 0.02, 0.02, (layout.railX0 + layout.railX1) / 2, layout.railY - 0.012, z, walnut); box(cc, 0.03, 0.62, 0.03, layout.railX0 + 0.02, 2.31, z + Math.sign(z - MZ) * 0.03, walnut) }
  return root
}
