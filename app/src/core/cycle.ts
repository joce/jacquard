/**
 * Kinematics of one pick: exact port of film/loomlib/cycle.py, proven against shared/cycle-vectors.json.
 * Phase p runs 0..1 over one pick. Card N is pressed at p = 0; card N+1 is pressed by p = 1.
 * Lengths in mm, angles in degrees.
 */
import LOOM from '../../../shared/loom.json'

const M = LOOM.machine
export const STROKE = M.griffeStroke
export const IDLE = M.idleLift
export const HOOK = M.hookHeight
export const TRAVEL = M.cylinder.travel
export const HALF_FACE = M.cylinder.face / 2
export const NEEDLE_TRAVEL = M.needleTravel
/** cylinder travel at which the fixed catch takes hold */
export const CATCH_AT = 15
/** quarter turn complete */
export const TURNED_AT = CATCH_AT + 2 * HALF_FACE
const REED_BACK = LOOM.loom.reedBack
const DEG = 180 / Math.PI

export const clamp01 = (x: number): number => (x < 0 ? 0 : x > 1 ? 1 : x)

export function smooth(a: number, b: number, x: number): number {
  const t = clamp01((x - a) / (b - a))
  return t * t * (3 - 2 * t)
}

/** Height of the griffe above its lowest point. */
export const griffe = (p: number): number => STROKE * (p < 0.47 ? smooth(0, 0.34, p) : 1 - smooth(0.6, 0.9, p))

export const rising = (p: number): boolean => p < 0.47

/** Outward travel of the cylinder, set by the swan-neck groove. */
export function cylinderTravel(h: number): number {
  let t = clamp01((h - 15) / 65)
  const k = 0.08
  if (t < k) t = (t * t) / (2 * k * (1 - k))
  else if (t > 1 - k) t = 1 - (1 - t) ** 2 / (2 * k * (1 - k))
  else t = (t - k / 2) / (1 - k)
  return TRAVEL * t
}

/** 0..90: turn done since card N was pressed. Turns only on the way out. */
export function cylinderAngle(p: number): number {
  if (!rising(p)) return 90
  const s = cylinderTravel(griffe(p))
  if (s <= CATCH_AT) return 0
  if (s >= TURNED_AT) return 90
  const c = (HALF_FACE - (s - CATCH_AT)) / (HALF_FACE * Math.SQRT2)
  return Math.acos(c) * DEG - 45
}

/** How far the corner pushes the hammer up while the prism turns. */
export function hammerLift(angle: number): number {
  const a = (angle % 90) / DEG
  return HALF_FACE * (Math.cos(a) + Math.sin(a) - 1)
}

/** Height of needle row 1 (top) .. 8 (bottom) above the rest board. */
export const needleEyeV = (row: number): number => M.needleRow1V - (row - 1) * M.needleRowPitch

export interface HookState { lift: number; head: number; tilt: number; needle: number }

/** Lift, head push, tilt and needle push of one hook. row 1 = nearest the cylinder = top needle. */
export function hookState(p: number, row: number, hole: boolean, nextHole: boolean): HookState {
  const h = griffe(p)
  const s = cylinderTravel(h)
  const up = rising(p)
  const now = up ? hole : nextHole // the card that is facing the needles
  const needle = now ? 0 : Math.max(0, NEEDLE_TRAVEL - s)
  const ratio = HOOK / needleEyeV(row)
  let head = needle * ratio
  let lift = 0
  if (hole) {
    lift = Math.max(0, h - IDLE)
    // a blank arriving early pushes the hook off the knife: it drops the last few mm
    if (!up) lift *= 1 - smooth(0.6 * NEEDLE_TRAVEL, NEEDLE_TRAVEL, needle)
  } else if (h > 6.5 && h < 24) {
    // the leaning face of the passing knife nudges the head aside, then it springs over
    head = Math.max(head, h >= 8 ? (6 * (24 - h)) / 16 : (6 * (h - 6.5)) / 1.5)
  }
  return { lift, head, tilt: Math.atan2(head, HOOK) * DEG, needle: head / ratio }
}

/** Distance of the reed from the fell. */
export function reed(p: number): number {
  if (p < 0.5) return REED_BACK * smooth(0.05, 0.34, p)
  const t = clamp01((p - 0.6) / 0.15)
  return REED_BACK * (1 - t * t * (2 - t)) // released, accelerating into the beat
}

/** 0..1 across the race; direction alternates with the pick. */
export const shuttle = (p: number): number => smooth(0.38, 0.55, p)

/** 0..1: share of one pick's advance done by the regulator. */
export const takeup = (p: number): number => smooth(0.05, 0.34, p)

/** 0..1: 1 = foot fully down. */
export const treadle = (p: number): number => griffe(p) / STROKE

export interface Frame {
  p: number; griffe: number; cylTravel: number; cylAngle: number; hammer: number; battenDeg: number
  reed: number; shuttle: number; takeup: number; treadle: number; topShaftDeg: number
}

export function frame(p: number): Frame {
  const h = griffe(p)
  const s = cylinderTravel(h)
  const a = cylinderAngle(p)
  return {
    p, griffe: h, cylTravel: s, cylAngle: a, hammer: hammerLift(a),
    battenDeg: Math.asin(s / M.cylinder.pivotAbove) * DEG,
    reed: reed(p), shuttle: shuttle(p), takeup: takeup(p), treadle: treadle(p),
    topShaftDeg: (h / M.topShaft.drumRadius) * DEG,
  }
}
