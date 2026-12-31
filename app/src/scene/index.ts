/** The playable loom's picture. See core/contract.ts for the interface. */
import * as THREE from 'three'
import type { LoomRuntime, SceneApi, ViewName } from '../core/contract'
import { frame as cycleFrame } from '../core/cycle'
import { edgeThreads, SPARE_COLUMN, spareUp } from '../core/edge'
import { buildCards, type Cards } from './cards'
import { reedBehind, reedLayout, shuttleRaise, sleyAngle } from './beat'
import { Director, SHOTS, type Named } from './cameras'
import { catchAngle } from './catch'
import { turnAt } from './chain'
import { buildCloth, type Cloth } from './cloth'
import { installSunMask, patch, silk, sunMaskGLSL, U } from './common'
import { CLOTH_Y, colZ, layout, LM, MACH, MM } from './dims'
import { buildHarness, type Harness } from './harness'
import { labelAnchors, pickAt, type Hit, type PickContext } from './labels'
import { buildLinkage, type Linkage } from './linkage'
import { buildMachine, type Machine } from './machine'
import { loadLightmaps, loadModel, type Model } from './model'
import { Post } from './post'
import { buildReed, type Reed } from './reed'
import { buildRoom, type Room } from './room'
import { buildSection, type Section } from './section'
import { buildThreads, type Threads } from './threads'
import { buildWeft, type Weft } from './weft'

const D2R = Math.PI / 180

/** Walls and floor stand metres behind the loom, so its shadow on them has a wide soft edge, and the sun patch stays quiet. */
function softShadow<T extends THREE.Material>(m: T): T {
  m.onBeforeCompile = (s) => {
    s.uniforms.uSunGain = U.uSunGain; s.uniforms.uSunExt = U.uSunExt
    s.fragmentShader = s.fragmentShader.replace('void main() {', 'uniform float uSunGain;\nvoid main() {')
      .replace('#include <lights_fragment_begin>', THREE.ShaderChunk.lights_fragment_begin.replace(/getShadow\( directionalShadowMap\[ i \][^?]*vDirectionalShadowCoord\[ i \] \)/, 'jSoftShadow( directionalShadowMap[ i ], directionalLightShadow.shadowBias, vDirectionalShadowCoord[ i ] )')
        .replace('spotLight = spotLights[ i ];', 'spotLight = spotLights[ i ]; spotLight.color = vec3( 0. );') // the key light is for the loom only
        .replace('directLight.color *= jSunMask(', 'directLight.color *= uSunGain * jSunMask('))
      .replace('#include <shadowmap_pars_fragment>', `#include <shadowmap_pars_fragment>
        uniform float uSunExt;
        float jSoftShadow(sampler2DShadow map, float bias, vec4 c){ vec3 q = c.xyz / c.w; vec2 e = min(q.xy, 1. - q.xy); float known = smoothstep(0., .10, min(e.x, e.y)); if (known <= 0. || q.z > 1.) return .45; /* beyond the map: half light, no edge */
          float rot = interleavedGradientNoise(gl_FragCoord.xy) * 6.2832, s = 0.; for (int k = 0; k < 18; k++) s += texture(map, vec3(q.xy + vogelDiskSample(k, 18, rot) * (.038 / uSunExt), q.z + bias - .001)); return mix(.45, s / 18., known); }`)
  }
  m.customProgramCacheKey = () => 'room-soft'
  return m
}
/** where a solid is cut open its back faces show: paint them as one flat cut face of end grain */
function cap<T extends THREE.Material>(m: T): T {
  m.onBeforeCompile = (s) => {
    s.fragmentShader = s.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nif (!gl_FrontFacing) { normal = normalize((viewMatrix * vec4(-1., .15, .3, 0.)).xyz); diffuseColor.rgb = vec3(.36, .20, .10); roughnessFactor = .8; metalnessFactor = 0.; }')
  }
  m.customProgramCacheKey = () => 'sley-cap'
  return m
}

class LoomScene implements SceneApi {
  private r!: THREE.WebGLRenderer
  private scene = new THREE.Scene()
  private loom!: LoomRuntime
  private dir = new Director()
  private post!: Post; private room!: Room; private model!: Model; private machine!: Machine; private harness!: Harness
  private cards!: Cards; private cloth!: Cloth; private weft!: Weft; private section!: Section; private linkage!: Linkage; private reed!: Reed; private threads!: Threads
  /** the 400 hooks, and the eight spare ones that weave the selvage */
  private state = new Uint8Array(8 * (SPARE_COLUMN + 1) * 4)
  private stateTex = new THREE.DataTexture(this.state, 8, SPARE_COLUMN + 1, THREE.RGBAFormat, THREE.UnsignedByteType)
  private w = 1440; private h = 900; private dpr = 1
  private q = 1; private mode: 'auto' | 'low' | 'medium' | 'high' = 'auto'; private scale = 1
  private times: number[] = []; private settle = 0;
  private hl: number | null = null; private hlAmt = 0; private hlShown = -1
  private time = 0; private lapse = 0; private jitter = 0
  private lastTurn = 0; private lastWound = 0; private windBlur = 0
  private lastPhase = 0; private lastPick = 0; private beatAge = 9; private landAge = 9
  private rate = 0; private turn = 0; private turnGoal = 0
  private cut = 0; private cutCol = 0; private cutColGoal = 0
  private cutPlane = new THREE.Plane(new THREE.Vector3(0, 0, -1), 9)
  /** in the shed view the near end of the sley is sawn off, so that one looks straight into the open shed */
  private shedPlane = new THREE.Plane(new THREE.Vector3(1, 0, 0), 9); private saw = 0
  private pickFns = new Set<(h: Hit) => void>(); private pointer: { x: number; y: number } | null = null; private pickDirty = false; private lastHit = ''
  private offs: (() => void)[] = []; private ready = false; private deckDirty = true
  /** true when the room's light was baked into lightmaps */
  private baked = false
  private reduced = matchMedia('(prefers-reduced-motion: reduce)').matches

  get view(): ViewName { return this.dir.view }

  async load(canvas: HTMLCanvasElement, loom: LoomRuntime, onProgress: (f: number) => void): Promise<void> {
    this.loom = loom
    const r = (this.r = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' }))
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.toneMapping = THREE.NoToneMapping; r.localClippingEnabled = true; r.info.autoReset = false
    // asking for the compiler's log makes the page wait for every single program; only worth it while developing
    r.debug.checkShaderErrors = import.meta.env.DEV
    this.guard(canvas)
    r.setPixelRatio(1); r.setClearColor('#0b0d12', 1); r.autoClear = false
    installSunMask(sunMaskGLSL(layout.window, layout.sun))
    U.uState.value = this.stateTex
    onProgress(0.05)
    this.room = await buildRoom(r, this.scene)
    this.model = await loadModel((f) => onProgress(0.05 + 0.5 * f))
    this.baked = await loadLightmaps(this.model)
    this.prepareModel(); this.hangReed(); this.dressBeam()
    this.machine = buildMachine(); this.cards = buildCards(); this.cloth = buildCloth(); this.harness = buildHarness(this.cloth.uniforms.uRow); this.weft = buildWeft(this.cloth.uniforms); this.threads = buildThreads(this.cloth, this.harness.ends)
    const cardMesh = this.cards.group.getObjectByName('gen_cards') as THREE.Mesh<THREE.InstancedBufferGeometry>
    this.section = buildSection({ mesh: cardMesh.geometry, uniforms: this.cards.uniforms })
    this.linkage = buildLinkage()
    this.scene.add(this.room.group, this.model.group, this.machine.group, this.harness.group, this.cards.group, this.cloth.group, this.weft.mesh, this.threads.group, this.section.group, this.linkage.group)
    this.post = new Post(r)
    this.q = this.top = this.guess()
    this.applyQuality()
    this.offs.push(loom.on('deck', () => { this.deckDirty = true }), loom.on('cloth-cleared', () => this.cloth.reset()), loom.on('cue', (c) => { if (c === 'beat') this.onBeat() }))
    this.listen(canvas)
    const start = this.dir.view
    for (;;) {
      // Losing the graphics context while loading is no reason to give up: wait for it and do this part again.
      while (this.lost) await new Promise((ok) => setTimeout(ok, 100))
      const losses = this.losses
      try { await this.warmUp((f) => onProgress(0.6 + 0.4 * f)) } catch (e) { if (losses === this.losses) throw e }
      if (losses === this.losses) break
    }
    this.cut = this.turn = this.lapse = 0
    this.dir.warp(start === 'free' || start === 'tour' ? 'loom' : start); this.dir.view = start
    this.resize(this.w, this.h, this.dpr)
    this.settle = 30; this.ready = true
    this.render(0.001); this.render(0.001)
    onProgress(1)
  }

  /**
   * Compiles everything in the background, also what only shows later, and draws every view once at a tiny size, so that
   * nothing is left to stutter on. In small steps: the page stays alive and the progress bar keeps moving.
   */
  private async warmUp(progress: (f: number) => void): Promise<void> {
    const r = this.r, cam = this.dir.cam, pause = () => new Promise((ok) => setTimeout(ok, 0))
    this.warming = true; this.threads.show(true)
    this.resize(this.w, this.h, this.dpr); this.update(0.001)
    const spare = new THREE.Group(); spare.add(...this.harness.variants(), ...this.machine.variants(), ...this.threads.variants())
    const parts: THREE.Object3D[] = this.post.variants()
    for (const g of [...this.scene.children, spare]) if (g.children.length > 1) parts.push(...g.children); else parts.push(g)
    try {
      // The target matters: programs differ between the screen and the picture we really draw into.
      for (let i = 0, t = performance.now(); i < parts.length; i++) {
        r.setRenderTarget(this.post.target); r.compile(parts[i], cam, this.scene); r.setRenderTarget(null)
        if (performance.now() - t > 24) { progress(0.25 * (i / parts.length)); await pause(); t = performance.now() }
      }
      const all = (r.info.programs ?? []) as unknown as { isReady(): boolean }[]
      for (let t0 = performance.now(), done = 0; done < all.length && performance.now() - t0 < 20000 && !this.lost;) {
        done = 0; for (const p of all) if (p.isReady()) done++
        progress(0.25 + (0.5 * done) / Math.max(1, all.length)); await new Promise((ok) => setTimeout(ok, 40))
      }
      const names = Object.keys(SHOTS) as Named[]
      this.post.resize(192, 120)
      spare.children.forEach((o) => { o.frustumCulled = false }); this.scene.add(spare)
      for (let i = 0; i < names.length; i++) {
        this.dir.warp(names[i]); this.cut = names[i] === 'hooks' ? 1 : 0; this.turn = names[i] === 'cloth' ? 0.5 : 0; this.lapse = i === 0 ? 0.5 : 0
        this.settle = 20; this.shadowKey = ''; this.shadowAge = 9; if (!this.lost) this.draw(0)
        if (i === 1) this.scene.remove(spare) // drawn twice: programs, vertex layouts and buffers are all on the GPU now
        progress(0.75 + (0.25 * (i + 1)) / names.length)
        await pause()
      }
    } finally { this.scene.remove(spare); this.warming = false; this.threads.show(false) }
  }

  // ---------------------------------------------------------------- model
  /** parts on the weaver's side of the machine, taken away for the cutaway */
  private fronts: THREE.Object3D[] = []
  /** the yarn in the shuttle: the same as the line it leaves behind */
  private quill: THREE.MeshStandardMaterial | null = null
  private prepareModel(): void {
    const inMachine = (o: THREE.Object3D | null): boolean => { for (; o; o = o.parent) if (/^(Griffe|AntiTwistGrid|Cylinder|NeedleBoard|NeedleRack|SpringBox|RestBoard)/.test(o.name)) return true; return false }
    this.model.group.traverse((o) => { if (/^(MachineFrameFront|GriffeFront|CylinderFront|CardBattenFront|Hammer|Catch|LoomFrameStandFront)/.test(o.name)) this.fronts.push(o) })
    const inSley = (o: THREE.Object3D | null): boolean => { for (; o; o = o.parent) { if (o.name === 'Shuttle') return false; if (o.name === 'Sley') return true } return false }
    const clones = new Map<THREE.Material, THREE.Material>()
    for (const m of this.model.meshes) {
      const room = (() => { for (let o: THREE.Object3D | null = m; o; o = o.parent) if (o.name.startsWith('Room')) return true; return false })()
      m.receiveShadow = true
      m.castShadow = !room
      if (m.name.startsWith('proto_') || (() => { for (let o: THREE.Object3D | null = m; o; o = o.parent) if (o.name.startsWith('proto_')) return true; return false })()) { m.visible = false; continue }
      if (room) {
        const c = softShadow((m.material as THREE.Material).clone()); m.material = c
        c.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, 0, -1), 3.45)] // no front wall: the camera may step back through it, as on a film set
      }
      if (inSley(m)) {
        const c = (m.material as THREE.MeshStandardMaterial).clone(); c.clippingPlanes = [this.shedPlane]; c.side = THREE.DoubleSide; m.material = cap(c)
        if ((m.material as THREE.Material).name === 'steel') m.visible = false // these blades know nothing of the warp; reed.ts draws them where the threads leave room
      }
      if (!inSley(m) && m.parent?.name === 'Shuttle' && (m.material as THREE.Material).name === 'weft') m.material = this.quill = (m.material as THREE.MeshStandardMaterial).clone()
      if (inMachine(m)) {
        const src = m.material as THREE.Material
        let c = clones.get(src)
        if (!c) { c = src.clone(); c.clippingPlanes = [this.cutPlane]; c.clipShadows = true; clones.set(src, c) }
        m.material = c
      }
    }
  }
  /** the winding on the warp beam takes the colour, the width and the threads of the warp in use */
  private winding: THREE.Mesh | null = null; private ends: THREE.Mesh[] = []
  private dressBeam(): void {
    const m = this.model.meshes.find((q) => (q.material as THREE.Material).name === 'warp'); if (!m) return
    this.winding = m
    // closed at both ends, also when the warp is narrower than the beam
    for (const s of [-1, 1]) {
      const e = new THREE.Mesh(new THREE.RingGeometry(0.05, 0.0994, 72), new THREE.MeshStandardMaterial({ color: '#b98a35', roughness: 0.75, side: THREE.DoubleSide }))
      e.rotation.y = (s * Math.PI) / 2; e.receiveShadow = true; e.name = 'gen_winding_end'; e.userData.side = s; this.ends.push(e); this.model.parts.WarpBeam?.add(e)
    }
    m.material = patch((m.material as THREE.MeshStandardMaterial).clone(), {
      key: 'winding', uniforms: {}, vMain: 'jPos = position; jNor = normal; vBeamX = (modelMatrix * vec4(position, 1.)).x;', vPars: 'out float vBeamX;',
      fPars: 'in float vBeamX; uniform vec3 uWarpColor;',
      fColor: 'float bx = vBeamX / uPitch, bw = fwidth(bx); diffuseColor.rgb = uWarpColor * mix(1., .72 + .56 * sqrt(max(0., 1. - pow(2. * abs(fract(bx) - .5), 2.))), 1. - smoothstep(.25, .6, bw));',
    })
  }
  private hangReed(): void { this.reed = buildReed(this.shedPlane); this.model.parts.Sley?.add(this.reed.mesh) }
  private animate(name: string, fn: (o: THREE.Object3D, rest: { p: THREE.Vector3; q: THREE.Quaternion }) => void): void {
    const o = this.model.parts[name]; if (!o) return
    const r = this.model.rest.get(o)!; o.position.copy(r.p); o.quaternion.copy(r.q); fn(o, r)
  }

  // ---------------------------------------------------------------- one frame
  private onBeat(): void { this.beatAge = 0; if (!this.reduced && this.loom.speed < 400) this.room.beat(this.time) }

  private update(dt: number): void {
    const L = this.loom
    this.time += dt
    if (this.deckDirty) {
      this.deckDirty = false
      this.harness.sync(L); this.cloth.sync(L); this.cards.sync(L)
      U.uPitch.value = L.threadPitch * MM; U.uWidth.value = (L.ends + 2 * edgeThreads(L.threadPitch)) * L.threadPitch * MM /* with the selvage */; U.uWarpColor.value.copy(silk(L.deck.warp))
      if (this.winding) this.winding.scale.x = U.uWidth.value / 0.72
      for (const e of this.ends) { e.position.x = (e.userData.side * U.uWidth.value) / 2; (e.material as THREE.MeshStandardMaterial).color.copy(U.uWarpColor.value).multiplyScalar(0.8) }
      const lay = reedLayout(L.ends, L.threadPitch * MM); this.reed.set(lay); U.uReedLay.value.set(lay.spacing, lay.offset, lay.squeeze, U.uReedLay.value.w)
      this.chooseColumn()
    }
    // Time lapse: when the picks run faster than the eye should be asked to follow, phases are spread evenly over the frames and blended.
    const picks = L.pickCount - this.lastPick
    const rate = L.running && dt > 0 ? ((picks + L.phase - this.lastPhase) / dt) * 60 : 0
    this.rate += (Math.max(0, rate) - this.rate) * (1 - Math.exp(-dt * 8))
    const fast = THREE.MathUtils.clamp((this.rate - 115) / 70, 0, 1)
    this.lapse += (fast - this.lapse) * (1 - Math.exp(-dt * (fast > this.lapse ? 9 : 5))); if (this.lapse < 0.002) this.lapse = 0
    let p = L.phase
    if (this.lapse > 0.6) { this.jitter = (this.jitter + 0.61803399) % 1; p = this.jitter }
    const c = cycleFrame(p)
    // In a dry tread the weaver only works the machine: no shuttle, no beat, no take-up.
    if (L.dry) { c.reed = 0; c.shuttle = 0; c.takeup = 0 }
    const turn = turnAt(L.chain, L.wound, p)
    // Winding by hand to a card far away: the prism spins too fast for single pictures, so they are blended.
    const spin = dt > 0 && Math.abs(L.chain + L.wound - this.lastTurn) < 40 ? Math.abs(L.wound - this.lastWound) / dt : 0
    this.lastTurn = L.chain + L.wound; this.lastWound = L.wound
    this.windBlur += (THREE.MathUtils.clamp((spin - 5) / 12, 0, 0.55) - this.windBlur) * (1 - Math.exp(-dt * 14)); if (this.windBlur < 0.01) this.windBlur = 0
    const rising = p < 0.47
    U.uTime.value = this.time
    U.uCyc.value.set(c.griffe, c.cylTravel, rising ? 1 : 0, p)
    const behind = reedBehind(c.reed)
    U.uReedLay.value.w = behind
    // Beat and landing: small shivers that die away.
    if (L.phase < this.lastPhase - 0.3 || picks !== 0) this.landAge = 0
    this.lastPhase = L.phase; this.lastPick = L.pickCount
    this.beatAge += dt; this.landAge += dt
    const calm = (this.reduced ? 0.15 : 1) * (1 - this.lapse)
    U.uTremble.value = calm * Math.exp(-this.beatAge * 6.5)
    U.uQuiver.value = calm * 0.9 * (Math.exp(-this.landAge * 9) + (p > 0.06 && p < 0.34 ? 0.12 : 0))
    U.uSway.value = calm * (0.55 + 0.8 * Math.exp(-this.beatAge * 1.2))
    const shake = calm * Math.exp(-this.beatAge * 10)

    // Highlight and cutaway
    const e = 1 - Math.exp(-dt * 8)
    this.hlAmt += ((this.hl === null ? 0 : 1) - this.hlAmt) * e; if (this.hlAmt < 0.004) { this.hlAmt = 0; if (this.hl === null) this.hlShown = -1 }
    if (this.hl !== null) this.hlShown = this.hl
    U.uDim.value = this.hlAmt * 0.92 * (1 - 0.8 * U.uCut.value) // in the cutaway the refused hooks stay plain to see
    const inCut = this.dir.shotName === 'hooks'
    this.cut += ((inCut ? 1 : 0) - this.cut) * (this.reduced ? 1 : 1 - Math.exp(-dt * 3.2)); if (this.cut < 0.003) this.cut = 0; if (this.cut > 0.997) this.cut = 1
    if (inCut && this.hl !== null) this.cutColGoal = this.hl >> 3
    this.cutCol += (this.cutColGoal - this.cutCol) * (this.reduced ? 1 : 1 - Math.exp(-dt * 6)); if (Math.abs(this.cutCol - this.cutColGoal) < 0.01) this.cutCol = this.cutColGoal
    const zc = colZ(Math.round(this.cutCol)), zf = THREE.MathUtils.lerp(colZ(Math.floor(this.cutCol)), colZ(Math.min(49, Math.floor(this.cutCol) + 1)), this.cutCol % 1)
    const cutZ = THREE.MathUtils.lerp(0.12, this.cutCol === this.cutColGoal ? zc : zf, THREE.MathUtils.smoothstep(this.cut, 0, 0.92))
    U.uCut.value = THREE.MathUtils.smoothstep(this.cut, 0.55, 1); U.uCutZ.value = this.cut > 0 ? cutZ : 9; U.uCutCol.value = this.cutCol
    this.cutPlane.constant = this.cut > 0 ? cutZ : 9
    this.saw += ((this.dir.shotName === 'shed' ? 1 : 0) - this.saw) * (this.reduced ? 1 : 1 - Math.exp(-dt * 5))
    this.shedPlane.constant = this.saw > 0.01 ? THREE.MathUtils.lerp(0.75, U.uWidth.value / 2 + 0.035, THREE.MathUtils.smoothstep(this.saw, 0, 0.95)) : 9
    this.dir.shift.set(0, 0, (this.cutCol === this.cutColGoal ? zc : zf) - colZ(0))

    // State of the 400 hooks
    const H = L.deck.columns * 8, next = L.nextCardIndex
    for (let h = 0; h < 400; h++) {
      const o = h * 4
      const used = h < H
      this.state[o] = used && L.raised(h) ? 255 : 0; this.state[o + 1] = used && L.hole(next, h) ? 255 : 0
      this.state[o + 2] = h === this.hlShown ? this.hlAmt * 255 : 0; this.state[o + 3] = used ? 255 : 0
    }
    // The selvage weaves plain by the running count of picks; after a tread without the shuttle the same shed opens again.
    for (let r = 0; r < 8; r++) {
      const o = (SPARE_COLUMN * 8 + r) * 4
      this.state[o] = spareUp(r, L.pickCount) ? 255 : 0; this.state[o + 1] = spareUp(r, L.pickCount + (L.dry ? 0 : 1)) ? 255 : 0
    }
    this.stateTex.needsUpdate = true

    // Big moving parts

    const lift = Math.max(0, c.griffe - MACH.idleLift) // some of the spare hooks always go up
    this.animate('Griffe', (o) => { o.position.y += c.griffe * MM })
    this.animate('AntiTwistGrid', (o) => { o.position.y += lift * MM })
    this.animate('CardBatten', (o) => { o.rotation.z = -c.battenDeg * D2R })
    this.animate('Cylinder', (o) => { o.rotation.z = -(((turn % 4) + 4) % 4) * 90 * D2R })
    this.animate('TopShaft', (o) => { o.rotation.x = c.topShaftDeg * D2R })
    this.animate('Treadle', (o) => { o.rotation.x = -Math.asin((0.2 - (LM.treadle.drop / 1000) * c.treadle) / (LM.treadle.length / 1000)) })
    this.animate('Hammer', (o) => { o.position.y += c.hammer * MM })
    this.animate('Catch', (o) => { o.rotation.z = -catchAngle(p) })
    this.animate('Sley', (o) => { o.rotation.x = sleyAngle(behind) })
    // The shuttle rides on the race, in front of the reed, and waits at the end of the race.
    const hw = U.uWidth.value / 2, sx = L.shuttleDir * 0.525 * (2 * c.shuttle - 1)
    this.animate('Shuttle', (o) => { o.position.x = sx; o.position.y += shuttleRaise(L.threadPitch * MM) })
    this.quill?.color.copy(silk(L.weftColor))
    this.weft.frame(p, L.shuttleDir, hw, L.weftColor, L.threadPitch * MM, L.dry)

    this.cloth.frame(L, c.takeup, L.dry ? 0 : p)
    const len = this.cloth.length
    this.animate('ClothBeam', (o) => { o.rotation.x += (len / this.cloth.beamRadius) % (Math.PI * 2) })
    this.animate('WarpBeam', (o) => { o.rotation.x += (len / layout.warpBeam.r) % (Math.PI * 2) })
    if (this.model.parts.Ratchet && !this.isChild('Ratchet', 'ClothBeam')) this.animate('Ratchet', (o) => { o.rotation.x += (len / this.cloth.beamRadius) % (Math.PI * 2) })
    const td = this.turnGoal - this.turn
    this.turn = this.reduced ? this.turnGoal : this.turn + Math.sign(td) * Math.min(Math.abs(td), dt / 1.5)
    this.cloth.setTurn(this.turn * this.turn * (3 - 2 * this.turn))

    const snap = this.reduced || this.lapse > 0.3
    this.animate('CardCradleHigh', (o, r) => { o.position.x = r.p.x + (this.cards.bar ?? layout.railX1) - layout.railX1 })
    this.cards.frame(L, c.cylTravel, turn, Math.max(dt, 0.001), snap, this.hlAmt > 0.3 ? this.hlShown : -1)
    this.linkage.frame(c.griffe * MM, this.model.parts.Treadle)

    this.dir.setWoven(L.cloth.length * L.threadPitch * MM, L.pickCount * L.threadPitch * MM, L.threadPitch * MM, this.dir.shotName === 'cloth' && !this.dir.busy ? dt : 1)
    this.dir.update(dt, shake)
    this.model.group.updateMatrixWorld()
    const cyl = this.model.parts.Cylinder
    this.section.frame(cutZ, this.cut > 0.9 ? 1 : 0, Math.round(this.cutCol), cyl ? cyl.matrixWorld : null, c.griffe)
    for (const o of this.fronts) o.visible = this.cut < 0.3
    this.threads.frame(L, { cam: this.dir.cam, height: this.post.size.y, phase: L.dry ? 0 : p, takeup: c.takeup, beamRadius: this.cloth.beamRadius, turn: this.turn })
    this.weft.mesh.visible = !this.threads.on
    this.harness.frame(this.dir.cam, this.threads.on ? this.threads.reach : null)
    this.machine.frame(inCut || this.cut > 0 || this.dir.shotName === 'cards' || this.dir.distance < 1.6 && this.dir.lookAt.y > 2.2, this.cut, this.cutCol)
  }
  private isChild(a: string, b: string): boolean { let o = this.model.parts[a]?.parent ?? null; for (; o; o = o.parent) if (o === this.model.parts[b]) return true; return false }

  /** the cutaway opens at the column with the most to show in the cards around now */
  private chooseColumn(): void {
    const d = this.loom.deck, n = d.cards.length; let best = 0, score = -1
    for (let c = 0; c < d.columns; c++) {
      let s = 0
      for (let k = 0; k < Math.min(24, n); k++) { const b = d.cards[(this.loom.cardIndex + k) % n].holes[c] ?? 0, v = b.toString(2).split('1').length - 1; s += (Math.min(v, 8 - v) + (v > 0 && v < 8 ? 1 : 0)) * (k < 3 ? 6 : 1) }
      s -= c * 0.4
      if (s > score) { score = s; best = c }
    }
    this.cutColGoal = best
  }

  render(dt: number): void { if (this.ready && !this.lost && !this.warming) this.draw(dt) }
  private warming = false
  private draw(dt: number): void {
    dt = Math.min(0.1, Math.max(0, dt))
    this.governor(dt)
    this.update(dt)
    const d = this.dir, th = 2 * Math.tan((d.cam.fov * Math.PI) / 360)
    U.uPx.value = th / this.post.size.y
    this.room.frame(this.time, this.dpr, U.uPx.value)
    this.room.fitShadow(d.lookAt, d.shotName === 'loom' ? 3.7 : Math.max(0.5, d.extent * 2.2))
    const focus = d.distance
    this.r.info.reset()
    this.shadowTurn()
    this.post.render(this.scene, d.cam, this.room.sun, { focus, aperture: d.ap, lapse: Math.max(this.lapse, this.windBlur), shafts: d.shafts, dim: U.uDim.value, time: this.time, exposure: d.ev * (1 - 0.18 * U.uDim.value), stage: d.stage })
    if (this.pickDirty || (this.pointer && L_running(this.loom))) this.doPick()
  }

  /** The shadow map is redrawn only when something it sees has moved; on weak machines at most every other frame. */
  private shadowKey = ''; private shadowAge = 0; noShadow = false
  private shadowTurn(): void {
    const s = this.room.sun.shadow, L = this.loom, c = U.uCyc.value, t = this.room.sun.target.position
    s.autoUpdate = false
    const key = `${c.w.toFixed(4)}|${L.pickCount}|${t.x.toFixed(4)},${t.y.toFixed(4)},${t.z.toFixed(4)},${s.camera.right}|${this.cut.toFixed(2)}|${this.turn.toFixed(3)}|${this.cutCol}`
    this.shadowAge++
    if (this.noShadow) return
    const due = key !== this.shadowKey && (this.q > 1 || this.shadowAge > 1 || this.dir.busy)
    if (due || this.shadowAge > (L.running ? 6 : 20)) { s.needsUpdate = true; this.shadowKey = key; this.shadowAge = 0 }
  }

  // ---------------------------------------------------------------- quality
  private guess(): number {
    if (Math.min(screen.width, screen.height) < 600 || /Android|iPhone|iPad/.test(navigator.userAgent)) return 0
    const gl = this.r.getContext(), x = gl.getExtension('WEBGL_debug_renderer_info'), n = String(gl.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : gl.RENDERER))
    if (/SwiftShader|llvmpipe|Basic Render/i.test(n)) return 0
    return /NVIDIA|GeForce|Radeon RX|Radeon Pro|Apple M\d/i.test(n) ? 2 : /Intel|UHD|Iris|Arc|Vega|Radeon/i.test(n) ? 1 : 1
  }
  private applyQuality(): void {
    this.machine.setQuality(this.q); this.harness.setQuality(this.q); this.threads.setQuality(this.q); this.room.setQuality(this.q); this.post.setQuality(this.q)
    this.times.length = 0; this.settle = 20
    this.resize(this.w, this.h, this.dpr)
  }
  setQuality(q: 'auto' | 'low' | 'medium' | 'high'): void {
    this.mode = q; this.scale = 1; this.tries = 2; this.good = 0
    const n = q === 'auto' ? this.guess() : q === 'low' ? 0 : q === 'medium' ? 1 : 2
    if (n !== this.q || this.ready) { this.q = n; this.applyQuality() }
  }
  private good = 0; private tries = 2; private top = 2
  /** Automatic choice: steps down quickly when frames are late. After half a minute without trouble it tries the better level again, twice at most. */
  private governor(dt: number): void {
    if (this.mode !== 'auto' || document.hidden || dt <= 0) return
    if (this.settle > 0) { this.settle--; return }
    this.times.push(dt); const n = this.q > 0 && dt > 0.045 ? 12 : 45; if (this.times.length < n) return
    const s = [...this.times].sort((a, b) => a - b), med = s[s.length >> 1]; this.times.length = 0
    if (med > 0.040 && this.q > 0) { this.q--; this.scale = 0.9; this.applyQuality() }
    else if (med < 0.0178 && this.tries > 0 && (this.q < this.top || this.scale < 1)) {
      this.good += s.reduce((a, b) => a + b, 0)
      if (this.good > 30 && !this.dir.busy) { this.good = 0; this.tries--; if (this.scale < 1) { this.scale = 1; this.resize(this.w, this.h, this.dpr) } else { this.q++; this.applyQuality() } }
    }
    else if (med > 0.0195) {
      this.good = 0
      if (this.scale > 0.8 && this.q > 0) { this.scale *= 0.85; this.resize(this.w, this.h, this.dpr) }
      else if (this.q > 0) { this.q--; this.scale = 1; this.applyQuality() }
      else if (this.scale > 0.55) { this.scale *= 0.85; this.resize(this.w, this.h, this.dpr) }
    }
  }
  get debug() { return { THREE, baked: this.baked, shots: SHOTS, q: this.q, scale: this.scale, info: this.r.info, renderer: this.r, scene: this.scene, dir: this.dir, post: this.post, model: this.model, threads: this.threads } }

  resize(w: number, h: number, dpr: number): void {
    this.w = Math.max(1, w); this.h = Math.max(1, h); this.dpr = dpr
    this.dir.resize(this.w, this.h)
    if (!this.r) return
    // At most about 5.5 million pixels: a 4K window looks the same and takes less than half the graphics memory.
    const cap = [1, 1.25, 2][this.q], most = Math.sqrt([1.6e6, 3.2e6, 5.5e6][this.q] / (this.w * this.h))
    const k = Math.min(dpr, cap, most) * this.scale * (this.q === 0 && w * h > 1.2e6 ? 0.85 : 1)
    this.r.setSize(Math.round(this.w * k), Math.round(this.h * k), false)
    this.post?.resize(Math.round(this.w * k), Math.round(this.h * k))
  }
  opening(): void { this.dir.opening() }
  setView(v: ViewName): void { if (v === 'hooks' && this.hl === null) this.chooseColumn(); this.dir.setView(v) }
  setInsets(i: { left: number; right: number; top: number; bottom: number }): void { this.dir.setInsets(i) }
  highlightHook(h: number | null): void { this.hl = h !== null && h >= 0 && h < 400 ? h : null }
  setClothFace(f: 'upper' | 'under'): void { this.turnGoal = f === 'under' ? 1 : 0 }

  // ---------------------------------------------------------------- pointer
  private ctx(): PickContext { return { cam: this.dir.cam, w: this.w, h: this.h, loom: this.loom, view: this.dir.shotName, cutCol: Math.round(this.cutCol), harness: this.harness, cards: this.cards, model: this.model, phase: this.loom.phase, width: this.loom.ends * this.loom.threadPitch * MM, edge: edgeThreads(this.loom.threadPitch) * this.loom.threadPitch * MM, ins: this.dir.insets } }
  private listen(cv: HTMLCanvasElement): void {
    const pts = new Map<number, { x: number; y: number }>(); let pinch = 0
    const on = <K extends keyof HTMLElementEventMap>(k: K, f: (e: HTMLElementEventMap[K]) => void, o?: AddEventListenerOptions) => { cv.addEventListener(k, f, o); this.offs.push(() => cv.removeEventListener(k, f, o)) }
    const loc = (e: MouseEvent) => { const b = cv.getBoundingClientRect(); return { x: ((e.clientX - b.left) / b.width) * this.w, y: ((e.clientY - b.top) / b.height) * this.h } }
    cv.style.touchAction = 'none'
    on('pointerdown', (e) => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY }); pinch = 0 })
    on('pointermove', (e) => {
      this.pointer = loc(e); this.pickDirty = true
      const p = pts.get(e.pointerId); if (!p) return
      const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY
      if (pts.size === 1) { if (e.buttons & 2 || e.buttons & 4 || e.shiftKey) this.dir.pan(dx, dy); else this.dir.orbit(dx, dy) }
      else if (pts.size === 2) {
        const [a, b] = [...pts.values()], d = Math.hypot(a.x - b.x, a.y - b.y)
        if (pinch) this.dir.zoom(pinch / d); pinch = d; this.dir.pan(dx / 2, dy / 2)
      }
    })
    const up = (e: PointerEvent) => { pts.delete(e.pointerId); pinch = 0 }
    on('pointerup', up); on('pointercancel', up)
    on('pointerleave', () => { this.pointer = null; this.pickDirty = true })
    on('wheel', (e) => { e.preventDefault(); this.dir.zoom(Math.exp(THREE.MathUtils.clamp(e.deltaY * (e.deltaMode ? 30 : 1), -240, 240) * 0.0013)) }, { passive: false })
    on('contextmenu', (e) => e.preventDefault())
  }
  private doPick(): void {
    this.pickDirty = false
    if (!this.pickFns.size) return
    const hit = this.pointer ? pickAt(this.ctx(), this.pointer.x, this.pointer.y) : null
    const k = JSON.stringify(hit); if (k === this.lastHit) return
    this.lastHit = k; for (const f of this.pickFns) f(hit)
  }
  onPick(fn: (h: Hit) => void): void { this.pickFns.add(fn) }
  labels(): { id: string; x: number; y: number; visible: boolean }[] { return this.ready ? labelAnchors(this.ctx()) : [] }

  /** The graphics card may take everything away at any time (sleep, driver reset, too many tabs). Then wait, and build again what cannot be uploaded again. */
  private lost = false; private losses = 0
  private contextFns = new Set<(s: 'lost' | 'restored') => void>()
  onContext(fn: (s: 'lost' | 'restored') => void): void { this.contextFns.add(fn) }
  private guard(cv: HTMLCanvasElement): void {
    const say = (s: 'lost' | 'restored') => { for (const f of this.contextFns) f(s) }
    const lost = (e: Event): void => { e.preventDefault(); this.lost = true; this.losses++; this.release(); say('lost') }
    const back = async (): Promise<void> => {
      const n = this.losses, wasReady = this.ready
      this.room?.relight(); this.cloth?.reset(); this.post?.reset()
      if (this.room) this.room.sun.shadow.map = null
      this.shadowKey = ''; this.settle = 30; this.lost = false
      if (wasReady) {
        const view = this.dir.view, shot = this.dir.shotName, keep = [this.cut, this.turn, this.lapse]
        await this.warmUp(() => {}).catch(() => {})
        if (n !== this.losses) return
        ;[this.cut, this.turn, this.lapse] = keep; this.dir.warp(shot); this.dir.view = view
        this.resize(this.w, this.h, this.dpr); this.ready = true; this.render(0.001)
      }
      say('restored')
    }
    cv.addEventListener('webglcontextlost', lost); cv.addEventListener('webglcontextrestored', back)
    this.offs.push(() => { cv.removeEventListener('webglcontextlost', lost); cv.removeEventListener('webglcontextrestored', back) })
  }

  /**
   * Lets go of everything that three keeps for the graphics card. What is needed again is sent again. Also called when the card has lost it
   * all: three starts anew then, but the old records stay tied to our geometries and textures, several megabytes each time.
   */
  private release(): void {
    const drop = (m: THREE.Material | undefined): void => {
      if (!m) return
      for (const v of Object.values(m)) if ((v as THREE.Texture | null)?.isTexture) (v as THREE.Texture).dispose()
      m.dispose()
    }
    for (const o of [this.scene, ...(this.machine?.variants() ?? []), ...(this.harness?.variants() ?? []), ...(this.threads?.variants() ?? [])]) o.traverse((q) => {
      const m = q as THREE.Mesh; if (!m.geometry) return
      m.geometry.dispose(); (Array.isArray(m.material) ? m.material : [m.material]).forEach(drop); drop(m.customDepthMaterial)
    })
    this.stateTex.dispose(); this.cloth?.dispose(); this.cards?.dispose(); this.harness?.dispose(); this.threads?.dispose(); this.reed?.dispose()
    this.room?.sun.shadow.dispose(); this.room?.dispose(); this.post?.dispose()
  }

  dispose(): void {
    this.offs.forEach((f) => f()); this.offs = []; this.ready = false; this.pickFns.clear()
    this.release(); this.scene.clear()
    // give the context back at once: browsers allow only a few, and drop the oldest without asking
    this.r?.dispose(); this.r?.forceContextLoss()
  }
}
const L_running = (l: LoomRuntime): boolean => l.running

export function createScene(): SceneApi { return new LoomScene() }
