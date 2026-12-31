/** Shared uniforms, GLSL and material patching. All moving parts read the same state, so nothing can drift apart. */
import * as THREE from 'three'
import { HARNESS_ROW, MAIL_Y, MAIL_Z, MX, MY, MZ, COL_SPAN, CLOTH_Y } from './dims'

export const U = {
  uTime: { value: 0 },
  /** griffe height mm, cylinder travel mm, 1 while rising, phase */
  uCyc: { value: new THREE.Vector4() },
  /** hooks: r raised now, g raised by the next card, b highlight, a carries thread */
  uState: { value: null as THREE.DataTexture | null },
  /** size of one render pixel at distance 1 */
  uPx: { value: 0.001 },
  /** 0..1: something is highlighted, the rest steps back */
  uDim: { value: 0 },
  /** hooks landing, warp after the beat, cords */
  uQuiver: { value: 0 }, uTremble: { value: 0 }, uSway: { value: 0 },
  /** cutaway: strength, z of the cut, and the first visible column */
  uCut: { value: 0 }, uCutZ: { value: 1 }, uCutCol: { value: 0 },
  uPitch: { value: 0.0006 }, uWidth: { value: 0.72 },
  uWarpColor: { value: new THREE.Color('#E3A93B') },
  /** reed: distance between blades, shift, how much threads are pressed together in a gap, and how far it stands behind the cloth (metres) */
  uReedLay: { value: new THREE.Vector4(0.0042, 0, 1, 0) },
  uGlow: { value: 1 },
  uSunGain: { value: 0.6 },
  /** half width of the sun shadow map in metres, so that soft edges keep their size */
  uSunExt: { value: 2 },
}

export const GLSL_STATE = /* glsl */ `
uniform float uTime, uPx, uDim, uQuiver, uTremble, uSway, uCut, uCutZ, uCutCol, uPitch, uWidth;
uniform vec4 uCyc, uReedLay;
uniform sampler2D uState;
float jSm(float a, float b, float x){ float t = clamp((x-a)/(b-a), 0., 1.); return t*t*(3.-2.*t); }
float jHash(float n){ return fract(sin(n*12.9898)*43758.5453); }
vec4 jState(float hook){ int h = int(hook + .5); return texelFetch(uState, ivec2(h & 7, h >> 3), 0); }
float jEyeV(float row){ return 288. - row * 6.85; }
/* same law as core/cycle.ts hookState(): x lift, y head push, z needle push, in mm; row is 0-based */
vec3 jHook(float row, float hole, float nxt){
  float h = uCyc.x, s = uCyc.y; bool up = uCyc.z > .5;
  float now = up ? hole : nxt;
  float needle = now > .5 ? 0. : max(0., 9. - s);
  float ratio = 345. / jEyeV(row);
  float head = needle * ratio, lift = 0.;
  if (hole > .5) {
    lift = max(0., h - 6.);
    if (!up) lift *= 1. - jSm(5.4, 9., needle);
  } else if (h > 6.5 && h < 24.) {
    head = max(head, h >= 8. ? 6. * (24. - h) / 16. : 6. * (h - 6.5) / 1.5);
  }
  return vec3(lift, head, head / ratio);
}
float jColZ(float c){ return ${MZ.toFixed(5)} + (${(COL_SPAN / 2).toFixed(4)} - c * 6.85 - (c > 25.5 ? 14. : 0.)) * .001; }
float jRowX(float r){ return ${MX.toFixed(5)} + (50. + r * 25.) * .001; }
const float jMY = ${MY.toFixed(5)};

const float jClothY = ${CLOTH_Y.toFixed(5)};
float jMailZ(float r){ return ${MAIL_Z.toFixed(5)} + (3.5 - r) * ${HARNESS_ROW.toFixed(5)}; }
/* mails at rest hang in the plane of the lower shed, so the shuttle runs clear of every row */
float jMailY(float r){ return jClothY - ${((CLOTH_Y - MAIL_Y) / -MAIL_Z).toFixed(5)} * abs(jMailZ(r)) + 1.7 * max(0., min(uPitch * .33, .0016) - .0007); }
/* how much light a column gets in the cutaway: 0 = in front of the cut and hidden, 1 at the cut, dim far behind */
float jFade(float col){
  float d = col - uCutCol;
  float f = d < -.5 ? 0. : mix(1., .10, smoothstep(.3, 5., d));
  return mix(1., f, uCut);
}
`

/** Ribbon that always faces the camera and shades like a round thread. Width is filtered to the pixel grid, so it never shimmers. */
export const GLSL_RIBBON = /* glsl */ `
varying vec4 vRib;   /* side -1..1, half width px incl. filter, real radius px, alpha */
varying vec3 vRibS;  /* side vector in view space */
varying vec3 vRibT;
float jLeastPx = 0.; /* a highlighted thread is never drawn thinner than this */
vec3 jRibbon(vec3 p, vec3 tangent, float side, float radius){
  vec3 v = cameraPosition - p; float d = length(v);
  float px = max(uPx * d, 1e-7);
  float rp = max(radius / px, jLeastPx);
  #ifdef J_SOLID
    float hw = max(rp, .55);
  #else
    float hw = rp + 1.5;
  #endif
  vec3 s = cross(tangent, v); float sl = length(s);
  s = sl > 1e-9 ? s / sl : vec3(1.,0.,0.);
  vRib = vec4(side, hw, rp, 1.);
  vRibS = mat3(viewMatrix) * s;
  vRibT = mat3(viewMatrix) * normalize(tangent);
  return p + s * side * hw * px;
}
`
export const GLSL_RIBBON_FRAG = /* glsl */ `
varying vec4 vRib; varying vec3 vRibS; varying vec3 vRibT;
/* integral of the quadratic B-spline: neighbouring threads always add up evenly, whatever their spacing */
float jI(float x){ float a = min(abs(x), 1.5); float v = a < .5 ? .75 * a - a*a*a / 3. : .5 - (1.5-a)*(1.5-a)*(1.5-a) / 6.; return x < 0. ? .5 - v : .5 + v; }
#ifdef J_SOLID
float jCover(){ return 1.; }
#else
float jCover(){ float d = abs(vRib.x) * vRib.y; float k = mix(1., 1.6, smoothstep(.7, 2., vRib.z)); return clamp(jI((d + vRib.z) * k) - jI((d - vRib.z) * k), 0., 1.) * vRib.w; }
#endif
vec3 jRibN(vec3 viewDir){
  float x = clamp(vRib.x * vRib.y / max(vRib.z, .6), -1., 1.) * .92;
  vec3 s = normalize(vRibS); vec3 n = normalize(cross(normalize(vRibT), s)); if (dot(n, viewDir) < 0.) n = -n;
  return normalize(s * x + n * sqrt(1. - x*x));
}
`

export interface Patch {
  vPars?: string; fPars?: string
  /** sets jPos and jNor in world space (the mesh itself sits at the origin); runs first */
  vMain?: string
  /** may move worldPosition, the place where the sun's shadow is looked up */
  vShadow?: string
  /** after map_fragment: may change diffuseColor or discard */
  fColor?: string
  /** after normal_fragment_begin: may change `normal` (view space) */
  fNormal?: string
  fRough?: string
  /** may change totalEmissiveRadiance */
  fEmissive?: string
  /** right before the pixel is written: may change outgoingLight */
  fOut?: string
  uniforms?: Record<string, THREE.IUniform>
  key: string
}

/** Late sun comes only through the window panes; also used by the light shafts. */
export function sunMaskGLSL(w: { x: number; y0: number; y1: number; z0: number; z1: number; cols: number; rows: number }, sun: number[]): string {
  const f = (n: number) => n.toFixed(4)
  const s = new THREE.Vector3(...(sun as [number, number, number])).normalize()
  return /* glsl */ `
#ifndef J_SUNMASK
#define J_SUNMASK
float jSunMask(vec3 wp){
  float t = (wp.x - (${f(w.x)})) / ${f(s.x)};
  vec2 q = wp.yz - t * vec2(${f(s.y)}, ${f(s.z)});
  float blur = .005 + .008 * max(t, 0.);
  vec2 a = vec2(${f(w.y0)}, ${f(w.z0)}), b = vec2(${f(w.y1)}, ${f(w.z1)});
  vec2 e = smoothstep(a - blur, a + blur, q) * (1. - smoothstep(b - blur, b + blur, q));
  vec2 n = vec2(${f(w.rows)}, ${f(w.cols)});
  vec2 cell = (b - a) / n;
  vec2 m = abs(fract((q - a) / cell + .5) - .5) * cell;
  vec2 bar = smoothstep(vec2(.015) - blur, vec2(.015) + blur, m);
  return e.x * e.y * bar.x * bar.y;
}
#endif
`
}

export function patch<T extends THREE.Material>(mat: T, p: Patch): T {
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, U, p.uniforms ?? {})
    if (p.vMain !== undefined) {
      sh.vertexShader = sh.vertexShader
        .replace('void main() {', `${GLSL_STATE}\n${p.vPars ?? ''}\nvoid main() {\nvec3 jPos = position; vec3 jNor = vec3(0.,1.,0.);\n${p.vMain}\n`)
        .replace('#include <begin_vertex>', 'vec3 transformed = jPos;')
        .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = jNor;')
    }
    if (p.vShadow) sh.vertexShader = sh.vertexShader.replace('#include <worldpos_vertex>', `#include <worldpos_vertex>\n#ifdef USE_SHADOWMAP\n${p.vShadow}\n#endif`)
    let f = sh.fragmentShader
    f = f.replace('void main() {', `uniform float uTime, uDim, uCut, uCutZ, uCutCol, uPitch, uWidth, uGlow, uPx; uniform vec4 uCyc; uniform sampler2D uState;\n${p.fPars ?? ''}\nvoid main() {`)
    if (p.fColor) f = f.replace('#include <map_fragment>', `#include <map_fragment>\n${p.fColor}`)
    if (p.fNormal) f = f.replace('#include <normal_fragment_begin>', `#include <normal_fragment_begin>\n${p.fNormal}`)
    if (p.fRough) f = f.replace('#include <metalnessmap_fragment>', `#include <metalnessmap_fragment>\n${p.fRough}`)
    if (p.fEmissive) f = f.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>\n${p.fEmissive}`)
    if (p.fOut) f = f.replace('#include <opaque_fragment>', `${p.fOut}\n#include <opaque_fragment>`)
    sh.fragmentShader = f
  }
  mat.customProgramCacheKey = () => p.key
  return mat
}

/** Sun mask for every standard material in the scene, ours and the model's. Call once before any material compiles. */
export function installSunMask(glsl: string): void {
  const c = THREE.ShaderChunk as unknown as Record<string, string>
  if (c.lights_pars_begin.includes('J_SUNMASK')) return
  c.lights_pars_begin = `${glsl}\n${c.lights_pars_begin}`
  c.lights_fragment_begin = c.lights_fragment_begin.replace(
    'getDirectionalLightInfo( directionalLight, directLight );',
    `getDirectionalLightInfo( directionalLight, directLight );
     directLight.color *= jSunMask(cameraPosition + transpose(mat3(viewMatrix)) * (-vViewPosition));`)
}

/** Baked light: where a lightmap exists it replaces the diffuse part of the room image, and dark corners also lose their reflections. */
export function installLightmaps(rgbm: boolean): void {
  const c = THREE.ShaderChunk as unknown as Record<string, string>
  c.lights_fragment_maps = c.lights_fragment_maps
    .replace('vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;', rgbm
      ? 'vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapTexel.a * 8.; lightMapIrradiance *= lightMapIrradiance * lightMapIntensity;'
      : 'vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;')
    .replace('irradiance += getIBLIrradiance( geometryNormal );', '#ifndef USE_LIGHTMAP\nirradiance += getIBLIrradiance( geometryNormal );\n#endif')
    .replace('radiance += iblRadiance;', '#ifdef USE_LIGHTMAP\niblRadiance *= smoothstep(0., .35, dot(lightMapIrradiance, vec3(.33)));\n#endif\nradiance += iblRadiance;')
}

/** instanced ribbon strip: position = (t along the thread 0..1, side -1/+1, point index) */
export function ribbonGeometry(points: number, instances: number): THREE.InstancedBufferGeometry {
  const g = new THREE.InstancedBufferGeometry()
  const pos = new Float32Array(points * 2 * 3)
  const idx: number[] = []
  for (let i = 0; i < points; i++) {
    for (let s = 0; s < 2; s++) pos.set([i / (points - 1), s ? 1 : -1, i], (i * 2 + s) * 3)
    if (i) { const a = (i - 1) * 2; idx.push(a, a + 1, a + 2, a + 2, a + 1, a + 3) }
  }
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3))
  g.setIndex(idx)
  g.instanceCount = instances
  return g
}

/** tube along a polyline: position = centre line, normal = radial direction, aRad = radius */
export function tubeGeometry(path: THREE.Vector3[], sides: number, radius: number | ((i: number) => number)): THREE.BufferGeometry {
  const n = path.length
  const pos: number[] = [], nor: number[] = [], rad: number[] = [], idx: number[] = []
  const t = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3(), prev = new THREE.Vector3()
  for (let i = 0; i < n; i++) {
    t.subVectors(path[Math.min(n - 1, i + 1)], path[Math.max(0, i - 1)]).normalize()
    if (i === 0) { a.set(0, 0, 1); if (Math.abs(t.z) > 0.9) a.set(0, 1, 0) } else a.copy(prev)
    a.addScaledVector(t, -a.dot(t)).normalize(); prev.copy(a)
    b.crossVectors(t, a)
    const r = typeof radius === 'number' ? radius : radius(i)
    for (let s = 0; s < sides; s++) {
      const w = (s / sides) * Math.PI * 2, c = Math.cos(w), d = Math.sin(w)
      pos.push(path[i].x, path[i].y, path[i].z)
      nor.push(a.x * c + b.x * d, a.y * c + b.y * d, a.z * c + b.z * d)
      rad.push(r)
      if (i) { const p = (i - 1) * sides, q = i * sides, s1 = (s + 1) % sides; idx.push(p + s, p + s1, q + s, q + s, p + s1, q + s1) }
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3))
  g.setAttribute('aRad', new THREE.Float32BufferAttribute(rad, 1))
  g.setIndex(idx)
  return g
}

export function instanced(g: THREE.BufferGeometry, count: number): THREE.InstancedBufferGeometry {
  const o = new THREE.InstancedBufferGeometry()
  for (const k of Object.keys(g.attributes)) o.setAttribute(k, g.attributes[k])
  o.setIndex(g.index)
  o.instanceCount = count
  return o
}

/** Generated parts move in the vertex shader, so three cannot know where they are: give it a sphere to cull with. */
export function bound(m: THREE.Mesh, x: number, y: number, z: number, r: number): void {
  m.geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(x, y, z), r)
  m.frustumCulled = true
}

const silkCache = new Map<string, THREE.Color>()
/**
 * Silk as it has to be painted to look like its colour on paper: a little deeper, because highlights and the film tone wash it out;
 * blues lifted towards cyan, or warm light turns them purple. Same rule as silk() in film/loomlib/mats.py.
 */
export function silk(hex: string): THREE.Color {
  let s = silkCache.get(hex)
  if (!s) {
    const c = new THREE.Color(hex), m = Math.max(c.r, c.g, c.b, 1e-6), f = (q: number) => Math.pow(q / m, 1.3) * m * 0.92
    s = new THREE.Color(f(c.r), f(c.g), f(c.b))
    if (s.b > 1.5 * s.r) s.setRGB(s.r * 0.7, s.g * 1.55, s.b * 1.28)
    else if (s.r > s.g && s.g > 3 * s.b) s.g *= 1.13
    s.setRGB(Math.min(1, s.r), Math.min(1, s.g), Math.min(1, s.b))
    silkCache.set(hex, s)
  }
  return s
}
