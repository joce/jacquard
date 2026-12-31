"""How the weaver moves: the channels of both legs through TIME. numpy only, no bpy.

The loom is the master: the foot bar follows the running phase of the pick exactly. The body leads it. Every channel has a
goal that looks a moment ahead (weight comes on to the ball before the bar moves), and a damped spring that follows the goal,
so that the leg gathers, gives, overshoots a little and settles, each joint in its own time. Nothing here can break the
contact of sole and bar: weaver.foot_frame() rolls the sole on the bar for whatever angles come out of here.

act(phase, t0, t1) -> dict of channels at RATE samples a second. Seeds belong to the number of the pick, so every press
is a little different; the values of one pick fade into those of the next while the foot rests."""
from __future__ import annotations
import math
import numpy as np
from . import cycle

RATE = 48                                            # stored samples a second (the film has 24 pictures)
FINE = 480                                           # the springs are solved in these steps
NAMES = ("clog", "slip", "hx", "hy", "hz", "roll", "yaw", "knee", "lclog", "lslip", "lknee")
NATURAL = 2.0                                        # seconds of one pick when nobody holds the loom


def treadle(P):
    return np.array([cycle.treadle(p % 1.0) for p in P])


def around(phase, t0, t1, natural=NATURAL):
    """phase(t) of a scene, going on before its first and after its last picture at the pace of ordinary work."""
    d = 1e-3; v0 = max((phase(t0 + d) - phase(t0)) / d, 0.0); v1 = max((phase(t1) - phase(t1 - d)) / d, 0.0); P0, P1 = phase(t0), phase(t1)
    def go(v, s, ease=.8):                           # way done after s seconds: the pace changes from v to the natural one
        q = min(s / ease, 1.0); w = 1 / natural
        return v * s + (w - v) * (ease * (q ** 3 - .5 * q ** 4) + max(s - ease, 0))
    return lambda t: P0 - go(v0, t0 - t) if t < t0 else P1 + go(v1, t - t1) if t > t1 else phase(t)


def spring(goal, f, z, dt):
    """second-order follower (natural frequency f in Hz, damping z); goal [n]."""
    w = 2 * math.pi * f; y, v = float(goal[0]), 0.0; out = np.empty(len(goal))
    for i, g in enumerate(goal):
        v += dt * (w * w * (g - y) - 2 * z * w * v); y += dt * v; out[i] = y
    return out


def sway(t, seed, period, lo=.12, hi=.9, n=7):
    """slow wandering of a living body, about -1..1; repeats after `period`."""
    r = np.random.default_rng(seed); k = np.unique(np.round(np.geomspace(max(lo, 1 / period), hi, n) * period)); a = r.normal(size=(len(k), 2)) / np.sqrt(k)[:, None]
    q = 2 * math.pi * np.outer(t, k) / period; s = (np.cos(q) * a[:, 0] + np.sin(q) * a[:, 1]).sum(1); return s / (2.0 * np.sqrt((a ** 2).sum() / 2))


def _picks(P, repeat, ch, seed=71):
    """one random number (about -1..1) for each pick, eased from one pick to the next between phase .90 and 1.0."""
    n = np.floor(P).astype(int); x = np.clip((P - n - .90) / .10, 0, 1); x = x * x * (3 - 2 * x); key = lambda m: m % repeat if repeat else m
    val = {m: np.clip(np.random.default_rng([seed, ch, key(m) % 1000003]).normal() * .6, -1.2, 1.2) for m in range(n.min(), n.max() + 2)}
    a = np.array([val[m] for m in n]); b = np.array([val[m + 1] for m in n]); return a + (b - a) * x


def act(phase, t0, t1, lead_in=6.0, keep=0.0, tail=0.0, repeat=0, period=23.0, natural=NATURAL, calm=1.0):
    """channels between t0 - keep and t1 + tail; the time before (lead_in seconds) is only there to get into the swing.
    repeat: number of picks after which the variation repeats (loops). Angles in degrees, lengths in metres."""
    F = around(phase, t0, t1 - 2e-4, natural); dt = 1 / FINE; t = np.arange(t0 - lead_in, t1 + tail + dt / 2, dt); g = np.arange(t[0] - 1, t[-1] + 1, 1 / 240)
    Pg = np.array([F(x) for x in g]); Tg = treadle(Pg); at = lambda d: np.interp(t + d, g, Tg); P = np.interp(t, g, Pg)
    var = lambda ch: _picks(P, repeat, ch) * calm; T = at(0)
    speed = lambda a, b: (at(b) - at(a)) / (b - a)
    felt = lambda v: 1.3 * v / (v + .6)                                              # a slow press is felt nearly as much as a quick one
    down, up = felt(np.maximum(speed(-.05, .05), 0)), felt(np.maximum(-speed(-.07, .07), 0))
    soon = felt(np.maximum(speed(.16, .30), 0)) * (1 - T) ** 2                        # the press is coming: the leg gathers
    after = felt(np.maximum(speed(-.24, -.10), 0)) * T ** 4                           # the bar has just come to a stop
    w = lambda s, **k: sway(t, s, period, **k)
    # the working foot, against the bar: hanging heel; up to gather; the ankle gives under the load; pushes through; settles
    foot = -9.5 + 19.5 * at(-.02) ** 1.5 + (8.0 + 1.6 * var(1)) * soon - (6.0 + 1.5 * var(2)) * down * (1 - T) - 4.0 * after - (4.5 + 1.2 * var(3)) * up * T + 1.4 * var(4) + .9 * w(11)
    foot = spring(foot, 3.4, .42, dt)
    late = spring(foot, 4.5, .8, dt)                                                  # the wood hangs on the toes and comes after the heel
    slip = 1.1 + .30 * np.maximum(foot + 4, 0) + .55 * (foot - late); slip = .25 * np.logaddexp(0, slip / .25); slip = 7 * np.tanh(slip / 7)
    clog = foot - slip; clog = np.where(clog < -9, -9 - 3.2 * np.tanh((-9 - clog) / 3.2), clog); clog = np.where(clog > 6, 6 + 3.0 * np.tanh((clog - 6) / 3.0), clog)
    # the pelvis carries both hips: it drops on to the pedal, tips to that side and turns with it
    body = at(.09) + .10 * soon * 0; H = lambda f, z, d: spring(at(d), f, z, dt)
    hx = .004 + (.016 + .003 * var(5)) * H(1.5, .55, .12) + .0035 * w(21)
    hy = -.935 + (.030 + .005 * var(6)) * H(1.9, .50, .13) + .004 * w(22) - .008 * spring(up, 2.0, .5, dt)
    hz = .815 - (.013 + .003 * var(7)) * H(2.1, .45, .11) + .007 * spring(soon, 2.4, .5, dt) + .0025 * w(23)
    roll = -4.5 * (1 - H(1.8, .5, .14)) + (2.6 + .5 * var(8)) * H(1.8, .5, .14) - 1.5 * spring(soon, 2.4, .5, dt) + .5 * w(24)      # + = right hip low
    yaw = -11 + (13 + 1.5 * var(9)) * H(1.7, .48, .12) + .9 * w(25)                   # + = right hip forward
    knee = .010 - .020 * H(1.6, .40, .05) + .012 * spring(soon - .8 * up, 2.2, .4, dt) + .007 * w(31) + .004 * var(10)            # sideways way of the knee, metres
    lclog = np.maximum(0, spring(.2 + 1.5 * H(1.6, .5, .05) + .8 * w(41), 2.5, .7, dt)); lclog = .1 * np.logaddexp(0, lclog / .1) - .07
    lslip = .6 + 1.9 * spring(at(.05), 2.0, .5, dt) + .9 * w(42); lslip = .3 * np.logaddexp(0, lslip / .3)
    lknee = -.004 - .013 * H(1.3, .42, .02) + .010 * w(43) + .004 * var(11)
    n = FINE // RATE; i0 = int(round((lead_in - keep) * FINE)); S = slice(i0, None, n)
    q = dict(t=t[S], P=P[S], clog=clog[S], slip=slip[S], hx=hx[S], hy=hy[S], hz=hz[S], roll=roll[S], yaw=yaw[S], knee=knee[S], lclog=lclog[S], lslip=lslip[S], lknee=lknee[S])
    return q
