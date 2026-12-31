/** Hooks, needles and springs: 400 of each and eight spare hooks for the selvage, posed in the vertex shader from the cards and the phase. */
import * as THREE from 'three'
import { SPARE_COLUMN } from '../core/edge'
import { MACH, MX } from './dims'
import { bound, instanced, patch, tubeGeometry } from './common'

const V = (x: number, y: number, z = 0) => new THREE.Vector3(x, y, z)

function hookPath(q: number): THREE.Vector3[] {
  const p: THREE.Vector3[] = [V(-10, MACH.lowerBendLeg), V(-10, 60), V(-10, 5)]
  const n = q > 0 ? 8 : 5
  for (let i = 1; i < n; i++) { const a = Math.PI + (i / n) * Math.PI; p.push(V(-5 + 5 * Math.cos(a), 5 + 5 * Math.sin(a))) }
  p.push(V(0, 5), V(0, 90), V(0, 180), V(0, 235), V(0, 290), V(0, 325), V(0, 342.6))
  for (let i = 1; i <= n; i++) { const a = (i / n) * Math.PI; p.push(V(-3.5 + 3.5 * Math.cos(a), 342.6 + 3.5 * Math.sin(a))) }
  p.push(V(-7, 339.5), V(-7.2, 336))
  return p
}

const COMMON_V = /* glsl */ `
in float aRad; uniform float uFirst;
out vec4 vK; /* highlight, fade, raised 0..1, pushed 0..1 */
out float vAl;
float jWire(vec3 centre, float r){ /* never thinner than about a pixel; the lost width becomes transparency */
  #ifdef J_SHADOW
    vAl = 1.; return max(r, .0009);
  #else
    float m = .55 * uPx * distance(cameraPosition, centre); vAl = min(1., r / m); return max(r, m);
  #endif
}
`
const COMMON_F = /* glsl */ `
in vec4 vK; in float vAl;
const vec3 J_GOLD = vec3(1., .56, .13), J_MADDER = vec3(.80, .035, .02);
float jTint;
`
const F_COLOR = /* glsl */ `
diffuseColor.a = vAl; if (vK.y < .01) discard;
diffuseColor.rgb *= mix(1., .3, uDim * (1. - vK.x));
jTint = max(vK.x, uCut * smoothstep(.55, 1., vK.y) * (1. - uDim * .8) * .8);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(1., .60, .16), jTint * smoothstep(.02, .25, vK.z) * .9);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.72, .05, .03), jTint * vK.w * .92);
`
/** gold while it is lifted, madder while a blank pushes; strong on the highlighted hook, gentle in the cutaway's front column */
const F_GLOW = /* glsl */ `
totalEmissiveRadiance += mix(J_GOLD * (.10 * vK.x + .75 * smoothstep(0., .3, vK.z) * jTint), J_MADDER * .42 * jTint, vK.w) * (1. + .8 * vK.x);
`
const HEAD = /* glsl */ `
float hook = float(gl_InstanceID) + uFirst; float col = floor(hook / 8.), row = hook - col * 8.;
vec4 st = jState(hook); float hole = step(.5, st.r), nxt = step(.5, st.g);
vec3 m = jHook(row, hole, nxt);
float blank = (uCyc.z > .5 ? hole : nxt) > .5 ? 0. : clamp((9. - uCyc.y) / 9., 0., 1.);
/* the refused hooks keep a faint madder while the chosen ones rise, so that the choice can be read at hand speed */
float refused = (1. - hole) * step(.5, st.a) * .68 * smoothstep(.02, .06, uCyc.w) * (1. - smoothstep(.40, .55, uCyc.w));
vK = vec4(st.b, jFade(col), clamp(m.x / 90., 0., 1.), max(blank, refused));
`

function wires(name: string, geo: THREE.BufferGeometry, body: string, mat: THREE.MeshStandardMaterialParameters): THREE.Mesh<THREE.InstancedBufferGeometry> {
  const uniforms = { uFirst: { value: 0 } }
  const m = patch(new THREE.MeshStandardMaterial({ transparent: true, ...mat }), {
    key: `wire-${name}`, uniforms, vPars: COMMON_V, vMain: HEAD + body, fPars: COMMON_F, fColor: F_COLOR, fEmissive: F_GLOW, fOut: 'outgoingLight *= vK.y;',
  })
  const mesh = new THREE.Mesh(instanced(geo, 400), m)
  bound(mesh, 0, 2.87, -0.35, 0.45)
  mesh.name = `gen_${name}`
  mesh.userData.first = uniforms.uFirst
  const depth = new THREE.MeshDepthMaterial({ depthPacking: THREE.BasicDepthPacking })
  depth.defines = { J_SHADOW: 1 }
  mesh.customDepthMaterial = patch(depth, { key: `wired-${name}`, uniforms, vPars: COMMON_V, vMain: HEAD + body, fPars: COMMON_F, fColor: 'if (vK.y < .5) discard;' })
  mesh.castShadow = true
  mesh.receiveShadow = true
  return mesh
}

export interface Machine {
  group: THREE.Group
  setQuality(q: number): void
  /** near: the machine fills the picture. cut: springs and needle eyes are only visible in the cutaway, in the first columns behind the cut */
  frame(near: boolean, cut: number, col: number): void
  variants(): THREE.Object3D[]
}

export function buildMachine(): Machine {
  const group = new THREE.Group()
  const make = (q: number) => {
    const sides = q === 0 ? 4 : q === 1 ? 6 : 8
    const hooks = wires('hook', tubeGeometry(hookPath(q), sides, MACH.hookWire / 2), /* glsl */ `
      float a = atan(m.y + uQuiver * hole * sin(uTime * 74. + hook * 1.7) * (.6 + .8 * jHash(hook)), 345.);
      float ca = cos(a), sa = sin(a);
      vec3 c = vec3(position.x * ca + position.y * sa, -position.x * sa + position.y * ca, position.z);
      vec3 n = vec3(normal.x * ca + normal.y * sa, -normal.x * sa + normal.y * ca, normal.z);
      vec3 w = vec3(jRowX(row) + c.x * .001, jMY + (c.y + m.x) * .001, jColZ(col) + .0022 + c.z * .001);
      jPos = w + n * jWire(w, aRad * .001); jNor = n;
    `, { color: '#8d9299', metalness: 0.92, roughness: 0.34 })
    const steel = { color: '#a9adb0', metalness: 0.95, roughness: 0.28 }
    const e = MACH.needleLoopEndU
    const needles = wires('needle', tubeGeometry(
      [V(MACH.needlePointU, 0), V(-9, 0), V(0, 0), V(60, 0), V(130, 0), V(200, 0), V(262, 0), V(266, 2), V(e - 2, 2), V(e, 0), V(e - 2, -2), V(266, -2), V(262, 0)],
      sides, (i) => (i === 0 ? 0.3 : MACH.needleWire / 2)), /* glsl */ `
      vec3 w = vec3(${MX.toFixed(5)} + (position.x + m.z) * .001, jMY + (jEyeV(row) + position.y) * .001, jColZ(col) + position.z * .001);
      jPos = w + normal * jWire(w, aRad * .001); jNor = normal;
    `, steel)
    const ring: THREE.Vector3[] = []
    const rn = q === 0 ? 8 : 14
    for (let i = 0; i <= rn; i++) { const a = (i / rn) * Math.PI * 2 - Math.PI / 2; ring.push(V(Math.cos(a) * 2.2, 0, 2.2 + Math.sin(a) * 2.2)) }
    const eyes = wires('eye', tubeGeometry(ring, Math.max(4, sides - 2), MACH.needleWire / 2), /* glsl */ `
      vec3 w = vec3(jRowX(row) + (position.x + m.z) * .001, jMY + (jEyeV(row) + position.y) * .001, jColZ(col) + position.z * .001);
      jPos = w + normal * jWire(w, aRad * .001); jNor = normal;
    `, steel)
    const helix: THREE.Vector3[] = []
    const turns = 9, per = q === 0 ? 6 : 10
    for (let i = 0; i <= turns * per; i++) { const a = (i / per) * Math.PI * 2; helix.push(V(i / (turns * per), Math.cos(a) * 2.2, Math.sin(a) * 2.2)) }
    const springs = wires('spring', tubeGeometry(helix, q === 0 ? 3 : 5, 0.35), /* glsl */ `
      vec3 w = vec3(${MX.toFixed(5)} + mix(${e.toFixed(1)} + m.z, ${(e + MACH.spring.rest).toFixed(1)}, position.x) * .001, jMY + (jEyeV(row) + position.y) * .001, jColZ(col) + position.z * .001);
      vec3 n = normalize(vec3(normal.x * .2, normal.yz));
      jPos = w + n * jWire(w, aRad * .001); jNor = n;
    `, { color: '#d0a24a', metalness: 1, roughness: 0.3 })
    return [hooks, needles, eyes, springs]
  }
  const sets = new Map<number, THREE.Mesh<THREE.InstancedBufferGeometry>[]>()
  const use = (q: number) => { if (!sets.has(q)) sets.set(q, make(q)); return sets.get(q)! }
  let q = 2, shown = -1
  return {
    group,
    setQuality(v) { q = v; shown = -1; use(0); use(q) },
    variants: () => use(0).map((m) => { const c = new THREE.Mesh(m.geometry, m.material); c.customDepthMaterial = m.customDepthMaterial; c.castShadow = c.receiveShadow = true; return c }),
    frame(near, cut, col) {
      const lod = near ? q : 0
      if (lod !== shown) { shown = lod; group.clear(); for (const m of use(lod)) group.add(m) }
      const c0 = cut > 0.5 ? Math.max(0, Math.floor(col - 0.5)) : 0
      use(lod).forEach((m, i) => {
        const inner = i >= 2
        m.visible = !inner || cut > 0.02
        m.userData.first.value = c0 * 8
        m.geometry.instanceCount = i === 0 ? (SPARE_COLUMN + 1 - c0) * 8 : Math.min(50 - c0, inner ? (cut > 0.5 ? 9 : 50) : 50) * 8
      })
    },
  }
}
