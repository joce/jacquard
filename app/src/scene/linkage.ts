/** Rope from the pulley to the treadle, and the strap from the drum to the griffe. */
import * as THREE from 'three'
import { MACH, MM } from './dims'
import { GLSL_RIBBON, GLSL_RIBBON_FRAG, patch, ribbonGeometry } from './common'

export interface Linkage { group: THREE.Group; frame(h: number, treadle: THREE.Object3D | undefined): void }

export function buildLinkage(): Linkage {
  const group = new THREE.Group()
  /** `turn` = +1: lies over the wheel from behind and leaves it towards the weaver; -1: the other way round */
  const mk = (color: string, r: number, twist: number, wheel: number, turn: number) => {
    const u = { uA: { value: new THREE.Vector3() }, uB: { value: new THREE.Vector3() }, uRun: { value: 0 } }
    const mat = patch(new THREE.MeshStandardMaterial({ color, roughness: 0.85, transparent: true, side: THREE.DoubleSide }), {
      key: `rope${r}`, uniforms: u, vPars: GLSL_RIBBON + 'uniform vec3 uA, uB; uniform float uRun; out float vY;',
      /* uA = middle of the wheel, uB = lower end. The first 16 points lie on the wheel, the last ones run straight down */
      vMain: `float R = ${wheel.toFixed(4)}, sg = ${turn.toFixed(1)}; vec3 d = uB - uA; vec3 P, T;
        /* where the straight part touches the wheel */
        float D = length(d.yz), be = atan(d.y, d.z * sg), en = be + acos(clamp(R / D, -1., 1.)), L = R * (3.6 - en);
        if (position.z < 15.5) { float a = mix(3.6, en, position.z / 15.); P = uA + vec3(0., R * sin(a), sg * R * cos(a)); T = vec3(0., -cos(a), sg * sin(a)); vY = R * (en - a); }
        else { float t = (position.z - 15.) / 14.; vec3 Q = uA + vec3(0., R * sin(en), sg * R * cos(en)); P = mix(Q, uB, t); T = uB - Q; vY = -t * length(T); P.x += sin(t * 3.14159) * .0025 * sin(uTime * 2.3) * uSway; }
        jPos = jRibbon(P, T, position.y, ${r.toFixed(4)}); vY -= uRun;`,
      fPars: GLSL_RIBBON_FRAG + 'in float vY;',
      fColor: `diffuseColor.a = jCover(); if (diffuseColor.a < .01) discard; { float t = fract(vY * ${twist.toFixed(1)} + vRib.x * .5); float k = smoothstep(.0, .25, t) * smoothstep(1., .75, t); diffuseColor.rgb *= mix(.55, 1.05, k) * mix(1., .3, uDim); }`,
      fNormal: 'normal = jRibN(normalize(vViewPosition));',
    })
    const m = new THREE.Mesh(ribbonGeometry(30, 1), mat); m.frustumCulled = false; m.renderOrder = 6; m.receiveShadow = true; group.add(m)
    return u
  }
  const drum = MACH.topShaft.drumRadius * MM, pulley = MACH.topShaft.pulleyRadius * MM
  const rope = mk('#b89c6c', 0.0065, 55, pulley, 1), strap = mk('#5c3a22', 0.004, 0.01, drum + 0.0035, -1)
  const foot = new THREE.Vector3()
  return {
    group,
    frame(h, treadle) {
      const ax = 0.43, ay = 3.395, az = -0.29
      rope.uA.value.set(ax, ay, az)
      if (treadle) { foot.set(0.31, 0.032, 1.865); treadle.localToWorld(foot) } else foot.set(ax, 0.1, 0.22)
      rope.uB.value.copy(foot); rope.uRun.value = (-h * pulley) / drum
      strap.uA.value.set(0, ay, az); strap.uB.value.set(0, 3.0915 + h, -0.35); strap.uRun.value = h
    },
  }
}
