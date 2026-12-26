/** Light and air: late sun through the window, a warm lamp, the sky of the room, floating lint, dust from the beat. */
import * as THREE from 'three'
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js'
import { layout } from './dims'
import { sunMaskGLSL, U } from './common'

export interface Room {
  group: THREE.Group
  sun: THREE.DirectionalLight
  lamp: THREE.PointLight
  sunDir: THREE.Vector3
  /** fit the sun's shadow map to what the camera looks at */
  fitShadow(centre: THREE.Vector3, extent: number): void
  frame(time: number, dpr: number, pxAt1: number): void
  beat(time: number): void
  /** (re)build the light of the room image */
  relight(): void
  dispose(): void
  setQuality(q: number): void
}

/** A tiny stand-in room, only used to light things when the baked image is missing. */
function envScene(): THREE.Scene {
  const s = new THREE.Scene()
  const box = (w: number, h: number, d: number, x: number, y: number, z: number, c: string, k: number) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); s.add(m)
  }
  box(5.6, 4.2, 7, 0.2, 0.3, 0, '#8d7a62', 0.20) // walls
  box(5.6, 0.05, 7, 0.2, -1.75, 0, '#5b3b22', 0.25); box(5.6, 0.05, 7, 0.2, 2.35, 0, '#6d5b46', 0.12)
  box(0.05, 2.8, 1.5, -2.55, 0.5, 0.3, '#e6e6ea', 5.0)
  box(1.6, 0.03, 2.0, 0.9, -1.70, -0.8, '#ffb877', 1.7) // sun patch
  box(0.12, 0.16, 0.12, 0.55, 0.35, 0.1, '#ffb066', 26)
  return s
}

export async function buildRoom(renderer: THREE.WebGLRenderer, scene: THREE.Scene): Promise<Room> {
  const group = new THREE.Group()
  const sunDir = new THREE.Vector3(...layout.sun).normalize()
  let hdr: THREE.DataTexture | null = null, env: THREE.WebGLRenderTarget | null = null
  try {
    const url = `${import.meta.env.BASE_URL}models/room.hdr`
    const head = await fetch(url, { method: 'HEAD' })
    if (!head.ok || (head.headers.get('content-type') ?? '').includes('html')) throw new Error('none')
    const t = await new HDRLoader().loadAsync(url)
    // the picture's middle looks to -z; three expects -z a quarter turn further left
    const { width: W, height: H, data } = t.image as unknown as { width: number; height: number; data: Uint16Array }, n = data.length / W / H, row = new Uint16Array(W * n), q = (W >> 2) * n
    for (let y = 0; y < H; y++) { const r = data.subarray(y * W * n, (y + 1) * W * n); row.set(r.subarray(q)); row.set(r.subarray(0, q), W * n - q); r.set(row) }
    t.mapping = THREE.EquirectangularReflectionMapping
    hdr = t
  } catch { /* the small stand-in room will do */ }
  const relight = (): void => {
    env?.dispose()
    const pm = new THREE.PMREMGenerator(renderer)
    env = hdr ? pm.fromEquirectangular(hdr) : pm.fromScene(envScene(), 0.02)
    scene.environment = env.texture
    hdr?.dispose(); pm.dispose()
  }
  relight()

  const sun = new THREE.DirectionalLight('#ffdcb0', 17)
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.0012; sun.shadow.radius = 2.2
  const lamp = new THREE.PointLight('#ffc48a', 1.5, 7, 2)
  lamp.position.set(...layout.lamp)
  // Sky light from the big window's side, gathered on the loom so that the eye goes there first.
  const key = new THREE.SpotLight('#fff0dc', 15, 9, 0.44, 1, 2)
  key.position.set(-1.5, 3.3, 2.6); key.target.position.set(-0.1, 1.75, -0.3)
  group.add(sun, sun.target, lamp, key, key.target)

  // What the window shows: a hazy evening over the roofs, bright enough to bloom.
  const sky = new THREE.Mesh(new THREE.PlaneGeometry(26, 14), new THREE.ShaderMaterial({
    uniforms: { uSun: { value: sunDir.clone().negate() } }, depthWrite: true,
    vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: /* glsl */ `varying vec3 vW; uniform vec3 uSun;
      float h(float n){ return fract(sin(n * 91.7) * 4375.5); }
      float roofs(float x, float s, float a){ float i = floor(x * s), f = fract(x * s); float b = .35 + .65 * h(i + a); float g = abs(f - .5) * .5 * h(i * 3.1 + a); float c = step(.80, h(i * 7.7 + a)) * step(abs(f - .3), .05) * .28; return b - g + c; }
      void main(){ vec3 d = normalize(vW - cameraPosition); float y = d.y; float s = max(0., dot(d, uSun));
        vec3 c = mix(vec3(1.30, .92, .62), vec3(.55, .70, .98), smoothstep(-.02, .42, y)) * 2.1;
        c += vec3(1.6, .95, .45) * pow(s, 24.) * 1.6 + vec3(2.2, 1.5, .8) * pow(s, 240.) * 3.;
        float z = vW.z; float r2 = -1.1 + 1.0 * roofs(z, .42, 9.), r1 = -1.9 + 1.2 * roofs(z, .27, 2.);
        float fw = .02; c = mix(c, vec3(.92, .72, .58) * 1.25, 1. - smoothstep(r2 - fw, r2 + fw, vW.y)); c = mix(c, vec3(.46, .36, .34) * 1.1, 1. - smoothstep(r1 - fw, r1 + fw, vW.y));
        gl_FragColor = vec4(c, 1.); }`,
  }))
  sky.rotation.y = Math.PI / 2; sky.position.set(-9, 3.2, 0); sky.name = 'gen_sky'; sky.frustumCulled = false
  group.add(sky)

  // Lint: soft specks that light up only where the sun passes.
  const N = 900
  const pos = new Float32Array(N * 3), rnd = new Float32Array(N * 3)
  for (let i = 0; i < N; i++) { pos.set([-2.4 + Math.random() * 4.6, 0.2 + Math.random() * 3.6, -2.2 + Math.random() * 4.4], i * 3); rnd.set([Math.random(), Math.random(), Math.random()], i * 3) }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('aR', new THREE.BufferAttribute(rnd, 3))
  const mask = sunMaskGLSL(layout.window, layout.sun)
  const uL = { uTime: U.uTime, uScale: { value: 1000 }, uGain: { value: 1 } }
  const lint = new THREE.Points(g, new THREE.ShaderMaterial({
    uniforms: uL, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `attribute vec3 aR; uniform float uTime, uScale; varying float vA; ${mask}
      void main(){ vec3 p = position; float t = uTime * (.25 + .5 * aR.x);
        p += vec3(sin(t * .31 + aR.y * 40.) * .16, sin(t * .23 + aR.z * 50.) * .10 - 0., cos(t * .27 + aR.x * 60.) * .16);
        p.y = mod(p.y - uTime * .004 * (.4 + aR.z), 3.7) + .1;
        vec4 mv = viewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * mv;
        float r = mix(.00045, .0013, aR.y * aR.y); float px = r * uScale / max(.05, -mv.z);
        gl_PointSize = max(2.2, px * 2.4); vA = min(1., px * px / 1.0) * jSunMask(p) * (.55 + .45 * sin(uTime * (1. + 2. * aR.x) + aR.y * 30.)) * smoothstep(.12, .5, -mv.z); }`,
    fragmentShader: /* glsl */ `varying float vA; uniform float uGain; void main(){ float d = length(gl_PointCoord - .5) * 2.; float a = smoothstep(1., .1, d); if (vA * a < .003) discard; gl_FragColor = vec4(vec3(1., .74, .45) * 2.6 * vA * a * uGain, 1.); }`,
  }))
  lint.frustumCulled = false; lint.renderOrder = 30; lint.name = 'gen_lint'

  // Dust knocked out of the cloth and the reed at each beat.
  const D = 140
  const dr = new Float32Array(D * 3); for (let i = 0; i < D * 3; i++) dr[i] = Math.random()
  const dg = new THREE.BufferGeometry(); dg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(D * 3), 3)); dg.setAttribute('aR', new THREE.BufferAttribute(dr, 3))
  const uD = { uTime: U.uTime, uScale: uL.uScale, uT0: { value: -100 }, uWidth: U.uWidth }
  const dust = new THREE.Points(dg, new THREE.ShaderMaterial({
    uniforms: uD, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `attribute vec3 aR; uniform float uTime, uScale, uT0, uWidth; varying float vA; ${mask}
      void main(){ float t = uTime - uT0; float k = 1. - exp(-t * 5.); float life = 1.1 + 1.3 * aR.y;
        vec3 v = vec3(aR.y - .5, .5 + .9 * aR.z, .25 + .8 * aR.x) * .07;
        vec3 p = vec3((aR.x - .5) * uWidth, 1.003, -.004) + v * k + vec3(sin(t * 2. + aR.z * 20.) * .006 * t, -.012 * t * t * aR.x, 0.);
        vec4 mv = viewMatrix * vec4(p, 1.); gl_Position = projectionMatrix * mv; float px = .0005 * uScale / max(.05, -mv.z);
        gl_PointSize = max(2., px * 2.6); vA = (t < life ? 1. - t / life : 0.) * min(1., px * px) * (.25 + .75 * jSunMask(p)); }`,
    fragmentShader: /* glsl */ `varying float vA; void main(){ float d = length(gl_PointCoord - .5) * 2.; float a = smoothstep(1., .1, d); if (vA * a < .003) discard; gl_FragColor = vec4(vec3(1., .8, .55) * 1.5 * vA * a, 1.); }`,
  }))
  dust.frustumCulled = false; dust.renderOrder = 31; dust.name = 'gen_dust'
  group.add(lint, dust)

  const right = new THREE.Vector3().crossVectors(sunDir, new THREE.Vector3(0, 1, 0)).normalize(), up = new THREE.Vector3().crossVectors(right, sunDir).normalize()
  let ext = 0
  return {
    group, sun, lamp, sunDir, relight,
    dispose() { env?.dispose(); hdr?.dispose(); lint.geometry.dispose(); dust.geometry.dispose() },
    fitShadow(c, extent) {
      // steps of 25 % keep the map from swimming while the camera moves
      const e = Math.pow(1.25, Math.ceil(Math.log(Math.min(3.8, Math.max(0.35, extent))) / Math.log(1.25)))
      const cam = sun.shadow.camera
      if (e !== ext) { ext = e; U.uSunExt.value = e; cam.left = cam.bottom = -e; cam.right = cam.top = e; cam.near = 0.1; cam.far = 11; cam.updateProjectionMatrix() }
      const texel = (2 * e) / sun.shadow.mapSize.x
      const a = Math.round(c.dot(right) / texel) * texel, b = Math.round(c.dot(up) / texel) * texel, d = c.dot(sunDir)
      sun.target.position.copy(right).multiplyScalar(a).addScaledVector(up, b).addScaledVector(sunDir, d)
      sun.position.copy(sun.target.position).addScaledVector(sunDir, -6)
      sun.shadow.normalBias = texel * 1.2; sun.shadow.bias = -0.00012 - texel * 0.05
    },
    frame(time, _dpr, pxAt1) {
      uL.uScale.value = 1 / pxAt1
      sun.intensity = 17 * (1 + 0.05 * Math.sin(time * 0.11) + 0.03 * Math.sin(time * 0.29 + 1))
      lamp.intensity = 1.5 * (1 + 0.03 * Math.sin(time * 7.3) * Math.sin(time * 2.1) + 0.015 * Math.sin(time * 13.7))
    },
    beat(t) { uD.uT0.value = t },
    setQuality(q) {
      const s = [1024, 2048, 3072][q]
      if (sun.shadow.mapSize.x !== s) { sun.shadow.mapSize.set(s, s); sun.shadow.map?.dispose(); sun.shadow.map = null; ext = 0 }
      lint.geometry.setDrawRange(0, [250, 600, 900][q])
    },
  }
}
