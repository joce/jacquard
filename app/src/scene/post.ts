/** Picture chain: HDR scene with MSAA, ambient occlusion, sun shafts, time-lapse blending, depth of field, bloom, film tone. */
import * as THREE from 'three'
import { layout } from './dims'
import { sunMaskGLSL } from './common'

const VERT = /* glsl */ `in vec3 position; out vec2 vUv; void main(){ vUv = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }`
const HEAD = /* glsl */ `precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DShadow; in vec2 vUv; out vec4 o;
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
`
const DEPTH = /* glsl */ `uniform sampler2D tDepth; uniform mat4 uInvProj; uniform vec2 uNF;
float lin(float d){ return uNF.x * uNF.y / (uNF.y - d * (uNF.y - uNF.x)); }
vec3 vpos(vec2 uv, float d){ vec4 p = uInvProj * vec4(vec3(uv, d) * 2. - 1., 1.); return p.xyz / p.w; }
`

type Uni = Record<string, THREE.IUniform>

export interface PostState { focus: number; aperture: number; lapse: number; shafts: number; dim: number; time: number; exposure: number; stage: number[] }

export class Post {
  private scene!: THREE.WebGLRenderTarget
  private ldr: THREE.WebGLRenderTarget[] = []
  private half: THREE.WebGLRenderTarget[] = []
  private mips: THREE.WebGLRenderTarget[] = []
  private tri: THREE.Mesh<THREE.BufferGeometry, THREE.RawShaderMaterial>
  private cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)
  private m: Record<string, THREE.RawShaderMaterial> = {}
  private w = 1; private h = 1; private q = 2
  private prevVP = new THREE.Matrix4(); private vp = new THREE.Matrix4(); private hist = 0; private histOk = false

  constructor(private r: THREE.WebGLRenderer) {
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3))
    this.tri = new THREE.Mesh(g, new THREE.RawShaderMaterial()); this.tri.frustumCulled = false
    const mk = (name: string, frag: string, uniforms: Uni, defines: Record<string, unknown> = {}) => {
      this.m[name] = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: 'precision highp float;\n' + VERT, fragmentShader: HEAD + frag, uniforms, defines, depthTest: false, depthWrite: false, toneMapped: false })
    }
    const D = (): Uni => ({ tDepth: { value: null }, uInvProj: { value: new THREE.Matrix4() }, uNF: { value: new THREE.Vector2() } })
    mk('ao', DEPTH + /* glsl */ `uniform vec2 uPx; uniform float uProjY; uniform float uRad;
      void main(){ float d = texture(tDepth, vUv).r; if (d >= .99999) { o = vec4(1., 0., 0., 1.); return; }
        vec3 p = vpos(vUv, d);
        vec2 e = uPx; vec3 pr = vpos(vUv + vec2(e.x, 0.), texture(tDepth, vUv + vec2(e.x, 0.)).r), pl = vpos(vUv - vec2(e.x, 0.), texture(tDepth, vUv - vec2(e.x, 0.)).r);
        vec3 pu = vpos(vUv + vec2(0., e.y), texture(tDepth, vUv + vec2(0., e.y)).r), pd = vpos(vUv - vec2(0., e.y), texture(tDepth, vUv - vec2(0., e.y)).r);
        vec3 dx = abs(pr.z - p.z) < abs(p.z - pl.z) ? pr - p : p - pl, dy = abs(pu.z - p.z) < abs(p.z - pd.z) ? pu - p : p - pd;
        vec3 n = normalize(cross(dx, dy));
        float rad = uRad * clamp(-p.z, .25, 2.5); float rs = min(rad * uProjY / -p.z * .5, .16);
        float a = ign(gl_FragCoord.xy) * 6.2832; float s = 0.;
        for (int i = 0; i < N; i++) { float t = (float(i) + .5) / float(N); float r = t * t * .95 + .05; float th = a + float(i) * 2.39996;
          vec2 uv = vUv + vec2(cos(th) * uPx.x / uPx.y, sin(th)) * r * rs; vec3 q = vpos(uv, texture(tDepth, uv).r) - p; float l2 = dot(q, q);
          float f = max(0., 1. - l2 / (rad * rad)); s += max(0., dot(q, n) * inversesqrt(l2 + 1e-8) - .08) * f; }
        o = vec4(pow(clamp(1. - 1.75 * s / float(N), 0., 1.), 1.35), -p.z, 0., 1.); }`,
      { ...D(), uPx: { value: new THREE.Vector2() }, uProjY: { value: 1 }, uRad: { value: 0.075 } }, { N: 12 })
    mk('blur', /* glsl */ `uniform sampler2D t; uniform vec2 uDir; void main(){ vec4 c = texture(t, vUv); float s = c.r * .28, w = .28;
        for (int i = 1; i < 4; i++) for (int k = -1; k < 2; k += 2) { vec4 q = texture(t, vUv + uDir * float(i * k)); float g = .22 / float(i) * step(abs(q.g - c.g), .02 * c.g + .002); s += q.r * g; w += g; }
        o = vec4(s / w, c.g, 0., 1.); }`, { t: { value: null }, uDir: { value: new THREE.Vector2() } })
    mk('shafts', DEPTH + sunMaskGLSL(layout.window, layout.sun) + /* glsl */ `uniform mat4 uInvView, uShadowM; uniform vec3 uEye, uSun; uniform sampler2DShadow tShadow; uniform float uTime;
      float hs(vec3 p){ return fract(sin(dot(p, vec3(12.9, 78.2, 37.7))) * 43758.5); }
      float ns(vec3 p){ vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(mix(hs(i), hs(i+vec3(1,0,0)), f.x), mix(hs(i+vec3(0,1,0)), hs(i+vec3(1,1,0)), f.x), f.y), mix(mix(hs(i+vec3(0,0,1)), hs(i+vec3(1,0,1)), f.x), mix(hs(i+vec3(0,1,1)), hs(i+vec3(1,1,1)), f.x), f.y), f.z); }
      void main(){ float d = texture(tDepth, vUv).r; vec3 wp = (uInvView * vec4(vpos(vUv, d), 1.)).xyz; vec3 rd = wp - uEye; float L = length(rd); rd /= L; L = min(L, 6.5);
        float j = ign(gl_FragCoord.xy); float s = 0.; float dt = L / float(N);
        for (int i = 0; i < N; i++) { vec3 p = uEye + rd * dt * (float(i) + j); if (p.x < -2.58) break; float m = jSunMask(p); if (m < .01) continue;
          vec4 c = uShadowM * vec4(p, 1.); vec3 q = c.xyz / c.w; float v = (all(greaterThan(q, vec3(0.))) && all(lessThan(q, vec3(1.)))) ? texture(tShadow, vec3(q.xy, q.z - .0008)) : 1.;
          s += m * v * (.55 + .9 * ns(p * 2.3 + vec3(uTime * .05, -uTime * .02, uTime * .03))) * dt; }
        float c = dot(rd, uSun); float ph = .35 + 1.1 * pow(max(0., c * .5 + .5), 3.);
        o = vec4(s * ph, lin(d), 0., 1.); }`,
      { ...D(), uInvView: { value: new THREE.Matrix4() }, uShadowM: { value: null }, uEye: { value: new THREE.Vector3() }, uSun: { value: new THREE.Vector3(...layout.sun).normalize() }, tShadow: { value: null }, uTime: { value: 0 } }, { N: 28 })
    mk('compose', DEPTH + /* glsl */ `uniform sampler2D t, tAO, tSh; uniform vec2 uLo; uniform float uShaft, uUseAO, uUseSh; uniform vec3 uStage;
      float up(sampler2D s, float z, out float w0){ vec2 st = vUv / uLo - .5; vec2 b = (floor(st) + .5) * uLo, f = fract(st); float a = 0., w = 1e-4;
        for (int i = 0; i < 4; i++) { vec2 k = vec2(float(i & 1), float(i >> 1)); vec4 q = texture(s, b + k * uLo); float g = mix(1. - f.x, f.x, k.x) * mix(1. - f.y, f.y, k.y) / (.004 + abs(q.g - z) / z); a += q.r * g; w += g; } w0 = w; return a / w; }
      void main(){ vec3 c = max(texture(t, vUv).rgb, 0.); float d = texture(tDepth, vUv).r, z = lin(d), w; 
        if (uUseAO > .5) { float ao = up(tAO, z, w); c *= mix(vec3(ao), vec3(1.), .12 + .5 * smoothstep(.9, 2.5, max(c.r, max(c.g, c.b)))) ; }
        c *= 1. - uStage.x * smoothstep(uStage.y, uStage.z, z);
        if (uUseSh > .5) { float s = up(tSh, z, w); c += vec3(1., .66, .36) * s * uShaft; }
        o = vec4(min(c, vec3(30.)), 1.); }`,
      { ...D(), t: { value: null }, tAO: { value: null }, tSh: { value: null }, uLo: { value: new THREE.Vector2() }, uShaft: { value: 0.1 }, uUseAO: { value: 1 }, uUseSh: { value: 1 }, uStage: { value: new THREE.Vector3() } })
    mk('accum', DEPTH + /* glsl */ `uniform sampler2D t, tHist; uniform mat4 uInvVP, uPrevVP; uniform float uA;
      void main(){ vec3 c = texture(t, vUv).rgb; float d = texture(tDepth, vUv).r; vec4 p = uInvVP * vec4(vec3(vUv, d) * 2. - 1., 1.); p /= p.w; vec4 q = uPrevVP * p; vec2 uv = q.xy / q.w * .5 + .5;
        float ok = step(0., uv.x) * step(uv.x, 1.) * step(0., uv.y) * step(uv.y, 1.); vec3 h = texture(tHist, uv).rgb;
        float a = mix(1., uA, ok); vec3 x = mix(sqrt(h), sqrt(c), a); o = vec4(x * x, 1.); }`,
      { ...D(), t: { value: null }, tHist: { value: null }, uInvVP: { value: new THREE.Matrix4() }, uPrevVP: { value: new THREE.Matrix4() }, uA: { value: 0.12 } })
    mk('coc', DEPTH + /* glsl */ `uniform sampler2D t; uniform float uFocus, uAp; void main(){ float z = lin(texture(tDepth, vUv).r); float c = clamp((z - uFocus) / z * uAp, -1., 1.); c = sign(c) * max(0., abs(c) - .06); o = vec4(min(texture(t, vUv).rgb, vec3(8.)), c); }`,
      { ...D(), t: { value: null }, uFocus: { value: 1 }, uAp: { value: 1 } })
    mk('dof', /* glsl */ `uniform sampler2D t; uniform vec2 uR; void main(){ vec4 c = texture(t, vUv); vec4 s = vec4(c.rgb, 1.); float mx = abs(c.a); float rot = ign(gl_FragCoord.xy) * 6.2832; 
        for (int i = 0; i < N; i++) { float r = sqrt((float(i) + .5) / float(N)); float a = float(i) * 2.39996 + rot; vec4 q = texture(t, vUv + vec2(cos(a), sin(a)) * r * uR);
          float reach = q.a > c.a + .02 ? min(abs(q.a), abs(c.a) + .05) : abs(q.a); float w = smoothstep(r - .18, r + .05, reach); s += vec4(q.rgb, 1.) * w; if (q.a < 0.) mx = max(mx, w * abs(q.a) * .9); }
        o = vec4(s.rgb / s.a, mx); }`, { t: { value: null }, uR: { value: new THREE.Vector2() } }, { N: 26 })
    mk('down', /* glsl */ `uniform sampler2D t; uniform vec2 uPx; uniform float uFirst; vec3 k(vec3 c){ return uFirst > .5 ? c / (1. + max(c.r, max(c.g, c.b)) * .25) : c; }
      void main(){ vec3 a = texture(t, vUv).rgb * .25; a = k(texture(t, vUv).rgb) * .25; for (int i = 0; i < 4; i++) { vec2 s = vec2(float(i & 1) * 2. - 1., float(i >> 1) * 2. - 1.); a += k(texture(t, vUv + s * uPx).rgb) * .1875; } 
        if (uFirst > .5) { float l = max(a.r, max(a.g, a.b)); a *= smoothstep(.55, 1.8, l) * .85 + .15; } o = vec4(a, 1.); }`, { t: { value: null }, uPx: { value: new THREE.Vector2() }, uFirst: { value: 0 } })
    mk('up', /* glsl */ `uniform sampler2D t, tB; uniform vec2 uPx; uniform float uK; void main(){ vec3 a = vec3(0.); for (int x = -1; x < 2; x++) for (int y = -1; y < 2; y++) a += texture(t, vUv + vec2(x, y) * uPx).rgb * (x == 0 ? .5 : .25) * (y == 0 ? .5 : .25); o = vec4(texture(tB, vUv).rgb + a * uK, 1.); }`,
      { t: { value: null }, tB: { value: null }, uPx: { value: new THREE.Vector2() }, uK: { value: 0.9 } })
    mk('final', /* glsl */ `uniform sampler2D t, tDof, tBloom; uniform float uExp, uBloom, uUseDof, uTime, uVig, uSharp; uniform vec2 uPx;
      vec3 aces(vec3 x){ const mat3 A = mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777), B = mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);
        x = A * x; vec3 a = x * (x + .0245786) - .000090537, b = x * (.983729 * x + .4329510) + .238081; return clamp(B * (a / b), 0., 1.); }
      /* AgX (Troy Sobotka; polynomial fit by Benjamin Wrensch) with a slightly punchier look; keeps gold gold under warm light */
      vec3 agx(vec3 v){ const mat3 M = mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);
        const mat3 I = mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116);
        v = M * v; v = clamp(log2(max(v, 1e-10)), -12.47393, 4.026069); v = (v + 12.47393) / 16.5;
        vec3 x2 = v * v, x4 = x2 * x2; v = 15.5 * x4 * x2 - 40.14 * x4 * v + 31.96 * x4 - 6.868 * x2 * v + .4298 * x2 + .1191 * v - .00232;
        float l = dot(v, vec3(.2126, .7152, .0722)); v = pow(max(v, 0.), vec3(1.3)); v = l + 1.25 * (v - l); return clamp(I * v, 0., 1.); }
      void main(){ vec3 c = texture(t, vUv).rgb;
        if (uSharp > 0.) { vec3 n = texture(t, vUv + vec2(uPx.x, 0.)).rgb + texture(t, vUv - vec2(uPx.x, 0.)).rgb + texture(t, vUv + vec2(0., uPx.y)).rgb + texture(t, vUv - vec2(0., uPx.y)).rgb; vec3 s = c + (c - n * .25) * uSharp; c = clamp(s, c * .6, c * 1.5); }
        if (uUseDof > .5) { vec4 d = texture(tDof, vUv); c = mix(c, d.rgb, smoothstep(.02, .20, d.a)); }
        c += texture(tBloom, vUv).rgb * uBloom;
        vec2 q = vUv - .5; float v = dot(q, q); c *= mix(1., smoothstep(.95, .12, v), uVig);
        c *= uExp;
        /* a little print-film character: cool shadows, warm lights */
        float l = dot(c, vec3(.2126, .7152, .0722)); c = mix(c * vec3(.93, .99, 1.10), c * vec3(1.03, 1., .955), smoothstep(.02, .55, l));
        c = agx(c);
        float g = ign(gl_FragCoord.xy + fract(uTime) * 61.7) - .5; c += g * (.012 * (1. - l) + .004);
        o = vec4(c, 1.); }`,
      { t: { value: null }, tDof: { value: null }, tBloom: { value: null }, uExp: { value: 1 }, uBloom: { value: 0.05 }, uUseDof: { value: 1 }, uTime: { value: 0 }, uVig: { value: 0.55 }, uSharp: { value: 0.18 }, uPx: { value: new THREE.Vector2() } })
  }

  get size(): THREE.Vector2 { return new THREE.Vector2(this.w, this.h) }
  setQuality(q: number): void { this.q = q; this.m.ao.defines.N = q > 1 ? 12 : 8; this.m.ao.needsUpdate = true; this.m.shafts.defines.N = q > 1 ? 26 : 14; this.m.shafts.needsUpdate = true; this.m.dof.defines.N = q > 1 ? 28 : 16; this.m.dof.needsUpdate = true; this.alloc() }
  resize(w: number, h: number): void { w = Math.max(16, Math.round(w)); h = Math.max(16, Math.round(h)); if (w === this.w && h === this.h) return; this.w = w; this.h = h; this.alloc() }

  private alloc(): void {
    this.free()
    const { w, h, q } = this
    const rt = (a: number, b: number, o: THREE.RenderTargetOptions = {}) => new THREE.WebGLRenderTarget(Math.max(1, Math.round(a)), Math.max(1, Math.round(b)), { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, ...o })
    const depth = new THREE.DepthTexture(w, h, THREE.UnsignedIntType); depth.minFilter = depth.magFilter = THREE.NearestFilter
    this.scene = rt(w, h, { depthBuffer: true, samples: q > 0 && w * h < 4.2e6 ? 4 : 2, depthTexture: depth })
    this.ldr = [rt(w, h)] // the two pictures for time lapse are made when they are first needed
    this.half = q > 0 ? [rt(w / 2, h / 2, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), rt(w / 2, h / 2, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), rt(w / 2, h / 2, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }), rt(w / 2, h / 2), rt(w / 2, h / 2)] : []
    this.mips = []
    for (let i = 1; i <= (q > 0 ? 6 : 5); i++) { this.mips.push(rt(w / 2 ** i, h / 2 ** i), rt(w / 2 ** i, h / 2 ** i)) }
    this.histOk = false
  }
  private free(): void { this.scene?.depthTexture?.dispose(); this.scene?.dispose(); for (const t of [...this.ldr, ...this.half, ...this.mips]) t.dispose() }

  private pass(name: string, to: THREE.WebGLRenderTarget | null, set: Record<string, unknown>): void {
    const m = this.m[name]
    for (const k in set) m.uniforms[k].value = set[k]
    this.tri.material = m
    this.r.setRenderTarget(to); this.r.render(this.tri as unknown as THREE.Scene, this.cam)
  }

  render(scene: THREE.Scene, cam: THREE.PerspectiveCamera, sun: THREE.DirectionalLight, s: PostState): void {
    const r = this.r, { w, h, q } = this
    r.setRenderTarget(this.scene); r.clear(); r.render(scene, cam)
    const depth = this.scene.depthTexture
    const D = { tDepth: depth, uInvProj: cam.projectionMatrixInverse, uNF: new THREE.Vector2(cam.near, cam.far) }
    const lo = new THREE.Vector2(1 / Math.round(w / 2), 1 / Math.round(h / 2))
    const useAO = q > 0, useSh = q > 0 && s.shafts > 0.001 && !!sun.shadow.map
    if (useAO) {
      this.pass('ao', this.half[0], { ...D, uPx: lo, uProjY: cam.projectionMatrix.elements[5] })
      this.pass('blur', this.half[1], { t: this.half[0].texture, uDir: new THREE.Vector2(lo.x, 0) })
      this.pass('blur', this.half[0], { t: this.half[1].texture, uDir: new THREE.Vector2(0, lo.y) })
    }
    if (useSh) {
      this.pass('shafts', this.half[2], { ...D, uInvView: cam.matrixWorld, uShadowM: sun.shadow.matrix, uEye: cam.position, tShadow: sun.shadow.map!.depthTexture, uTime: s.time })
      this.pass('blur', this.half[1], { t: this.half[2].texture, uDir: new THREE.Vector2(lo.x, 0) })
      this.pass('blur', this.half[2], { t: this.half[1].texture, uDir: new THREE.Vector2(0, lo.y) })
    }
    let cur = this.ldr[0]
    this.pass('compose', cur, { ...D, t: this.scene.texture, tAO: useAO ? this.half[0].texture : null, tSh: useSh ? this.half[2].texture : null, uLo: lo, uShaft: s.shafts, uUseAO: useAO ? 1 : 0, uUseSh: useSh ? 1 : 0, uStage: new THREE.Vector3(s.stage[0], s.focus + s.stage[1], s.focus + s.stage[2]) })
    this.vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)
    if (s.lapse > 0.001) {
      while (this.ldr.length < 3) this.ldr.push(new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: false }))
      const a = 1 + this.hist, b = 2 - this.hist
      const inv = this.vp.clone().invert()
      this.pass('accum', this.ldr[b], { ...D, t: cur.texture, tHist: this.ldr[a].texture, uInvVP: inv, uPrevVP: this.prevVP, uA: this.histOk ? THREE.MathUtils.lerp(1, 0.09, Math.pow(s.lapse, 0.35)) : 1 })
      this.hist = 1 - this.hist; this.histOk = true; cur = this.ldr[b]
    } else this.histOk = false
    this.prevVP.copy(this.vp)
    const useDof = q > 0 && s.aperture > 0.01
    if (useDof) {
      this.pass('coc', this.half[3], { ...D, t: cur.texture, uFocus: s.focus, uAp: s.aperture })
      this.pass('dof', this.half[4], { t: this.half[3].texture, uR: new THREE.Vector2((0.017 * h) / w, 0.017) })
    }
    let src: THREE.Texture = cur.texture, sw = w, sh = h
    const n = this.mips.length / 2
    for (let i = 0; i < n; i++) { this.pass('down', this.mips[i * 2], { t: src, uPx: new THREE.Vector2(1 / sw, 1 / sh), uFirst: i ? 0 : 1 }); src = this.mips[i * 2].texture; sw = this.mips[i * 2].width; sh = this.mips[i * 2].height }
    for (let i = n - 2; i >= 0; i--) { const t = this.mips[i * 2]; this.pass('up', this.mips[i * 2 + 1], { t: src, tB: t.texture, uPx: new THREE.Vector2(1 / sw, 1 / sh), uK: 0.92 }); src = this.mips[i * 2 + 1].texture; sw = t.width; sh = t.height }
    this.pass('final', null, { t: cur.texture, tDof: useDof ? this.half[4].texture : null, tBloom: src, uExp: s.exposure, uUseDof: useDof ? 1 : 0, uTime: s.time, uPx: new THREE.Vector2(1 / w, 1 / h) })
  }
  /** what the scene is drawn into */
  get target(): THREE.WebGLRenderTarget { return this.scene }
  /** meshes that carry every pass, for compiling ahead */
  variants(): THREE.Object3D[] { return Object.values(this.m).map((m) => new THREE.Mesh(this.tri.geometry, m)) }
  /** after a lost context */
  reset(): void { this.alloc() }
  dispose(): void { this.free(); for (const k in this.m) this.m[k].dispose(); this.tri.geometry.dispose() }
}
