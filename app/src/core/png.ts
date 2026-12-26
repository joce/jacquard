/** Writes an indexed PNG line by line, so a cloth of any length can be saved (a canvas stops at about 16 000 to 65 000 lines). */
import type { Indexed } from './cloth'

const CRC = new Uint32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c })
function crc(b: Uint8Array): number {
  let c = 0xffffffff
  for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}
function chunk(type: string, data: Uint8Array): Uint8Array {
  const out = new Uint8Array(12 + data.length), v = new DataView(out.buffer)
  v.setUint32(0, data.length)
  for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i)
  out.set(data, 8)
  v.setUint32(8 + data.length, crc(out.subarray(4, 8 + data.length)))
  return out
}

export async function encodePng(img: Indexed, onProgress?: (f: number) => void): Promise<Blob> {
  const bits = img.palette.length <= 4 ? 2 : img.palette.length <= 16 ? 4 : 8
  const per = 8 / bits, line = Math.ceil(img.width / per)
  const head = new Uint8Array(13), v = new DataView(head.buffer)
  v.setUint32(0, img.width); v.setUint32(4, img.height); head[8] = bits; head[9] = 3
  let y = 0
  const lines = 256
  const source = new ReadableStream<Uint8Array>({
    async pull(c) {
      if (y >= img.height) { c.close(); return }
      const n = Math.min(lines, img.height - y), out = new Uint8Array(n * (line + 1))
      for (let j = 0; j < n; j++, y++) {
        const row = img.row(y), at = j * (line + 1) + 1
        if (bits === 8) out.set(row, at)
        else for (let x = 0; x < img.width; x++) out[at + Math.floor(x / per)] |= row[x] << (8 - bits - (x % per) * bits)
      }
      onProgress?.(y / img.height)
      c.enqueue(out)
      await new Promise(r => setTimeout(r)) // let the loom keep moving
    },
  }, { highWaterMark: 0 })
  const idat = new Uint8Array(await new Response(source.pipeThrough(new CompressionStream('deflate') as unknown as ReadableWritablePair<Uint8Array, Uint8Array>)).arrayBuffer())
  const parts = [Uint8Array.of(137, 80, 78, 71, 13, 10, 26, 10), chunk('IHDR', head), chunk('PLTE', Uint8Array.from(img.palette.flat())), chunk('IDAT', idat), chunk('IEND', new Uint8Array())]
  return new Blob(parts as BlobPart[], { type: 'image/png' })
}
