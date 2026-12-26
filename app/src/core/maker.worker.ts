/** Turns pixels into holes away from the page, so that it never stands still. */
import { autoThreshold, grayFromRgba, pictureToGrid, type PictureOptions } from './picture'

export interface MakeJob { id: number; rgba: ArrayBuffer; w: number; h: number; columns: number; findThreshold: boolean; options: PictureOptions }
export interface MakeDone { id: number; holes: ArrayBuffer; cards: number; threshold: number }

const port = self as unknown as { onmessage: ((e: MessageEvent<MakeJob>) => void) | null; postMessage(m: MakeDone, t: Transferable[]): void }
port.onmessage = e => {
  const { id, rgba, w, h, columns, findThreshold, options } = e.data
  const gray = grayFromRgba(new Uint8ClampedArray(rgba), w, h)
  const threshold = findThreshold ? autoThreshold(gray) : options.threshold
  const g = pictureToGrid(gray, { ...options, threshold })
  const holes = new Uint8Array(h * columns)
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (g.data[y * w + x]) holes[y * columns + (x >> 3)] |= 0x80 >> (x & 7)
  port.postMessage({ id, holes: holes.buffer, cards: h, threshold }, [holes.buffer])
}
