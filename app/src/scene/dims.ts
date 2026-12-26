/** Sizes from shared/loom.json, converted to metres in three.js axes: x = weaver's right, y = up, z = towards the weaver. */
import LOOM from '../../../shared/loom.json'

const M = LOOM.machine
const L = LOOM.loom
export const MM = 0.001
export const ROWS = 8
export const COLS = 50
export const HOOKS = 400

/** machine origin: front face of the needle board, top of the rest board, middle of the columns */
export const MX = M.originWorld.x * MM
export const MY = M.originWorld.z * MM
export const MZ = -M.originWorld.yCentre * MM

export const COL_SPAN = (COLS - 1) * M.columnPitch + LOOM.columnGap
/** distance of a column (0-based) from column 1, in mm, with the gap for the lacing */
export const colOffset = (c: number): number => c * M.columnPitch + (c >= LOOM.columnGapAfter ? LOOM.columnGap : 0)
/** three.js z of the needle axis of a column. Column 0 is nearest the weaver. */
export const colZ = (c: number): number => MZ + (COL_SPAN / 2 - colOffset(c)) * MM
/** hooks stand this much nearer the weaver than their needle; the eye reaches round */
export const HOOK_DZ = 2.2 * MM
export const rowX = (r: number): number => MX + (M.hookRow1U + r * M.hookRowPitch) * MM
export const eyeY = (r: number): number => MY + (M.needleRow1V - r * M.needleRowPitch) * MM

export const CYL = {
  x: MX + M.cylinder.centreU * MM, y: MY + M.cylinder.centreV * MM, z: MZ,
  half: (M.cylinder.face / 2) * MM, pivot: M.cylinder.pivotAbove * MM, len: M.cylinder.length * MM,
}
export const CARD = { len: LOOM.card.length * MM, wid: LOOM.card.width * MM, thick: LOOM.card.thick * MM, draw: 59.6 * MM }

export const CLOTH_Y = L.clothLineZ * MM
export const MAIL_Y = L.mailRestZ * MM
export const MAIL_Z = -L.mailY * MM
export const COMBER_Y = L.comberZ * MM
export const LINGO_Y = L.lingoTopZ * MM
export const LINGO_LEN = L.lingoLength * MM
export const HARNESS_ROW = 9 * MM
/** row 0 (first in the card column) hangs nearest the weaver */
export const mailZ = (row: number): number => MAIL_Z + (3.5 - row) * HARNESS_ROW

export const PAL = LOOM.palette
export { LOOM, M as MACH, L as LM }

/** Places where the static model meets the generated parts (agreed with the model's author). */
export const layout = {
  breast: { y: 0.97, z: 0.42, r: 0.03 },
  clothBeam: { y: 0.8, z: 0.36, r: 0.075 },
  warpBeam: { y: 0.9, z: -1.75, r: 0.1 },
  lease: [{ y: 1.0, z: -0.8 }, { y: 1.0, z: -0.95 }],
  leaseR: 0.009,
  railY: 2.62, railX0: -0.52, railX1: -1.15, railZ: [-0.115, -0.585],
  /** late sun: direction the light travels */
  sun: [0.9, -0.2, -0.38] as [number, number, number],
  /** window opening in the left wall */
  window: { x: -2.6, y0: 0.9, y1: 3.7, z0: -0.2, z1: 1.3, cols: 3, rows: 6 },
  lamp: [0.55, 2.15, 0.35] as [number, number, number],
}
