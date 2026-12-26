/** All explanations in one place, in plain words. */
import type { ViewName } from '../core/contract'

export const VIEWS: { id: ViewName; name: string; about: string }[] = [
  { id: 'loom', name: 'Loom', about: 'The whole loom in its workshop' },
  { id: 'weaver', name: 'Weaver', about: 'What the weaver sees: shuttle, reed and new cloth' },
  { id: 'cards', name: 'Cards', about: 'The chain of cards and the block that turns them' },
  { id: 'hooks', name: 'Hooks', about: 'Inside the machine: needles read the card and choose the hooks' },
  { id: 'shed', name: 'Shed', about: 'From the side: raised threads above, the others below, the shuttle between' },
  { id: 'cloth', name: 'Cloth', about: 'Close to the finished cloth' },
  { id: 'free', name: 'Free', about: 'Drag to turn, scroll or pinch to come closer' },
  { id: 'tour', name: 'Tour', about: 'A slow tour of all the views' },
]

/** The pick in stages. `at` = phase where the stage begins. */
export const STAGES: { at: number; name: string; say: (c: { card: number; next: number; up: number; down: number; hold: boolean; dry: boolean }) => string }[] = [
  { at: 0, name: 'Choose', say: c => `Card ${c.card} is pressed against the needles. Where it has a hole, the needle slips through and its hook stays over its blade. Where it has none, the card pushes the needle back, and the needle tilts its hook off the blade.` },
  { at: 0.05, name: 'Lift', say: c => `The foot goes down and a frame of blades rises. It lifts the hooks that were left in place, with their threads: ${c.up} up, ${c.down} down. Meanwhile the block of cards swings away and turns to the next card.` },
  { at: 0.34, name: 'Shuttle', say: c => c.dry ? 'The weaver treads once without throwing the shuttle, only to swing the block of cards free. No line is woven.' : c.hold
    ? 'The threads have parted. This gap is called the shed. The shuttle has crossed it. Let go to close the threads and beat the new line in.'
    : 'The threads have parted. This gap is called the shed. The shuttle carries the coloured thread across: under the raised threads, over the others.' },
  { at: 0.6, name: 'Beat', say: c => c.dry ? 'The foot comes up and the threads fall. Nothing is beaten in, for no thread was laid.'
    : 'The foot comes up and the threads fall. The comb, called the reed, swings forward and beats the new line in. A real weaver does this, and throws the shuttle, by hand.' },
  { at: 0.8, name: 'Next', say: c => `The block of cards swings back without turning and presses card ${c.next} against the needles, ready for the next line.` },
]
export const stageOf = (p: number): number => { let i = 0; while (i < STAGES.length - 1 && p >= STAGES[i + 1].at) i++; return i }

/** while the chain is wound to a chosen card */
export const WINDING = { name: 'Wind the cards', say: (card: number): string => `The weaver turns the block by hand to the card you chose. Card ${card} comes next.` }
export const HAND_WORK = 'On the real loom the weaver throws the shuttle and swings the reed by hand. Jacquard’s machine only chooses the threads. Here the loom does the hand work for you.'

/** Names and one-line explanations of the parts, for labels and pointing in 3D. */
export const PARTS: Record<string, [name: string, what: string]> = {
  card: ['Card', 'One card is one line of the cloth. A hole means: lift this thread.'],
  cylinder: ['Card cylinder', 'A square block that presses each card against the needles, then turns a quarter.'],
  batten: ['Card frame', 'Swings the card cylinder towards the needles and away again.'],
  catch: ['Catch', 'Holds one edge of the cylinder as it swings out, and so makes it turn.'],
  hammer: ['Hammer', 'Presses on the cylinder so that it stops square.'],
  needle: ['Needle', 'Feels one place on the card. Each needle holds one hook.'],
  'needle-board': ['Needle board', 'Keeps the needles in line with the holes.'],
  'spring-box': ['Spring box', 'Small brass springs push the needles back when the card leaves.'],
  hook: ['Hook', 'Upright: it will be lifted. Pushed aside: it stays down.'],
  knife: ['Blade', 'Rises and catches every hook that stands upright.'],
  griffe: ['Griffe', 'The frame of eight blades. The weaver’s foot lifts it.'],
  'rest-board': ['Rest board', 'The hooks stand on this board until they are lifted.'],
  cord: ['Cords', 'Each hook pulls one cord for every thread it lifts.'],
  'comber-board': ['Comber board', 'Spreads the cords, so each reaches its own thread.'],
  mail: ['Eye', 'A small eye of glass. One warp thread runs through it.'],
  weight: ['Weights', 'Pull the threads down again. No spring is needed.'],
  warp: ['Warp', 'The threads that run along the cloth. The cards decide which of them rise.'],
  'warp-beam': ['Warp beam', 'The roller that holds the unwoven warp.'],
  'lease-rods': ['Lease rods', 'Keep the threads in order.'],
  shed: ['Shed', 'The gap between raised and lowered threads. The shuttle flies through it.'],
  reed: ['Reed', 'A comb of thin steel. The weaver swings it by hand to beat each new line into the cloth.'],
  shuttle: ['Shuttle', 'Carries the coloured thread, the weft, from side to side. The weaver throws it by hand.'],
  fell: ['Edge of the cloth', 'Here the newest line joins the cloth.'],
  cloth: ['Cloth', 'Where a warp thread was raised you see the warp colour; where it stayed down, the shuttle’s colour.'],
  'cloth-beam': ['Cloth beam', 'The roller that winds up the finished cloth.'],
  treadle: ['Treadle', 'The only thing the weaver’s foot has to press.'],
  rope: ['Rope', 'Joins the treadle to the blades at the top.'],
}

/** The hand slider gives every stage the same room, though some take longer than others. */
export function stageToPhase(u: number): number {
  const n = STAGES.length, i = Math.min(n - 1, Math.floor(u * n)), end = STAGES[i + 1]?.at ?? 1
  return STAGES[i].at + (end - STAGES[i].at) * (u * n - i)
}
export function phaseToStage(p: number): number {
  const i = stageOf(p), end = STAGES[i + 1]?.at ?? 1
  return (i + (p - STAGES[i].at) / (end - STAGES[i].at)) / STAGES.length
}
