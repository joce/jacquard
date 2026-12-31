/** The blades of the reed: drawn here, because they have to stand in the gaps of whatever warp is on the loom. They hang in the model's sley. */
import * as THREE from 'three'
import { BLADE, type ReedLayout } from './beat'
import { patch } from './common'
import { layout } from './dims'

export interface Reed { mesh: THREE.InstancedMesh; set(l: ReedLayout): void; dispose(): void }

export function buildReed(cut: THREE.Plane): Reed {
  // Seen at a slant from some way off the blades stand closer than the pixels. Then all take one light, and none is shaded by its
  // neighbour: their lit edges would make rings that crawl when the reed moves.
  const toSun = new THREE.Vector3(...layout.sun).normalize().multiplyScalar(-0.022) // from any point of a blade this leads out of the reed
  const material = patch(new THREE.MeshStandardMaterial({ color: '#6f757c', metalness: 0.9, roughness: 0.42, clippingPlanes: [cut] }), {
    key: 'reed', vPars: 'out float vFar; out vec3 vMean;', fPars: 'in float vFar; in vec3 vMean;',
    vMain: /* glsl */ `jPos = position; jNor = normal;
      { vec3 w = (modelMatrix * instanceMatrix * vec4(position, 1.)).xyz, v = cameraPosition - w; float d = length(v);
        /* by pixels from blade to blade, and only at a slant: from the front one looks through the gaps */
        vFar = (1. - smoothstep(4., 9., uReedLay.x * length(v.yz) / (d * d * uPx))) * smoothstep(.4, .9, abs(v.x) / length(v.xz));
        vMean = mat3(viewMatrix) * normalize(vec3(v.x, 0., v.z)); }`,
    vShadow: `worldPosition.xyz += vFar * vec3(${toSun.toArray().map((v) => v.toFixed(5)).join()});`,
    fNormal: 'normal = nonPerturbedNormal = normalize(mix(normal, normalize(vMean), vFar));',
    fOut: 'outgoingLight *= 1. - .8 * vFar;', // about what is lost in the gaps
  })
  const t = BLADE.halfThick, d = BLADE.halfDepth, C = [[-t, -d], [t, -d], [t, d], [-t, d]], pos: number[] = [], nor: number[] = [], idx: number[] = []
  for (const y of [BLADE.y0, BLADE.y1]) C.forEach(([x, z]) => { pos.push(x, y, z); nor.push(Math.sign(x) * Math.SQRT1_2, 0, Math.sign(z) * Math.SQRT1_2) })
  for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; idx.push(i, i + 4, j, j, i + 4, j + 4) }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setIndex(idx)
  const mesh = new THREE.InstancedMesh(g, material, 256), m = new THREE.Matrix4()
  mesh.name = 'gen_reed'; mesh.frustumCulled = false; mesh.castShadow = mesh.receiveShadow = true
  return {
    mesh,
    set(l) { mesh.count = Math.min(256, l.count); for (let i = 0; i < mesh.count; i++) mesh.setMatrixAt(i, m.makeTranslation(l.first + i * l.spacing, 0, 0)); mesh.instanceMatrix.needsUpdate = true },
    dispose() { mesh.dispose(); g.dispose() },
  }
}
