/** Cut faces of the cutaway: prism, card edges, needle board, spring box, rest board and knives, drawn on the plane of one column. */
import * as THREE from 'three'
import { MACH, MM, MX, MY } from './dims'
import { patch, type Patch } from './common'

export interface Section {
  group: THREE.Group
  prism: THREE.Mesh
  knives: THREE.Mesh
  frame(cutZ: number, amount: number, col: number, prismWorld: THREE.Matrix4 | null, griffe: number): void
}

const WOOD = /* glsl */ `
in vec2 vP;
float jh(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float jnz(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(jh(i), jh(i+vec2(1,0)), f.x), mix(jh(i+vec2(0,1)), jh(i+vec2(1,1)), f.x), f.y); }
/* end grain: growth rings and pores */
vec3 jEnd(vec2 p, vec3 a, vec3 b, vec2 c){ float r = length(p - c) * .9 + jnz(p * .12) * 3.; float g = .5 + .5 * sin(r * 1.35); g = g * g; float po = smoothstep(.72, .95, jnz(p * 2.6)); return mix(a, b, g) * (1. - .22 * po) * (.9 + .2 * jnz(p * .5)); }
/* a bore seen in section: shaded like a half pipe */
vec3 jBore(vec3 col, float d, float r){ float px = max(fwidth(d), 1e-4); float k = clamp((r - abs(d)) / px + .5, 0., 1.); float q = clamp(d / r, -1., 1.); vec3 in_ = vec3(.035, .022, .014) * (1. + 1.6 * (1. - q * q) * step(0., -q) + 1.1 * sqrt(1. - q*q)); return mix(col, in_, k); }
`

export function buildSection(cards: { mesh: THREE.InstancedBufferGeometry; uniforms: Record<string, THREE.IUniform> }): Section {
  const group = new THREE.Group()
  const u = { uCol: { value: 0 }, uAmt: { value: 0 } }
  const face = (name: string, w: number, h: number, cx: number, cy: number, color: string, body: string, x: Partial<Patch> = {}) => {
    const g = new THREE.PlaneGeometry(w, h); g.translate(cx, cy, 0)
    const p = g.attributes.position
    const vp = new Float32Array(p.count * 2); for (let i = 0; i < p.count; i++) { vp[i * 2] = p.getX(i); vp[i * 2 + 1] = p.getY(i) }
    g.setAttribute('aP', new THREE.BufferAttribute(vp, 2)); g.scale(MM, MM, MM)
    const m = patch(new THREE.MeshStandardMaterial({ color, roughness: 0.75 }), {
      key: `sec-${name}`, uniforms: u, vPars: 'in vec2 aP; out vec2 vP;', vMain: 'jNor = normal; vP = aP;',
      fPars: WOOD + 'uniform float uCol, uAmt;', fColor: `if (uAmt < .5) discard; vec2 p = vP; ${body} diffuseColor.rgb *= mix(1., .5, uDim);`,
      fEmissive: 'totalEmissiveRadiance += diffuseColor.rgb * .05;', ...x,
    })
    const mesh = new THREE.Mesh(g, m); mesh.receiveShadow = true; mesh.name = `gen_section_${name}`
    return mesh
  }
  const rowsV = 'float r = clamp(floor((288. - p.y) / 6.85 + .5), 0., 7.); float yy = p.y - (288. - r * 6.85);'

  const prism = face('prism', 59.6, 59.6, 0, 0, '#8a5a34', /* glsl */ `
    vec2 q = abs(p.x) > abs(p.y) ? vec2(p.y, 29.8 - abs(p.x)) : vec2(p.x, 29.8 - abs(p.y));
    vec3 c = jEnd(p, vec3(.42, .24, .12), vec3(.60, .38, .20), vec2(9., -46.));
    float r = clamp(floor((q.x + 23.975) / 6.85 + .5), 0., 7.); float d = q.x + 23.975 - r * 6.85;
    float px = max(fwidth(q.y), 1e-4); float in_ = clamp((15. - q.y) / px + .5, 0., 1.);
    c = mix(c, jBore(c, d, 2.6), in_);
    float ax = length(p); c = mix(c, vec3(.34, .35, .37) * (.75 + .5 * smoothstep(-7., 7., p.y - p.x)) * (1. - .5 * smoothstep(6., 7., ax)), clamp((7. - ax) / max(fwidth(ax), 1e-4) + .5, 0., 1.));
    diffuseColor.rgb = c;`)
  prism.matrixAutoUpdate = false
  const nb = MACH.needleBoard
  const board = face('board', nb.thick, nb.high, nb.thick / 2, 264, '#5a3a20', /* glsl */ `${rowsV}
    vec3 c = jEnd(p, vec3(.20, .11, .055), vec3(.33, .19, .10), vec2(6., 420.));
    diffuseColor.rgb = jBore(c, yy, 1.35);`)
  const [s0, s1] = MACH.springBoxU
  const box = face('springbox', s1 - s0, nb.high, (s0 + s1) / 2, 264, '#7a5232', /* glsl */ `${rowsV}
    vec3 c = jEnd(p, vec3(.36, .21, .10), vec3(.52, .33, .17), vec2(320., 120.));
    diffuseColor.rgb = p.x < 343.3 ? jBore(c, yy, 2.9) : c;`)
  const rb = MACH.restBoard
  const rest = face('rest', rb.wide, rb.thick, 137.5, -rb.thick / 2, '#5a3a20', /* glsl */ `
    float r = clamp(floor((p.x - 45.) / 25. + .5), 0., 7.); float dx = p.x - (45. + r * 25.);
    vec3 c = jEnd(p, vec3(.22, .12, .06), vec3(.36, .21, .11), vec2(137., -260.));
    float rad = mix(3.2, 7.5, smoothstep(-7., 0., p.y));
    diffuseColor.rgb = jBore(c, dx, rad);`)

  // Knives: eight leaning blades, cut bright.
  const kn = { ...MACH.knife, deep: 22, thick: 1.8 } // the blades as modelled: slimmer than the plan, so that pushed hooks clear them
  const lean = (kn.leanDeg * Math.PI) / 180
  const pos: number[] = [], aP: number[] = [], idx: number[] = []
  for (let r = 0; r < 8; r++) {
    const tx = MACH.hookRow1U + r * MACH.hookRowPitch - MACH.hookWire / 2 - kn.gapToHook, b = r * 4
    const ax = Math.sin(lean), ay = Math.cos(lean) // up along the blade: towards the hook
    const nx = -ay, ny = ax
    for (const [s, t] of [[0, 0], [0, 1], [1, 0], [1, 1]]) {
      const x = tx - ax * kn.deep * s + nx * kn.thick * t, y = kn.topV - kn.thick * ax - ay * kn.deep * s + ny * kn.thick * t
      pos.push(x * MM, y * MM, 0); aP.push(s, t)
    }
    idx.push(b, b + 1, b + 2, b + 2, b + 1, b + 3)
  }
  const kg = new THREE.BufferGeometry()
  kg.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); kg.setAttribute('aP', new THREE.Float32BufferAttribute(aP, 2))
  kg.setAttribute('normal', new THREE.Float32BufferAttribute(new Array(pos.length).fill(0).map((_, i) => (i % 3 === 2 ? 1 : 0)), 3)); kg.setIndex(idx)
  const knives = new THREE.Mesh(kg, patch(new THREE.MeshStandardMaterial({ color: '#c9ced4', roughness: 0.32, metalness: 0.75, side: THREE.DoubleSide }), {
    key: 'sec-knives', uniforms: u, vPars: 'in vec2 aP; out vec2 vP;', vMain: 'jNor = normal; vP = aP;', fPars: 'in vec2 vP; uniform float uAmt;',
    fColor: 'if (uAmt < .5) discard; diffuseColor.rgb *= mix(1., .45, uDim);',
    fEmissive: 'totalEmissiveRadiance += vec3(.20, .23, .27) * (.35 + .65 * smoothstep(.85, 1., 1. - vP.x)) * (1. - .7 * uDim);',
  }))
  knives.name = 'gen_section_knives'

  // Cards cut along the column: solid where there is no hole.
  const cg = new THREE.InstancedBufferGeometry()
  { const p = new THREE.PlaneGeometry(1, 1, 1, 1); cg.setAttribute('position', p.attributes.position); cg.setAttribute('normal', p.attributes.normal); cg.setIndex(p.index)
    cg.setAttribute('aJ', cards.mesh.getAttribute('aJ')); cg.setAttribute('aC', cards.mesh.getAttribute('aC')) }
  const strip = new THREE.Mesh(cg, patch(new THREE.MeshStandardMaterial({ color: '#efdcb2', roughness: 0.8, side: THREE.DoubleSide }), {
    key: 'sec-card', uniforms: { ...u, ...cards.uniforms }, vPars: 'in vec4 aJ, aC; out vec2 vP; flat out vec4 vC4;',
    vMain: /* glsl */ `vec2 d = normalize(aJ.zw - aJ.xy + vec2(0., 1e-7)); vec2 n = vec2(d.y, -d.x);
      vec2 q = .5 * (aJ.xy + aJ.zw) + d * position.y * .0596 + n * (position.x - .5) * .0012;
      jPos = vec3(q, uCutZ + .0002); jNor = vec3(0., 0., 1.); vP = vec2(position.x, position.y * 59.6); vC4 = aC;`,
    fPars: 'in vec2 vP; flat in vec4 vC4; uniform float uCol, uAmt; uniform sampler2D uCardTex;',
    fColor: /* glsl */ `if (uAmt < .5) discard; float r = clamp(floor((23.975 - vP.y) / 6.85 + .5), 0., 7.);
      int b = int(texelFetch(uCardTex, ivec2(int(uCol + .5), int(vC4.x + .5)), 0).r * 255. + .5);
      if (((b >> (7 - int(r))) & 1) == 1 && abs(vP.y - (23.975 - r * 6.85)) < 2.25) discard;`,
    fEmissive: 'totalEmissiveRadiance += vec3(.95, .74, .45) * .32 * (1. - .4 * uDim);',
  }))
  strip.frustumCulled = false; strip.name = 'gen_section_cards'

  const fixed = new THREE.Group(); fixed.add(board, box, rest); fixed.position.set(MX, MY, 0)
  group.add(fixed, prism, knives, strip)
  group.traverse((o) => { o.frustumCulled = false }) // all of it is drawn during warm-up, so nothing compiles later
  const m = new THREE.Matrix4()
  return {
    group, prism, knives,
    frame(cutZ, amount, col, pw, h) {
      group.visible = amount > 0.5
      u.uAmt.value = amount; u.uCol.value = col
      cg.instanceCount = cards.mesh.instanceCount
      fixed.position.z = cutZ
      knives.position.set(MX, MY + h * MM, cutZ + 0.0001)
      if (pw) { prism.matrix.copy(pw); prism.matrix.elements[14] = cutZ; m.identity() }
    },
  }
}
