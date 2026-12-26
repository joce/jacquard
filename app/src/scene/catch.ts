/** The catch rides on whichever bar of the lantern is under its nose: port of film/loomlib/linkage.py catch_lift(). Millimetres. */
import { CATCH_AT, cylinderAngle, cylinderTravel, griffe, HALF_FACE } from '../core/cycle'
import { MACH } from './dims'

const U0 = MACH.cylinder.centreU, V0 = MACH.cylinder.centreV, PIV = MACH.cylinder.pivotAbove
const HOLD_U = U0 - HALF_FACE - CATCH_AT, DEPTH = 8, PIVOT_U = 34

function bar(k: number, travel: number, angle: number): [number, number] {
  const th = Math.asin(travel / PIV), a = ((135 - 90 * k - angle) * Math.PI) / 180, R = HALF_FACE * Math.SQRT2
  const x = R * Math.cos(a), y = -PIV + R * Math.sin(a), c = Math.cos(th), s = Math.sin(th)
  return [U0 + x * c + y * s, V0 + PIV - x * s + y * c]
}
export function catchLift(p: number): number {
  const t = cylinderTravel(griffe(p)), an = cylinderAngle(p), rest = V0 + HALF_FACE
  if (p < 0.5) return t > CATCH_AT ? Math.max(0, bar(0, t, an)[1] - rest) : 0
  let lift = 0
  for (let k = 0; k < 4; k++) {
    const [u, v] = bar(k, t, an), x = u - HOLD_U, top = v - rest
    if (top < -20 || x < -17) continue
    lift = Math.max(lift, x < 0 ? top + DEPTH * Math.min(1, (x + 17) / 9) : x < 2.2 ? top + DEPTH * (1 - x / 2.2) : top)
  }
  return Math.max(0, lift)
}
/** radians; the nose points outwards (-x) and lifts */
export const catchAngle = (p: number): number => Math.asin(Math.min(0.9, catchLift(p) / (PIVOT_U - HOLD_U)))
