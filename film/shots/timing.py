"""Narration timing (film/audio/timing.json) and motion curves. Pure Python: used by Blender, the overlay and the editor."""
from __future__ import annotations
import bisect, json, re
from pathlib import Path

FILM = Path(__file__).resolve().parents[1]
FPS = 24
_T = None


def table():
    global _T
    if _T is None:
        _T = json.loads((FILM / "audio" / "timing.json").read_text("utf-8"))
    return _T


def shots():
    return [s["id"] for s in table()["shots"]]


class Clock:
    """times of one shot, in seconds from its start."""

    def __init__(self, sid):
        self.s = next(x for x in table()["shots"] if x["id"] == sid)
        self.id, self.frames, self.dur, self.f0 = sid, self.s["frames"], self.s["duration"], self.s["startFrame"]

    def line(self, k):
        l = self.s["lines"][k - 1]
        return l["start"], l["end"]

    def w(self, k, word, n=1, end=False):
        """start (or end) of the n-th `word` in line k."""
        hit = [x for x in self.s["lines"][k - 1]["words"] if re.sub(r"[^\w']", "", x["word"]).lower() == word.lower()]
        if len(hit) < n:
            raise KeyError(f"{self.id} line {k}: no {word!r} number {n}")
        return hit[n - 1]["end" if end else "start"]


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(a, b, x):
    if b <= a:
        return 1.0 if x >= b else 0.0
    t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)


def heavy(a, b, x):
    """starts slowly, ends softly: minimum jerk."""
    if b <= a:
        return 1.0 if x >= b else 0.0
    t = clamp((x - a) / (b - a)); return t * t * t * (t * (6 * t - 15) + 10)


def window(a, b, x, fade=.35):
    """0 -> 1 around a, 1 -> 0 before b."""
    return smooth(a, a + fade, x) * (1 - smooth(b - fade, b, x))


def mix(a, b, k):
    if isinstance(a, (tuple, list)):
        return tuple(mix(x, y, k) for x, y in zip(a, b))
    return a + (b - a) * k


def in_order(t):
    """A cue that names the wrong occurrence of a word once made the loom skip two picks: times must rise."""
    for i, (a, b) in enumerate(zip(t, t[1:])):
        if b < a:
            raise ValueError(f"key {i + 1} at {b:.2f} s comes after key {i} at {a:.2f} s: wrong word or wrong occurrence?")


class Track:
    """keys (time, value[, curve]); curve shapes the way TO that key: 'heavy' (default), 'smooth', 'line', 'cut'."""

    def __init__(self, *keys, curve="heavy"):
        self.k = [(k[0], k[1], k[2] if len(k) > 2 else curve) for k in keys]
        self.t = [k[0] for k in self.k]
        assert all(b >= a for a, b in zip(self.t, self.t[1:])), "keys out of order: %s" % self.t

    def __call__(self, t):
        i = bisect.bisect_right(self.t, t)
        if i == 0:
            return self.k[0][1]
        if i == len(self.k):
            return self.k[-1][1]
        (t0, a, _), (t1, b, c) = self.k[i - 1], self.k[i]
        if c == "cut":
            return a
        x = (t - t0) / (t1 - t0)
        return mix(a, b, x if c == "line" else x * x * (3 - 2 * x) if c == "smooth" else heavy(0, 1, x))


class Flow:
    """keys (time, value): one smooth curve through all keys (monotone cubic), for phases and long camera moves."""

    def __init__(self, *keys, ends=(0.0, 0.0)):
        self.t = [k[0] for k in keys]; v = [k[1] for k in keys]; in_order(self.t)
        self.tup = isinstance(v[0], (tuple, list))
        cols = list(zip(*v)) if self.tup else [v]
        self.c = [(list(c), self._slopes(self.t, list(c), ends)) for c in cols]

    @staticmethod
    def _slopes(t, v, ends):
        n = len(t); h = [t[i + 1] - t[i] for i in range(n - 1)]; d = [(v[i + 1] - v[i]) / h[i] for i in range(n - 1)]
        m = [0.0] * n
        for i in range(1, n - 1):
            if d[i - 1] * d[i] > 0:
                a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                m[i] = (a + b) / (a / d[i - 1] + b / d[i])
        m[0] = d[0] if ends[0] is None else ends[0]; m[-1] = d[-1] if ends[1] is None else ends[1]
        return m

    def __call__(self, t):
        T = self.t; t = clamp(t, T[0], T[-1]); i = min(max(bisect.bisect_right(T, t) - 1, 0), len(T) - 2)
        h = T[i + 1] - T[i]; x = (t - T[i]) / h; out = []
        for v, m in self.c:
            out.append((2 * x**3 - 3 * x**2 + 1) * v[i] + (x**3 - 2 * x**2 + x) * h * m[i] + (-2 * x**3 + 3 * x**2) * v[i + 1] + (x**3 - x**2) * h * m[i + 1])
        return tuple(out) if self.tup else out[0]


def find(track, value, t0, t1, n=4000):
    """first time between t0 and t1 at which a rising track reaches value (for sound events)."""
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        if track(t) >= value:
            return t
    return None
