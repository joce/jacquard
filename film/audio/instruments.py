"""The chamber: felt piano, plucked gut, bowed strings, small wooden percussion. Physical models, no samples.

Each call returns one dry mono note, cached; pitch is a MIDI number, vel 0..1.
"""
from __future__ import annotations

import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.signal import fftconvolve

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sfx
from dsp import SR, _bowed, _pluck, band, bar, fade, modal, noise, pulse, seconds, wander


def hz(midi: float) -> float:
    return 440 * 2 ** ((midi - 69) / 12)


def _release(x: np.ndarray, at: float, t60: float) -> np.ndarray:
    n = seconds(at)
    if n < len(x):
        t = np.arange(len(x) - n) / SR
        x = x.copy()
        x[n:] *= 10 ** (-3 * t / t60)
        x = x[: n + seconds(min(t60 * 1.1, (len(x) - n) / SR))]
    return fade(x, 0, 0.03)


# ---------------------------------------------------------------- felt piano
@lru_cache(None)
def _soundboard():
    rng = np.random.default_rng(21)
    return bar("board", 0.009, 1.35, rng, 0.4, top=3000, wide=0.9, held=1.6, spread=0.02)


@lru_cache(2000)
def piano(midi: int, vel: float, dur: float, take: int = 0) -> np.ndarray:
    """Three strings a hair out of tune, a soft hammer, partials stretched by stiffness, felt between them."""
    rng = np.random.default_rng((midi, int(vel * 100), take, 77))
    f0 = hz(midi)
    stiff = 7e-5 * 2 ** ((midi - 45) / 9.5) if midi > 45 else 7e-5 * 2 ** ((45 - midi) / 16)
    n = np.arange(1, 60)
    f = n * f0 * np.sqrt(1 + stiff * n * n)
    keep = f < 9000
    n, f = n[keep], f[keep]
    strike = 0.12
    shape = np.abs(np.sin(np.pi * n * strike)) + 0.02
    full = 11.0 * 2 ** (-(midi - 48) / 15)  # seconds for the first partial
    t = full / (1 + (f / 1500) ** 1.15 + 0.03 * n)
    strings = 3 if midi > 50 else 2
    fs, ts, gs = [], [], []
    for s in range(strings):
        cents = (0.0, 0.7, -0.55)[s] + 0.25 * rng.standard_normal()
        weight = (1.0, 0.8, 0.8)[s]
        # each string moves up-down (loud, dies soon) and sideways (quiet, stays)
        fs += [f * 2 ** (cents / 1200), f * 2 ** ((cents + 0.35) / 1200)]
        ts += [t * 0.45, t * 1.25]
        gs += [shape * weight, shape * weight * 0.22]
    board = np.clip(f / (f + 90), 0, 1)
    gs = [g * board for g in gs]
    contact = (0.0023 - 0.0014 * vel) * (f0 / 262) ** -0.42
    hammer = pulse(contact, 1.0, 1.35)
    ring = min(dur + 1.2, max(1.0, full))
    y = modal(hammer, (np.concatenate(fs), np.concatenate(ts), np.concatenate(gs)), ring)
    y /= np.sqrt((y[seconds(0.004): seconds(0.15)] ** 2).mean()) + 1e-9
    thud = modal(pulse(0.0045), _soundboard(), 0.35)
    y[: len(thud)] += thud / np.abs(thud).max() * 0.35
    m = seconds(0.05)
    y[:m] += band(noise(m, rng), 200, 1600) * np.hanning(m) * 0.05  # felt
    y = fade(y, 0.0012, 0.05)
    return _release(y, dur, 0.28 * 2 ** (-(midi - 60) / 30)) * 0.10 * vel**1.35 * min(1.0, 2 ** (-(midi - 74) / 18))


# ---------------------------------------------------------------- plucked strings
@lru_cache(None)
def _box(kind: str) -> np.ndarray:
    """Impulse response of a small wooden body: a cloud of short resonances under a slowly falling curve."""
    seed, lows, hill, top, keep = {
        "harp": (31, (112, 158, 214, 262, 331, 402, 478), 1500, 6500, 0.55),
        "cello": (32, (98, 174, 206, 237, 302, 388, 470), 1300, 4800, 0.12),
        "viola": (33, (138, 224, 262, 340, 412, 505, 610), 1800, 5600, 0.12),
        "violin": (34, (275, 312, 395, 460, 545, 680, 830), 2500, 6500, 0.12),
    }[kind]
    rng = np.random.default_rng(seed)
    f = np.concatenate([lows, np.sort(rng.uniform(lows[-1] * 1.15, top, 90))])
    q = np.where(f < lows[-1] * 1.1, rng.uniform(12, 22, len(f)), rng.uniform(18, 40, len(f)))
    level = np.where(f < lows[-1] * 1.1, 0.55, 0.33 * (1 + 1.6 * np.exp(-(np.log2(f / hill) / 0.55) ** 2)) * (lows[-1] / f) ** 0.35)
    g = level * np.exp(0.35 * rng.standard_normal(len(f))) * rng.choice([-1, 1], len(f))
    # above that the wood only follows: a dense, falling haze that carries bow noise and finger noise
    hf = np.sort(rng.uniform(top, 15000, 130))
    f, q = np.concatenate([f, hf]), np.concatenate([q, rng.uniform(25, 45, 130)])
    g = np.concatenate([g, 0.30 * (top / hf) ** 1.6 * np.exp(0.3 * rng.standard_normal(130)) * rng.choice([-1, 1], 130)])
    ir = modal(np.array([1.0]), (f, 2.2 * q / f, g), 0.16)
    ir /= np.sqrt((ir**2).sum())
    ir[0] += keep
    return fade(ir, 0, 0.03)


@lru_cache(3000)
def pluck(midi: int, vel: float, dur: float, take: int = 0, spot: float = 0.22, mute: float = 0.0) -> np.ndarray:
    """A gut string pulled aside by a fingertip and let go. mute 0..1 = the hand resting on it."""
    rng = np.random.default_rng((midi, int(vel * 100), take, 5))
    f0 = hz(midi)
    period = SR / f0
    t60 = 4.6 * 2 ** (-(midi - 50) / 14) * (1 - 0.88 * mute)
    n = seconds(min(dur + 0.6, t60 * 1.15))
    finger = pulse((0.0010 - 0.0006 * vel) * (f0 / 220) ** -0.3 * (1 + 1.5 * mute), 1.0, 1.2)
    gap = max(1, int(period * (spot + rng.uniform(-0.02, 0.02))))
    exc = np.zeros(gap + len(finger))
    exc[: len(finger)] += finger
    exc[gap:] -= finger
    y = np.zeros(n)
    for cents, weight, life in ((0.0, 1.0, 1.0), (1.3, 0.45, 1.5)):  # two directions of swing
        loss = 10 ** (-3 * period / SR / (t60 * life))
        y += weight * _pluck(exc, period * 2 ** (-(cents + rng.normal(0, 0.4)) / 1200), loss, min(0.45, 0.10 + 0.22 * mute + 40 / f0 * 0.2), n)
    y = fftconvolve(y, _box("harp"))[:n]
    y = band(y, max(40, f0 * 0.5), None, 1)
    y /= np.sqrt((y[: seconds(0.25)] ** 2).mean()) + 1e-9
    return _release(fade(y, 0.0004, 0.03), dur, 0.35) * 0.075 * vel**1.2


# ---------------------------------------------------------------- bowed strings
def _string_loss(midi: int) -> float:
    return float(np.interp(midi, [40, 69, 88], [0.45, 0.38, 0.12]))


@lru_cache(None)
def _bow_tuning(midi: int, beta: float) -> float:
    """The friction makes the string a little flat: play it once, measure, correct (ratio)."""
    f0, n = hz(midi), seconds(1.0)
    one = np.ones(n)
    y = _bowed(one * f0, one * 0.5, one * 0.2 * np.minimum(1, np.arange(n) / 2000), one * beta, one * 0, n, _string_loss(midi))[n // 2:]
    size = 1 << 18
    spec = np.abs(np.fft.rfft(y * np.hanning(len(y)), size))
    fr = np.fft.rfftfreq(size, 1 / SR)
    near = (fr > f0 * 0.93) & (fr < f0 * 1.07)
    k = np.argmax(np.where(near, spec, 0))
    a, b, c = np.log(spec[k - 1: k + 2] + 1e-12)
    peak = fr[k] + 0.5 * (a - c) / (a - 2 * b + c) * fr[1]
    return float(np.clip(f0 / peak, 0.96, 1.04))


@lru_cache(1500)
def bow(midi: int, vel: float, dur: float, players: int = 5, kind: str = "auto", vib: float = 1.0, attack: float = 0.18,
        swell: float = 0.0, take: int = 0, air: float = 0.0) -> np.ndarray:
    """A desk of players on one note. swell > 0 grows, < 0 fades. air 0..1: light, slow, close to the fingerboard."""
    if kind == "auto":
        kind = "cello" if midi < 57 else "viola" if midi < 69 else "violin"
    rng = np.random.default_rng((midi, int(vel * 100), players, take, int(dur * 100)))
    tail = 0.35
    n = seconds(dur + tail)
    t = np.arange(n) / SR
    out = np.zeros(n)
    beta0 = 0.127 + 0.05 * air
    base = hz(midi) * _bow_tuning(midi, round(beta0, 3))
    for _ in range(players):
        late = abs(rng.normal(0, 0.018)) if players > 1 else 0
        depth = vib * rng.uniform(9, 15) * np.clip((t - late - 0.25) / 0.6, 0, 1) * (1 if midi > 50 else 0.7)
        rate = rng.uniform(4.9, 5.9)
        cents = (rng.normal(0, 3.2) if players > 1 else 0) + depth * np.sin(2 * np.pi * rate * t + rng.uniform(0, 6)) + 1.6 * wander(n, 2.5, rng)
        a = attack * rng.uniform(0.85, 1.2)
        up = np.clip((t - late) / a, 0, 1)
        down = np.clip((dur + 0.06 * rng.standard_normal() - t) / 0.22, 0, 1)
        env = np.sin(up * np.pi / 2) ** 1.2 * np.sin(down * np.pi / 2) ** 0.8
        grow = 1 + swell * (np.clip(t / dur, 0, 1) - (0.5 if swell > 0 else 0.0))
        speed = (0.03 + (0.07 + 0.17 * vel) * grow * (1 + 0.05 * wander(n, 4, rng))) * env
        force = np.clip(0.30 + 0.40 * vel - 0.18 * air + 0.05 * wander(n, 3, rng), 0.05, 0.9) * np.ones(n)
        grit = band(noise(n, rng), 300, 7000, 1) * (0.05 + 0.08 * air)
        y = _bowed(base * 2 ** (cents / 1200), force, speed, np.full(n, beta0), grit, n, _string_loss(midi) + 0.10 * air)
        out += y * rng.uniform(0.85, 1.1)
    out = fftconvolve(out, _box(kind))[:n]
    out = band(out, max(45, hz(midi) * 0.6), 12500 - 7000 * air - 3500 * (1 - vel), 1)
    ref = out[seconds(min(0.3, dur * 0.4)): seconds(dur)]
    out /= np.sqrt((ref**2).mean()) + 1e-9
    shape = 1.0 if swell == 0 else (1 + swell * (np.clip(t / dur, 0, 1) - (0.5 if swell > 0 else 0.0)))
    return fade(out * shape, 0.004, 0.08) * 0.055 * vel**1.25


# ---------------------------------------------------------------- wood and iron, small
@lru_cache(None)
def wood(midi: int, vel: float, take: int = 0) -> np.ndarray:
    """A tuned hardwood bar under a wrapped mallet."""
    rng = np.random.default_rng((midi, take, 8))
    f0 = hz(midi)
    f = f0 * np.array([1, 3.93, 9.3, 2.7])
    t = np.array([0.55, 0.16, 0.06, 0.05]) * 2 ** (-(midi - 60) / 16)
    y = modal(pulse((0.0022 - 0.0012 * vel) * (f0 / 262) ** -0.3), (f, t, np.array([1, 0.45, 0.25, 0.3])), 0.8)
    y += 0.25 * modal(pulse(0.002), bar("board", 0.02, 0.4, rng, 0.3, top=2500, wide=0.08, held=3), 0.8)
    return fade(y / np.abs(y).max(), 0.0005, 0.03) * 0.22 * vel**1.2


@lru_cache(None)
def glass(midi: int, vel: float, take: int = 0) -> np.ndarray:
    """The glass eyes of the harness, touched."""
    f = hz(midi) * np.array([1, 2.756, 5.404]) * (1 + 0.0006 * take)
    y = modal(pulse(0.0005), (f, np.array([1.5, 0.6, 0.2]), np.array([1, 0.35, 0.15])), 1.8)
    return fade(y / np.abs(y).max(), 0.0005, 0.1) * 0.10 * vel


@lru_cache(None)
def thump(vel: float, take: int = 0) -> np.ndarray:
    """The loom's own beat, heard from the next room: the drum of this score."""
    y = band(sfx.beat(np.random.default_rng(900 + take)), 42, 900, 1)
    return y / np.abs(y).max() * 0.42 * vel


@lru_cache(None)
def knock(vel: float, take: int = 0) -> np.ndarray:
    return sfx.norm(band(sfx.shuttle_catch(np.random.default_rng(700 + take)), 200, 5000, 1), 0.20 * vel)


@lru_cache(None)
def tick(vel: float, take: int = 0) -> np.ndarray:
    return sfx.norm(sfx.ratchet(np.random.default_rng(500 + take)), 0.10 * vel)


@lru_cache(None)
def whisk(vel: float, dur: float, take: int = 0) -> np.ndarray:
    """Shuttle on the race, as a brush."""
    return sfx.norm(band(sfx.shuttle_run(np.random.default_rng(300 + take), dur, land=False), 500, 8000, 1), 0.10 * vel)


if __name__ == "__main__":  # tuning and level of every instrument
    import soundfile as sf
    out = Path(__file__).resolve().parents[1] / "build/sound/inst"
    out.mkdir(parents=True, exist_ok=True)

    def pitch_of(y: np.ndarray, f0: float) -> float:
        y = y[seconds(0.15): seconds(1.2)]
        s = np.abs(np.fft.rfft(y * np.hanning(len(y)), 1 << 18))
        fr = np.fft.rfftfreq(1 << 18, 1 / SR)
        ok = (fr > f0 * 0.94) & (fr < f0 * 1.06)
        return 1200 * math.log2(fr[np.argmax(np.where(ok, s, 0))] / f0)

    for name, play in (("piano", lambda m: piano(m, 0.5, 2.0)), ("pluck", lambda m: pluck(m, 0.6, 2.0)), ("bow", lambda m: bow(m, 0.5, 2.0)),
                       ("solo", lambda m: bow(m, 0.6, 2.0, players=1, vib=0))):
        tape = []
        for m in (38, 45, 50, 57, 62, 69, 74, 81, 86):
            y = play(m)
            tape.append(np.pad(y, (0, seconds(0.2))))
            s = np.abs(np.fft.rfft(y[: seconds(1.0)])) ** 2
            fr = np.fft.rfftfreq(seconds(1.0) if len(y) > SR else len(y), 1 / SR)
            harm = sum(s[(fr > hz(m) * k * 0.97) & (fr < hz(m) * k * 1.03)].sum() for k in range(1, 40)) / s.sum()
            print(f"{name:6s} {m} {pitch_of(y, hz(m)):+6.1f} cents  rms {np.sqrt((y[:SR]**2).mean()):.3f} peak {np.abs(y).max():.3f}  "
                  f"centroid {(fr * s).sum() / s.sum():5.0f} ({(fr * s).sum() / s.sum() / hz(m):4.1f}x)  in the harmonics {harm:.2f}")
        sf.write(out / f"{name}.wav", np.concatenate(tape), SR)
