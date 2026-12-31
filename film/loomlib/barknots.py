"""How the cords and ropes of the drawloom are tied to the wooden bar (loomlib/drawboy.py). Two knots, laid out loosely and
pulled tight by knots.solve(): each is ONE line without a break, keeps its thickness and stays out of the wood.
    uv run python -m loomlib.barknots       solves them again (about a minute)
Millimetres, origin on the axis of the bar, x along it, y away from the helper, z up.
- cords: two neighbours are the two halves of one long cord, folded over the bar in a lark's head;
- ropes: once round the bar, then two half hitches round the rope itself, with the cut end left standing out."""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from . import knots as KN

FILE = Path(__file__).parent / "assets" / "barknots.npz"
BAR, CORD, ROPE, IN = 24.0, 1.7, 6.2, 1.80            # radii of bar, cord, rope; half the distance of the two cords of a pair in their knot


def load(): return dict(np.load(FILE))


def _bar(P): return np.hypot(P[:, 1], P[:, 2]) - BAR


def cords():
    """lark's head seen from the side of its bight: two cords come down the front of the bar, dip under the bight, go once round the bar,
    come over its top outside their own way down, and are joined by the bight that lies across both and grips them."""
    R = BAR + CORD * 1.05; on = lambda x, a, r=R: np.array([x, -r * math.cos(math.radians(a)), -r * math.sin(math.radians(a))])
    half = [np.array([-IN, -R, z]) for z in (120.0, 80.0, 45.0, 22.0, 10.0)] + [on(-IN, 0), on(-IN, 25), on(-2.3, 55), on(-3.1, 95), on(-3.9, 140), on(-4.6, 185), on(-5.1, 230), on(-5.3, 270), on(-5.3, 305), on(-5.3, 330), on(-5.1, 344, R + .3), on(-4.3, 351, R + 1.6)]
    line = half + [on(0, 353.5, R + CORD * 2.1)] + [p * (-1, 1, 1) for p in half[::-1]]

    def hold(X):
        P = X[0]; n = len(P); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; e = np.minimum(s, s[-1] - s) < 108; m = np.arange(n) < n / 2; P[e & m, 0] = -IN; P[e & ~m, 0] = IN; P[e, 1] = -R
        # drawn tight by the load the bight stays where it is; without friction it would slip off over the top
        c = (np.arange(n) - (n - 1) / 2) * np.linalg.norm(P[1] - P[0]); q = np.abs(c) < 3.4; P[q, 0] = c[q]; P[q, 1] = -(R + CORD * 2.08 - .010 * c[q] ** 2); P[q, 2] = 2.6 + .02 * c[q] ** 2
    return KN.solve([line], [CORD], _bar, h=.7, steps=2600, pull=.28, note="lark on bar", hold=hold)[0]


def rope():
    r = ROPE; R = BAR + r * 1.02; Y = -R; w = r * 2.06                                  # the standing part hangs down the front of the bar
    on = lambda x, a: np.array([x, -R * math.cos(math.radians(a)), -R * math.sin(math.radians(a))]); by = lambda al, q, z: np.array([q * math.cos(math.radians(al)), Y + q * math.sin(math.radians(al)), z])
    P = [np.array([0, Y, z]) for z in (190.0, 140.0, 100.0, 70.0, 45.0, 20.0)] + [on(0, 0), on(1.5, 40), on(4, 90), on(7, 135), on(10, 180), on(12.5, 215), on(14.5, 245), np.array([16.0, -9.0, 35.0]), np.array([16.0, -20.0, 43.0])]
    P += [by(0, w * 1.12, 47), by(-45, w, 50), by(-90, w, 51), by(-135, w, 50), by(-180, w, 48), by(-225, w, 46), by(-270, w, 45), by(-315, w, 44), by(-360, w * 1.10, 43)]
    P += [by(-405, w * 1.62, 46), by(-450, w * 2.02, 57), by(-495, w * 1.62, 67), by(-540, w * 1.06, 71), by(-585, w, 71), by(-630, w, 71), by(-675, w, 70), by(-720, w * 1.05, 68), by(-765, w, 65), by(-810, w, 64), by(-855, w * 1.10, 63.5), by(-890, w * 1.9, 62), by(-898, w * 3.1, 58), by(-902, w * 4.3, 52)]

    def hold(X):
        Q = X[0]; n = len(Q); i = np.arange(n); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; m = s < 172; Q[m, 0] = 0; Q[m, 1] = Y
    return KN.solve([P], [r], _bar, h=2.6, steps=1500, pull=.16, note="rope on bar", hold=hold)[0]


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as ex: a, b = ex.submit(cords), ex.submit(rope); a, b = a.result(), b.result()
    np.savez_compressed(FILE, cords=a.astype(np.float32), rope=b.astype(np.float32)); print(len(a), len(b), "saved")
