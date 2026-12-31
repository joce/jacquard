/** Cords, mails, weights and warp ends, those of the selvage too. One instance per warp end; the hook that drives it is looked up in a texture. */
import * as THREE from 'three'
import type { LoomRuntime } from '../core/contract'
import { edgeRow, edgeThreads, SPARE_COLUMN } from '../core/edge'
import { COMBER_Y, layout, LINGO_LEN, LINGO_Y, MAIL_Y } from './dims'
import { GLSL_YARN } from './threads'
import { shedWarp } from './yarn'
import { bound, GLSL_RIBBON, GLSL_RIBBON_FRAG, instanced, patch, ribbonGeometry, type Patch } from './common'

const MAX_ENDS = 4096
const f = (n: number) => n.toFixed(5)

const ENDS = /* glsl */ `
uniform sampler2D uEnds; uniform float uEndCount, uFlip;
out vec4 vK;
vec4 jEnd(){ int i = gl_InstanceID; if (uFlip > .5) i = int(uEndCount) - 1 - i; return texelFetch(uEnds, ivec2(i & 255, i >> 8), 0); }
`
const HEAD = /* glsl */ `
vec4 e = jEnd(); float hook = e.x; float col = floor(hook / 8.), row = hook - col * 8.; float x = e.y, rnd = e.z;
vec4 st = jState(hook); vec3 m = jHook(row, step(.5, st.r), step(.5, st.g)); float lift = m.x * .001;
vK = vec4(st.b, clamp(m.x / 90., 0., 1.), rnd, 0.);
`
const FRAG = GLSL_RIBBON_FRAG + /* glsl */ `
in vec4 vK;
const vec3 J_GOLD = vec3(1., .56, .13);
`
/** soft streak of light along silk: brightest where the half vector is square to the thread */
const SILK = (gain: string, pow: string) => /* glsl */ `
#if NUM_DIR_LIGHTS > 0
{ vec3 T = normalize(vRibT); vec3 H = normalize(directionalLights[0].direction + geometryViewDir); float th = dot(T, H);
  outgoingLight += reflectedLight.directDiffuse * ${gain} * pow(max(0., 1. - th*th), ${pow}); }
#endif
`

export interface Harness {
  group: THREE.Group
  warp: THREE.Mesh
  sync(loom: LoomRuntime): void
  /** `near`: between these x and in front of this z threads.ts draws the warp, so that it runs on into the cloth */
  frame(camera: THREE.PerspectiveCamera, near: THREE.Vector3 | null): void
  /** hook, x and a random number for every thread, those of the selvage first */
  readonly ends: THREE.IUniform
  setQuality(q: number): void
  /** meshes with every material this module may switch to, for compiling ahead */
  variants(): THREE.Object3D[]
  dispose(): void
  /** world x of an end */
  endX(i: number): number
}

export function buildHarness(row: THREE.IUniform): Harness {
  const group = new THREE.Group()
  const data = new Float32Array(MAX_ENDS * 4)
  const tex = new THREE.DataTexture(data, 256, MAX_ENDS / 256, THREE.RGBAFormat, THREE.FloatType)
  tex.needsUpdate = true
  const u = { uRow: row, uEnds: { value: tex }, uEndCount: { value: 0 }, uFlip: { value: 0 }, uCutOff: { value: new THREE.Vector3() }, uShedW: { value: new THREE.Vector2() } }
  const L = layout

  /**
   * Two ways to draw a sheet of threads. [0] far: soft filtered lines blended over each other, which stay even at any distance.
   * [1] near: plain solid ribbons smoothed by multisampling, nearest first, so that hidden threads cost nothing and depth is right.
   */
  const ribbonMat = (key: string, vMain: string, mat: THREE.MeshStandardMaterialParameters, { solid: own, ...fr }: Partial<Patch> & { solid?: Partial<Patch> }) =>
    [false, true].map((solid) => {
      const m = new THREE.MeshStandardMaterial({ transparent: !solid, depthWrite: solid, side: THREE.DoubleSide, ...mat })
      if (solid) (m.defines ??= {}).J_SOLID = 1
      return patch(m, {
        key: `${key}${solid ? 's' : 'b'}`, vPars: GLSL_RIBBON + ENDS, vMain: HEAD + vMain, fPars: FRAG, uniforms: u,
        fNormal: 'normal = jRibN(normalize(vViewPosition));', ...fr, fColor: solid ? fr.fColor!.replace(/if \(diffuseColor\.a[^;]*discard;/, '') : fr.fColor, ...(solid ? own : {}),
      })
    })

  // Warp: round the beam, over and under the lease rods, through the mail, to the fell.
  const REED_MARK = 0.45 // which point of the last stretch that is
  const warpV = (pts: string, n: number) => /* glsl */ `
    float TT[${n}] = float[${n}](${pts});
    float s = TT[int(position.z + .5)];
    float par = mod(floor(x / max(uPitch, 1e-5) + 1000.), 2.) * 2. - 1.;
    vec3 K[8];
    /* it leaves the wound beam at the top; the last bit of the way round lies in the winding */
    K[0] = vec3(x, ${f(L.warpBeam.y + L.warpBeam.r * 0.955)}, ${f(L.warpBeam.z - L.warpBeam.r * 0.25)});
    K[1] = vec3(x, ${f(L.warpBeam.y + L.warpBeam.r * 0.9925)}, ${f(L.warpBeam.z - L.warpBeam.r * 0.10)});
    K[2] = vec3(x, ${f(L.warpBeam.y + L.warpBeam.r)}, ${f(L.warpBeam.z)});
    float rw = min(uPitch * .33, .0016);
    K[3] = vec3(x, ${f(L.lease[1].y)} + par * (${f(L.leaseR)} + rw), ${f(L.lease[1].z)});
    K[4] = vec3(x, ${f(L.lease[0].y)} - par * (${f(L.leaseR)} + rw), ${f(L.lease[0].z)});
    K[5] = vec3(x, jMailY(row) + lift, jMailZ(row));
    K[6] = vec3(x, jClothY, 0.);
    K[7] = K[6];
    int k = min(int(floor(s)), 5); float fr = s - float(k);
    vec3 A = K[k], B = K[k + 1];
    if (k == 5) {
      /* one point of the thread lies exactly in the reed, where the threads of a gap are pressed together to make room for the blades */
      float at = clamp(1. + uReedLay.w / A.z, .02, .998), mid = ${f(REED_MARK)}, c = (floor((x - uReedLay.y) / uReedLay.x) + .5) * uReedLay.x + uReedLay.y;
      vec3 R = mix(A, B, at); R.x = c + (x - c) * uReedLay.z;
      if (fr <= mid) { B = R; fr = fr / mid; } else { A = R; fr = (fr - mid) / (1. - mid); }
    }
    vec3 P = mix(A, B, fr); vec3 T = B - A;
    /* from here on threads.ts has it: all further points come together there */
    if (k == 5 && P.z > uCutOff.z && x > uCutOff.x && x < uCutOff.y) { if (A.z > uCutOff.z) { B = A; A = K[5]; T = B - A; } float t = (uCutOff.z - A.z) / (B.z - A.z); P = mix(A, B, t); }
    if (k == 5) fr = (P.z - K[5].z) / -K[5].z;
    float env = (k == 5 || k == 4 || k == 2) ? sin(fr * 3.14159) : 0.;
    P.y += env * uTremble * (.0016 * sin(uTime * 88. + rnd * 40.) + .0010 * sin(uTime * 61. + x * 60.));
    if (k == 4) P.y -= env * .0025 * (1. - vK.y);
    jLeastPx = 1.1 * st.b;
    #ifdef J_SOLID
      /* flat yarn: how wide it looks depends on where one looks from */
      { vec3 t = normalize(T), s = normalize(cross(t, cameraPosition - P)); jPos = jRibbon(P, T, position.y, length(vec2(uShedW.x * s.x, uShedW.y * length(s.yz)))); vUp = mat3(viewMatrix) * normalize(vec3(0., 1., 0.) - t * t.y); }
    #else
      jPos = jRibbon(P, T, position.y, min(uPitch * .33, .0016)); vUp = vec3(0.);
    #endif
    vWZ = P.z;
  `
  const warpF: Partial<Patch> & { solid: Partial<Patch> } = {
    vPars: GLSL_RIBBON + ENDS + 'out float vWZ; out vec3 vUp; uniform vec2 uShedW; uniform vec3 uCutOff;', fPars: FRAG + GLSL_YARN + 'in float vWZ; in vec3 vUp; uniform vec3 uWarpColor; uniform vec2 uShedW; uniform vec4 uRow; vec3 yCol;',
    solid: {
      fNormal: /* glsl */ `yCol = diffuseColor.rgb; float yw = uPitch / max(1e-7, uPx * length(vViewPosition));
        if (yw < 10.5) normal = jRibN(normalize(vViewPosition)); /* too small for any of this to show */ else { vec3 T = normalize(vRibT), S = normalize(vUp), B = cross(T, S), v = normalize(vViewPosition); float x = clamp(vRib.x * vRib.y / max(vRib.z, .6), -1., 1.);
          float q = atan(dot(v, B) / uShedW.x, dot(v, S) / uShedW.y) + asin(x) * sign(dot(cross(T, v), normalize(vRibS))); normal = normalize(S * cos(q) / uShedW.y + B * sin(q) / uShedW.x);
          /* the ribbon stands in the middle of the thread, but one sees the front of it */
          float ct = dot(v, T); vec3 si = normalize(vRibS); float front = sqrt(max(0., 1. - x * x)) * uShedW.x * uShedW.y / length(vec2(uShedW.x * dot(si, B), uShedW.y * dot(si, S))) * ct / sqrt(max(.01, 1. - ct * ct));
          jYarn(normal, T, S, uShedW.x, uShedW.y, (vWZ + front) / uPitch - uRow.x, yw, diffuseColor.rgb); }`,
      fOut: 'outgoingLight -= totalSpecular * .8; outgoingLight += jSheen(normalize(vRibT), geometryViewDir, normal, yCol, reflectedLight.directDiffuse / max(diffuseColor.rgb, vec3(.02)), 0., 1.) * mix(1., .35, uDim);',
    },
    fColor: /* glsl */ `
      diffuseColor.rgb = uWarpColor * (.86 + .28 * vK.z) * mix(1., .16, uDim * (1. - vK.x));
      diffuseColor.a = jCover(); if (diffuseColor.a < .004) discard;`,
    fEmissive: /* glsl */ `
      { float shed = smoothstep(-.75, -.36, vWZ);
        totalEmissiveRadiance += uWarpColor * vK.y * shed * .16 * uGlow * (1. - .8 * uDim);
        totalEmissiveRadiance += J_GOLD * vK.x * (.9 + 2.2 * vK.y); }`,
    fOut: SILK('1.1', '60.'),
  }
  const P17 = '0.,1.,2.,2.33,2.66,3.,4.,4.35,4.7,4.92,5.,5.08,5.25,5.45,5.65,5.85,6.', P11 = '0.,1.,2.,3.,4.,4.5,5.,5.2,5.45,5.7,6.'
  const silk = { roughness: 0.42, metalness: 0 }
  const warpMat = [ribbonMat('warp11', warpV(P11, 11), silk, warpF), ribbonMat('warp17', warpV(P17, 17), silk, warpF)]
  const warp = new THREE.Mesh<THREE.InstancedBufferGeometry, THREE.Material>(ribbonGeometry(17, 0), warpMat[1][0])
  warp.name = 'gen_warp'

  // Cord: from the lower bend of the hook, through the rest board, fanning out to its hole in the comber board, down to the mail.
  const cordV = (n: number) => /* glsl */ `
    float i = position.z; vec3 P, T;
    vec3 top = vec3(jRowX(row) - .005, jMY - .001 + lift, jColZ(col) + .0022);
    vec3 neck = vec3(jRowX(row) - .004, jMY - .115 + lift, jColZ(col) + .0022);
    vec3 hole = vec3(x, ${f(COMBER_Y)}, jMailZ(row));
    vec3 mail = vec3(x, jMailY(row) + .0135 + lift, jMailZ(row));
    float a = clamp((i - 1.) / ${f(n - 4)}, 0., 1.);
    if (i < .5) { P = top; T = neck - top; }
    else if (i > ${f(n - 2.5)} && i < ${f(n - 1.5)}) { P = hole; T = mail - hole; P.y -= .003; }
    else if (i > ${f(n - 1.5)}) { P = mail; T = mail - hole; }
    else { P = mix(neck, hole, a); T = hole - neck;
      float env = sin(a * 3.14159);
      P.x += env * uSway * .0035 * sin(uTime * 2.1 + col * .13 + rnd * .9);
      P.z += env * uSway * .0030 * sin(uTime * 1.7 + x * 7. + rnd * .7);
      P.x += env * uTremble * .0012 * sin(uTime * 70. + rnd * 30.); }
    float r = (i < 1.5 && a < .01) ? .0008 : min(.0005, uPitch * .45);
    jPos = jRibbon(P, T, position.y, r);
    { float d = col - uCutCol; vRib.w = mix(1., d < -.5 ? 0. : 1., uCut); if (vRib.w <= 0.) jPos = vec3(0., -50., 0.); vK.w = mix(1., mix(1., .10, smoothstep(.3, 5., d)), uCut); }
  `
  const cordF: Partial<Patch> = {
    fColor: /* glsl */ `
      diffuseColor.rgb *= (.72 + .5 * vK.z) * mix(1., .14, uDim * (1. - vK.x));
      diffuseColor.a = jCover(); if (diffuseColor.a < .004) discard;`,
    fOut: 'outgoingLight *= vK.w;',
    fEmissive: 'totalEmissiveRadiance += J_GOLD * (vK.y * .055 * uGlow * (1. - uDim) + vK.x * (.3 + 1.2 * vK.y));',
  }
  const linen = { color: '#cbb995', roughness: 0.85 }
  const cordMat = [ribbonMat('cord8', cordV(8), linen, cordF), ribbonMat('cord12', cordV(12), linen, cordF)]
  const cords = new THREE.Mesh<THREE.InstancedBufferGeometry, THREE.Material>(ribbonGeometry(12, 0), cordMat[1][0])
  cords.name = 'gen_cords'

  // Weights: thin lead rods under the mails.
  const lingoMat = ribbonMat('lingo', /* glsl */ `
    float i = position.z;
    float y = i < .5 ? jMailY(row) - .0135 : jMailY(row) - ${f(MAIL_Y - LINGO_Y)} + (i < 1.5 ? .004 : i < 2.5 ? 0. : -${f(LINGO_LEN)});
    vec3 P = vec3(x, y + lift, jMailZ(row));
    float low = clamp((jMailY(row) - y) / .5, 0., 1.);
    P.x += low * low * uSway * .0012 * sin(uTime * 5.3 + rnd * 6.28);
    P.z += low * low * uSway * .0016 * sin(uTime * 4.7 + rnd * 11.);
    jPos = jRibbon(P, vec3(0., -1., 0.), position.y, i < 1.5 ? .0004 : min(.0015, uPitch * 8. * .36));
    vK.w = i < 1.5 ? 0. : 1.;
  `, { color: '#4a4d52', roughness: 0.42, metalness: 0.85 }, {
    fColor: /* glsl */ `
      diffuseColor.rgb = mix(vec3(.6, .5, .34), diffuseColor.rgb, step(.5, vK.w)) * (.7 + .6 * vK.z) * mix(1., .25, uDim * (1. - vK.x));
      diffuseColor.a = jCover(); if (diffuseColor.a < .004) discard;`,
    fEmissive: 'totalEmissiveRadiance += J_GOLD * vK.x * (.05 + .3 * vK.y);',
  })
  const lingoes = new THREE.Mesh<THREE.InstancedBufferGeometry, THREE.Material>(ribbonGeometry(4, 0), lingoMat[0])
  lingoes.name = 'gen_lingoes'

  // Mails: small glass ovals.
  const mails = new THREE.Mesh(instanced(new THREE.TorusGeometry(0.78, 0.24, 6, 14), 0), patch(
    new THREE.MeshStandardMaterial({ color: '#dfe9e4', roughness: 0.08, metalness: 0.1, transparent: true }), {
      key: 'mail', uniforms: u, vPars: ENDS + 'out float vAl;',
      vMain: HEAD + /* glsl */ `
        float sx = min(max(.0019, (min(uPitch * .33, .0016) + .0003) / .54), uPitch * 8. * .40); /* the eye is wide enough for its thread */ vec3 sc = vec3(sx, .0135, .0010);
        vec3 c = vec3(x, jMailY(row) + lift, jMailZ(row));
        float g = max(1., .8 * uPx * distance(cameraPosition, c) / sx);
        vAl = 1. / g;
        jPos = c + position * sc * vec3(g, 1., g); jNor = normalize(position / sc * .001);`,
      fPars: 'in vec4 vK; in float vAl; const vec3 J_GOLD = vec3(1., .56, .13);',
      fColor: 'diffuseColor.a *= vAl; diffuseColor.rgb *= mix(1., .25, uDim * (1. - vK.x));',
      fEmissive: 'totalEmissiveRadiance += J_GOLD * (vK.x * (.3 + vK.y) + .05 * vK.y * uGlow * (1. - uDim));',
    }))
  mails.name = 'gen_mails'

  const all = [lingoes, mails, cords, warp]
  all.forEach((m, i) => { m.frustumCulled = false; m.receiveShadow = true; m.renderOrder = 10 + i; group.add(m) })
  const bounds = () => { bound(lingoes, 0, 0.7, -0.35, 0.50); bound(mails, 0, 1, -0.35, 0.42); bound(cords, 0, 1.8, -0.35, 1); bound(warp, 0, 1, -0.9, 1.05) }
  bounds()

  // Fine threads are blended and leave no depth, so the blur of the distance would take them for the floor below. This sheet, seen by nobody, tells it where the lower threads are.
  const place = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), patch(new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide }), {
    key: 'place', vMain: 'float zb = -.35 * (.5 - position.y) - .0005; jPos = vec3(position.x * uWidth, jMailY(3.5) - (jMailY(3.5) - jClothY) * (1. + zb / .35) - .0015, zb);' }))
  place.material.transparent = true; place.renderOrder = 20; place.frustumCulled = false; place.name = 'gen_place'; group.add(place)

  /** all threads, and how many of them stand in the selvage at each side */
  let key = '', n = 0, edge = 2, pitch = 0.0006, hi = 1

  return {
    group, warp, ends: u.uEnds,
    dispose: () => tex.dispose(),
    variants: () => [...warpMat.flat(), ...cordMat.flat(), ...lingoMat].map((m) => new THREE.Mesh(warp.geometry, m)),
    endX: (i) => (i + edge - (n - 1) / 2) * pitch,
    sync(loom) {
      const d = loom.deck
      const k = `${loom.ends}|${d.columns}|${d.tie}|${d.repeats}|${loom.threadPitch}`
      if (k === key) return
      key = k; edge = edgeThreads(loom.threadPitch); n = Math.min(MAX_ENDS, loom.ends + 2 * edge); pitch = loom.threadPitch * 0.001
      const last = loom.hookOfEnd(loom.ends - 1)
      for (let i = 0; i < n; i++) {
        const e = i - edge
        data[i * 4] = e >= 0 && e < loom.ends ? loom.hookOfEnd(e) : SPARE_COLUMN * 8 + edgeRow(e, loom.ends, last)
        data[i * 4 + 1] = (i - (n - 1) / 2) * pitch
        const h = Math.sin(i * 127.1 + 3.7) * 43758.5453
        data[i * 4 + 2] = h - Math.floor(h)
      }
      tex.needsUpdate = true
      u.uEndCount.value = n
      for (const m of all) (m.geometry as THREE.InstancedBufferGeometry).instanceCount = n
    },
    frame(cam, near) {

      const px = (2 * Math.tan((cam.fov * Math.PI) / 360)) / 900
      const dz = Math.max(0, cam.position.z - 0.02, -0.4 - cam.position.z)
      const out = Math.abs(cam.position.x) - (n * pitch) / 2
      const wide = pitch / (px * Math.max(0.05, Math.hypot(Math.max(0, out), cam.position.y - MAIL_Y, dz)))
      const [sw, sh] = shedWarp(pitch); u.uShedW.value.set(sw, sh); if (near) u.uCutOff.value.copy(near); else u.uCutOff.value.set(0, 0, 9)
      const k = near || (wide > 3.2 || (out > 0.1 && wide > 1.1)) ? 1 : 0
      // blended: far threads first; solid: near threads first
      u.uFlip.value = cam.position.x < 0 !== (k === 1) ? 1 : 0
      warp.material = warpMat[hi][k]; cords.material = cordMat[hi][k]; lingoes.material = lingoMat[k]; place.visible = k === 0
    },
    setQuality(q) {
      hi = q > 0 ? 1 : 0
      warp.geometry.dispose(); cords.geometry.dispose()
      warp.geometry = ribbonGeometry(hi ? 17 : 11, n); cords.geometry = ribbonGeometry(hi ? 12 : 8, n)
      bounds()
    },
  }
}
