"""The teaching flower: 24 hooks x 24 cards, drawn square by square."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from binding import clean_edges, damask, limit_floats, weave_levels  # noqa: E402
from deck import check, write_deck  # noqa: E402

# '#' petal, leaf, stem; '.' ground; first line = top = last card
ART = """
........................
.........###.###........
........#########.......
........####.####.......
....###.####.####.###...
...######.##.##.######..
...########...########..
...#######..#..#######..
....#####..###..#####...
.......#..#####..#......
....#####..###..#####...
...#######..#..#######..
...########...########..
...######.##.##.######..
....###.####.####.###...
........####.####.......
........#########.......
.........###.###........
............#...........
.####.......#......####.
.#######....#...#######.
..#######...#..#######..
....######..#.######....
.......####.#.####......
"""


def grid(art):
    a = np.array([[c == "#" for c in l] for l in art.strip().splitlines()])
    return a[::-1]


def main():
    m = grid(ART)
    assert m.shape == (24, 24), m.shape
    holes = damask(m, step=5)
    f = write_deck("little-flower", "Little flower",
                   "Three columns of holes, 24 cards, one flower: small enough to follow every hole to its thread.",
                   holes, repeats=8)
    print(check(f)[1])


if __name__ == "__main__":
    main()
