/** The weft in progress: from the selvage it was last beaten in, across the shed to the shuttle, then drawn straight and beaten. */
import * as THREE from 'three'
import { CLOTH_Y } from './dims'
import { GLSL_RIBBON, GLSL_RIBBON_FRAG, patch, ribbonGeometry, silk } from './common'

export interface Weft { mesh: THREE.Mesh; frame(p: number, dir: number, halfWidth: number, shuttleX: number, shuttleZ: number, reed: number, color: string, pitch: number): void }

export function buildWeft(): Weft {
  const u = { uW0: { value: new THREE.Vector4() }, uW1: { value: new THREE.Vector4() }, uWCol: { value: new THREE.Color() } }
  const mat = patch(new THREE.MeshStandardMaterial({ transparent: true, side: THREE.DoubleSide, roughness: 0.4 }), {
    key: 'weft', uniforms: u, vPars: GLSL_RIBBON + 'uniform vec4 uW0, uW1; out float vShow;',
    /* uW0: start x, end x, end z, slack; uW1: radius, straight 0..1, y drop at the shed, visible */
    vMain: /* glsl */ `
      vec3 P[2];
      for (int k = 0; k < 2; k++) {
        float t = clamp(position.x + float(k) * .01, 0., 1.);
        float x = mix(uW0.x, uW0.y, t);
        /* from the edge of the cloth to the shuttle; loose at first, then drawn straight; the reed pushes the far part home */
        float z = max(uW0.z * mix(1. - pow(1. - t, 1.7), t, uW1.y), -uReed * .001 - .0002);
        float y = ${CLOTH_Y.toFixed(3)} - uW1.z * smoothstep(0., .20, -z) + .0004;
        z += uW0.w * sin(t * 6.3) * sin(t * 3.14159) * .6; y += abs(uW0.w) * .3 * sin(t * 12.6) * (1. - t);
        P[k] = vec3(x, y, z);
      }
      if (uW1.w < .5) { P[0] = vec3(0., -9., 0.); P[1] = P[0] + vec3(1.,0.,0.); }
      jPos = jRibbon(P[0], P[1] - P[0] + vec3(1e-6, 0., 0.), position.y, uW1.x); vShow = 1.;`,
    fPars: GLSL_RIBBON_FRAG + 'uniform vec3 uWCol;',
    fColor: 'diffuseColor.rgb = uWCol * mix(1., .85, uDim); diffuseColor.a = jCover(); if (diffuseColor.a < .004) discard;',
    fNormal: 'normal = jRibN(normalize(vViewPosition));',
    fEmissive: 'totalEmissiveRadiance += uWCol * .22 * uGlow;',
  })
  const mesh = new THREE.Mesh(ribbonGeometry(40, 1), mat)
  mesh.frustumCulled = false; mesh.renderOrder = 12; mesh.name = 'gen_weft'
  return {
    mesh,
    frame(p, dir, hw, sx, sz, reed, color, pitch) {
      u.uWCol.value.copy(silk(color))
      // The thread always runs from the edge where it was last beaten in to the shuttle. Once beaten, the new line belongs to the cloth.
      const beaten = p >= 0.75
      const start = beaten ? dir * hw : -dir * hw
      const inBox = beaten || p < 0.38
      const end = sx - Math.sign(sx - start) * 0.09
      const drawn = beaten ? 0 : THREE.MathUtils.smoothstep(p, 0.54, 0.62)
      const z = p > 0.55 && !beaten ? -0.2065 : Math.min(sz, 0)
      const slack = inBox ? 0 : 0.006 * THREE.MathUtils.smoothstep(p, 0.38, 0.45) * (1 - drawn)
      u.uW0.value.set(start, end, z, slack)
      u.uW1.value.set(Math.max(0.0003, Math.min(0.0016, pitch * 0.4)), drawn, inBox ? 0.008 : 0.022 * (1 - THREE.MathUtils.smoothstep(p, 0.6, 0.75)), 1)
    },
  }
}
