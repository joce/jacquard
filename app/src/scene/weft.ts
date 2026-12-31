/** The weft in progress: one thread with the last line: round the outermost warp thread in a bow, across the shed to the shuttle, then drawn straight and beaten. The way it takes is worked out in beat.ts. */
import * as THREE from 'three'
import { TURN, WEFT_POINTS, weftPath, weftRadius, type V3 } from './beat'
import { GLSL_HOLE, type Cloth } from './cloth'
import { GLSL_RIBBON, GLSL_RIBBON_FRAG, patch, ribbonGeometry, silk } from './common'

export interface Weft { mesh: THREE.Mesh; frame(p: number, dir: number, halfWidth: number, color: string, pitch: number, dry: boolean): void }

export function buildWeft(cloth: Cloth['uniforms']): Weft {
  const path: V3[] = [], full: number[] = []
  const u = { ...cloth, uWay: { value: Array.from({ length: WEFT_POINTS }, () => new THREE.Vector4()) }, uWCol: { value: new THREE.Color() } }
  const mat = patch(new THREE.MeshStandardMaterial({ alphaToCoverage: true, side: THREE.DoubleSide, roughness: 0.8 }) /* soft edges by coverage: a blended rim would hide the threads behind it */, {
    key: 'weft', uniforms: u, vPars: GLSL_RIBBON + `out vec2 vAt; uniform vec4 uWay[${WEFT_POINTS}]; /* and the radius there */`,
    vMain: /* glsl */ `
      int i = int(position.z + .5); vec3 P = uWay[i].xyz;
      vec3 T = normalize(uWay[min(i + 1, ${WEFT_POINTS - 1})].xyz - P + 1e-7) + normalize(P - uWay[max(i - 1, 0)].xyz + 1e-7);
      jLeastPx = 1.1; jPos = jRibbon(P, T, position.y, uWay[i].w); vAt = jPos.xz;`,
    fPars: GLSL_RIBBON_FRAG + GLSL_HOLE + 'uniform vec4 uRow; uniform vec3 uWCol; in vec2 vAt;',
    // at the edge of the cloth the lifted threads have closed over it already: there it runs under them, as it will in the cloth
    fColor: 'if (vAt.y > 0. && abs(vAt.x) < uWidth * .5 && uRow.z < .5) { float q = vAt.x / uPitch + uClothN.x * .5, i = floor(q); if (abs(q - i - .5) < .36 && jHole(i, uRow.y) > .5) discard; }\n' +
      'diffuseColor.rgb = uWCol * mix(1., .85, uDim); diffuseColor.a = jCover(); if (diffuseColor.a < .004) discard;',
    fNormal: 'normal = jRibN(normalize(vViewPosition));',
    fEmissive: 'totalEmissiveRadiance += uWCol * .22 * uGlow;',
    fOut: 'outgoingLight -= totalSpecular * .8;', // silk shines in its own colour: a white gloss under the warm sun would turn the blue to purple
  })
  const mesh = new THREE.Mesh(ribbonGeometry(WEFT_POINTS, 1), mat)
  mesh.frustumCulled = false; mesh.name = 'gen_weft'
  return {
    mesh,
    frame(p, dir, hw, color, pitch, dry) {
      u.uWCol.value.copy(silk(color)); const r = weftRadius(pitch), wide = TURN.r * pitch
      weftPath(p, dir, hw, pitch, dry, path, full).forEach((q, i) => u.uWay.value[i].set(q[0], q[1], q[2], r + (wide - r) * full[i]))
    },
  }
}
