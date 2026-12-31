/**
 * Cloth woven from the runtime's picks. Every crossing is read from a texture (hole = warp on the upper side).
 * Close up the shader builds single silk yarns; far away the same texture's mip levels give the exact average colour.
 */
import * as THREE from 'three'
import type { LoomRuntime, WovenPick } from '../core/contract'
import { CLOTH_Y, layout } from './dims'
import { patch, silk } from './common'
import { TURN } from './beat'
import { edgeThreads, edgeUp } from '../core/edge'
import { GLSL_SHARE } from './share'

const LINEN = '#cdbf9f'

/** is the warp above the weft at thread i, line k? */
export const GLSL_HOLE = /* glsl */ `
uniform sampler2D uWoven;
uniform vec4 uClothN;   /* ends, period, texture rows, hooks */
float jm(float a, float n){ return a - n * floor(a / n); }
float jHole(float i, float k){ float h = texelFetch(uWoven, ivec2(int(jm(i, uClothN.y)), int(jm(k, uClothN.z))), 0).a;
  return i < 0. || i >= uClothN.x ? 1. - jm(i + k, 2.) : h; } /* the selvage weaves plain. The texture has an even number of rows, so k is even when the count of picks is */
`
const FRAG_PARS = GLSL_HOLE + GLSL_SHARE + /* glsl */ `
in vec2 vC; in vec3 vTan;
uniform sampler2D uWeft; uniform vec3 uWarpColor;
uniform vec4 uRow;      /* row at the fell (mod rows), row being woven, beaten 0/1, relief */
uniform float uEdge; /* threads of the selvage at each side: they always weave plain */
uniform float uTurned; /* down to this distance from the fell the cloth in the loom shows its other side too, like the piece in the hand */
in vec3 vTx;
const vec3 J_GOLD = vec3(1., .56, .13);
float jh1(float n){ return fract(sin(n * 78.233) * 43758.5453); }
float jn2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
  float a = jh1(i.x + i.y * 57.), b = jh1(i.x + 1. + i.y * 57.), c = jh1(i.x + (i.y + 1.) * 57.), d = jh1(i.x + 1. + (i.y + 1.) * 57.);
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y); }
float jArc(float x, float r){ float q = x / r; return sqrt(max(0., 1. - q * q)); }
/* set by the colour stage, used by normal and light stages */
vec3 jN3; vec3 jWarpCol; vec3 jWeftCol; float jWarpShare; float jOcc; float jHi; float jFar; vec2 jSlope;
`
const FRAG_COLOR = /* glsl */ `
{
  if (vC.y < uTubes.y && jThreads(length(vViewPosition), uPitch)) discard; /* here are real threads */
  bool turned = vC.y < uTurned;
  bool under = gl_FrontFacing == turned;
  vec2 g = vec2((turned ? -vC.x : vC.x) / uPitch + uClothN.x * .5, uRow.x - vC.y / uPitch);
  vec2 fw = max(abs(dFdx(g)), abs(dFdy(g))); float w = max(fw.x, fw.y);
  jFar = smoothstep(.17, .38, w);
  float beyond = max(-uEdge - g.x, g.x - uClothN.x - uEdge), side = g.x < 0. ? -1. : 1.;
  if (beyond > 0. && jFar > .98) discard;
  vec4 av = texture(uWoven, vec2(g.x / uClothN.y, g.y / uClothN.z));
  vec3 wf = texture(uWeft, vec2(.5, g.y / uClothN.z)).rgb;
  float share = av.a; vec3 weftPart = av.rgb;
  float e = max(-g.x, g.x - uClothN.x) / max(w, .001) + .5; if (e > 0.) { e = min(e, 1.); share = mix(share, .5, e); weftPart = mix(weftPart, wf * .5, e); }
  if (w < .6 && jFar > 0. && beyond <= 0.) {
    /* a few pixels to a crossing: its edges are smoothed over one pixel instead of falling into steps */
    vec2 o = g - .5, c = floor(o), t = clamp((o - c - .5) / max(fw, 1e-4) + .5, 0., 1.);
    float s = mix(mix(jHole(c.x, c.y), jHole(c.x + 1., c.y), t.x), mix(jHole(c.x, c.y + 1.), jHole(c.x + 1., c.y + 1.), t.x), t.y), k = 1. - smoothstep(.4, .6, w);
    share = mix(share, s, k); weftPart = mix(weftPart, wf * (1. - s), k);
  }
  if (under) { share = 1. - share; weftPart = max(vec3(0.), wf - weftPart); }
  /* floats crowd over the points that tie them, so a binding point shows a little less than its cell */
  float sh2 = mix(share, share * share * (3. - 2. * share), 1.3);
  weftPart *= (1. - sh2) / max(1. - share, .02); share = sh2;
  vec3 far = uWarpColor * share + weftPart;
  float i = floor(g.x), k = floor(g.y); vec2 q = g - vec2(i, k) - .5;
  float sgn = under ? -1. : 1.;
  jSlope = vec2(0.); jOcc = 1.; jHi = 0.; jWarpShare = share;
  if (jFar > 0. && beyond <= 0.) {
    /* and the threads still show as ribs, darker between two of them, weaker with every pixel they lose */
    vec2 r = 1. - 4. * q * q; float rib = mix(r.y, r.x, smoothstep(.2, .8, share)); far *= mix(1., .46 + .72 * rib, 1. - smoothstep(.13, .34, w));
  }
  vec3 near = far;
  if (beyond > 0.) {
    /* the turn of the weft: half an oval round the outermost thread, from the line that ran to this side to the next one */
    float b = side > 0. ? 2. * floor(g.y * .5) + 1. : 2. * floor((g.y + 1.) * .5); /* it stands about the border between lines b - 1 and b */
    if (b > uRow.y - (uRow.z > .5 ? 0. : 1.) + .5) discard; /* the newest turn is still in the making: weft.ts */
    vec2 e = vec2(max(0., beyond - TURN_LEG), g.y - b); /* straight out a little, then half a circle */ float le = max(length(e), 1e-4), d = le - .5, yarn = mix(TURN_R, TURN_TIP, smoothstep(0., TURN_LEG, beyond)), r = yarn * (1. - jFar);
    if (abs(d) > r) discard;
    float row = g.y < b ? b - 1. : b, arc = jArc(d, yarn);
    float fine = 1. - smoothstep(.02, .12, w), along = atan(e.y, e.x) * .5;
    float fib = .6 * jn2(vec2(along, d * 15. + b * 17.)) + .4 * jn2(vec2(along * 2., d * 37. + b * 7.)) - .5;
    near = texelFetch(uWeft, ivec2(0, int(jm(row, uClothN.z))), 0).rgb * (.90 + .2 * jh1(row * 2.11 + 7.)) * (1. + fib * .55 * fine);
    jSlope = -.42 * d / (yarn * yarn * max(.35, arc)) * vec2(side * e.x, e.y) / le * (1. - jFar);
    jWarpShare = 0.; jOcc = mix(mix(.35, 1., arc), 1., jFar); far = wf;
  } else if (jFar < .999) {
    float s0 = (jHole(i, k) * 2. - 1.) * sgn;
    float dy = q.y > 0. ? 1. : -1., dx = q.x > 0. ? 1. : -1.;
    float sy = (jHole(i, k + dy) * 2. - 1.) * sgn, sx = (jHole(i + dx, k) * 2. - 1.) * sgn;
    float sy2 = (jHole(i, k - dy) * 2. - 1.) * sgn, sx2 = (jHole(i - dx, k) * 2. - 1.) * sgn;
    float ty = abs(q.y) * 2., tx = abs(q.x) * 2.;
    float ey = ty * ty * (3. - 2. * ty), ex = tx * tx * (3. - 2. * tx);
    /* long floats bulge and crowd over the single points that tie them down */
    float tieW = step(sy + sy2, -1.5) * step(.5, s0), tieF = step(1.5, sx + sx2) * step(.5, -s0);
    float zw = mix(s0, .5 * (s0 + sy) - .30 * tieW, ey), zf = -mix(s0, .5 * (s0 + sx) + .30 * tieF, ex);
    zf += .75 * tieW * smoothstep(.45, 1., tx); zw += .75 * tieF * smoothstep(.45, 1., ty);
    const float A = .20, TW = .42, TF = .42;
    float rw = .56 + .05 * step(.5, s0 + sy) - .10 * tieW * ey, rf = .56 + .05 * step(.5, -s0 - sx) - .10 * tieF * ex;
    float hw = A * zw + TW * jArc(q.x, rw), hf = A * zf + TF * jArc(q.y, rf);
    float isRow = step(.5, abs(k - uRow.y) < .5 ? 1. - uRow.z : 0.);
    if (isRow > .5) { hf = -9.; if (abs(q.x) > .36) discard; }
    bool warp = hw > hf;
    float fine = 1. - smoothstep(.02, .12, w);
    if (warp) {
      float tone = .90 + .2 * jh1(i * 1.37);
      float fib = .6 * jn2(vec2(q.x * 15. + g.y * 1.1 + i * 13., g.y * .35)) + .4 * jn2(vec2(q.x * 37. + g.y * 1.1 + i * 5., g.y * .8)) - .5;
      near = uWarpColor * tone * (1. + fib * .55 * fine);
      jSlope = vec2(-TW * q.x / (rw * rw * max(.35, jArc(q.x, rw))) + fib * .9 * fine, A * (.5 * (sy - s0)) * 6. * ty * (1. - ty) * 2. * dy);
      jWarpShare = 1.;
    } else {
      vec4 wc = texelFetch(uWeft, ivec2(0, int(jm(k, uClothN.z))), 0);
      float tone = .90 + .2 * jh1(k * 2.11 + 7.);
      float fib = .6 * jn2(vec2(g.x * .30, q.y * 15. + g.x * .35 + k * 17.)) + .4 * jn2(vec2(g.x * .7, q.y * 37. + g.x * .35 + k * 7.)) - .5;
      near = wc.rgb * tone * (1. + fib * .55 * fine);
      jSlope = vec2(-A * (.5 * (sx - s0)) * 6. * tx * (1. - tx) * 2. * dx, -TF * q.y / (rf * rf * max(.35, jArc(q.y, rf))) + fib * .9 * fine);
      jWarpShare = 0.;
    }
    float top = max(hw, hf);
    jOcc = mix(mix(.16, 1., smoothstep(-.05, .50, top)), 1., jFar);
    float j = jm(i, uClothN.y); float hook = j < uClothN.w ? j : 2. * uClothN.w - 2. - j; int hk = int(hook + .5);
    float hl = i < 0. || i >= uClothN.x ? 0. : texelFetch(uState, ivec2(hk & 7, hk >> 3), 0).b;
    jHi = hl * (warp ? 1. : 0.) * (1. - jFar);
    jSlope *= (1. - jFar);
  }
  jOcc *= mix(1., .94 + .12 * share, jFar);
  diffuseColor.rgb = mix(near, far, jFar);
  jWarpShare = mix(jWarpShare, share, jFar);
  jWarpCol = mix(near, uWarpColor, jFar); jWeftCol = mix(near, wf, jFar);
  diffuseColor.rgb *= jOcc * mix(1., .35, uDim * (1. - jHi));
}
`
const FRAG_NORMAL = /* glsl */ `
vec3 jTw, jTf;
{
  vec3 n0 = normal; vec3 ty = normalize(vTan); vec3 tx = normalize(vTx) * (vC.y < uTurned ? -1. : 1.);
  /* rows count towards the fell, so +row is -s */
  normal = normalize(n0 + tx * (-jSlope.x) * 1.1 + (-ty) * (-jSlope.y) * 1.1);
  jTw = normalize(ty - normal * dot(ty, normal)); jTf = normalize(tx - normal * dot(tx, normal));
}
`
const FRAG_OUT = /* glsl */ `
{
  vec3 V = geometryViewDir;
  vec3 sheen = vec3(0.);
  float eW = 48., eF = 42.;
  vec3 cW = mix(jWarpCol * 1.25, vec3(1., .93, .80), .10), cF = mix(jWeftCol * 1.7, vec3(.75, .86, 1.), .05);
  #if NUM_DIR_LIGHTS > 0
  { vec3 L = directionalLights[0].direction; vec3 H = normalize(L + V);
    float a = dot(jTw, H), b = dot(jTf, H);
    vec3 sun = reflectedLight.directDiffuse / max(diffuseColor.rgb, vec3(.02));
    sheen += sun * (jWarpShare * cW * pow(max(0., 1. - a*a), eW) + (1. - jWarpShare) * cF * pow(max(0., 1. - b*b), eF)) * 1.4; }
  #endif
  /* the window's sky as a wide soft light: this is what makes damask turn from bright to dark as one moves */
  { vec3 L = normalize((viewMatrix * vec4(-.80, .52, .25, 0.)).xyz); vec3 H = normalize(L + V);
    float a = dot(jTw, H), b = dot(jTf, H), nl = max(0., dot(normal, L)) * .8 + .2;
    sheen += vec3(.70, .80, .98) * nl * uSkySheen * (jWarpShare * cW * pow(max(0., 1. - a*a), eW * .30) + (1. - jWarpShare) * cF * pow(max(0., 1. - b*b), eF * .30)); }
  { vec3 L = normalize((viewMatrix * vec4(.35, .85, .40, 0.)).xyz); vec3 H = normalize(L + V); /* the lamp over the bench */
    float a = dot(jTw, H), b = dot(jTf, H), nl = max(0., dot(normal, L));
    sheen += vec3(1., .74, .46) * nl * .35 * uSkySheen * (jWarpShare * cW * pow(max(0., 1. - a*a), eW * .6) + (1. - jWarpShare) * cF * pow(max(0., 1. - b*b), eF * .6)); }
  outgoingLight += sheen * mix(1., 1.12, jFar) * jOcc * mix(1., .35, uDim);
  outgoingLight += J_GOLD * jHi * 1.1;
}
`

export interface Cloth {
  group: THREE.Group
  mesh: THREE.Mesh
  /** cloth taken up so far, in metres; turns the beam */
  length: number
  beamRadius: number
  /** the woven crossings and the weft colours, one row per line; for tests */
  readonly textures: [THREE.DataTexture, THREE.DataTexture]
  /** the crossings and how to read them, for weft.ts */
  readonly uniforms: { uWoven: THREE.IUniform; uWeft: THREE.IUniform; uClothN: THREE.IUniform; uRow: THREE.IUniform; uEdge: THREE.IUniform }
  /** where threads.ts draws real threads instead of this sheet: pixels in one thread spacing from which on, 0 = nowhere; metres from the fell */
  readonly share: { value: THREE.Vector2 }
  /** the piece in the hand, and how far the cloth in the loom shows its other side */
  readonly swatch: THREE.Mesh; readonly turned: number
  sync(loom: LoomRuntime): void
  /** the cloth was cut off or replaced: read all of it again */
  reset(): void
  dispose(): void
  frame(loom: LoomRuntime, takeup: number, phase: number): void
  /** 0 = lies in the loom, 1 = turned over in the hand */
  setTurn(t: number): void
}


export function buildCloth(): Cloth {
  const group = new THREE.Group()
  let P = 1, N = 256, H = 8
  let data = new Uint8Array(4), weft = new Uint8Array(4)
  let tex = new THREE.DataTexture(data, 1, 1), wtex = new THREE.DataTexture(weft, 1, 1)
  let hookOf = new Uint16Array(1)
  const u = {
    uWoven: { value: tex as THREE.Texture }, uWeft: { value: wtex as THREE.Texture },
    uClothN: { value: new THREE.Vector4(1200, 400, 2048, 400) }, uRow: { value: new THREE.Vector4(0, -10, 0, 1) }, uEdge: { value: 2 },
    uSkySheen: { value: 1.0 },
  }
  const uTurned = { value: 0 }, share = { value: new THREE.Vector2() }
  const pars = `uniform float uSkySheen;\n#define TURN_LEG ${(TURN.out - 0.5).toFixed(3)}\n#define TURN_R ${TURN.r.toFixed(3)}\n#define TURN_TIP ${TURN.tip.toFixed(3)}\n${FRAG_PARS}`
  const make = (turned: THREE.IUniform) => patch(new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, roughness: 0.8, metalness: 0 }), {
    key: 'cloth', uniforms: { ...u, uTurned: turned, uTubes: share },
    vPars: 'in float aS; in vec3 aT; out vec2 vC; out vec3 vTan, vTx;',
    vMain: /* glsl */ `
      jPos = vec3(position.x * (uWidth * .5 + 1.3 * uPitch), position.y, position.z); jNor = normal; /* a little more, for the turns of the weft */
      vC = vec2(jPos.x, aS); vTan = normalize(mat3(modelViewMatrix) * aT); vTx = mat3(modelViewMatrix) * vec3(1., 0., 0.);`,
    fPars: pars, fColor: FRAG_COLOR, fNormal: FRAG_NORMAL, fOut: FRAG_OUT,
  })

  const mat = make(uTurned)
  // Path of the cloth: fell, breast roller, cloth beam. Rebuilt when the beam has grown noticeably.
  const B = layout.breast, C = layout.clothBeam
  const geo = new THREE.BufferGeometry()
  const flat = new THREE.BufferGeometry()
  const buildPath = (R: number) => {
    const p: { y: number; z: number; ny: number; nz: number; s: number }[] = []
    let s = 0
    const add = (y: number, z: number, ny: number, nz: number) => { const q = p[p.length - 1]; if (q) s += Math.hypot(y - q.y, z - q.z); p.push({ y, z, ny, nz, s }) }
    for (let i = 0; i <= 12; i++) add(CLOTH_Y, (i / 12) * B.z, 1, 0)
    const dz = C.z - B.z, dy = C.y - B.y, D = Math.hypot(dz, dy)
    const phi = Math.atan2(-dz, -dy) + Math.acos((R - B.r) / D)
    for (let i = 1; i <= 12; i++) { const a = (i / 12) * phi; add(B.y + B.r * Math.cos(a), B.z + B.r * Math.sin(a), Math.cos(a), Math.sin(a)) }
    for (let i = 0; i <= 56; i++) { const a = phi + (i / 56) * Math.PI * 2, r = R - 0.0008 * (i / 56); add(C.y + r * Math.cos(a), C.z + r * Math.sin(a), Math.cos(a), Math.sin(a)) }
    fill(geo, p); fill(flat, p.slice(0, 13))
    return s
  }
  const fill = (g: THREE.BufferGeometry, p: { y: number; z: number; ny: number; nz: number; s: number }[]) => {
    const pos: number[] = [], nor: number[] = [], tan: number[] = [], as: number[] = [], idx: number[] = []
    p.forEach((q, i) => {
      for (const x of [-1, 1]) { pos.push(x, q.y, q.z); nor.push(0, q.ny, q.nz); tan.push(0, -q.nz, q.ny); as.push(q.s) }
      if (i) { const a = (i - 1) * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3) }
    })
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
    g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3))
    g.setAttribute('aT', new THREE.Float32BufferAttribute(tan, 3))
    g.setAttribute('aS', new THREE.Float32BufferAttribute(as, 1))
    g.setIndex(idx)
  }
  buildPath(C.r)
  const mesh = new THREE.Mesh(geo, mat)
  mesh.frustumCulled = false; mesh.castShadow = true; mesh.receiveShadow = true; mesh.name = 'gen_cloth'
  const depth = new THREE.MeshDepthMaterial({ side: THREE.DoubleSide })
  const depthP = patch(depth, { key: 'clothd', vMain: 'jPos = vec3(position.x * uWidth * .5, position.yz);' })
  mesh.customDepthMaterial = depthP
  const swatch = new THREE.Mesh(flat, make({ value: 0 }))
  swatch.frustumCulled = false; swatch.castShadow = true; swatch.receiveShadow = true; swatch.visible = false; swatch.name = 'gen_swatch'
  swatch.customDepthMaterial = depthP
  group.add(mesh, swatch)

  const col = new THREE.Color()
  const cache = new Map<string, [number, number, number]>()
  const rgb = (c: string) => {
    let v = cache.get(c)
    if (!v) { const h = col.copy(silk(c)).getHex(THREE.SRGBColorSpace); v = [h >> 16, (h >> 8) & 255, h & 255]; cache.set(c, v) }
    return v
  }
  /** Textures that still have to go to the graphics card whole. As long as that has not happened, no row may be sent by itself: three would then send only that row. */
  const whole = new Set<THREE.Texture>()
  const sendWhole = () => { for (const t of [tex, wtex]) { t.clearUpdateRanges(); t.needsUpdate = true; whole.add(t) } }
  const mark = (row: number) => { if (!whole.has(tex)) tex.addUpdateRange(row * P * 4, P * 4); if (!whole.has(wtex)) wtex.addUpdateRange(row * 4, 4) }
  const mod = (a: number, n: number) => ((a % n) + n) % n
  const writeRow = (k: number, holeAt: (hook: number) => boolean, color: string) => {
    const t = mod(k, N), c = rgb(color), o = t * P * 4
    for (let j = 0; j < P; j++) {
      const a = o + j * 4
      if (holeAt(hookOf[j])) { data[a] = data[a + 1] = data[a + 2] = 0; data[a + 3] = 255 } else { data[a] = c[0]; data[a + 1] = c[1]; data[a + 2] = c[2]; data[a + 3] = 0 }
    }
    const b = t * 4
    weft[b] = c[0]; weft[b + 1] = c[1]; weft[b + 2] = c[2]; weft[b + 3] = 255
    mark(t)
  }
  const pickHole = (p: WovenPick) => (h: number) => ((p.holes[h >> 3] ?? 0) & (128 >> (h & 7))) !== 0
  const plain = (k: number) => { let j = 0; return () => edgeUp(j++, k) }

  let key = '', done = 0, pending = -1, needAll = true, R = C.r, clear = -1
  const api: Cloth = {
    group, mesh, length: 0, beamRadius: C.r, uniforms: u, share, swatch,
    get turned() { return uTurned.value },
    get textures() { return [tex, wtex] as [THREE.DataTexture, THREE.DataTexture] },
    reset() { needAll = true },
    dispose() { tex.dispose(); wtex.dispose(); geo.dispose(); flat.dispose() },
    sync(loom) {
      const d = loom.deck, k = `${d.columns}|${d.tie}|${loom.ends}|${loom.threadPitch}`
      H = d.columns * 8
      if (k !== key) {
        key = k
        P = d.tie === 'straight' ? H : Math.min(loom.ends, Math.max(1, 2 * H - 2))
        const need = 1.15 / (loom.threadPitch * 0.001)
        N = 256; while (N < need && N < 4096) N *= 2
        data = new Uint8Array(P * N * 4); weft = new Uint8Array(N * 4)
        hookOf = new Uint16Array(P); for (let j = 0; j < P; j++) hookOf[j] = loom.hookOfEnd(j)
        tex.dispose(); wtex.dispose(); whole.clear()
        const mk = (a: Uint8Array, w: number) => {
          const t = new THREE.DataTexture(a as Uint8Array<ArrayBuffer>, w, N, THREE.RGBAFormat, THREE.UnsignedByteType)
          t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping
          t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.NearestFilter; t.generateMipmaps = true; t.anisotropy = 8
          t.onUpdate = () => { whole.delete(t) }
          return t
        }
        tex = mk(data, P); wtex = mk(weft, 1)
        u.uWoven.value = tex; u.uWeft.value = wtex
        needAll = true
      }
      u.uClothN.value.set(loom.ends, P, N, H); u.uEdge.value = edgeThreads(loom.threadPitch)
    },
    frame(loom, takeup, phase) {
      const n = loom.pickCount
      if (n < done || loom.clothStart !== clear) { if (n < done || (loom.clothStart === n && done !== n)) needAll = true; clear = loom.clothStart }
      if (needAll || n - done >= N) {
        const from = n - N + 8
        for (let k = from; k < n; k++) {
          const i = k - loom.clothStart
          if (i >= 0) { const p = loom.cloth.at(i); writeRow(k, pickHole(p), p.color) } else writeRow(k, plain(k), LINEN)
        }
        for (let k = n; k < n + 8; k++) writeRow(k, plain(k), LINEN)
        sendWhole()
        needAll = false; done = n; pending = -1
      } else if (n > done) {
        for (let k = done; k < n; k++) { const i = k - loom.clothStart; if (i >= 0) { const p = loom.cloth.at(i); writeRow(k, pickHole(p), p.color) } }
        tex.needsUpdate = wtex.needsUpdate = true
        done = n; pending = -1
      }
      const beaten = phase >= 0.75, laid = phase >= 0.38 // from here weft.ts asks which threads are above the new line
      if (!laid) pending = -1
      if (laid && pending !== n) { writeRow(n, (h) => loom.raised(h), loom.weftColor); tex.needsUpdate = wtex.needsUpdate = true; pending = n }
      const pitch = loom.threadPitch * 0.001
      const m = mod(n, N)
      u.uRow.value.set(m + takeup, m, beaten ? 1 : 0, 1)
      api.length = (n + takeup) * pitch
      const nr = Math.min(0.125, Math.sqrt(C.r * C.r + (api.length * 0.00035) / Math.PI))
      if (Math.abs(nr - R) > 0.0002) { R = nr; buildPath(R) }
      api.beamRadius = R
    },
    setTurn(t) {
      uTurned.value = 1.4 * THREE.MathUtils.smoothstep(t, 0.3, 0.8)
      swatch.visible = t > 0.0005
      const a = t * Math.PI
      swatch.rotation.z = -a
      const lift = 0.035 * Math.min(1, t * 6) + 0.30 * Math.sin(a)
      swatch.position.set(-Math.sin(-a) * -CLOTH_Y, CLOTH_Y - CLOTH_Y * Math.cos(a) + lift, 0.012 * Math.min(1, t * 6))
    },
  }
  return api
}
