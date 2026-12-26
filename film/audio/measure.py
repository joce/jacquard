"""Measurements used to judge sound without hearing it: pitch, loudness, true peak."""
from __future__ import annotations

import numpy as np
from scipy.signal import lfilter, resample_poly


def f0_track(x: np.ndarray, sr: int, lo: float = 60, hi: float = 420, hop: float = 0.01) -> tuple[np.ndarray, np.ndarray]:
    """Pitch in Hz per hop (nan when unvoiced) by normalised autocorrelation, and its strength 0..1."""
    dec = max(1, sr // 8000)
    y = resample_poly(x, 1, dec) if dec > 1 else x
    r = sr / dec
    n, h = int(0.045 * r), int(hop * r)
    lags = np.arange(int(r / hi), int(r / lo) + 1)
    frames = max(0, (len(y) - n - lags[-1]) // h)
    f0, clarity = np.full(frames, np.nan), np.zeros(frames)
    loud = np.sqrt(np.convolve(y**2, np.ones(n) / n, "same")).max()
    idx = np.arange(n)
    for i in range(frames):
        a = y[i * h: i * h + n + lags[-1]]
        w = a[:n]
        e0 = float(w @ w)
        if e0 / n < (loud * 0.04) ** 2:
            continue
        seg = a[idx[None, :] + lags[:, None]]
        c = seg @ w / np.sqrt(e0 * (seg**2).sum(1) + 1e-12)
        k = int(np.argmax(c > 0.9 * c.max()))  # first strong peak, to avoid octave drops
        while k + 1 < len(c) and c[k + 1] > c[k]:
            k += 1
        clarity[i] = c[k]
        if c[k] > 0.6:
            d = 0.0
            if 0 < k < len(c) - 1:
                q = c[k - 1] - 2 * c[k] + c[k + 1]
                d = 0.5 * (c[k - 1] - c[k + 1]) / q if q else 0.0
            f0[i] = r / (lags[k] + d)
    return f0, clarity


def _k_weight(x: np.ndarray, sr: int) -> np.ndarray:
    """ITU-R BS.1770 pre-filter, coefficients recomputed for any sample rate."""
    f, g, q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    k, vh = np.tan(np.pi * f / sr), 10 ** (g / 20)
    vb = vh**0.4996667741545416
    a0 = 1 + k / q + k * k
    x = lfilter([(vh + vb * k / q + k * k) / a0, 2 * (k * k - vh) / a0, (vh - vb * k / q + k * k) / a0],
                [1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0], x, axis=0)
    f, q = 38.13547087602444, 0.5003270373238773
    k = np.tan(np.pi * f / sr)
    a0 = 1 + k / q + k * k
    return lfilter([1, -2, 1], [1, 2 * (k * k - 1) / a0, (1 - k / q + k * k) / a0], x, axis=0)


def loudness_blocks(x: np.ndarray, sr: int, window: float = 0.4, step: float = 0.1) -> np.ndarray:
    """Loudness (LUFS) of each window. x is (n,) or (n, channels)."""
    x = x[:, None] if x.ndim == 1 else x
    p = np.cumsum(np.vstack([np.zeros((1, x.shape[1])), _k_weight(x, sr) ** 2]), axis=0)
    n, h = int(window * sr), int(step * sr)
    if len(x) < n:
        n = len(x)
    starts = np.arange(0, len(x) - n + 1, h)
    return -0.691 + 10 * np.log10(((p[starts + n] - p[starts]) / n).sum(1) + 1e-14)


def lufs(x: np.ndarray, sr: int) -> float:
    """Integrated loudness with the two gates of BS.1770."""
    b = loudness_blocks(x, sr)
    b = b[b > -70]
    if not len(b):
        return -120.0
    mean = lambda v: 10 * np.log10(np.mean(10 ** (v / 10)))
    return float(mean(b[b > mean(b) - 10]))


def true_peak(x: np.ndarray) -> float:
    """dBTP, 4x oversampled."""
    x = x[:, None] if x.ndim == 1 else x
    return float(20 * np.log10(max(np.abs(resample_poly(x[:, c], 4, 1)).max() for c in range(x.shape[1])) + 1e-12))
