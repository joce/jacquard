/**
 * The cloth as real round threads, wherever they are big enough on the screen: warp and weft going over and under each other, the turns at
 * the edges, the warp running out into the shed and the weft in progress. cloth.ts draws the rest as a sheet and leaves out exactly what
 * is drawn here; between the two lies a soft border. Nothing is rebuilt: each piece of thread from one crossing to the next is an instance
 * that reads the crossings from the texture of the sheet. The way of the threads is worked out in yarn.ts, and the formulas here are the same.
 */
import * as THREE from 'three'
import type { LoomRuntime } from '../core/contract'
import { edgeThreads, edgeUp, pickDir } from '../core/edge'
import { warpRadius, weftRadius } from './beat'
import { GLSL_HOLE, type Cloth } from './cloth'
import { patch, silk, type Patch } from './common'
import { GLSL_SHARE } from './share'
import { CLOTH_Y, layout } from './dims'
import { BEND, clothWay, HUMP, looseWeft, MAX_POINTS, onWay, PLIES, SHED_ROWS, shedWarp, TURN_LENGTH, TURN_WAVES, turnLength, TWIST, weftOut, weftThread, YARN, type Way } from './yarn'

const f = (n: number): string => n.toFixed(5)

/** Half of a tube, the half one sees: a strip whose rims lie exactly on the outline, so few faces look round. a = -1..1 across it. */
const GLSL_TUBE = /* glsl */ `
#ifndef J_EASE
#define J_EASE
float jEase(float t){ t = clamp(t, 0., 1.); return t * t * (3. - 2. * t); }
#endif
out vec3 yT, yU; out vec4 yV; /* place along the thread, half width, half height, how far it is woven in */ out vec4 yW; /* tone, highlight, glow, height above the middle plane in spacings */ out vec3 yCol;
uniform mat4 uObj; uniform vec4 uEye; /* the camera as the piece sees it, and which side of it is up */
vec3 yPos, yNor;
#define jTube(a, b, c, d, e, g) jTubeAt(a, b, c, d, e, g); jPos = yPos; jNor = yNor
void jTubeAt(vec3 P, vec3 T, vec3 up, float hw, float hh, float a){
  T = normalize(T); up *= uEye.w; vec3 S = normalize(up - T * dot(T, up)), B = cross(T, S), v = uEye.xyz - P;
  float q = atan(dot(v, B) / hw, dot(v, S) / hh) + a * 1.5708, c = cos(q), s = sin(q);
  yPos = (uObj * vec4(P + S * hh * c + B * hw * s, 1.)).xyz; yNor = mat3(uObj) * normalize(S * c / hh + B * s / hw);
  yT = mat3(viewMatrix) * (mat3(uObj) * T); yU = mat3(viewMatrix) * (mat3(uObj) * S); yV.yz = vec2(hw, hh);
}
`
/** Silk: smooth, with fine fibres. Thick yarn lets one just guess its three plies; on fine silk there is next to nothing of them.
 * Nearly no foil, no rope. Fades into an even surface as the thread gets small. */
export const GLSL_YARN = /* glsl */ `
float yh2(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
/* noise that closes round the thread after n cells */
float yn2(vec2 p, float n){ vec2 i = floor(p), g = fract(p); g = g*g*(3.-2.*g); float x0 = i.x - n * floor(i.x / n), x1 = i.x + 1. - n * floor((i.x + 1.) / n), y = i.y - 192. * floor(i.y / 192.), y1 = i.y + 1. - 192. * floor((i.y + 1.) / 192.);
  return mix(mix(yh2(vec2(x0, y)), yh2(vec2(x1, y)), g.x), mix(yh2(vec2(x0, y1)), yh2(vec2(x1, y1)), g.x), g.y); }
/* N normal, T along the thread, S its upper side, all in view space; s = place along it, w = pixels in one thread spacing */
void jYarn(inout vec3 N, vec3 T, vec3 S, float hw, float hh, float s, float w, inout vec3 col){
  float near = smoothstep(10.5, 24., w), fine = smoothstep(mix(16., 26., smoothstep(.0010, .0030, uPitch)), mix(50., 80., smoothstep(.0010, .0030, uPitch)), w); if (near <= 0.) return;
  near *= mix(.06, .5, smoothstep(.0010, .0030, uPitch));
  T = normalize(T); vec3 B = cross(T, S); float q = atan(dot(N, B) * hw, dot(N, S) * hh), ply = q * ${f(PLIES / (2 * Math.PI))} + s * ${f(TWIST)};
  float c = cos(6.28319 * ply), d = sin(6.28319 * ply); vec3 E = cross(T, N);
  /* the same whichever way one runs along the thread, as the weft turns back at every edge */
  float fib = 0., tilt = 0.; if (fine > 0.) { vec2 u = vec2(ply * 27. + s * 1.5, s * .75); float a = yn2(u, ${f(PLIES * 27)}), b = yn2(-u, ${f(PLIES * 27)}); fib = (a + b - 1.) * .75; tilt = (a - b) * .75; }
  float groove = pow(.5 - .5 * c, 3.);
  col *= 1. - near * .38 * groove + fine * fib * .50;
  N = normalize(N + (near * d * .26 + fine * tilt * .55) * (E + T * .45));
}
/* the same quiet light on the silk as on the sheet; k = 0 warp, 1 weft */
vec3 jSheen(vec3 T, vec3 V, vec3 N, vec3 col, vec3 sun, float k, float sky){
  vec3 c = mix(mix(col * 1.25, vec3(1., .93, .80), .10), mix(col * 1.7, vec3(.75, .86, 1.), .05), k), o = vec3(0.); float e = mix(48., 42., k);
  #if NUM_DIR_LIGHTS > 0
  { vec3 H = normalize(directionalLights[0].direction + V); float a = dot(T, H); o += sun * c * pow(max(0., 1. - a*a), e * .5) * .9; }
  #endif
  { vec3 L = mat3(viewMatrix) * vec3(-.81106, .52719, .25346), H = normalize(L + V); float a = dot(T, H); o += vec3(.70, .80, .98) * (max(0., dot(N, L)) * .8 + .2) * sky * c * pow(max(0., 1. - a*a), e * .30); }
  o *= 1. + .9 * k;
  { vec3 L = mat3(viewMatrix) * vec3(.34913, .84788, .39900), H = normalize(L + V); float a = dot(T, H); o += vec3(1., .74, .46) * max(0., dot(N, L)) * .35 * sky * c * pow(max(0., 1. - a*a), e * .6); }
  return o;
}
`
const FRAG = (kind: number): { fPars: string; fNormal: string; fEmissive: string; fOut: string } => ({
  fPars: GLSL_YARN + GLSL_SHARE + `in vec3 yT, yU; in vec4 yV, yW; in vec3 yCol; float yOcc;`,
  fNormal: /* glsl */ `
    { float w = uPitch / max(1e-7, uPx * length(vViewPosition)); vec3 col = yCol; vec3 up = normalize(yU);
      
      #ifdef J_MIXED
        if (!jThreads(length(vViewPosition), uPitch)) discard; /* only where sheet and threads meet: throwing pixels away costs the early depth test */
      #endif
      float side = dot(normal, up);
      /* deep between its neighbours a thread gets little light */
      yOcc = mix(1., mix(.30, 1., smoothstep(-.42, .44, yW.w)) * mix(.62, 1., smoothstep(-.15, .75, side)), yV.w * mix(.45, 1., smoothstep(5., 13., w)));
      jYarn(normal, yT, up, yV.y, yV.z, yV.x, w, col);
      diffuseColor.rgb = col * ${kind ? '1.30' : '1.0'} * yW.x * yOcc * mix(1., .35, uDim * (1. - yW.y)); }`,
  fEmissive: `totalEmissiveRadiance += yCol * yW.z * uGlow + vec3(1., .56, .13) * yW.y * 1.1;`,
  fOut: /* glsl */ `outgoingLight -= totalSpecular * .8;
    outgoingLight += jSheen(normalize(yT), geometryViewDir, normal, yCol * yW.x, reflectedLight.directDiffuse / max(diffuseColor.rgb, vec3(.02)), ${f(kind)}, 1.) * yOcc * mix(1., .35, uDim);`,
})
/** a strip: position = (across -1..1, along 0..1, number along) */
function strip(along: number, across: number): THREE.InstancedBufferGeometry {
  const g = new THREE.InstancedBufferGeometry(), pos: number[] = [], idx: number[] = [], m = across + 1
  for (let j = 0; j <= along; j++) for (let i = 0; i < m; i++) pos.push((2 * i) / across - 1, j / along, j)
  for (let j = 0; j < along; j++) for (let i = 0; i < across; i++) { const a = j * m + i; idx.push(a, a + 1, a + m, a + m, a + 1, a + m + 1) }
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.instanceCount = 0
  g.setAttribute('normal', new THREE.Float32BufferAttribute(new Float32Array(pos.length), 3)) // without one, three shades every face flat
  return g
}

/** The wave of a thread over and under the others, as wave() in yarn.ts: level and evenly bent at every crossing. */
const GLSL_WAVE = /* glsl */ `
float wQ(float t){ t = clamp(t, 0., 1.); return t * t * t * (10. - 15. * t + 6. * t * t); }
float wA(float t){ t = clamp(t, 0., 1.); float u = 1. - t; return .5 * t * t * u * u * u; }
float wAd(float t){ t = clamp(t, 0., 1.); float u = 1. - t; return t * u * u * (1. - 2.5 * t); }
float wCrest(float a, float s, float b){ float d = a + b - 2. * s; return ${f(HUMP / 4)} * d * abs(d); }
/* height and slope; ca, cb = how the thread is bent on the two crossings */
vec2 wWave(float s0, float s1, float ca, float cb, float t){ return vec2(mix(s0, s1, wQ(t)) + ca * wA(t) + cb * wA(1. - t), (s1 - s0) * 30. * t * t * (1. - t) * (1. - t) + ca * wAd(t) - cb * wAd(1. - t)); }
`
const CELL = GLSL_WAVE + /* glsl */ `
uniform sampler2D uCross; uniform float uSmooth; /* small pieces do without the crossings before and after */
uniform vec3 uWarpColor;
uniform sampler2D uWeft, uEnds; uniform vec4 uRow, uCell /* first thread, threads, first line, lines */, uWay /* flat, phi, R, run */; uniform float uRun /* crossings in one piece */, uEdge, uTurned, uSkip, uLast /* the last beaten line */;
${GLSL_HOLE}
/* s metres from the fell along the cloth: place, outward normal, direction */
void jWay(float s, out vec3 P, out vec3 N, out vec3 D){
  const vec3 B = vec3(${f(layout.breast.y)}, ${f(layout.breast.z)}, ${f(layout.breast.r)}); const vec2 C = vec2(${f(layout.clothBeam.y)}, ${f(layout.clothBeam.z)});
  if (s < uWay.x) { P = vec3(0., jClothY, s); N = vec3(0., 1., 0.); D = vec3(0., 0., 1.); return; }
  s -= uWay.x; float bend = B.z * uWay.y, a = min(uWay.y, s / B.z), l = max(0., s - bend), c, q;
  if (l < uWay.w) { c = cos(a); q = sin(a); P = vec3(0., B.x + B.z * c - q * l, B.y + B.z * q + c * l); } else { a = uWay.y + (l - uWay.w) / uWay.z; c = cos(a); q = sin(a); P = vec3(0., C.x + uWay.z * c, C.y + uWay.z * q); }
  N = vec3(0., c, q); D = vec3(0., -q, c);
}
/* when the piece in the hand is turned over, the cloth that comes out from under it goes on with that side; under it nothing changes */
float jSide(float k){ float s = (uRow.x - k - .5) * uPitch; return s > uWay.x + .004 && s < uTurned ? -1. : 1.; }
float jSgn(float i, float k){ return jHole(i, k) * 2. - 1.; }
vec4 jEndOf(float i){ int e = int(i + uEdge + .5); return texelFetch(uEnds, ivec2(e & 255, e >> 8), 0); }
float jTone(float n){ return .93 + .12 * fract(sin(n * 78.233) * 43758.5453); }
`
export interface Threads {
  group: THREE.Group
  /** true while the loom's cloth is drawn as threads, at least in part */
  readonly on: boolean
  /** the warp threads it draws, by the places of the first and the last, metres; z behind which harness.ts goes on */
  readonly reach: THREE.Vector3
  frame(loom: LoomRuntime, o: { cam: THREE.PerspectiveCamera; height: number; phase: number; takeup: number; beamRadius: number; turn: number }): void
  setQuality(q: number): void
  /** everything it can draw, for compiling ahead */
  show(all: boolean): void
  variants(): THREE.Object3D[]
  dispose(): void
}
/** pixels in one thread spacing from which on the threads are drawn */
const LEAST = 4.2

export function buildThreads(cloth: Cloth, ends: THREE.IUniform): Threads {
  const group = new THREE.Group(); group.name = 'gen_threads'
  const pts = weftOut(), ptex = new THREE.DataTexture(pts.points, 2048, (MAX_POINTS * 2) / 2048, THREE.RGBAFormat, THREE.FloatType), xtex = new THREE.DataTexture(pts.cross, 256, 16, THREE.RGBAFormat, THREE.FloatType)
  const shared = { ...cloth.uniforms, uEnds: ends, uTubes: cloth.share, uWay: { value: new THREE.Vector4() }, uLast: { value: 0 }, uTurn: { value: 1 }, uPts: { value: ptex }, uCount: { value: 0 }, uCross: { value: xtex }, uWCol: { value: new THREE.Color() }, uShedW: { value: new THREE.Vector4() }, uClear: { value: 0 } }
  const place = () => ({ uObj: { value: new THREE.Matrix4() }, uEye: { value: new THREE.Vector4(0, 0, 0, 1) }, uCell: { value: new THREE.Vector4() }, uTurned: { value: 0 }, /** the cut end of the piece in the hand is warp */ uSkip: { value: 0 }, uRun: { value: 1 }, uSmooth: { value: 1 } })
  const inLoom = place(), inHand = place()
  const std = (): THREE.MeshStandardMaterial => new THREE.MeshStandardMaterial({ roughness: 0.7, metalness: 0 })
  const vShadow = 'worldPosition.xyz += vec3(-.0016, .0022, .0007) + vec3(0., uPitch * .5, 0.);' // the sheet throws the shadow: look for it from just above
  const geo: THREE.InstancedBufferGeometry[] = [], mats: THREE.Material[] = []
  /** the same material twice: whole, and with the soft border to the sheet */
  const both = (key: string, p: Omit<Patch, 'key'>): [THREE.Material, THREE.Material] => { const m = std(); m.defines = { ...m.defines, J_MIXED: 1 }; return [patch(std(), { ...p, key }), patch(m, { ...p, key: `${key}-mixed` })] }
  const twins = new Map<THREE.Mesh, [THREE.Material, THREE.Material]>()
  const cell = (name: string, g: THREE.InstancedBufferGeometry, key: string, p: Omit<Patch, 'key'>): THREE.Mesh<THREE.InstancedBufferGeometry> => { const t = both(key, p), o = mesh(name, g, t[1]); mats.push(t[0]); twins.set(o, t); return o }
  const mesh = (name: string, g: THREE.InstancedBufferGeometry, m: THREE.Material): THREE.Mesh<THREE.InstancedBufferGeometry> => {
    const o = new THREE.Mesh(g, m); o.name = `gen_yarn_${name}`; o.frustumCulled = false; o.receiveShadow = true; group.add(o); geo.push(g); mats.push(m); return o
  }
  // pieces by size on the screen: [along, across]
  const LOD: [number, number][] = [[4, 3], [5, 4], [14, 9], [2, 2], [8, 6]]
  /** many small threads: several crossings in one piece, as graphics chips dislike thousands of tiny ones */
  const RUN = [6, 3, 1, 6, 1]
  const cells = LOD.map(([a, b], l) => strip(a * RUN[l], b)), turnGeo = LOD.map(([a, b]) => strip(10 + 4 * a, b))
  const build = (own: ReturnType<typeof place>, tag: string) => {
    const u = { ...shared, ...own }
    const warp = cell(`warp${tag}`, strip(4, 3), 'yarn-warp', { uniforms: u, vPars: GLSL_TUBE + CELL, vShadow, ...FRAG(0), vMain: /* glsl */ `
      int id = gl_InstanceID, ni = int(uCell.y); float t = position.y * uRun, n = min(floor(t), uRun - 1.), i = uCell.x + float(id % ni), k = uCell.z + float(id / ni) * uRun + n; t -= n; if (k > uCell.z + uCell.w - 1.) { k = uCell.z + uCell.w - 1.; t = 1.; }
      float m = jSide(k), s0 = jSgn(i, k), s1 = k + .5 > uLast ? s0 : jSgn(i, k + 1.);
      vec3 P, N, D; jWay((uRow.x - (k + .5 + t)) * uPitch, P, N, D);
      float ca = 0., cb = 0.; vec4 en = jEndOf(i);
      if (uSmooth > .5) {
        float a = jSgn(i, k - 1.), b = k + .5 > uLast ? s0 : 0.; /* behind the last line the thread goes to the shed, over or under the weft that is coming */
        if (k + 1.5 < uLast) b = jSgn(i, k + 2.); else if (k + .5 < uLast) { int e = int(i + uEdge + .5); vec4 w = texelFetch(uCross, ivec2(e & 255, e >> 8), 0); b = w.w > .5 ? jSgn(i, uLast + 1.) * w.z : 0.; }
        ca = wCrest(a, s0, k + .5 > uLast ? 0. : s1); cb = k + .5 > uLast ? 0. : wCrest(s0, s1, b);
      }
      vec2 wv = wWave(s0, s1, ca, cb, t) * m; float h = wv.x * ${f(YARN.warp)}, tip = k + .5 > uLast ? sqrt(max(.0004, 1. - pow(t, 6.))) : 1.;
      P += N * h * uPitch; P.x = (i + .5 - uClothN.x * .5) * uPitch * m;
      jTube(P, -D + N * wv.y * ${f(YARN.warp)}, N, uPitch * ${f(YARN.w)} * tip, uPitch * ${f(YARN.h)} * tip, position.x);
      yV.x = k + .5 + t; yV.w = 1.; yCol = uWarpColor; int hk = int(en.x + .5); yW = vec4(.91 + .16 * en.z, texelFetch(uState, ivec2(hk & 7, hk >> 3), 0).b, 0., dot(jPos - (uObj * vec4(P - N * h * uPitch, 1.)).xyz, mat3(uObj) * N) / uPitch * uEye.w);` })
    const weft = cell(`weft${tag}`, strip(4, 3), 'yarn-weft', { uniforms: u, vPars: GLSL_TUBE + CELL, vShadow, ...FRAG(1), vMain: /* glsl */ `
      int id = gl_InstanceID, ni = int(ceil((uCell.y - 1.) / uRun)); float t = position.y * uRun, n = min(floor(t), uRun - 1.), i = uCell.x + float(id % ni) * uRun + n, k = uCell.z + uSkip + float(id / ni); t -= n; if (i > uCell.x + uCell.y - 2.) { i = uCell.x + uCell.y - 2.; t = 1.; }
      float m = jSide(k), s0 = jSgn(i, k), s1 = jSgn(i + 1., k);
      vec3 P, N, D; jWay((uRow.x - (k + .5)) * uPitch, P, N, D);
      float ca = 0., cb = 0.; if (uSmooth > .5) { ca = wCrest(i < .5 - uEdge ? s0 : jSgn(i - 1., k), s0, s1); cb = wCrest(s0, s1, i > uClothN.x + uEdge - 2.5 ? s1 : jSgn(i + 2., k)); }
      vec2 wv = wWave(s0, s1, ca, cb, t) * m; float h = -wv.x * ${f(YARN.weft)}, x = i + .5 + t - uClothN.x * .5; vec3 M = P; P += N * h * uPitch; P.x = x * uPitch * m;
      jTube(P, vec3(m, 0., 0.) - N * wv.y * ${f(YARN.weft)}, N, uPitch * ${f(YARN.w)}, uPitch * ${f(YARN.h)}, position.x);
      yV.x = x; yV.w = 1.; yCol = texelFetch(uWeft, ivec2(0, int(jm(k, uClothN.z))), 0).rgb; yW = vec4(jTone(jm(k, uClothN.z)), 0., 0., dot(jPos - (uObj * vec4(P - N * h * uPitch, 1.)).xyz, mat3(uObj) * N) / uPitch * uEye.w);` })
    const turn = cell(`turn${tag}`, strip(24, 4), 'yarn-turn', { uniforms: u, vPars: GLSL_TUBE + CELL + /* glsl */ `uniform float uTurn;
      /* out from the edge, share of the way to the next line, height, how far it has narrowed: turnAtEdge() in yarn.ts */
      vec4 jTurn(float u){ float v = 1. - u, u2 = u * u, v2 = v * v, u3 = u2 * u, v3 = v2 * v;
        vec4 a = vec4(v3 * v3 * v, 7. * v3 * v3 * u, 21. * v3 * v2 * u2, 35. * v3 * v * u3), b = vec4(35. * v3 * u3 * u, 21. * v2 * u3 * u2, 7. * v * u3 * u3, u3 * u3 * u);
        return vec4(dot(a, vec4(${BEND.out.slice(0, 4).map(f)})) + dot(b, vec4(${BEND.out.slice(4).map(f)})), dot(a, vec4(${BEND.on.slice(0, 4).map(f)})) + dot(b, vec4(${BEND.on.slice(4).map(f)})),
          cos(3.14159265 * u) + ${f(BEND.hump * BEND.reach * BEND.reach)} * (wA(u / ${f(BEND.reach)}) - wA(v / ${f(BEND.reach)})), jEase((min(u, v) - .03) / .21)); }`, vShadow, ...FRAG(1), vMain: /* glsl */ `
      float side = float(gl_InstanceID & 1) * 2. - 1., n = float(gl_InstanceID >> 1), t = position.y;
      /* the line that ran to this side and turns here: even ones to the right */
      float k = 2. * floor(uLast * .5) - 2. * n + (side > 0. ? 0. : 1.), m = jSide(k), edge = uClothN.x * .5 + uEdge; if (k + 1. > uLast + .25) k = -1e5;
      float s0 = jSgn(side > 0. ? uClothN.x + uEdge - 1. : -uEdge, k); vec4 q = jTurn(t), qa = jTurn(max(0., t - .004)), qb = jTurn(min(1., t + .004));
      vec3 P, N, D; jWay((uRow.x - (k + .5 + q.y)) * uPitch, P, N, D); vec3 M = P;
      P += N * (-s0 * ${f(YARN.weft)} * q.z * m * uPitch); P.x = side * (edge + q.x) * uPitch * m;
      vec3 T = vec3(side * m * (qb.x - qa.x), 0., 0.) - D * (qb.y - qa.y) - N * (s0 * ${f(YARN.weft)} * m * (qb.z - qa.z));
      if (t < .001 || t > .999) T = vec3(side * m * (t < .5 ? 1. : -1.), 0., 0.);
      jTube(P, T, N, uPitch * mix(${f(YARN.w)}, ${f(YARN.tip)}, q.w), uPitch * mix(${f(YARN.h)}, ${f(YARN.tip)}, q.w), position.x);
      if (k < uCell.z - 2. + 3. * uSkip) jPos = vec3(0., -50., 0.);
      yV.x = edge - .5 + ${f(TURN_LENGTH)} * (t + dot(vec4(${TURN_WAVES.map(f)}), sin(6.28318531 * t * vec4(1., 2., 3., 4.)))) + (uTurn - ${f(TURN_LENGTH)}) * wQ(t); yV.w = 1. - .6 * q.w; 
      vec3 c0 = texelFetch(uWeft, ivec2(0, int(jm(k, uClothN.z))), 0).rgb, c1 = texelFetch(uWeft, ivec2(0, int(jm(k + 1., uClothN.z))), 0).rgb; yCol = mix(c0, c1, smoothstep(.49, .51, t));
      yW = vec4(mix(jTone(jm(k, uClothN.z)), jTone(jm(k + 1., uClothN.z)), t), 0., 0., dot(jPos - (uObj * vec4(M, 1.)).xyz, mat3(uObj) * N) / uPitch * uEye.w); yW.w = jPos.y < -40. ? 0. : yW.w;` })
    return { warp, weft, turn, u: own }
  }
  const A = build(inLoom, ''), B = build(inHand, '2')

  // The warp from the last line out into the shed, over and under the weft that is being woven.
  const shedGeo = [strip(34, 3), strip(42, 4), strip(130, 9), strip(28, 3), strip(72, 6)]
  const shed = mesh('shed', strip(44, 3), patch(std(), { key: 'yarn-shed', uniforms: { ...shared, ...inLoom }, vShadow: 'worldPosition.xyz += vec3(-.0016, .0022 + uPitch * .5, .0007) * (1. - smoothstep(0., .02, -transformed.z));', ...FRAG(0), vPars: GLSL_TUBE + CELL + /* glsl */ `
      uniform vec4 uShedW; uniform float uClear;
      float yLine, yTrem, yFar, yPrev; float jBack(float z){ float e = .5 * uPitch; return .5 * (sqrt(z * z + e * e) - z); }
      float jBase(float z){ return yLine * jBack(z) + yTrem * (z < 0. ? sin(3.14159 * min(1., -z / yFar)) : 0.); }
      float jShed(float z, float z0, float s0, vec4 w){ /* w: place of the coming weft, height needed there, how far it is woven in, over it or under it: shedHeight() in yarn.ts */
        float amp = ${f(YARN.warp)} * uPitch, on = w.w != 0. && w.x < z0 ? 1. : 0., d = (z0 - z) / uPitch, c0 = wCrest(yPrev, s0, on * w.w * w.z);
        float y = jBase(z) + (s0 * amp - jBase(z0)) * (1. - wQ(d)) + amp * c0 * wA(d);
        if (on > .5) { float g = abs(z - w.x) / uPitch, b = w.y - jBase(w.x); y += b * (1. - wQ(g)) + mix(${f(-2 * HUMP)} * b, amp * wCrest(s0, w.w, 0.), w.z) * wA(g); }
        return d < 0. ? jBase(z) - jBase(z0) + amp * (mix(s0, yPrev, wQ(-d)) + c0 * wA(-d)) : y; /* a little of it lies in the cloth already */ }`, vMain: /* glsl */ `
      float i = uCell.x + float(gl_InstanceID); vec4 en = jEndOf(i); float hook = en.x, col = floor(hook / 8.), row = hook - col * 8.; vec4 st = jState(hook); float lift = jHook(row, step(.5, st.r), step(.5, st.g)).x;
      yFar = -jMailZ(row); yLine = (jMailY(row) + lift * .001 - jClothY) / yFar; float x = (i + .5 - uClothN.x * .5) * uPitch;
      yTrem = uTremble * (.0016 * sin(uTime * 88. + en.z * 40.) + .0010 * sin(uTime * 61. + x * 60.));
      float z0 = (uRow.x - uLast - .5) * uPitch, r = position.y * ${f(SHED_ROWS + 0.6)} - .12, z = z0 - r * uPitch, s0 = jSgn(i, uLast); yPrev = jSgn(i, uLast - 1.);
      int e = int(i + uEdge + .5); vec4 w = texelFetch(uCross, ivec2(e & 255, e >> 8), 0);
      if (w.w > .5) { float s = jSgn(i, uLast + 1.), b = jBase(w.x), need = w.y + s * mix(uClear, ${f(YARN.warp + YARN.weft)} * uPitch, w.z); w.y = mix(s > 0. ? max(b, need) : min(b, need), need, w.z); w.w = s; } else w.w = 0.;
      float d = uPitch * .02, y = jShed(z, z0, s0, w), y1 = jShed(z - d, z0, s0, w), y0 = jShed(z + d, z0, s0, w);
      /* pressed together in the gaps of the reed, as harness.ts has it */
      float c = (floor((x - uReedLay.y) / uReedLay.x) + .5) * uReedLay.x + uReedLay.y, xr = c + (x - c) * uReedLay.z, w0 = max(uReedLay.w, .002 * yFar);
      x = z > 0. ? x : -z < w0 ? mix(x, xr, -z / w0) : mix(xr, x, (-z - w0) / (yFar - w0));
      float in_ = 1. - smoothstep(.4, 2.4, r);
      jTube(vec3(x, jClothY + y, z), vec3(0., y1 - y0, -2. * d), vec3(0., 1., 0.), mix(uShedW.x, ${f(YARN.w)} * uPitch, in_), mix(uShedW.y, ${f(YARN.h)} * uPitch, in_), position.x);
      yV.x = uRow.x - z / uPitch; yV.w = 1. - smoothstep(.2, 1.8, r); yCol = uWarpColor;
      yW = vec4(mix(.86 + .28 * en.z, .91 + .16 * en.z, in_), st.b, clamp(lift / 90., 0., 1.) * .16 * (1. - .8 * uDim) * smoothstep(0., .9, position.y), (jPos.y - jClothY - jBase(z)) / uPitch);` }))
  // The weft in progress.
  const PER = 48, run = mesh('run', strip(PER, 6), patch(std(), { key: 'yarn-run', uniforms: { ...shared, ...inLoom }, ...FRAG(1), vShadow: 'worldPosition.xyz += vec3(-.0016, .0022 + uPitch * .5, .0007) * smoothstep(-.02, 0., transformed.z);', vPars: GLSL_TUBE + CELL + /* glsl */ `
      uniform sampler2D uPts; uniform float uCount; uniform vec3 uWCol; vec4 jPt(int j, int c){ int q = 2 * clamp(j, 0, int(uCount) - 1) + c; return texelFetch(uPts, ivec2(q & 2047, q >> 11), 0); }`, vMain: /* glsl */ `
      int j = gl_InstanceID * ${PER} + int(position.z + .5); vec4 p = jPt(j, 0), q = jPt(j, 1); vec3 a = p.xyz - jPt(j - 1, 0).xyz, b = jPt(j + 1, 0).xyz - p.xyz; float la = length(a), lb = length(b);
      vec3 T = (la > 1e-7 ? a / la : vec3(0.)) + (lb > 1e-7 ? b / lb : vec3(0.)); if (dot(T, T) < 1e-6) T = vec3(1., 0., 0.);
      float least = .55 * uPx * distance(cameraPosition, p.xyz);
      jTube(p.xyz, T, vec3(0., 1., 0.), max(q.x, least), max(q.y, least), position.x);
      yV.x = p.w; yV.w = q.z; yCol = uWCol; yW = vec4(jTone(jm(uRow.y, uClothN.z)), 0., .16 * (1. - q.z), (jPos.y - jClothY) / uPitch);` }))

  // ------------------------------------------------------------ what is in sight
  const m4 = new THREE.Matrix4(), v3 = new THREE.Vector3(), vp = new THREE.Matrix4()
  /** threads and lines that are in the picture and at least `least` pixels wide. The piece is a sheet of straight lines across, so each line is cut at the edges of the picture. */
  const sight = (vpm: THREE.Matrix4, eye: THREE.Vector3, way: Way, half: number, pitch: number, off: number, reach: number, px: number, least: number): { x0: number; x1: number; first: number; rows: number; big: number; small: number } => {
    const e = vpm.elements; let x0 = half, x1 = -half, first = 1e9, rows = 0, big = 0, small = 1e9
    for (let r = -2; r * pitch < reach; r += r < 24 ? 1 : 3) {
      const [y, z, ny, nz] = onWay(way, Math.max(0, r * pitch)), zz = r < 0 ? r * pitch * 3 : z
      if ((eye.y - y) * ny + (eye.z - zz) * nz < -pitch) continue
      let lo = -half, hi = half
      // clip coordinates are linear in x
      const at = (q: number): [number, number] => [e[q], e[q + 4] * y + e[q + 8] * zz + e[q + 12]], X = at(0), Y = at(1), W = at(3), M = 1.06
      for (const [a, b] of [[M * W[0] - X[0], M * W[1] - X[1]], [M * W[0] + X[0], M * W[1] + X[1]], [M * W[0] - Y[0], M * W[1] - Y[1] + 4 * pitch], [M * W[0] + Y[0], M * W[1] + Y[1] + 4 * pitch], [W[0], W[1] - 0.004]]) {
        if (Math.abs(a) < 1e-12) { if (b < 0) lo = 1e9 } else if (a > 0) lo = Math.max(lo, -b / a); else hi = Math.min(hi, -b / a)
      }
      // near enough? the distance falls and rises again along the line
      const near = Math.min(hi, Math.max(lo, eye.x)), d2 = (eye.y - y) ** 2 + (eye.z - zz) ** 2, D = pitch / (px * least), w2 = D * D - d2
      if (hi <= lo) continue
      if (w2 <= 0) { small = 0; continue }
      const w = Math.sqrt(w2); if (lo < eye.x - w || hi > eye.x + w) small = 0
      lo = Math.max(lo, eye.x - w); hi = Math.min(hi, eye.x + w); if (hi <= lo) continue
      x0 = Math.min(x0, lo); x1 = Math.max(x1, hi); rows = Math.max(rows, r + 4 + off); first = Math.min(first, r - 4); big = Math.max(big, pitch / (px * Math.sqrt(d2 + (eye.x - near) ** 2))); small = Math.min(small, pitch / (px * Math.sqrt(d2 + Math.max(Math.abs(eye.x - lo), Math.abs(eye.x - hi)) ** 2)))
    }
    return { x0, x1, first: Math.max(0, first), rows, big, small }
  }
  let q = 2, on = false, all = false, up = (_h: number): boolean => false
  const lod = (g: THREE.InstancedBufferGeometry[], o: THREE.Mesh<THREE.InstancedBufferGeometry>, l: number, n: number): void => { if (o.geometry !== g[l]) o.geometry = g[l]; g[l].instanceCount = n }
  // the piece in the hand has its own strips, so that both can be drawn in one picture
  const more = () => LOD.map(([a, b], l) => strip(a * RUN[l], b)), cells2 = more(), cells3 = more(), cells4 = more(), turnGeo2 = LOD.map(([a, b]) => strip(10 + 4 * a, b))
  geo.push(...cells, ...cells2, ...cells3, ...cells4, ...turnGeo, ...turnGeo2, ...shedGeo)
  return {
    group,
    get on() { return on },
    reach: new THREE.Vector3(),
    setQuality(v) { q = v },
    show(v) { all = v },
    variants: () => [...twins].map(([o, t]) => { const m = new THREE.Mesh(o.geometry, t[0]); m.receiveShadow = true; return m }),
    dispose() { for (const g of new Set(geo)) g.dispose(); for (const m of mats) m.dispose(); ptex.dispose(); xtex.dispose() },
    frame(loom, o) {
      const mm = loom.threadPitch, pitch = mm * 0.001, edge = edgeThreads(mm), n = loom.ends, half = (n / 2 + edge) * pitch, beaten = !loom.dry && o.phase >= 0.75
      const px = (2 * Math.tan((o.cam.fov * Math.PI) / 360)) / o.height, way = clothWay(o.beamRadius), rowAt = cloth.uniforms.uRow.value as THREE.Vector4, last = rowAt.y - (beaten ? 0 : 1), off = Math.ceil(rowAt.x - last)
      shared.uWay.value.set(way.flat, way.phi, way.R, way.run); shared.uLast.value = last; shared.uTurn.value = turnLength(half / pitch - 0.5)
      // on a weak chip the threads go as far as the bend round the breast beam; what hangs down behind it is seen at a slant and stays a sheet
      const reach = Math.min(way.flat + layout.breast.r * way.phi + (q > 1 ? way.run + way.R * 2.4 : 0), (cloth.uniforms.uClothN.value.z - 24) * pitch)
      vp.multiplyMatrices(o.cam.projectionMatrix, o.cam.matrixWorldInverse)
      const most = q > 1 ? 20000 : 11000
      const place = (S: typeof A, M: THREE.Matrix4 | null, far: number, turned: number, G: [THREE.InstancedBufferGeometry[], THREE.InstancedBufferGeometry[], THREE.InstancedBufferGeometry[]]): number => {
        const u = S.u; u.uObj.value.identity(); v3.copy(o.cam.position); m4.copy(vp)
        if (M) { u.uObj.value.copy(M); v3.applyMatrix4(m4.copy(M).invert()); m4.multiplyMatrices(vp, M) }
        const under = v3.y < CLOTH_Y; u.uEye.value.set(v3.x, v3.y, v3.z, M && under ? -1 : 1); u.uTurned.value = turned
        // a turned piece is looked at from below: the same lines, seen through the other side
        const eye = v3.clone(); if (M && under) eye.y = 2 * CLOTH_Y - eye.y
        let least = LEAST, s = sight(m4, eye, way, half, pitch, off, far, px, least)
        for (let k = 0; k < 4 && ((s.x1 - s.x0) / pitch) * (s.rows - s.first) > most; k++) { least *= Math.sqrt((((s.x1 - s.x0) / pitch) * (s.rows - s.first)) / most) * 1.02; s = sight(m4, eye, way, half, pitch, off, far, px, least) }
        const seen = q > 0 && s.rows > 0 && s.x1 > s.x0
        const i0 = Math.max(-edge, Math.floor(s.x0 / pitch + n / 2) - 1), i1 = Math.min(n + edge - 1, Math.ceil(s.x1 / pitch + n / 2) + 1), ni = seen ? i1 - i0 + 1 : 0, n1 = seen ? Math.min(s.rows, Math.ceil(far / pitch) + off) : 0, nk = Math.max(0, n1 - s.first)
        // turned over, left is right
        const a0 = turned > 0 ? Math.min(i0, n - 1 - i1) : i0, a1 = turned > 0 ? Math.max(i1, n - 1 - i0) : i1, na = ni ? a1 - a0 + 1 : 0
        const count = na * nk, faces = q > 1 ? 560e3 : 380e3, fits = (l: number): boolean => 4 * count * LOD[l][0] * LOD[l][1] < faces
        const size = s.big > 70 && fits(2) ? 2 : s.big > 28 && fits(4) ? 4 : s.big > 11 && fits(1) ? 1 : q < 2 && s.big < 14 ? 3 : 0
        u.uCell.value.set(a0, na, last - n1 + (M ? 1 : 0), nk)
        const run = RUN[size]; u.uRun.value = run; u.uSmooth.value = size === 0 || size === 3 ? 0 : 1
        lod(G[0], S.warp, size, na * Math.ceil(nk / run)); lod(G[1], S.weft, size, Math.ceil(Math.max(0, na - 1) / run) * (M ? Math.max(0, nk - 1) : s.first > 0 ? nk : nk + 1)); u.uSkip.value = M ? 1 : 0; lod(G[2], S.turn, size, nk ? n1 + 6 : 0)
        const mixed = s.small < least * 1.4 ? 1 : 0; for (const o of [S.warp, S.weft, S.turn]) o.material = twins.get(o)![mixed]
        S.warp.visible = S.weft.visible = S.turn.visible = na > 1 || all
        ;(S as { least?: number }).least = seen ? least : 0; (S as { size?: number }).size = size
        return na
      }
      const swatch = cloth.swatch; let hand = 0
      if (swatch.visible || all) { swatch.updateMatrixWorld(); hand = place(B, swatch.matrixWorld, way.flat, 0, [cells3, cells4, turnGeo2]) } else B.warp.visible = B.weft.visible = B.turn.visible = false
      const ni = place(A, null, reach, cloth.turned, [cells, cells2, turnGeo]), size = (A as unknown as { size: number }).size
      on = ni > 0
      cloth.share.value.set(on || hand ? Math.max((A as unknown as { least: number }).least, hand ? (B as unknown as { least: number }).least : 0) : 0, reach)
      shed.visible = run.visible = on || all
      if (!on && !all) return
      const i0 = inLoom.uCell.value.x, laid = !loom.dry && o.phase >= 0.38, k = loom.pickCount
      up = (h) => loom.raised(h)
      const old = loom.cloth.length ? loom.cloth.at(loom.cloth.length - 1) : null
      const isUp = (i: number): boolean => (i < 0 || i >= n ? edgeUp(i, k) : up(loom.hookOfEnd(i)))
      const wasUp = (i: number): boolean => (beaten ? isUp(i) : i < 0 || i >= n || !old ? edgeUp(i, k - 1) : (old.holes[loom.hookOfEnd(i) >> 3] & (128 >> (loom.hookOfEnd(i) & 7))) !== 0)
      weftThread({ phase: o.phase, dir: pickDir(k), pitch, dry: loom.dry, ends: n, edge, up: laid ? isUp : null, before: wasUp, from: i0, to: i0 + Math.max(1, ni), per: [4, 6, 10, 4, 8][size] }, pts)
      // only the rows in use go to the graphics card; what else is in these textures is never read
      for (const [t, wide, used] of [[ptex, 2048, pts.count * 2], [xtex, 256, n + 2 * edge]] as const) { t.clearUpdateRanges(); for (let r = 0; r * wide < used; r++) t.addUpdateRange(r * wide * 4, Math.min(wide, used - r * wide) * 4); t.needsUpdate = true }
      shared.uCount.value = pts.count; run.geometry.instanceCount = Math.ceil(pts.count / PER); shared.uWCol.value.copy(silk(loom.weftColor))
      const [sw, sh] = shedWarp(pitch), [lw, lh] = looseWeft(pitch); shared.uShedW.value.set(sw, sh, lw, lh); shared.uClear.value = warpRadius(pitch) + weftRadius(pitch)
      lod(shedGeo, shed, size, ni); this.reach.set((i0 - 0.5 - (n - 1) / 2) * pitch, (i0 + ni - 0.5 - (n - 1) / 2) * pitch, -(SHED_ROWS - 1) * pitch); inLoom.uEye.value.w = 1
    },
  }
}
