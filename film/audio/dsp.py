"""Building blocks: resonators, strings, bows, rooms. 48 kHz, float64, mono unless said otherwise."""
from __future__ import annotations

import math
from functools import lru_cache

import numba as nb
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt, sosfiltfilt

SR = 48000


def seconds(n: float) -> int:
    return int(round(n * SR))


def db(x: float) -> float:
    return 10 ** (x / 20)


def band(x: np.ndarray, lo: float | None, hi: float | None, order: int = 2, zero_phase: bool = False) -> np.ndarray:
    f = sosfiltfilt if zero_phase else sosfilt
    if lo and hi:
        return f(butter(order, [lo, hi], "band", fs=SR, output="sos"), x, axis=0)
    if lo:
        return f(butter(order, lo, "high", fs=SR, output="sos"), x, axis=0)
    return f(butter(order, hi, "low", fs=SR, output="sos"), x, axis=0)


def add(bed: np.ndarray, x: np.ndarray, at: float, gain: float = 1.0) -> None:
    """Mix x into bed at `at` seconds, cutting what does not fit."""
    i = seconds(at)
    if i < 0:
        x, i = x[-i:], 0
    n = min(len(x), len(bed) - i)
    if n > 0:
        bed[i: i + n] += gain * x[:n]


def fade(x: np.ndarray, a: float = 0.002, b: float = 0.02) -> np.ndarray:
    y = x.copy()
    n, m = min(len(y), seconds(a)), min(len(y), seconds(b))
    shape = (slice(None),) + (None,) * (y.ndim - 1)
    if n:
        y[:n] *= (np.sin(np.linspace(0, np.pi / 2, n)) ** 2)[shape]
    if m:
        y[-m:] *= (np.cos(np.linspace(0, np.pi / 2, m)) ** 2)[shape]
    return y


# ---------------------------------------------------------------- solids
@nb.njit(cache=True, fastmath=True, nogil=True)
def _modal(force, freq, t60, gain, n):
    out = np.zeros(n)
    m = len(force)
    for k in range(len(freq)):
        w = 2 * math.pi * freq[k] / 48000
        r = 10 ** (-3 / (t60[k] * 48000))
        a1, a2, b = 2 * r * math.cos(w), -r * r, gain[k] * math.sin(w)
        y1 = y2 = 0.0
        for i in range(n):
            y = a1 * y1 + a2 * y2 + (b * force[i] if i < m else 0.0)
            y2, y1 = y1, y
            out[i] += y
            if i > m and abs(y) + abs(y2) < 1e-9:
                break
    return out


def modal(force: np.ndarray, modes: tuple[np.ndarray, np.ndarray, np.ndarray], dur: float) -> np.ndarray:
    """A force through a set of resonances (Hz, T60 s, gain)."""
    f, t, g = (np.asarray(v, float) for v in modes)
    ok = f < 20000
    return _modal(np.asarray(force, float), f[ok], t[ok], g[ok], seconds(dur))


def pulse(contact: float, velocity: float = 1.0, skew: float = 1.5) -> np.ndarray:
    """Force of one elastic contact lasting `contact` seconds (Hertz-like bump), area ~ velocity."""
    n = max(3, int(round(contact * SR)))
    p = np.sin(np.linspace(0, np.pi, n + 2)[1:-1]) ** skew
    return p * velocity / p.sum()


# how a material rings: sound speed along the grain (m/s), loss factor (T60 = 2.2 / (loss * f)), extra damping with f
MATERIAL = {
    "iron": (5100, 0.0012, 2e-7), "wire": (5100, 0.004, 5e-7), "walnut": (4000, 0.013, 1.2e-5),
    "boxwood": (4100, 0.011, 9e-6), "beam": (3700, 0.035, 2.5e-5), "board": (3800, 0.022, 1.8e-5),
    "lead": (1200, 0.03, 1e-5), "pasteboard": (2200, 0.09, 4e-5), "glass": (5300, 0.002, 4e-7),
}
_FREE = [4.7300, 7.8532, 10.9956, 14.1372, 17.2788]


def bar(material: str, thick: float, length: float, rng: np.random.Generator, strike: float = 0.3, top: float = 14000,
        wide: float | None = None, held: float = 1.0, spread: float = 0.01) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Bending modes of a real bar or board, from its size in metres. held > 1: gripped, so it rings shorter."""
    c, loss, extra = MATERIAL[material]
    kappa = thick / (4 if material in ("wire", "lead") else math.sqrt(12))
    freqs, gains = [], []

    def series(L: float, weight: float, where: float) -> None:
        for i in range(60):
            b = _FREE[i] if i < 5 else (2 * i + 3) * math.pi / 2
            f = b * b * c * kappa / (2 * math.pi * L * L)
            f /= math.sqrt(1 + (b * kappa / L) ** 2 * 3.5)  # thick bars: shear lowers the high modes
            if f > top:
                break
            freqs.append(f)
            gains.append(weight * (0.25 + abs(math.cos((i + 2) * math.pi * where))))
    series(length, 1.0, strike)
    if wide:  # across the grain wood is about four times slower
        n0 = len(freqs)
        series(wide / math.sqrt(0.27 if material not in ("iron", "glass") else 1.0), 0.6, 0.37)
        lengthways = freqs[:n0]
        for i, a in enumerate(lengthways[:6]):
            for j, b in enumerate(freqs[n0:n0 + 4]):
                freqs.append(math.hypot(a, b) * 1.04)
                gains.append(0.35)
    f = np.array(freqs) * (1 + spread * rng.standard_normal(len(freqs)))
    g = np.array(gains) * np.exp(0.35 * rng.standard_normal(len(freqs))) * rng.choice([-1, 1], len(freqs))
    t = 2.2 / (f * (loss * held + extra * f))
    radiates = np.clip(f / (500 if material not in ("wire",) else 3500), 0.05, 1) ** (1.0 if material != "wire" else 1.6)
    return f, np.minimum(t, 2.5), g * radiates


def merge(*sets: tuple) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Several mode sets, each (modes, gain), as one body."""
    return tuple(np.concatenate([np.asarray(s[i]) * (g if i == 2 else 1) for s, g in sets]) for i in range(3))


def noise(n: int, rng: np.random.Generator) -> np.ndarray:
    return rng.standard_normal(n)


def wander(n: int, rate: float, rng: np.random.Generator) -> np.ndarray:
    """Slow random curve, about -1..1, changing `rate` times a second."""
    k = max(4, int(n / SR * rate) + 4)
    pts = rng.standard_normal(k) * 0.6
    x = np.linspace(1, k - 2.001, n)
    i = x.astype(int)
    u = x - i
    a, b, c, d = pts[i - 1], pts[i], pts[i + 1], pts[np.minimum(i + 2, k - 1)]
    return b + 0.5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


# ---------------------------------------------------------------- strings
@nb.njit(cache=True, fastmath=True, nogil=True)
def _pluck(exc, period, loss, damp, n):
    """Karplus-Strong string: one round trip of the string as a delay line with a loss filter and exact tuning."""
    w0 = 2 * math.pi / period
    delay = math.atan2(damp * math.sin(w0), (1 - damp) + damp * math.cos(w0)) / w0  # of the loss filter
    d = period - delay
    k = int(d) - 1
    fr = d - k
    c0 = -(fr - 1) * (fr - 2) * (fr - 3) / 6
    c1 = fr * (fr - 2) * (fr - 3) / 2
    c2 = -fr * (fr - 1) * (fr - 3) / 2
    c3 = fr * (fr - 1) * (fr - 2) / 6
    size = k + 8
    buf = np.zeros(size)
    out = np.zeros(n)
    x1 = 0.0
    pos = 0
    m = len(exc)
    for i in range(n):
        v = (c0 * buf[(pos - k) % size] + c1 * buf[(pos - k - 1) % size]
             + c2 * buf[(pos - k - 2) % size] + c3 * buf[(pos - k - 3) % size])
        y = loss * ((1 - damp) * v + damp * x1)
        x1 = v
        if i < m:
            y += exc[i]
        buf[pos] = y
        out[i] = y
        pos = (pos + 1) % size
    return out


@nb.njit(cache=True, fastmath=True, nogil=True)
def _bowed(freq, force, speed, beta, nz, n, damp):
    """Bowed string: two travelling-wave delay lines meet under the bow, where hair and string stick and slip."""
    size = 4096
    nut, bridge = np.zeros(size), np.zeros(size)
    out = np.zeros(n)
    lp = 0.0
    p = 0
    for i in range(n):
        total = 48000 / freq[i] - 2.0 - damp / (1 - damp)
        b = total * beta[i]
        a = total - b
        ia, ib = int(a), int(b)
        fa, fb = a - ia, b - ib
        vn = nut[(p - 1 - ia) % size] * (1 - fa) + nut[(p - 2 - ia) % size] * fa
        vb = bridge[(p - 1 - ib) % size] * (1 - fb) + bridge[(p - 2 - ib) % size] * fb
        lp = (1 - damp) * vb + damp * lp
        rb = -0.96 * lp
        rn = -vn * 0.997
        dv = speed[i] * (1 + nz[i]) - (rb + rn)
        z = abs(dv * (5.0 - 4.0 * force[i])) + 0.75
        t = 1.0 / (z * z * z * z)
        if t > 0.98:
            t = 0.98
        nut[p] = rb + dv * t
        bridge[p] = rn + dv * t
        out[i] = vb
        p = (p + 1) % size
    return out


# ---------------------------------------------------------------- rooms
@lru_cache(None)
def room_ir(name: str) -> np.ndarray:
    """Stereo impulse response: mirror-image reflections of a real box, then a tail that decays per octave."""
    size, source, ear, t60, wall, length, seed = {
        # bare limewashed stone, timber floor and ceiling, 4.2 m high (shared/loom.json)
        "workshop": ((8.0, 6.0, 4.2), (4.2, 3.2, 1.6), (4.0, 1.4, 1.5), (0.75, 0.85, 0.85, 0.75, 0.62, 0.45, 0.28), 0.78, 1.3, 5),
        # a small chamber hall for the music
        "hall": ((19.0, 13.0, 9.0), (9.6, 9.5, 1.3), (9.3, 3.2, 1.7), (2.3, 2.3, 2.15, 1.9, 1.55, 1.1, 0.7), 0.80, 3.2, 9),
    }[name]
    rng = np.random.default_rng(seed)
    n = seconds(length)
    out = np.zeros((n, 2))
    lx, ly, lz = size
    direct = math.dist(source, ear)
    mix_at = 0.045 if name == "workshop" else 0.085
    for side, dx in enumerate((-0.12, 0.12)):
        e = (ear[0] + dx, ear[1], ear[2])
        for i in range(-6, 7):
            for j in range(-6, 7):
                for k in range(-6, 7):
                    if i == j == k == 0:
                        continue
                    p = tuple(m * L + (s if m % 2 == 0 else L - s) for m, L, s in ((i, lx, source[0]), (j, ly, source[1]), (k, lz, source[2])))
                    d = math.dist(p, e)
                    t = (d - direct) / 343
                    if t > mix_at * 2:
                        continue
                    hits = abs(i) + abs(j) + abs(k)
                    pan = 0.5 + 0.5 * (p[0] - e[0]) / d * (1 if side else -1)
                    g = direct / d * wall**hits * (0.35 + 0.65 * pan) * (1 - t / (mix_at * 2)) * (-1 if rng.random() < 0.3 else 1)
                    at = t * SR + rng.uniform(-3, 3)
                    # rough stone smears each reflection a little
                    m = 24 + 14 * hits
                    grain = rng.standard_normal(m) * np.exp(-np.arange(m) / (3 + 4 * hits))
                    grain[0] += 2
                    grain *= g / np.sqrt((grain**2).sum())
                    a = int(at)
                    if 0 <= a < n - m:
                        out[a: a + m, side] += grain
    early = float((out**2).sum())
    time = np.arange(n) / SR
    tail = np.zeros((n, 2))
    centres = (125, 250, 500, 1000, 2000, 4000, 8000)
    for c, t in zip(centres, t60):
        lo, hi = c / math.sqrt(2) if c > 125 else None, c * math.sqrt(2) if c < 8000 else 15000
        w = noise((n + 2000) * 2, rng).reshape(-1, 2)
        w = band(w, lo, hi, 2)[2000:]
        if c <= 250:  # low notes reach both ears alike
            w = w.mean(1, keepdims=True) * 1.2 + 0.35 * w
        tail += w * (10 ** (-3 * time / t))[:, None]
    ramp = np.clip((time - mix_at * 0.35) / mix_at, 0, 1) ** 1.5
    tail *= ramp[:, None]
    ratio = 1.0 if name == "workshop" else 1.6  # energy of the tail against the early part
    tail *= math.sqrt(ratio * early / float((tail**2).sum()))
    ir = band(out + tail, 60, 16000, 1)
    ir = fade(ir, 0, 0.1)
    return ir / math.sqrt(float((ir**2).sum()) / 2)


def reverb(x: np.ndarray, name: str, pre: float = 0.0) -> np.ndarray:
    """Wet signal only, stereo, same length plus the tail."""
    ir = room_ir(name)
    x = np.stack([x, x], 1) if x.ndim == 1 else x
    wet = np.stack([fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1)
    if pre:
        wet = np.vstack([np.zeros((seconds(pre), 2)), wet])
    return wet


def pan(x: np.ndarray, where: float | np.ndarray) -> np.ndarray:
    """-1 left .. 1 right: level difference plus the small arrival difference between two ears."""
    p = np.clip(where, -1, 1)
    a = (p + 1) * np.pi / 4
    y = np.stack([x * np.cos(a), x * np.sin(a)], 1) * math.sqrt(2)
    if np.isscalar(where) and abs(where) > 0.02:
        k = int(round(abs(where) * 0.00045 * SR))
        side = 0 if where > 0 else 1
        if k:
            y[k:, side] = y[:-k, side].copy()
            y[:k, side] = 0
    return y


def soft_limit(x: np.ndarray, ceiling: float) -> np.ndarray:
    k = ceiling * 0.8
    a = np.abs(x)
    y = x.copy()
    o = a > k
    y[o] = np.sign(x[o]) * (k + (ceiling - k) * np.tanh((a[o] - k) / (ceiling - k)))
    return y
