/**
 * The selvage: a few warp threads more at each edge of the cloth that always weave plain, whatever the cards say. They hold the turns of
 * the weft. They are no part of the pattern: the deck, its holes, `ends` and every number shown leave them out.
 * They hang from a spare row of eight hooks behind the fifty that the cards rule; machines of this size had one for this purpose.
 *
 * Edge threads are counted on from the pattern: -1, -2, .. to the weaver's left, ends, ends + 1, .. to the right.
 */

/** column of the spare hooks, 0-based: the one after the last that a card can reach */
export const SPARE_COLUMN = 50
/** threads at each edge: two thick ones, or a narrow band of fine silk */
export const edgeThreads = (pitchMm: number): number => (pitchMm >= 2.5 ? 2 : Math.max(2, Math.min(12, 2 * Math.floor(4 / pitchMm))))

const mod = (a: number, n: number): number => ((a % n) + n) % n
/**
 * Is edge thread i up in line k? k is the running count of picks (LoomRuntime.pickCount), not the number of a card: a chain with an odd
 * number of cards would otherwise lift the same threads twice where its last card meets the first.
 */
export const edgeUp = (i: number, k: number): boolean => mod(i + k, 2) === 0
/** the spare hook (row in its column, 0..7) that lifts edge thread i. `lastHook` = hook of the last pattern thread, so that the rows of the harness run on without a gap */
export const edgeRow = (i: number, ends: number, lastHook: number): number => (i < 0 ? mod(i, 8) : ((lastHook & 7) + 1 + i - ends) & 7)
/** is the spare hook in this row up in line k? The same answer as edgeUp for every thread it holds. */
export const spareUp = (row: number, k: number): boolean => edgeUp(row, k)
/** +1 when the shuttle flew to the weaver's right in line k. There the weft turns round the outermost thread into line k + 1. */
export const pickDir = (k: number): 1 | -1 => (mod(k, 2) ? -1 : 1)
