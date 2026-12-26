/**
 * The interface between core (simulation, deck), ui (editor, HUD) and scene (three.js).
 * core and ui never import three. scene never touches the DOM outside its canvas and never edits a deck.
 */

/** Holes are stored one byte per column. High bit = row 1 (top). 1 = hole = warp up. */
/** Decks and cards are immutable: every edit makes new objects, so `===` tells whether a card changed. */
export interface Card { readonly holes: Uint8Array; readonly shuttle: number }
export interface Deck {
  name: string; about: string
  /** columns in use, 1..50; hooks in use H = columns * 8 */
  columns: number
  tie: 'straight' | 'point'
  /** how many times the figure repeats across the cloth */
  repeats: number
  warp: string
  shuttles: { name: string; color: string }[]
  /** set while the cards are exactly those of a ready-made pattern. Only such a set starts on cloth of its own pattern. */
  preset?: string
  /** any number of cards, at least 1. Must stay fast with 20 000. */
  cards: Card[]
}

/** One woven line, frozen when it was beaten in, so later edits to the deck never rewrite finished cloth. */
export interface WovenPick { holes: Uint8Array; shuttle: number; color: string; cardIndex: number }

export type ViewName =
  | 'loom'      // the whole loom in the workshop
  | 'weaver'    // from the bench: fell, shuttle, cloth
  | 'cards'     // card chain and cylinder
  | 'hooks'     // front section of the machine: needles, hooks, knives (cutaway)
  | 'shed'      // from the side, through the open shed
  | 'cloth'     // close over the finished cloth
  | 'free'      // orbit by the user
  | 'tour'      // slow automatic cuts between the above

/** Live state. The scene reads it once per frame; the ui subscribes to 'change' events. */
export interface LoomRuntime {
  readonly deck: Deck
  /** index of the card pressed at phase 0 of the current pick */
  readonly cardIndex: number
  /** the card that will be pressed next. From phase 0.60 on it is always (cardIndex + 1 + wound) mod length. */
  readonly nextCardIndex: number
  /** quarter turns of the prism wound by hand in this tread, signed, fractional while winding. The phase holds meanwhile. 0 at the start of a tread. */
  readonly wound: number
  /** quarter turns of the prism before this tread. chain + wound never jumps. */
  readonly chain: number
  /** a tread without shuttle, beat and take-up: how a weaver frees the prism to wind it to another card */
  readonly dry: boolean
  /** picks finished since the cloth was started, never reset by looping the deck */
  readonly pickCount: number
  /** 0..1 inside the pick, see cycle.ts */
  readonly phase: number
  readonly running: boolean
  /** picks per minute; hand speed is about 30 to 40, up to 2400 for time lapse (the sim may finish several picks per frame) */
  readonly speed: number
  /** finished cloth, newest last. Bounded history: see clothStart. */
  readonly cloth: { length: number; at(i: number): WovenPick }
  /** +1 when the shuttle flies to the weaver's right on this pick */
  readonly shuttleDir: 1 | -1
  /** which hooks card i raises: true = hole. hook is 0-based */
  hole(cardIndex: number, hook: number): boolean
  /** 0-based hook that drives a warp end (0-based from the weaver's left), with the current tie and repeats */
  hookOfEnd(end: number): number
  readonly ends: number
  /** selection of the pick in progress. Latched when the knives catch (phase about 0.06), so editing the deck never moves a lifted hook. */
  raised(hook: number): boolean
  /** colour of the shuttle of the pick in progress */
  readonly weftColor: string
  /** number of the oldest pick still in `cloth`: pickCount - cloth.length. Negative when cloth was on the loom before the first pick. */
  readonly clothStart: number
  /** mm between ends and between picks: min(720 / ends, 6). Cloth width = ends * threadPitch, centred. */
  readonly threadPitch: number
  /** cards touched by the last 'deck' event, as indices [from, to) in the new deck */
  readonly deckChange: { from: number; to: number }
  /** advance time; called once per animation frame by main.ts before scene.render */
  tick(dtSeconds: number): void
  on(event: 'pick' | 'change' | 'deck' | 'cloth-cleared', fn: () => void): () => void
  /** sound cues fire in time with the phase */
  on(event: 'cue', fn: (cue: SoundCue) => void): () => void
}
export type SoundCue = 'treadle' | 'griffe-up' | 'cylinder-turn' | 'shuttle' | 'beat' | 'griffe-down' | 'card-press'

export interface SceneApi {
  /** resolves when the first beautiful frame is ready; report 0..1 progress */
  load(canvas: HTMLCanvasElement, loom: LoomRuntime, onProgress: (f: number) => void): Promise<void>
  render(dtSeconds: number): void
  resize(width: number, height: number, dpr: number): void
  setView(view: ViewName): void
  readonly view: ViewName
  /** part of the canvas hidden by UI panels, in CSS px, so the camera can frame its subject in what is left */
  setInsets(i: { left: number; right: number; top: number; bottom: number }): void
  /** glow one hook and everything it drives (needle, cords, warp ends); null clears */
  highlightHook(hook: number | null): void
  /** fires when the user points at a hook, needle, cord, thread or card hole in 3D. card = the card pointed at, if it was one */
  onPick(fn: (hit: { hook: number; card?: number } | { part: string; card?: number } | null) => void): void
  /** labels for the main parts of the current view, positioned by the scene in CSS px each frame */
  labels(): { id: string; x: number; y: number; visible: boolean }[]
  setQuality(q: 'auto' | 'low' | 'medium' | 'high'): void
  /** show the cloth's underside */
  setClothFace(face: 'upper' | 'under'): void
  /** the graphics were lost (render does nothing meanwhile), or are back and complete again. May be registered before load(). */
  onContext(fn: (state: 'lost' | 'restored') => void): void
  /** one slow camera move over the machine, ending in the 'loom' view; anything the person does ends it */
  opening(): void
  dispose(): void
}
