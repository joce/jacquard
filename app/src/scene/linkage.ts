/** Rope from the pulley to the treadle, and the strap from the drum to the griffe. */
import * as THREE from 'three'
import { MACH, MM } from './dims'
import { GLSL_RIBBON, GLSL_RIBBON_FRAG, patch, ribbonGeometry } from './common'

export interface Linkage { group: THREE.Group; frame(h: number, shaft: number, treadle: THREE.Object3D | undefined, time: number, cloth: number): void }

export function buildLinkage(): Linkage {
  const group = new THREE.Group()
  const mk = (color: string, r: number, twist: number) => {
    const u = { uA: { value: new THREE.Vector3() }, uB: { value: new THREE.Vector3() }, uRun: { value: 0 }, uC: { value: new THREE.Vector3() } }
    const mat = patch(new THREE.MeshStandardMaterial({ color, roughness: 0.85, transparent: true, side: THREE.DoubleSide }), {
      key: `rope${r}`, uniforms: u, vPars: GLSL_RIBBON + 'uniform vec3 uA, uB; uniform float uRun; out float vY;',
      vMain: `vec3 P = mix(uA, uB, position.x); P.x += sin(position.x * 3.14159) * .0025 * sin(uTime * 2.3) * uSway; jPos = jRibbon(P, uB - uA, position.y, ${r.toFixed(4)}); vY = P.y - uRun;`,
      fPars: GLSL_RIBBON_FRAG + 'in float vY;',
      fColor: `diffuseColor.a = jCover(); if (diffuseColor.a < .01) discard; { float t = fract(vY * ${twist.toFixed(1)} + vRib.x * .5); float k = smoothstep(.0, .25, t) * smoothstep(1., .75, t); diffuseColor.rgb *= mix(.55, 1.05, k) * mix(1., .3, uDim); }`,
      fNormal: 'normal = jRibN(normalize(vViewPosition));',
    })
    const m = new THREE.Mesh(ribbonGeometry(12, 1), mat); m.frustumCulled = false; m.renderOrder = 6; m.receiveShadow = true; group.add(m)
    return u
  }
  const rope = mk('#b89c6c', 0.0065, 55), strap = mk('#5c3a22', 0.004, 0.01)
  const drum = MACH.topShaft.drumRadius * MM, pulley = MACH.topShaft.pulleyRadius * MM
  const foot = new THREE.Vector3()
  return {
    group,
    frame(h, _shaft, treadle) {
      const ax = 0.43, ay = 3.395, az = -0.29
      rope.uA.value.set(ax, ay, az + pulley)
      if (treadle) { foot.set(ax - 0.12, 0.05, 1.82); treadle.localToWorld(foot) } else foot.set(ax, 0.1, 0.22)
      rope.uB.value.copy(foot); rope.uRun.value = (-h * pulley) / drum
      strap.uA.value.set(0, ay, az - drum); strap.uB.value.set(0, 3.085 + h, -0.35); strap.uRun.value = h
    },
  }
}
