"""Test vectors for a port of binding.py: shared/decks/binding-vectors.json"""
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
from binding import damask, limit_floats, longest_floats, rank_table, shade_threshold, shaded  # noqa: E402
from deck import DECKS  # noqa: E402


def lines(a):
    return ["".join(str(int(v)) for v in r) for r in a]


def main():
    y, x = np.mgrid[0:16, 0:16]
    disc = (x - 7.5) ** 2 + (y - 7.5) ** 2 < 36
    ramp = np.round(np.clip((x + 2 * y) / 45, 0, 1), 3)
    y, x = np.mgrid[0:20, 0:24]
    lozenge = np.abs(x - 23) + np.abs(y - 9.5) < 9.2       # half a lozenge on the turning thread
    v = []
    a = dict(n=8, step=3, figure=7, ground=1, clean=True, max_float=9, tie="straight")
    v.append(dict(name="disc", function="damask", params=a, input=lines(disc), holes=lines(damask(disc, **a))))
    b = dict(levels=13, n=8, step=3, max_float=9, tie="straight")
    v.append(dict(name="ramp", function="shaded", params=b, input=ramp.tolist(), holes=lines(shaded(ramp, **b))))
    c = dict(n=8, step=5, figure=7, ground=1, clean=True, max_float=9, tie="point")
    v.append(dict(name="lozenge, point tie, picks not a multiple of 8", function="damask", params=c,
                  input=lines(lozenge), holes=lines(damask(lozenge, **c))))
    d = dict(max_float=5, tie="straight")
    solid = np.zeros((12, 16), int); solid[2:10, 3:14] = 1
    v.append(dict(name="solid block, repair only", function="limit_floats", params=dict(d, passes=40),
                  input=lines(solid), holes=lines(limit_floats(solid, **d))))
    for t in v:
        h = np.array([[int(ch) for ch in r] for r in t["holes"]])
        t["longest"] = longest_floats(h, t["params"]["tie"])
    out = {"_doc": "input[p][h] and holes[p][h]: line 0 = pick 1 = the BOTTOM line of the picture, character 0 = hook 1. "
                   "Masks and holes are strings of 0/1, greys are numbers 0..1. Made by film/patterns/vectors.py from binding.py.",
           "rank_table": {"8,3": rank_table(8, 3), "8,5": rank_table(8, 5), "5,2": rank_table(5, 2)},
           "shade_threshold_8_3": shade_threshold(8, 3).tolist(), "vectors": v}
    f = DECKS / "binding-vectors.json"
    f.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    for t in v:
        print(t["name"], t["longest"])


if __name__ == "__main__":
    main()
