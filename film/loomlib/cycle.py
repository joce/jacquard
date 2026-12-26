"""Kinematics of one pick. Pure Python, no bpy: the film and the app must agree on this.

phase p runs 0..1 over one pick. Card N is pressed at p = 0; card N+1 is pressed by p = 1.
Lengths in mm, angles in degrees. Source: docs/MECHANISM.md sections 4d, 10a, 10b.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

LOOM = json.loads((Path(__file__).resolve().parents[2] / "shared" / "loom.json").read_text("utf-8"))
_M = LOOM["machine"]
STROKE = _M["griffeStroke"]
IDLE = _M["idleLift"]
HOOK = _M["hookHeight"]
TRAVEL = _M["cylinder"]["travel"]
HALF_FACE = _M["cylinder"]["face"] / 2
NEEDLE_TRAVEL = _M["needleTravel"]
CATCH_AT = 15.0  # cylinder travel at which the fixed catch takes hold
TURNED_AT = CATCH_AT + 2 * HALF_FACE  # quarter turn complete


def clamp01(x: float) -> float:
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smooth(a: float, b: float, x: float) -> float:
    t = clamp01((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def griffe(p: float) -> float:
    """Height of the griffe above its lowest point."""
    return STROKE * (smooth(0.0, 0.34, p) if p < 0.47 else 1 - smooth(0.60, 0.90, p))


def rising(p: float) -> bool:
    return p < 0.47


def cylinder_travel(h: float) -> float:
    """Outward travel of the cylinder, set by the swan-neck groove."""
    t = clamp01((h - 15) / 65)
    k = 0.08  # rounded corners of the groove
    if t < k:
        t = t * t / (2 * k * (1 - k))
    elif t > 1 - k:
        t = 1 - (1 - t) ** 2 / (2 * k * (1 - k))
    else:
        t = (t - k / 2) / (1 - k)
    return TRAVEL * t


def cylinder_angle(p: float) -> float:
    """0..90: turn done since card N was pressed. Turns only on the way out."""
    if not rising(p):
        return 90.0
    s = cylinder_travel(griffe(p))
    if s <= CATCH_AT:
        return 0.0
    if s >= TURNED_AT:
        return 90.0
    c = (HALF_FACE - (s - CATCH_AT)) / (HALF_FACE * math.sqrt(2))
    return math.degrees(math.acos(c)) - 45.0


def hammer_lift(angle: float) -> float:
    """How far the corner pushes the hammer up while the prism turns."""
    a = math.radians(angle % 90)
    return HALF_FACE * (math.cos(a) + math.sin(a) - 1)


def needle_eye_v(row: int) -> float:
    """Height of needle row 1 (top) .. 8 (bottom) above the rest board."""
    return _M["needleRow1V"] - (row - 1) * _M["needleRowPitch"]


def hook_state(p: float, row: int, hole: bool, next_hole: bool) -> dict:
    """lift, head push, tilt and needle push of one hook. row 1 = nearest the cylinder = top needle."""
    h = griffe(p)
    s = cylinder_travel(h)
    now = hole if rising(p) else next_hole  # the card that is facing the needles
    needle = 0.0 if now else max(0.0, NEEDLE_TRAVEL - s)
    ratio = HOOK / needle_eye_v(row)
    head = needle * ratio
    lift = 0.0
    if hole:
        lift = max(0.0, h - IDLE)
        if not rising(p):  # a blank arriving early pushes the hook off the knife: it drops the last few mm
            lift *= 1 - smooth(0.6 * NEEDLE_TRAVEL, NEEDLE_TRAVEL, needle)
    elif 6.5 < h < 24:  # the leaning face of the passing knife nudges the head aside, then it springs over
        nudge = 6 * (24 - h) / 16 if h >= 8 else 6 * (h - 6.5) / 1.5
        head = max(head, nudge)
    return {
        "lift": lift,
        "head": head,
        "tilt": math.degrees(math.atan2(head, HOOK)),
        "needle": head / ratio,
    }


def reed(p: float) -> float:
    """Distance of the reed from the fell."""
    back = LOOM["loom"]["reedBack"]
    if p < 0.5:
        return back * smooth(0.05, 0.34, p)
    t = clamp01((p - 0.60) / 0.15)
    return back * (1 - t * t * (2 - t))  # released, accelerating into the beat


def shuttle(p: float) -> float:
    """0..1 across the race; direction alternates with the pick."""
    return smooth(0.38, 0.55, p)


def takeup(p: float) -> float:
    """0..1: share of one pick's advance done by the regulator."""
    return smooth(0.05, 0.34, p)


def treadle(p: float) -> float:
    """0..1: 1 = foot fully down."""
    return griffe(p) / STROKE


def frame(p: float) -> dict:
    h = griffe(p)
    s = cylinder_travel(h)
    a = cylinder_angle(p)
    return {
        "p": p, "griffe": h, "cylTravel": s, "cylAngle": a, "hammer": hammer_lift(a),
        "battenDeg": math.degrees(math.asin(s / _M["cylinder"]["pivotAbove"])),
        "reed": reed(p), "shuttle": shuttle(p), "takeup": takeup(p), "treadle": treadle(p),
        "topShaftDeg": math.degrees(h / _M["topShaft"]["drumRadius"]),
    }


def vectors(n: int = 200) -> list[dict]:
    out = []
    for i in range(n):
        f = frame(i / n)
        f["hooks"] = [
            {"row": r, "hole": x, "next": y, **hook_state(i / n, r, x, y)}
            for r in (1, 4, 8) for x in (False, True) for y in (False, True)
        ]
        out.append(f)
    return out


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[2] / "shared" / "cycle-vectors.json"
    path.write_text(json.dumps(vectors(), separators=(",", ":")), "utf-8")
    print("wrote", path)
