/**
 * The laced chain of cards. On the prism the joints follow its corners exactly; the rest hangs as chains of rigid links
 * (true equilibrium of a hanging chain), with a light spring on every joint so that it swings and flops.
 * Coordinates of the chain are x,y in the world; cards lie along z.
 */
import * as THREE from 'three'
import type { Card, LoomRuntime } from '../core/contract'
import { CAP, cardInSlot, Chain, drawnCards, highBar } from './chain'
import { CARD, COL_SPAN, layout, MZ } from './dims'
import { bound, GLSL_RIBBON, GLSL_RIBBON_FRAG, patch, ribbonGeometry } from './common'

const mod = (a: number, n: number): number => ((a % n) + n) % n

const CARD_F = /* glsl */ `
in vec2 vQ; in vec3 vWp, vE1, vE2, vN0; flat in vec4 vC4; in float vRim, vFront;
uniform sampler2D uCardTex, uDigits; uniform float uHl; uniform vec2 uHlDim;
const vec3 J_GOLD = vec3(1., .56, .13), J_MADDER = vec3(.80, .035, .02);
vec2 jCell(vec2 q){ float c = q.x + ${(COL_SPAN / 2).toFixed(4)}; float g = c > 178. ? 1. : 0.; c -= g * 14.; float k = clamp(floor(c / 6.85 + .5), g * 26., g > .5 ? 49. : 25.);
  return vec2(k, clamp(floor((23.975 - q.y) / 6.85 + .5), 0., 7.)); }
vec2 jCentre(vec2 cell){ return vec2(cell.x * 6.85 + (cell.x > 25.5 ? 14. : 0.) - ${(COL_SPAN / 2).toFixed(4)}, 23.975 - cell.y * 6.85); }
float jBit(vec2 cell, float slot){ int b = int(texelFetch(uCardTex, ivec2(int(cell.x), int(slot + .5)), 0).r * 255. + .5); return float((b >> (7 - int(cell.y))) & 1); }
/* signed distance to the nearest hole edge in mm, negative inside a hole */
float jHoleSd(vec2 q, float slot){
  vec2 c = jCell(q); float d = 99.;
  if (jBit(c, slot) > .5) d = length(q - jCentre(c)) - 2.25;
  d = min(d, length(vec2(abs(q.x) - 190., q.y)) - 4.5);
  d = min(d, length(vec2(abs(q.x) - 201., abs(q.y) - 22.)) - 2.);
  d = min(d, length(vec2(q.x - 6.85, abs(q.y) - 22.)) - 2.);
  return d;
}
float jh(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float jnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(jh(i), jh(i+vec2(1,0)), f.x), mix(jh(i+vec2(0,1)), jh(i+vec2(1,1)), f.x), f.y); }
float jWall;
`
const CARD_COLOR = /* glsl */ `
jWall = 0.;
if (uCut > .001 && vWp.z > uCutZ) discard;
{
  vec2 q = vQ; float pm = max(length(dFdx(q)), length(dFdy(q)));
  float sd = jHoleSd(q, vC4.x);
  if (vRim > .5) sd = 9.;
  float a = clamp(sd / max(pm, 1e-4) + .5, 0., 1.);
  float coarse = smoothstep(1.4, 3.2, pm);
  if (coarse > 0.) { vec2 c = jCell(q); vec2 e = step(abs(q), vec2(182., 28.));
    a = mix(a, 1. - .34 * jBit(c, vC4.x) * e.x * e.y, coarse); }
  if (a < .5 && coarse < .5) {
    /* looking into a hole: the far edge of the bore shows the thickness of the pasteboard */
    vec3 V = normalize(cameraPosition - vWp); float vn = dot(V, vN0);
    vec2 t = -vec2(dot(V, vE1), dot(V, vE2)) / max(abs(vn), .15) * ${(CARD.thick * 1000).toFixed(2)};
    if (jHoleSd(q + t, vC4.x) > 0.) { a = 1.; jWall = 1.; }
  }
  diffuseColor.a = a; if (a < .06) discard;
  float n = jnoise(q * .35 + vC4.y * 7.) * .6 + jnoise(q * 1.7) * .4;
  float edge = min(208. - abs(q.x), 29.8 - abs(q.y));
  vec3 base = diffuse * (.86 + .22 * n) * mix(.80, 1., smoothstep(0., 3.5, edge)) * (.93 + .14 * jh(vec2(vC4.y, 3.)));
  base *= mix(1., .9, smoothstep(.55, .8, jnoise(q * .06 + vC4.y)));
  /* thumbed darker near the holes, rim of the punch */
  base *= mix(.72, 1., smoothstep(0., .9, sd / 1.));
  base *= mix(1., .45, jWall);
  if (vC4.z > .5 && vFront > .5) { /* number inked on the needle side, on the rim beyond the peg hole */
    float num = vC4.y; float digits = num < 9.5 ? 1. : num < 99.5 ? 2. : num < 999.5 ? 3. : num < 9999.5 ? 4. : 5.;
    vec2 g = vec2((digits * 2.2 - q.y) / 4.4, (q.x + 206.) / 7.6); float cell = floor(g.x);
    if (g.y > 0. && g.y < 1. && cell >= 0. && cell < digits && vRim < .5) {
      float dgt = mod(floor(num / pow(10., digits - 1. - cell) + .0005), 10.);
      float ink = textureGrad(uDigits, vec2((dgt + fract(g.x)) / 10., g.y), dFdx(vec2(g.x / 10., g.y)), dFdy(vec2(g.x / 10., g.y))).r;
      base = mix(base, vec3(.10, .06, .05), ink * .8); }
  }
  diffuseColor.rgb = base * mix(1., .45, uDim);
}
`
const CARD_GLOW = /* glsl */ `
if (uHl > -.5 && vRim < .5) {
  vec2 c = vec2(floor(uHl / 8.), mod(uHl, 8.)); float d = length(vQ - jCentre(c)); float on = jBit(c, vC4.x);
  float ring = smoothstep(4.6, 3.1, d) * smoothstep(1.6, 2.4, d) + (1. - on) * smoothstep(3.1, 1., d) * .6;
  float w = vC4.w; /* 1 for the card at the needles */
  totalEmissiveRadiance += mix(J_MADDER, J_GOLD, on) * ring * (.35 + 1.3 * w);
}
`

function digitTexture(): THREE.Texture {
  const c = document.createElement('canvas'); c.width = 640; c.height = 96
  const g = c.getContext('2d')!
  g.fillStyle = '#000'; g.fillRect(0, 0, 640, 96); g.fillStyle = '#fff'; g.font = 'italic 88px Georgia, "Times New Roman", serif'; g.textAlign = 'center'; g.textBaseline = 'middle'
  for (let i = 0; i < 10; i++) g.fillText(String(i), i * 64 + 32, 50)
  const t = new THREE.CanvasTexture(c); t.anisotropy = 8; return t
}

export interface Cards {
  group: THREE.Group
  sync(loom: LoomRuntime): void
  /** turn = quarter turns of the prism so far, hand winding included */
  frame(loom: LoomRuntime, travel: number, turn: number, dt: number, snap: boolean, highlight: number): void
  /** joints (x0 y0 x1 y1) and deck index of every drawn card; slot 0 is the card at the needles */
  joints: Float32Array
  cardOf: Int32Array
  /** number of the card in slot 0, counting every quarter turn */
  base: number
  /** where the high bar stands for this many cards */
  bar: number | undefined
  slots: number
  /** uniforms shared with the section view */
  uniforms: Record<string, THREE.IUniform>
  setMsaa(on: boolean): void
  dispose(): void
}

export function buildCards(): Cards {
  const group = new THREE.Group()
  const MAXS = CAP + 4
  const texData = new Uint8Array(50 * 256)
  const tex = new THREE.DataTexture(texData, 50, 256, THREE.RedFormat, THREE.UnsignedByteType)
  tex.unpackAlignment = 1
  tex.needsUpdate = true
  const uniforms: Record<string, THREE.IUniform> = { uCardTex: { value: tex }, uDigits: { value: digitTexture() }, uHl: { value: -1 }, uHlDim: { value: new THREE.Vector2() } }

  // Card body: a thin slab, two subdivisions across so it can curl a little.
  const geo = new THREE.InstancedBufferGeometry()
  {
    const b = new THREE.BoxGeometry(1, 1, 1, 1, 4, 1) // x: along the card, y: across (chain direction), z: thickness
    geo.setAttribute('position', b.attributes.position); geo.setAttribute('normal', b.attributes.normal); geo.setIndex(b.index)
  }
  const aJ = new THREE.InstancedBufferAttribute(new Float32Array(MAXS * 4), 4).setUsage(THREE.DynamicDrawUsage)
  const aC = new THREE.InstancedBufferAttribute(new Float32Array(MAXS * 4), 4).setUsage(THREE.DynamicDrawUsage)
  const aB = new THREE.InstancedBufferAttribute(new Float32Array(MAXS), 1).setUsage(THREE.DynamicDrawUsage)
  geo.setAttribute('aJ', aJ); geo.setAttribute('aC', aC); geo.setAttribute('aB', aB)
  const POSE = /* glsl */ `
    in vec4 aJ, aC; in float aB;
    void jCardFrame(out vec3 c, out vec3 up, out vec3 nn){
      vec2 d = normalize(aJ.zw - aJ.xy + vec2(0., 1e-7)); up = vec3(d, 0.); nn = vec3(d.y, -d.x, 0.);
      c = vec3(.5 * (aJ.xy + aJ.zw), ${MZ.toFixed(4)}); }
  `
  const vMain = /* glsl */ `
    vec3 c, up, nn; jCardFrame(c, up, nn);
    float y = position.y * ${CARD.draw.toFixed(5)}; float bend = aB * (1. - 4. * position.y * position.y);
    jPos = c + up * y + nn * ((position.z - .5) * ${CARD.thick.toFixed(5)} + bend) + vec3(0., 0., -position.x * ${CARD.len.toFixed(4)});
    vec3 nb = normalize(nn + up * (8. * position.y * aB / ${CARD.draw.toFixed(5)}));
    jNor = normalize(nb * normal.z + up * normal.y - vec3(0., 0., 1.) * normal.x);
  `
  const mat = patch(new THREE.MeshStandardMaterial({ color: '#D9C49A', roughness: 0.82, metalness: 0, alphaToCoverage: true }), {
    key: 'card', uniforms, vPars: POSE + 'out vec2 vQ; out vec3 vWp, vE1, vE2, vN0; flat out vec4 vC4; out float vRim, vFront;',
    vMain: vMain + /* glsl */ `vQ = vec2(position.x * ${(CARD.len * 1000).toFixed(1)}, position.y * ${(CARD.draw * 1000).toFixed(1)}); vWp = jPos; vC4 = aC;
      vE1 = vec3(0., 0., -1.); vE2 = up; vN0 = nn; vRim = abs(normal.z) < .5 ? 1. : 0.; vFront = step(.5, normal.z);`,
    fPars: CARD_F, fColor: CARD_COLOR, fEmissive: CARD_GLOW,
  })
  const mesh = new THREE.Mesh(geo, mat)
  mesh.frustumCulled = false; mesh.castShadow = true; mesh.receiveShadow = true; mesh.name = 'gen_cards'
  const depth = new THREE.MeshDepthMaterial()
  mesh.customDepthMaterial = patch(depth, { key: 'cardd', uniforms, vPars: POSE + 'out vec2 vQ; flat out vec4 vC4;',
    vMain: vMain + `vQ = vec2(position.x * ${(CARD.len * 1000).toFixed(1)}, position.y * ${(CARD.draw * 1000).toFixed(1)}); vC4 = aC;`,
    fPars: CARD_F.replace('in vec3 vWp, vE1, vE2, vN0;', '').replace('in float vRim, vFront;', ''), fColor: 'if (jHoleSd(vQ, vC4.x) < 0.) discard;' })
  group.add(mesh)

  // Lacing: two cords weave through the holes at both ends and in the middle, always on opposite sides, crossing between cards.
  const lace = new THREE.InstancedBufferGeometry()
  {
    const r = ribbonGeometry(9, 1); lace.setAttribute('position', r.attributes.position); lace.setIndex(r.index)
    lace.setAttribute('aJ', new THREE.InstancedBufferAttribute(aJ.array, 4, false, 6).setUsage(THREE.DynamicDrawUsage))
  }
  const laceJ = lace.getAttribute('aJ') as THREE.InstancedBufferAttribute
  const laceMat = patch(new THREE.MeshStandardMaterial({ color: '#e9dfc6', roughness: 0.9, transparent: true, side: THREE.DoubleSide }), {
    key: 'lace', vPars: GLSL_RIBBON + 'in vec4 aJ; out float vZ;', vMain: /* glsl */ `
      int id = gl_InstanceID % 6; float strand = id < 3 ? 1. : -1.; float px0 = id % 3 == 0 ? -201. : id % 3 == 1 ? 6.85 : 201.;
      vec2 d = normalize(aJ.zw - aJ.xy + vec2(0., 1e-7)); vec3 up = vec3(d, 0.), nn = vec3(d.y, -d.x, 0.);
      vec3 P[2];
      for (int k = 0; k < 2; k++) {
        float Y[9] = float[9](-31., -27., -22.8, -21.2, 0., 21.2, 22.8, 27., 31.);
        int i = int(position.z + .5) + k; float extra = i > 8 ? 4. : 0.; i = min(i, 8);
        float y = Y[i] + extra; float side = abs(y) < 22. ? strand : -strand; if (abs(y) > 30.) side = 0.;
        float lat = strand * (abs(y) < 22. ? 0. : 1.3 * sin((abs(y) - 22.) / 9. * 1.5708)) * sign(y);
        P[k] = vec3(.5 * (aJ.xy + aJ.zw), ${MZ.toFixed(4)} - (px0 + lat) * .001) + up * y * .001 + nn * (-.0006 + side * .0013);
      }
      jPos = jRibbon(P[0], P[1] - P[0], position.y, .0007); vZ = jPos.z;`,
    fPars: GLSL_RIBBON_FRAG + 'in float vZ;', fColor: 'if (uCut > .001 && vZ > uCutZ) discard; diffuseColor.a = jCover(); if (diffuseColor.a < .01) discard; diffuseColor.rgb *= mix(1., .45, uDim);',
    fNormal: 'normal = jRibN(normalize(vViewPosition));',
  })
  const laceMesh = new THREE.Mesh(lace, laceMat); laceMesh.frustumCulled = false; laceMesh.renderOrder = 8; laceMesh.receiveShadow = true; laceMesh.name = 'gen_lacing'
  group.add(laceMesh)
  bound(mesh, -0.65, 2.45, MZ, 1.05); bound(laceMesh, -0.65, 2.45, MZ, 1.05)

  // Wires that carry the folds, and the guide roller at the far end of the cradle.
  const wireGeo = ribbonGeometry(2, 0)
  const aW = new THREE.InstancedBufferAttribute(new Float32Array(32 * 2), 2).setUsage(THREE.DynamicDrawUsage)
  wireGeo.setAttribute('aW', aW)
  const wireMesh = new THREE.Mesh(wireGeo, patch(new THREE.MeshStandardMaterial({ color: '#8c8f94', metalness: 0.9, roughness: 0.35, transparent: true, side: THREE.DoubleSide }), {
    key: 'foldwire', vPars: GLSL_RIBBON + 'in vec2 aW;', vMain: `vec3 P = vec3(aW, mix(${(layout.railZ[0] + 0.03).toFixed(3)}, ${(layout.railZ[1] - 0.03).toFixed(3)}, position.x)); jPos = jRibbon(P, vec3(0.,0.,1.), position.y, .0016);`,
    fPars: GLSL_RIBBON_FRAG, fColor: 'diffuseColor.a = jCover(); if (diffuseColor.a < .01) discard;', fNormal: 'normal = jRibN(normalize(vViewPosition));',
  }))
  wireMesh.frustumCulled = false; wireMesh.renderOrder = 7; wireMesh.name = 'gen_foldwires'
  group.add(wireMesh)


  const cardOf = new Int32Array(CAP + 4)
  const refs: (Card | null)[] = new Array(256).fill(null)
  let slots = 8, len = 1, colsKey = 0, chain = new Chain(8)

  const api: Cards = {
    group, joints: aJ.array as Float32Array, cardOf, slots, uniforms, base: 0, bar: undefined,
    dispose() { tex.dispose(); (uniforms.uDigits.value as THREE.Texture).dispose() },
    setMsaa(on) { if (mat.alphaToCoverage !== on) { mat.alphaToCoverage = on; mat.needsUpdate = true } },
    sync(loom) {
      len = loom.deck.cards.length
      slots = drawnCards(len)
      if (chain.n !== slots) chain = new Chain(slots)
      api.slots = slots; api.bar = highBar(slots)?.[0]
      geo.instanceCount = slots; lace.instanceCount = slots * 6
      if (loom.deck.columns !== colsKey) { colsKey = loom.deck.columns; refs.fill(null) }
    },
    frame(loom, travel, turn, dt, snap, highlight) {
      uniforms.uHl.value = highlight
      const base = Math.floor(turn + 1e-9), part = turn - base
      if (chain.update(turn, travel, dt, snap) || base !== api.base) {
        for (let j = 0; j < slots; j++) { const a = chain.joint(base, j), b = chain.joint(base, j + 1); aJ.setXYZW(j, a[0], a[1], b[0], b[1]); aB.setX(j, 0.00035 * chain.shape.free[mod(base + j, slots)] * Math.sin(mod(base + j, slots) * 91.7)) }
        const rods = chain.shape.rods
        rods.forEach((r, i) => { if (i < 32) aW.setXY(i, r[0] - 0.0012, r[1] - 0.0024) })
        wireGeo.instanceCount = Math.min(32, rods.length)
        aW.needsUpdate = aJ.needsUpdate = aB.needsUpdate = laceJ.needsUpdate = true
      }
      api.base = base
      // The card in slot 0 is the one the needles feel: the loom obeys the same number.
      const first = mod(base, len)
      let dirty = false
      for (let j = 0; j < slots; j++) {
        const ci = cardInSlot(j, first, len, slots), card = loom.deck.cards[ci]
        cardOf[j] = ci
        if (refs[j] !== card) {
          refs[j] = card; dirty = true
          for (let q = 0; q < 50; q++) texData[j * 50 + q] = card.holes[q] ?? 0
        }
        aC.setXYZW(j, j, ci + 1, 1, j === (part < 0.5 ? 0 : 1) ? 1 : 0)
      }
      if (dirty) tex.needsUpdate = true
      aC.needsUpdate = true
    },
  }
  return api
}
