"""Checks the kinematics against docs/MECHANISM.md. Run: uv run python -m loomlib.test_cycle"""
import math
from loomlib.cycle import (cylinder_angle, cylinder_travel, griffe, hook_state, reed, shuttle, vectors, HALF_FACE, STROKE)

N = 4000
P = [i / N for i in range(N + 1)]


def near(a, b, tol, what):
    assert abs(a - b) <= tol, f"{what}: {a} vs {b}"


# table 4d: phase -> griffe height
for p, h in [(0, 0), (.05, 6), (.08, 15), (.12, 27), (.18, 52), (.25, 80), (.34, 96), (.60, 96), (.68, 80), (.75, 48), (.81, 22), (.83, 15), (.90, 0)]:
    near(griffe(p), h, 2.0, f"griffe({p})")
# exact turning law
near(cylinder_angle(next(p for p in P if cylinder_travel(griffe(p)) >= 46)), 45, .6, "45 deg at s=46")
# never turns while touching the needles or on the way in
for p in P:
    s, a = cylinder_travel(griffe(p)), cylinder_angle(p)
    if 0 < a < 90:
        assert p < .34 and s >= 15
        # nearest corner of the turning prism must clear the needle points (9 mm in front of the pressed face)
        r = math.radians(a)
        reach = HALF_FACE * (math.cos(r) + math.sin(r)) - HALF_FACE
        assert s - reach > 9, f"prism hits points at p={p}: clearance {s-reach-9:.2f}"
# continuity of everything
for r in range(1, 9):
    for x in (0, 1):
        for y in (0, 1):
            prev = hook_state(0, r, x, y)
            for p in P[1:]:
                cur = hook_state(p, r, x, y)
                for k in cur:
                    assert abs(cur[k] - prev[k]) < 1.2, f"jump in {k} row {r} hole {x} next {y} p={p}: {prev[k]} -> {cur[k]}"
                prev = cur
            # end of this pick must equal the start of the next
            a, b = hook_state(1, r, x, y), hook_state(0, r, y, 1)
            for k in a:
                near(a[k], b[k], 1e-6, f"loop closure {k}")
    assert hook_state(.45, r, 1, 0)["lift"] == STROKE - 6 and hook_state(.45, r, 0, 1)["lift"] == 0
near(hook_state(0, 1, 0, 0)["head"], 10.8, .1, "head row 1"); near(hook_state(0, 8, 0, 0)["head"], 12.9, .1, "head row 8")
# the shuttle only flies through an open shed with the reed back, and has left before the reed moves
for p in P:
    if 0 < shuttle(p) < 1:
        assert griffe(p) == STROKE and reed(p) == 230
near(reed(.75), 0, 1e-9, "beat-up"); assert len(vectors()) == 200
print("cycle ok")
