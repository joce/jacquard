/// <reference types="node" />
/** Measures the mix the app really makes: node test/loudness.ts (needs the dev server on 5180). LUFS as in ITU-R BS.1770, mono. */
import { launch } from './browser.ts'
const b = await launch(), p = await b.newPage()
await p.goto('http://localhost:5180/audio/manifest.json') // the origin, without the app
const rows = await p.evaluate(async () => {
  const A = await import('/src/ui/audio.ts' as string), R = await import('/src/core/runtime.ts' as string)
  const SR = 48000, m = await (await fetch('/audio/manifest.json')).json()
  const dec = new OfflineAudioContext(1, 1, SR)
  const get = async (f: string) => dec.decodeAudioData(await (await fetch(`/audio/${f}`)).arrayBuffer())
  const shots: Record<string, { b: AudioBuffer[]; g: number }> = {}
  for (const [k, s] of Object.entries({ ...m.cues, ...m.ui }) as [string, any][]) shots[k] = { b: await Promise.all(s.files.map(get)), g: s.gain }
  const beds = { ambience: { b: await get(m.ambience.file), d: m.ambience }, music: { b: await get(m.music.file), d: m.music } }
  const db = (x: number) => +(20 * Math.log10(Math.max(1e-9, x))).toFixed(1)
  /** render, then peak and loudness: loudest 400 ms and mean over all */
  const render = async (secs: number, fill: (ac: OfflineAudioContext, out: AudioNode) => void) => {
    const ac = new OfflineAudioContext(1, secs * SR, SR), out = A.mixer(ac); fill(ac, out)
    const x = await ac.startRendering(), d = x.getChannelData(0)
    let peak = 0; for (const v of d) peak = Math.max(peak, Math.abs(v))
    const k = new OfflineAudioContext(1, secs * SR, SR), n = k.createBufferSource(); n.buffer = x
    n.connect(k.createIIRFilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585])).connect(k.createIIRFilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621])).connect(k.destination); n.start()
    const q = (await k.startRendering()).getChannelData(0), w = 0.4 * SR, sum = new Float64Array(q.length + 1)
    for (let i = 0; i < q.length; i++) sum[i + 1] = sum[i] + q[i] * q[i]
    const L = (e: number) => +(-0.691 + 10 * Math.log10(Math.max(1e-12, e))).toFixed(1)
    let top = 0; for (let i = 0; i + w < q.length; i += 480) top = Math.max(top, (sum[i + w] - sum[i]) / w)
    return { 'peak dBFS': db(peak), 'loudest 400 ms LUFS': L(top), 'mean LUFS': L(sum[q.length] / q.length) }
  }
  const bed = (k: 'ambience' | 'music') => (ac: OfflineAudioContext, out: AudioNode) => { const n = ac.createBufferSource(), g = ac.createGain(); n.buffer = beds[k].b; n.loop = true; n.loopStart = beds[k].d.loopStart; n.loopEnd = beds[k].d.loopEnd; g.gain.value = beds[k].d.gain * (k === 'music' ? A.MUSIC_TRIM : 1); n.connect(g).connect(out); n.start(0, beds[k].d.loopStart) }
  const loom = (rate: number, secs: number) => (ac: OfflineAudioContext, out: AudioNode) => {
    const last: Record<string, number> = {}
    for (let n = 0; n * 60 / rate < secs; n++) for (const c of R.CUES) {
      const t = (n + c.at) * 60 / rate; if (t >= secs) continue
      const s = shots[c.cue], q = A.plan(c.cue, rate, t, last[c.cue] ?? -1); if (!q) continue
      last[c.cue] = t; A.voice(ac, out, s.b[n % s.b.length], s.g, q, t)
    }
  }
  const out: Record<string, any> = {}
  for (const k of Object.keys(shots)) { const all = []; for (const x of shots[k].b) all.push(await render(2, (ac, o) => A.voice(ac, o, x, shots[k].g, { gain: 1, rate: 1, offset: 0, delay: 0 }, 0.1))); out[k] = all.sort((a, b) => b['loudest 400 ms LUFS'] - a['loudest 400 ms LUFS'])[0] }
  out['MUSIC alone'] = await render(60, bed('music')); out['ROOM alone'] = await render(16, bed('ambience'))
  for (const r of [36, 72, 120, 240, 600, 2400]) out[`loom at ${r}`] = await render(20, loom(r, 20))
  for (const r of [36, 2400]) out[`loom at ${r} + room + music`] = await render(30, (ac, o) => { loom(r, 30)(ac, o); bed('music')(ac, o); bed('ambience')(ac, o) })
  return out
})
console.table(rows)
await b.close()
