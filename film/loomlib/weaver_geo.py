"""The legs of the weaver as numbers: sizes, the bent leg, the trousers at rest, and where every bone is. numpy only, no
bpy: used by weaver.py (pictures) and weaver_bake.py (cloth)."""
from __future__ import annotations
import math
import numpy as np
from . import cycle, dims as D


def unit(v):
    v = np.asarray(v, float); n = np.linalg.norm(v, axis=-1, keepdims=True); return v / np.where(n == 0, 1, n)


# foot coordinates: origin on the sole under the ball of the foot, y towards the toes, z up
ROCK = .180                                          # radius of the sole under the ball
ANKLE = np.array([0.0, -.125, .118])
SHANK, THIGH = .425, .425
KNEE = ANKLE[2] + SHANK                              # height of the knee in the straight leg
BEND = .075                                          # the knee bends over this length up and down
HEM = ANKLE[2] + .094                                # where the straight trousers end; hanging they reach a little lower
BAR_TOP = np.array([D.TREADLE_PIVOT[0], -D.TREADLE_L + .035, .021])     # middle of the foot bar's top: x world, y z from the hinge
FOOT_X, TOE_OUT = .205, math.radians(9)
LEFT = dict(ball=(-.300, -.350), toe_out=math.radians(15))
HIPS = -.0075, .1225                                  # middle of the pelvis (x) and half the distance of the hips
TOES = np.array([0.0, .030, .030])                   # the foot turns about this point inside the clog


def lerp(k, a, b):
    return a + (b - a) * k


def table(x, pts):
    """smooth curve through (x, y) points (monotone cubic)."""
    X, Y = np.array(pts, float).T; h = np.diff(X); d = np.diff(Y) / h; m = np.zeros(len(X)); m[0], m[-1] = d[0], d[-1]
    ok = d[1:] * d[:-1] > 0; m[1:-1][ok] = 2 * (d[1:] * d[:-1])[ok] / (d[1:] + d[:-1])[ok]
    x = np.clip(x, X[0], X[-1]); i = np.clip(np.searchsorted(X, x) - 1, 0, len(h) - 1); t = (x - X[i]) / h[i]
    return (Y[i] * (1 + 2 * t) + h[i] * m[i] * t) * (1 - t) ** 2 + (Y[i + 1] * (3 - 2 * t) - h[i] * m[i + 1] * (1 - t)) * t ** 2


#        height above the ankle: half width x, half depth y, middle y
CALF = [(-.02, .034, .044, .000), (.0, .0335, .043, .000), (.05, .0305, .0375, -.001), (.10, .0335, .0400, -.002), (.17, .0445, .0500, -.007), (.24, .0535, .0585, -.012), (.30, .0540, .0580, -.011),
        (.37, .0485, .0530, -.004), (.425, .0525, .0585, .004), (.50, .0590, .0640, .002), (.62, .0700, .0740, .0), (.85, .0800, .0840, .0)]


def _leg_radii(k):
    p = np.array(CALF); return [table(k, p[:, [0, i]]) for i in (1, 2, 3)]


# ---- the bent leg: coordinates of the straight leg <-> bent ---------------------------------------------------------
def bend(p, flex):
    """straight leg (foot coordinates, foot at a right angle) -> knee bent by flex; the shank stays where it is."""
    s = p[:, 2] - (KNEE - BEND); y0 = ANKLE[1]; r = 2 * BEND / max(flex, 1e-5)
    a = np.clip(s, 0, 2 * BEND) / r; rest = s - np.clip(s, 0, 2 * BEND); y = p[:, 1] - y0
    q = p.copy()                                     # the axis curves back, towards -y
    q[:, 1] = y0 - r * (1 - np.cos(a)) + y * np.cos(a) - rest * np.sin(a)
    q[:, 2] = KNEE - BEND + r * np.sin(a) + y * np.sin(a) + rest * np.cos(a)
    return q


def unbend(q, flex):
    r = 2 * BEND / max(flex, 1e-5); y, z = q[:, 1] - ANKLE[1] + r, q[:, 2] - (KNEE - BEND)      # centre of the bend at -r
    a = np.clip(np.arctan2(z, np.maximum(y, 1e-6)), 0, flex); a = np.where(z < 0, 0, a)
    c, s = np.cos(a), np.sin(a); p = q.copy(); rest = -y * s + z * c
    p[:, 1] = ANKLE[1] + y * c + z * s - r; p[:, 2] = KNEE - BEND + a * r + rest
    return p


# ---- trousers ----------------------------------------------------------------------------------------------------
CU, CV = 112, 164                                      # the simulated cloth, a point every 5 mm
NU, NV = 2 * CU, 2 * CV - 1                          # the drawn cloth
TOP_K = .93                                          # upper end, above the ankle
TROUSER = [(.06, .0735, .0820, -.006), (.12, .0745, .0835, -.007), (.24, .0775, .0870, -.011), (.33, .0795, .0880, -.008), (.425, .0830, .0900, .000), (.52, .0880, .0940, .000), (.65, .0960, .1000, .0), (.80, .1020, .1060, .0), (.95, .1080, .1120, .0)]


def _tube(NU=NU, NV=NV):
    k = np.linspace(HEM - ANKLE[2], TOP_K, NV); p = np.array(TROUSER); rx, ry, cy = [table(k, p[:, [0, i]])[:, None] for i in (1, 2, 3)]
    a = np.arange(NU) / NU * 2 * math.pi
    v = np.stack([rx * np.sin(a), ANKLE[1] + cy + ry * np.cos(a), np.broadcast_to((ANKLE[2] + k)[:, None], (NV, NU))], -1)
    return v.reshape(-1, 3)


def turn(p, flex, sign=1):
    """[NU * NV, 3] vectors kept in the frame of the bent leg <-> of the shank: each row turns with the knee."""
    k = np.linspace(HEM, ANKLE[2] + TOP_K, len(p) // (CU if len(p) == CU * CV else NU)); a = np.clip((k - (KNEE - BEND)) / (2 * BEND), 0, 1) * flex * sign
    q = p.reshape(len(k), -1, 3); c, s = np.cos(a)[:, None], np.sin(a)[:, None]; return np.stack([q[..., 0], q[..., 1] * c - q[..., 2] * s, q[..., 1] * s + q[..., 2] * c], -1).reshape(-1, 3)


HEM_R, HEM_STEP = .0021, .0008                        # half the thickness of the folded hem; the step where the turned-in cloth ends


def hem_edge(T):
    """the hem is folded up inside and sewn: twice as thick as the cloth, a small step where it ends, a round lower edge.
    T [NV, NU, 3] the drawn cloth in the world -> the same with the step, and seven more rows: round the edge and up inside."""
    k = 16; T = T.copy(); low = T[:k].copy(); n = np.cross(np.roll(low, -1, 1) - np.roll(low, 1, 1), np.gradient(low, axis=0)); n = unit(n); n = n * np.sign((n * (low - low.mean(1, keepdims=True))).sum(-1).mean(1))[:, None, None]
    step = np.clip((10.5 - np.arange(k)) / 2.5, 0, 1); T[:k] += n * (HEM_STEP * step)[:, None, None]; down = unit(T[0] - T[2])
    a = np.radians((45, 90, 135, 180))[:, None, None]; lip = T[0] - n[0] * HEM_R * (1 - np.cos(a)) + down * HEM_R * np.sin(a); up = [2, 5, 9]
    return T, np.concatenate([lip, T[up] - n[up] * 2 * HEM_R])


def _rz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def _rot_x(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])


def foot_frame(p, heel):
    """origin (world) and rotation of the working clog at phase p, its heel lifted by `heel` degrees against the foot bar.
    The sole rolls on the bar: no slip, no gap, whatever the angle."""
    th = D.treadle_angle(cycle.treadle(p % 1.0)); al = -math.radians(heel)               # + about x lifts the toes
    Rb = _rot_x(th); yaw = _rz(-TOE_OUT)                                                # toes point a little outwards, to +x
    C = BAR_TOP + (FOOT_X - D.TREADLE_PIVOT[0], .004, ROCK) + yaw @ np.array([0, ROCK * -al, 0])      # centre of the rolling circle
    R = Rb @ yaw @ _rot_x(al)
    hinge = np.array([0, D.TREADLE_PIVOT[1], D.TREADLE_PIVOT[2]])
    return hinge + Rb @ C - R @ np.array([0, 0, ROCK]), R


def still_frame(heel):
    """the other clog: it stands on the floor and lifts its heel a little, rolling on the same round sole."""
    al = -math.radians(heel); yaw = _rz(LEFT["toe_out"]); R = yaw @ _rot_x(al)
    return np.array([*LEFT["ball"], .0002 + ROCK]) + yaw @ np.array([0, ROCK * -al, 0]) - R @ np.array([0, 0, ROCK]), R


def hips(q):
    """right and left hip: one pelvis that shifts, tips and turns."""
    r, y = math.radians(q["roll"]), math.radians(q["yaw"]); a = HIPS[1] * np.array([math.cos(r) * math.cos(y), math.sin(y), -math.sin(r)]); c = np.array([HIPS[0] + q["hx"], q["hy"], q["hz"]]); return c + a, c - a


def stance(p, q):
    """everything that places the two legs at phase p with the channels q: {side: (clog origin, rotation, slip, hip, pole)}."""
    r, l = hips(q); return {"R": (*foot_frame(p, q["clog"]), q["slip"], r, (.22 + 5 * q["knee"], 1, .9)), "L": (*still_frame(q["lclog"]), q["lslip"], l, (-.25 + 5 * q["lknee"], 1, .7))}


def bones(side, origin, R, slip, H, pole):
    """the frames of one leg: foot(v) and shank(v) map foot coordinates to the world; joints and knee angle."""
    flip = np.array([-1.0, 1, 1]) if side == "L" else np.ones(3); Rs = _rot_x(-math.radians(slip)); foot = lambda v: ((((v - TOES) @ Rs.T) + TOES) * flip) @ R.T + origin
    A, K, flex = leg_joints(foot(ANKLE), H, pole); zs = unit(K - A); x = np.cross(zs, H - K); x = unit(x) if np.linalg.norm(x) > 1e-6 else np.array([1.0, 0, 0])
    if x[0] < 0: x = -x
    S = np.stack([x, np.cross(zs, x), zs], 1); shank = lambda v: ((v - ANKLE) * flip) @ S.T + A
    return flip, foot, shank, S, (A, K, flex)


def leg_joints(A, H, pole):
    """two-bone inverse kinematics: ankle, knee, knee angle (0 = straight)."""
    v = H - A; d = float(np.linalg.norm(v)); d = min(d, (SHANK + THIGH) * .998)
    e = unit(v); o = np.asarray(pole, float); o = unit(o - e * (o @ e))
    a = (SHANK ** 2 - THIGH ** 2 + d * d) / (2 * d)
    return A, A + e * a + o * math.sqrt(max(SHANK ** 2 - a * a, 0)), math.pi - math.acos(np.clip((SHANK ** 2 + THIGH ** 2 - d * d) / (2 * SHANK * THIGH), -1, 1))
