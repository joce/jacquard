"""Binding (French: liage): how a picture becomes cloth.

A picture punched as solid holes gives threads that lie loose across the whole
shape. These functions turn a picture into holes that are also a real weave.
Pure integer logic on small tables, so it ports line by line to TypeScript.

Conventions
-----------
* `holes[p][h]` : p = pick = card (0 = first card woven), h = hook (0-based).
  1 = hole = warp lifted = warp visible on the upper side.
* Pictures are given in the same order, so row 0 is the FIRST pick. Seen by the
  weaver the first pick is the lowest: flip an ordinary top-down image first.

The one idea: the tie table
---------------------------
An n-end satin puts one tie per thread every n picks, moved `step` threads for
each pick (step and n share no divisor, step != 1 and != n-1). For every point

    k    = (h - step * p) mod n            which of the n places of the satin
    rank = RANK[k]   (0 .. n-1)            0 for the tie, then the place one pick
                                           later on the same thread, and so on

"hole if rank < level" gives, for level = 1 .. n-1, a ladder of satins with
`level` threads in n on top:  1 = weft satin, n/2 = half and half, n-1 = warp
satin. The ladder is NESTED, therefore, for ANY picture whatever:

    rank 0   is a hole in every level   -> no weft float longer than n-1
    rank n-1 is a blank in every level  -> no warp float longer than n-1

and this is true along the threads and along the picks, and across the joins
too when hooks and cards are multiples of n. Point ties, and sizes that are not
multiples of n, need `limit_floats` afterwards.
"""
from __future__ import annotations

import numpy as np

N = 8
STEP = 3


def rank_table(n: int = N, step: int = STEP) -> list[int]:
    """RANK[k]: order in which the n places of the satin are filled.
    Going one pick up on the same thread changes k by -step."""
    rank = [0] * n
    k = 0
    for r in range(n):
        rank[k] = r
        k = (k - step) % n
    return rank


def rank_map(picks: int, hooks: int, n: int = N, step: int = STEP) -> np.ndarray:
    p = np.arange(picks)[:, None]
    h = np.arange(hooks)[None, :]
    return np.array(rank_table(n, step))[(h - step * p) % n]


def weave_levels(level, n: int = N, step: int = STEP) -> np.ndarray:
    """level[p][h] in 1..n-1 (threads out of n on top) -> holes."""
    level = np.clip(np.asarray(level), 1, n - 1)
    return (rank_map(*level.shape, n, step) < level).astype(np.uint8)


def damask(mask, n: int = N, step: int = STEP, figure: int | None = None, ground: int = 1,
           clean: bool = True, max_float: int = 9, tie: str = "straight") -> np.ndarray:
    """Two-tone cloth. mask 1 = figure (warp satin), 0 = ground (weft satin).
    clean: take away single tie points that touch the outline and make it look
    bitten, wherever the floats stay within max_float."""
    mask = np.asarray(mask).astype(bool)
    figure = n - 1 if figure is None else figure
    holes = weave_levels(np.where(mask, figure, ground), n, step)
    if clean:
        holes = clean_edges(holes, mask, max_float, tie)
    return limit_floats(holes, max_float, tie)


def shade_threshold(n: int = N, step: int = STEP) -> np.ndarray:
    """(2n x 2n) table of thresholds t = 4*rank + sub, sub = 0..3. `sub` spreads
    each step of the ladder over 4 neighbouring satin repeats, giving 4 times
    more greys without ever leaving two adjacent rungs."""
    p = np.arange(2 * n)[:, None]
    h = np.arange(2 * n)[None, :]
    sub = np.array([[0, 2], [3, 1]])[p // n, h // n]
    return 4 * rank_map(2 * n, 2 * n, n, step) + sub


def shaded(gray, levels: int = 13, n: int = N, step: int = STEP,
           max_float: int = 9, tie: str = "straight") -> np.ndarray:
    """Many-tone cloth, as in woven portraits. gray 0..1 (1 = warp colour).
    levels: number of different greys, 2 .. 4*(n-2)+1 (= 25 for n = 8)."""
    gray = np.clip(np.asarray(gray, dtype=np.float64), 0, 1)
    q = np.floor(gray * (levels - 1) + 0.5) / (levels - 1)      # 0..1 in `levels` steps
    t = 4 + np.floor(q * 4 * (n - 2) + 0.5).astype(int)         # 4 .. 4(n-1)
    P, H = gray.shape
    thr = shade_threshold(n, step)
    m = 2 * n
    holes = (thr[np.arange(P)[:, None] % m, np.arange(H)[None, :] % m] < t).astype(np.uint8)
    return limit_floats(holes, max_float, tie)


# ---------------------------------------------------------------- floats

def tie_order(hooks: int, tie: str = "straight") -> np.ndarray:
    """Hook index of each warp thread over one full repeat of the cloth."""
    if tie == "point" and hooks > 2:
        return np.concatenate([np.arange(hooks), np.arange(hooks - 2, 0, -1)])
    return np.arange(hooks)


def _run_at(seq: np.ndarray, i: int) -> tuple[int, int]:
    """Cells of the same value before and after i, on a closed ring."""
    n, v = len(seq), seq[i]
    a = 0
    while a < n - 1 and seq[(i - a - 1) % n] == v:
        a += 1
    b = 0
    while b < n - 1 - a and seq[(i + b + 1) % n] == v:
        b += 1
    return a, b


def runs(seq: np.ndarray) -> list[tuple[int, int]]:
    """Closed ring -> [(start, length)]; a constant ring gives one run."""
    n = len(seq)
    cut = np.flatnonzero(seq != np.roll(seq, 1))
    if len(cut) == 0:
        return [(0, n)]
    nxt = np.append(cut[1:], cut[0] + n)
    return [(int(a), int(b - a)) for a, b in zip(cut, nxt)]


def longest_floats(holes: np.ndarray, tie: str = "straight") -> dict:
    """Longest float for warp (along a thread) and weft (along a pick), on the
    upper and the under side, with all repeats joined on to each other."""
    holes = np.asarray(holes)
    out = {"warp_up": 0, "warp_down": 0, "weft_up": 0, "weft_down": 0}
    for col in holes.T:
        for s, l in runs(col):
            k = "warp_up" if col[s] else "warp_down"
            out[k] = max(out[k], l)
    for row in holes[:, tie_order(holes.shape[1], tie)]:
        for s, l in runs(row):
            k = "weft_down" if row[s] else "weft_up"
            out[k] = max(out[k], l)
    return out


def limit_floats(holes: np.ndarray, max_float: int = 9, tie: str = "straight",
                 passes: int = 40) -> np.ndarray:
    """Break every float longer than max_float by turning one point of it.
    Picks first, then threads, until nothing changes. In a long float the
    candidates are the points that leave both halves short enough; the one
    chosen makes the shortest new float the other way, then the most nearly
    central, then the first."""
    holes = np.array(holes, dtype=np.uint8)
    order = tie_order(holes.shape[1], tie)

    def fix(line_of, other_run, flip, count):
        changed = False
        for i in range(count):
            guard = 0
            while guard < 400:
                guard += 1
                seq = line_of(i)
                long = [(s, l) for s, l in runs(seq) if l > max_float]
                if not long or len(seq) <= max_float:
                    break
                s, l = long[0]
                lo, hi = max(0, l - 1 - max_float), min(l - 1, max_float)
                if lo > hi:                       # too long for one cut: start at one end
                    lo, hi = max_float - 3, max_float
                best = None
                for j in range(lo, hi + 1):
                    c = (s + j) % len(seq)
                    key = (other_run(i, c, seq[c]), abs(2 * j - (l - 1)), j)
                    if best is None or key < best[0]:
                        best = (key, c)
                flip(i, best[1])
                changed = True
        return changed

    def col_run_if_flipped(p, c, v):
        col = holes[:, order[c]].copy(); col[p] = 1 - v
        a, b = _run_at(col, p); return a + b + 1

    def row_run_if_flipped(h, p, v):
        row = holes[p].copy(); row[h] = 1 - v; row = row[order]
        a, b = _run_at(row, h); return a + b + 1

    def flip_row(p, c): holes[p, order[c]] ^= 1
    def flip_col(h, p): holes[p, h] ^= 1

    for _ in range(passes):
        a = fix(lambda p: holes[p, order], col_run_if_flipped, flip_row, holes.shape[0])
        b = fix(lambda h: holes[:, h], row_run_if_flipped, flip_col, holes.shape[1])
        if not a and not b:
            break
    return holes


def clean_edges(holes: np.ndarray, mask: np.ndarray, max_float: int = 9,
                tie: str = "straight") -> np.ndarray:
    """Remove tie points that touch the outline of a figure.
    A lone hole in the ground beside a figure makes a bump on its edge; a lone
    blank inside the figure at its edge makes a bite. Turn such a point back to
    the colour of its own area if all floats through it stay <= max_float.
    Points are visited pick by pick, hook by hook. (Neighbours wrap round.)"""
    holes = np.array(holes, dtype=np.uint8)
    mask = np.asarray(mask).astype(bool)
    order = tie_order(holes.shape[1], tie)
    wrong = holes.astype(bool) != mask
    edge = np.zeros_like(mask)
    for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
        edge |= np.roll(mask, d, ax) != mask
    for p, h in zip(*np.nonzero(wrong & edge)):
        holes[p, h] ^= 1
        a, b = _run_at(holes[:, h], int(p))
        c, d = _run_at(holes[p, order], int(h))
        if a + b + 1 > max_float or c + d + 1 > max_float:
            holes[p, h] ^= 1
    return holes
