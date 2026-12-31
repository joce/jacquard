"""Derived positions, in METRES, Blender world axes (+X weaver's right, +Y back, +Z up).

Everything starts from shared/loom.json. Pure numpy, no bpy.
Machine-local frame (u, v, w): u towards the springs (+X), v up from the rest board (+Z), w along the columns (+Y).
"""
from __future__ import annotations
import math
import numpy as np
from .cycle import LOOM

MM = 0.001
_M, _L, _C = LOOM["machine"], LOOM["loom"], LOOM["card"]
ROWS, COLS = 8, LOOM["columns"]

# machine frame origin
OX, OY, OZ = _M["originWorld"]["x"] * MM, _M["originWorld"]["yCentre"] * MM, _M["originWorld"]["z"] * MM


def world(u, v, w):
    """machine-local millimetres -> world metres"""
    return np.stack(np.broadcast_arrays(OX + np.asarray(u) * MM, OY + np.asarray(w) * MM, OZ + np.asarray(v) * MM), -1)


HOOK_SIDE = 2.2  # mm: a hook stands this much nearer the weaver than its needle


def col_w(c):
    """w (mm) of the needle / card-hole axis of column c = 1..50."""
    c = np.asarray(c, float)
    return (c - 1) * _M["columnPitch"] + np.where(c > LOOM["columnGapAfter"], LOOM["columnGap"], 0.0) - 174.825


def row_u(r):
    return _M["hookRow1U"] + (np.asarray(r, float) - 1) * _M["hookRowPitch"]


def row_v(r):
    return _M["needleRow1V"] - (np.asarray(r, float) - 1) * _M["needleRowPitch"]


HALF_CARD = _M["cylinder"]["face"] / 2          # 31: outer face of a card on the prism
CARD_T = _C["thick"]                              # 1.2
HALF_WOOD = HALF_CARD - CARD_T                    # 29.8: the wooden prism itself
CARD_PITCH = _C["width"]                          # 62 in the chain
CARD_W = 2 * HALF_WOOD                            # 59.6 drawn width, so neighbours meet at the corner
CYL_U, CYL_V = _M["cylinder"]["centreU"], _M["cylinder"]["centreV"]
PIVOT_UP = _M["cylinder"]["pivotAbove"]
BATTEN_PIVOT = world(CYL_U, CYL_V + PIVOT_UP, 0.0)
CYL_REST = world(CYL_U, CYL_V, 0.0)
LANTERN_W = (216.0, 248.0)                        # |w| range of the lanterns
ROLLER_U, ROLLER_V = -85.0, 430.0                 # griffe roller that runs in the swan-neck, griffe down

# card chain cradle (agreed with the app)
RAIL_Z, RAIL_X0, RAIL_X1 = 2.620, -0.52, -1.15
RAIL_TILT = 0.0                                     # fall of the card rails, metres per metre: the film sets 3 degrees (shots/base.py), the browser model has level rails
RAIL_Y = (0.1285, 0.5715)                         # the card wires (+-215.5 mm) lie on them and still pass between the lanterns
FOLD = 12

# top shaft
SHAFT_Y, SHAFT_Z = 0.290, 3.395
DRUM_R, PULLEY_R, PULLEY_X = _M["topShaft"]["drumRadius"] * MM, _M["topShaft"]["pulleyRadius"] * MM, 0.430

# loom
CLOTH_Z = _L["clothLineZ"] * MM
CLOTH_W = _L["clothWidth"] * MM
MAIL_Y, MAIL_REST = _L["mailY"] * MM, _L["mailRestZ"] * MM
MAIL_ROW = 0.009
COMBER_Z = _L["comberZ"] * MM
LINGO_TOP, LINGO_L = _L["lingoTopZ"] * MM, _L["lingoLength"] * MM
MAIL_H = 0.027
BREAST = (-0.420, 0.970, 0.030)                   # y, z, r
CLOTH_BEAM = (-0.360, 0.800, 0.075)
WARP_BEAM = (1.750, 0.900, 0.100)
LEASE = ((0.800, 1.000, 0.009), (0.950, 1.000, 0.009))
SLEY_PIVOT = (0.0, 0.040, _L["sleyPivotZ"] * MM)
SLEY_R = SLEY_PIVOT[2] - CLOTH_Z


def rail_z(x):
    """height of the card rails at x: highest at the front bar, so that the wires slide away from the machine by themselves."""
    return RAIL_Z - RAIL_TILT * (RAIL_X0 - x)


REED_BACK = _L["reedBack"] * MM
SHED = 0.045 / MAIL_Y                                # slope of the lower shed: mails are hung so that all lower threads lie in one plane
SHUTTLE_LY = -0.0275                                # the shuttle runs this far in front of the reed (sley coordinates)
SHUTTLE_EYE = (-0.0186, 0.0140)                     # where the weft leaves the shuttle: across and above the middle of its sole
KNIFE_DEEP, KNIFE_THICK = _M["knife"]["deep"], _M["knife"]["thick"]


def _race():
    """slope of the race and its depth below the cloth line, so that with the sley back it lies just under the lower threads."""
    a = math.atan2(REED_BACK - SLEY_PIVOT[1], SLEY_R); tilt = -(a + math.atan(SHED)); lz = -SLEY_R
    for _ in range(20):
        y = SLEY_PIVOT[1] + SHUTTLE_LY * math.cos(a) - lz * math.sin(a); z = SLEY_PIVOT[2] + SHUTTLE_LY * math.sin(a) + lz * math.cos(a)
        lz -= z - (CLOTH_Z - SHED * y - .0009)
    return tilt, -lz - SLEY_R


RACE_TILT, RACE_DROP = _race()                      # radians about +X, metres


def mail_rest(y):
    """height of a mail at rest whose thread row stands at y."""
    return CLOTH_Z - SHED * np.asarray(y, float)


TREADLE_PIVOT = (0.120, _L["treadle"]["hingeY"] * MM, 0.090)
TREADLE_L, TREADLE_DROP = _L["treadle"]["length"] * MM, _L["treadle"]["drop"] * MM
TREADLE_LOW = 0.050                                # height of the front end, foot down
ROPE_Y = -0.280
SHUTTLE_PARK = 0.525
NECK = 0.290                                      # from the board under the hooks down to the knot of the tail cord with its harness cords
SLEEPER = 0.125                                   # from the comber board up to the knot of the doubled twine, thread down
PICK_PITCH = CLOTH_W / LOOM["film"]["warpEnds"]   # 0.6 mm: square cells

# room and light (agreed with the app)
ROOM_X, ROOM_Y, ROOM_Z = (-2.6, 3.2), (-3.6, 3.2), _L["ceilingZ"] * MM
WINDOW_Y, WINDOW_Z = (-1.3, 0.2), (0.9, 3.7)
SUN_DIR = np.array([0.90, 0.38, -0.20]) / np.linalg.norm([0.90, 0.38, -0.20])


REED_HALF = .0032                                   # half the depth of a blade (dent), along the warp


def reed_centre(reed_m, weft_r=0.0):
    """Where the middle of the blades crosses the cloth line. cycle.reed() is the way left to the beat: at 0 the FRONT EDGE
    of the blades touches the last weft (radius weft_r), it does not enter the cloth. The allowance fades out towards the
    drawn-back position, where the race must lie just under the lower threads."""
    return reed_m + (REED_HALF + weft_r) * (1 - min(1.0, max(0.0, reed_m / REED_BACK)))


def reed_front(reed_m, weft_r=0.0):
    return reed_centre(reed_m, weft_r) - REED_HALF


def sley_angle(reed_m, weft_r=0.0):
    """rotation about +X of the sley for the reed reed_m short of the beat."""
    return math.atan2(reed_centre(reed_m, weft_r) - SLEY_PIVOT[1], SLEY_R)


def dent_positions(pitch, cloth_w, half=.375):
    """Blades stand in the gaps between warp threads: on thread boundaries, about 4 mm apart, or one per gap in coarse warps."""
    step = pitch * max(1, round(.0042 / pitch)); a = -cloth_w / 2
    return a + step * np.arange(math.ceil((-half - a) / step), math.floor((half - a) / step) + 1)


def treadle_angle(t):
    """rotation about +X; t = 0 foot up, 1 = foot down. The front end points to -Y, so up is negative."""
    z = TREADLE_LOW + TREADLE_DROP * (1 - t) - TREADLE_PIVOT[2]
    return -math.asin(z / TREADLE_L)
