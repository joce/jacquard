"""The loom's sounds, by physical modelling. Every part is a real size from shared/loom.json.

A sound here is always a force (contact, friction, stick-slip) through the resonances of the
wood, wire or iron it acts on. Each maker takes a random generator, so no two are alike.

    uv run python audio/sfx.py            write one of everything to build/sound/sfx/ and print measurements
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dsp import (SR, add, band, bar, db, fade, merge, modal, noise, pan, pulse, reverb, seconds, wander)

Rng = np.random.Generator


# ---------------------------------------------------------------- bodies that sound
def frame_body(rng: Rng):
    """The loom frame: 2.6 m walnut and beech timbers, pegged and loaded, so it knocks rather than rings."""
    return merge((bar("beam", 0.14, 2.6, rng, 0.21, top=1500, held=1.5, spread=0.03), 1.0),
                 (bar("beam", 0.10, 1.3, rng, 0.33, top=2200, held=1.6, spread=0.03), 0.8),
                 (bar("beam", 0.12, 1.85, rng, 0.4, top=1800, held=1.5, spread=0.03), 0.6))


def sley_body(rng: Rng):
    return merge((bar("walnut", 0.07, 1.1, rng, 0.45, top=3500, wide=0.12, held=2.2, spread=0.02), 1.0), (frame_body(rng), 0.8))


def rest_board(rng: Rng):
    return bar("board", 0.019, 0.40, rng, rng.uniform(0.1, 0.9), top=6000, wide=0.23, held=2.0, spread=0.02)


def prism(rng: Rng):
    return merge((bar("board", 0.062, 0.43, rng, 0.3, top=7000, held=1.4), 1.0),
                 (bar("board", 0.03, 0.5, rng, 0.4, top=5000, wide=0.08, held=2), 0.6))


def hook_wire(rng: Rng, held: float = 1.0):
    return bar("wire", 0.0022, 0.345 * rng.uniform(0.98, 1.02), rng, rng.uniform(0.02, 0.1), top=13000, held=held, spread=0.015)


# ---------------------------------------------------------------- small contacts
@lru_cache(None)
def _ticks(kind: str, count: int = 40) -> tuple[np.ndarray, ...]:
    """A shelf of small contacts, each a little different, to scatter by the hundred."""
    rng = np.random.default_rng({"hook": 1, "drop": 2, "needle": 3, "mail": 4, "lingo": 5, "card": 6, "dent": 7}[kind])
    out = []
    for _ in range(count):
        if kind == "hook":  # iron crook taken by an iron blade, loaded by its cord
            y = modal(pulse(rng.uniform(0.00010, 0.00022)), hook_wire(rng, rng.uniform(3, 7)), 0.12)
            y += 0.22 * modal(pulse(0.0004), bar("iron", 0.0025, 0.40, rng, 0.4, top=5000, wide=0.026, held=22), 0.12)
        elif kind == "drop":  # lower bend of the hook landing on the board
            y = 0.5 * modal(pulse(rng.uniform(0.0002, 0.0004)), hook_wire(rng, rng.uniform(6, 14)), 0.12)
            y += 1.0 * modal(pulse(rng.uniform(0.0005, 0.0009)), rest_board(rng), 0.12)
        elif kind == "needle":  # wire point on pasteboard: almost no ring
            y = modal(pulse(rng.uniform(0.0003, 0.0007)), bar("pasteboard", 0.0012, 0.10, rng, rng.random(), top=7000, wide=0.062, held=1.2), 0.05)
            y += 0.12 * modal(pulse(0.0003), bar("wire", 0.0017, 0.30, rng, 0.05, top=9000, held=12), 0.05)
        elif kind == "mail":
            y = modal(pulse(0.00016), bar("glass", 0.0022, 0.027, rng, 0.2, top=17000, held=14), 0.05)
        elif kind == "lingo":  # soft lead wires touching
            y = modal(pulse(0.0006), bar("lead", 0.003, 0.30, rng, rng.random(), top=6000, held=1.3), 0.06)
        elif kind == "card":  # a stiff card falling flat on another
            n = seconds(0.05)
            puff = band(noise(n, rng), 250, 2600) * np.exp(-np.arange(n) / SR / 0.008)
            y = 0.02 * puff + modal(pulse(0.0012), bar("pasteboard", 0.0012, 0.416, rng, 0.45, top=5000, wide=0.062), 0.05)
        else:  # reed dents: thin steel, brushed
            y = modal(pulse(0.0002), bar("iron", 0.0004, 0.10, rng, 0.5, top=9000, held=30), 0.04)
        out.append(fade(y / np.sqrt((y**2).sum()) * 0.1, 0.0, 0.01))
    return tuple(out)


def scatter(kind: str, times: np.ndarray, gains: np.ndarray, dur: float, rng: Rng) -> np.ndarray:
    bed = np.zeros(seconds(dur))
    shelf = _ticks(kind)
    for t, g in zip(times, gains):
        add(bed, shelf[rng.integers(len(shelf))], t, g)
    return bed


def rub(dur: float, rng: Rng, speed: np.ndarray, body, grain: float, rough: float = 0.6) -> np.ndarray:
    """Wood sliding on wood: noise whose brightness and strength follow the speed (0..1), through a body."""
    n = seconds(dur)
    v = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(speed)), speed)
    a, b = band(noise(n, rng), 120, grain * 0.5, 1), band(noise(n, rng), grain * 0.5, grain * 2.2, 1)
    lumps = 1 + rough * wander(n, 45, rng)
    f = (a * 0.7 * v**0.8 + b * v**1.7) * np.clip(lumps, 0.1, 3)
    y = modal(f * 0.02, body, dur)
    return y / (np.abs(y).max() + 1e-9)


def creak(dur: float, rng: Rng, start: float, end: float, body, soft: float = 0.0012, jitter: float = 0.12) -> np.ndarray:
    """Stick-slip: a joint or a rope lets go again and again, `start` to `end` times a second."""
    f = np.zeros(seconds(dur))
    t = rng.uniform(0.0, 0.02)
    while t < dur * 0.97:
        u = t / dur
        size = np.sin(np.pi * u) ** 0.7 * np.exp(0.5 * rng.standard_normal())
        add(f, pulse(soft * rng.uniform(0.7, 1.4)), t, size)
        rate = start * (end / start) ** u
        t += max(0.004, (1 + jitter * rng.standard_normal()) / rate)
        if rng.random() < 0.02:
            t += rng.uniform(0.02, 0.06)
    y = modal(f, body, dur + 0.12)
    return y / (np.abs(y).max() + 1e-9)


def norm(x: np.ndarray, peak: float) -> np.ndarray:
    return x * peak / (np.abs(x).max() + 1e-12)


def rasp(x: np.ndarray) -> np.ndarray:
    return band(x, 45, None, 2)


# ---------------------------------------------------------------- the machine's voices. All mono, dry, peak about `level`
def treadle_down(rng: Rng, dur: float = 0.5) -> np.ndarray:
    """Foot on the board, hinge and rope take the load, the beam moves the air."""
    y = np.zeros(seconds(dur + 0.45))
    foot = modal(pulse(rng.uniform(0.005, 0.008)), merge((bar("beam", 0.045, 1.9, rng, 0.05, top=1200, held=2), 1), (frame_body(rng), 0.5)), 0.4)
    add(y, norm(foot, 0.55), 0.0)
    hinge = creak(dur * 0.8, rng, rng.uniform(38, 55), rng.uniform(70, 110), bar("beam", 0.045, 0.5, rng, 0.2, top=4200, held=1.3), 0.0006)
    add(y, hinge, dur * 0.08, 0.12 * rng.uniform(0.6, 1.3))
    add(y, rope(rng, dur * 0.9), dur * 0.05, 0.06)
    return rasp(y)


def treadle_up(rng: Rng, dur: float = 0.5) -> np.ndarray:
    y = np.zeros(seconds(dur + 0.4))
    add(y, creak(dur * 0.7, rng, rng.uniform(70, 95), rng.uniform(35, 45), bar("beam", 0.045, 0.5, rng, 0.2, top=4000, held=1.3), 0.0007), 0.03, 0.09)
    add(y, rope(rng, dur * 0.8), 0.02, 0.04)
    add(y, norm(modal(pulse(0.007), frame_body(rng), 0.35), 0.18), dur * 0.95)
    return rasp(y)


def rope(rng: Rng, dur: float) -> np.ndarray:
    """Hemp tightening over a pulley: fibres slip in bursts."""
    n = seconds(dur)
    y = creak(dur, rng, rng.uniform(16, 26), rng.uniform(24, 40), bar("board", 0.03, 0.3, rng, 0.3, top=3200, held=3), 0.0016, 0.35)[:n]
    fibres = band(noise(n, rng), 900, 3800) * np.clip(wander(n, 24, rng), 0, 2) ** 2 * np.sin(np.linspace(0, np.pi, n))
    return y + 0.5 * fibres / (np.abs(fibres).max() + 1e-9)


def griffe_up(rng: Rng, hooks: int = 200, dur: float = 0.5) -> np.ndarray:
    """The knives take the hooks (a shower of ticks), then the loaded frame slides up its grooves."""
    y = np.zeros(seconds(dur + 0.3))
    k = max(1, int(hooks))
    t = np.abs(rng.normal(0.018, 0.013, k)) + rng.choice([0, 0.007, 0.013], k)  # eight blades, none quite level
    g = np.exp(0.6 * rng.standard_normal(k))
    crowd = 1 / k**0.38  # neighbours load the same blade, so many hooks are denser, not k times louder
    y += scatter("hook", t, g * crowd * 1.5, dur + 0.3, rng)
    later = rng.integers(k // 6 + 2, k // 3 + 4)  # wires chatter in the grid on the way
    y += scatter("hook", 0.05 + (dur * 0.8) * rng.beta(1.6, 2.2, later), 0.35 * crowd * np.exp(0.7 * rng.standard_normal(later)), dur + 0.3, rng)
    m = min(220, k * 2)
    y += scatter("lingo", 0.03 + dur * rng.beta(1.5, 2.0, m), 0.10 * np.exp(0.5 * rng.standard_normal(m)), dur + 0.3, rng)
    y += scatter("mail", 0.03 + dur * rng.beta(1.5, 2.0, m // 5), 0.05 * np.exp(0.5 * rng.standard_normal(m // 5)), dur + 0.3, rng)
    y = norm(y, 1.0)
    add(y, rub(dur, rng, np.sin(np.linspace(0, np.pi, 40)), prism(rng), 1500), 0.0, 0.07)
    add(y, norm(modal(pulse(0.004), frame_body(rng), 0.3), 0.22), 0.012)
    return rasp(norm(y, 0.42 * min(1.0, 0.45 + k / 360)))


def griffe_slide(rng: Rng, dur: float = 0.5) -> np.ndarray:
    """Only the loaded frame in its grooves, with the weights starting to move under it."""
    y = np.zeros(seconds(dur + 0.3))
    add(y, rub(dur, rng, np.sin(np.linspace(0, np.pi, 40)), prism(rng), 1500), 0.0, 0.10)
    m = 160
    y += scatter("lingo", 0.03 + dur * rng.beta(1.5, 2.0, m), 0.12 * np.exp(0.5 * rng.standard_normal(m)), dur + 0.3, rng)
    add(y, norm(modal(pulse(0.004), frame_body(rng), 0.3), 0.12), 0.0)
    return rasp(y)


def hooks_tick(rng: Rng, hooks: int = 200) -> np.ndarray:
    """The blades take the crooks: one clear tick for one hook, a shower for hundreds."""
    k = max(1, int(hooks))
    t = 0.001 + (np.abs(rng.normal(0.014, 0.012, k)) + rng.choice([0, 0.007, 0.013], k) if k > 1 else np.zeros(1))
    y = norm(scatter("hook", t, np.exp(0.5 * rng.standard_normal(k)), 0.3, rng), 0.40 * min(1.0, 0.55 + k / 400))
    add(y, norm(modal(pulse(0.003), frame_body(rng), 0.25), 0.05), t.min())
    return rasp(y)


def griffe_land(rng: Rng) -> np.ndarray:
    """The griffe back on its stops: iron and walnut on felted wood."""
    y = np.zeros(seconds(0.5))
    add(y, norm(modal(pulse(0.0045), merge((frame_body(rng), 1.0), (prism(rng), 0.6)), 0.45), 0.34), 0.0)
    add(y, norm(modal(pulse(0.0006), bar("iron", 0.0025, 0.40, rng, 0.4, top=6000, wide=0.026, held=20), 0.15), 0.06), 0.001)
    return rasp(y)


def cylinder_out(rng: Rng, dur: float = 0.2) -> np.ndarray:
    """The batten swings away: roller in its iron groove, pivots, then the corner in the catch, creaking round."""
    y = np.zeros(seconds(dur + 0.2))
    add(y, rub(dur, rng, np.sin(np.linspace(0, np.pi, 40)), prism(rng), 900), 0.0, 0.05)
    small = bar("iron", 0.008, 0.07, rng, 0.2, top=14000, held=16)
    add(y, norm(modal(pulse(0.0003), merge((small, 0.7), (prism(rng), 1.0)), 0.15), 0.16), dur * 0.35)
    add(y, creak(dur * 0.6, rng, 60, 130, prism(rng), 0.0009), dur * 0.38, 0.05)
    return rasp(y)


def griffe_down(rng: Rng, hooks: int = 200, dur: float = 0.5) -> np.ndarray:
    """Knives slip past the resting heads; at the end the lifted hooks land on the board and the weights settle."""
    y = np.zeros(seconds(dur + 0.45))
    k = max(1, int(hooks))
    m = k // 3 + 3
    y += scatter("hook", dur * (0.45 + 0.5 * rng.beta(2.5, 1.6, m)), 0.22 / k**0.3 * np.exp(0.7 * rng.standard_normal(m)), dur + 0.45, rng)
    add(y, rub(dur, rng, np.sin(np.linspace(0, np.pi, 40)) ** 0.8, prism(rng), 1200), 0.0, 0.035)
    m = min(200, k)
    y += scatter("lingo", dur * (0.3 + 0.9 * rng.beta(2, 1.6, m)), 0.12 * np.exp(0.5 * rng.standard_normal(m)), dur + 0.45, rng)
    add(y, hooks_drop(rng, k), dur - 0.03, 1.0)
    return rasp(y)


def hooks_drop(rng: Rng, hooks: int = 200) -> np.ndarray:
    k = max(1, int(hooks))
    t = 0.005 + np.abs(rng.normal(0.022, 0.016, k))
    y = scatter("drop", t, np.exp(0.5 * rng.standard_normal(k)) / k**0.4, 0.32, rng)
    bounce = rng.random(k) < 0.4
    y += scatter("drop", t[bounce] + rng.uniform(0.02, 0.05, bounce.sum()), 0.3 / k**0.4 * np.ones(bounce.sum()), 0.32, rng)
    y = norm(y + scatter("hook", t, 0.5 * np.exp(0.5 * rng.standard_normal(k)) / k**0.4, 0.32, rng), 1.0)
    add(y, norm(modal(pulse(0.005), merge((rest_board(rng), 0.7), (frame_body(rng), 1.0)), 0.3), 0.55), 0.018)
    return rasp(norm(y, 0.45 * min(1.0, 0.45 + k / 360)))


def card_press(rng: Rng, blanks: int = 200) -> np.ndarray:
    """Hundreds of needle points meet the pasteboard; the batten stops, softly, against the board."""
    k = max(4, int(blanks))
    y = norm(scatter("needle", 0.002 + np.abs(rng.normal(0.010, 0.009, k)), np.exp(0.5 * rng.standard_normal(k)), 0.4, rng), 0.24)
    add(y, _ticks("card")[rng.integers(40)], 0.0, 1.2)
    add(y, norm(modal(pulse(0.0026), merge((prism(rng), 1.0), (frame_body(rng), 0.3)), 0.3), 0.12), 0.012)
    springs = modal(noise(seconds(0.05), rng) * np.hanning(seconds(0.05)) * 0.02, bar("wire", 0.0012, 0.12, rng, 0.2, top=9000, held=9), 0.12)
    add(y, norm(springs, 0.03), 0.012)
    return rasp(norm(y, 0.30))


def catch_click(rng: Rng) -> np.ndarray:
    """The iron foot of the hammer slaps down flat on the lantern: a small, dry, definite click."""
    iron = merge((bar("iron", 0.010, 0.085, rng, 0.2, top=15000, wide=0.03, held=7, spread=0.02), 0.8),
                 (bar("iron", 0.009, 0.22, rng, 0.03, top=11000, held=34, spread=0.03), 1.0))
    y = np.zeros(seconds(0.35))
    add(y, norm(modal(pulse(0.00016), iron, 0.2), 0.62), 0.0)
    add(y, norm(modal(pulse(0.0009), prism(rng), 0.2), 0.32), 0.0003)
    add(y, norm(modal(pulse(0.0003), iron, 0.2), 0.12), rng.uniform(0.020, 0.032))
    add(y, norm(modal(pulse(0.004), frame_body(rng), 0.3), 0.14), 0.001)
    return norm(y, 0.5)


def card_fold(rng: Rng, cards: int = 7, dur: float = 0.45) -> np.ndarray:
    """The chain moves on by one: laced cards tip over the prism and hang, wires tap the cradle."""
    y = np.zeros(seconds(dur + 0.15))
    for i in range(cards):
        t = dur * (i + rng.uniform(0, 0.8)) / cards
        add(y, _ticks("card")[rng.integers(40)], t, 1.0 * np.exp(0.4 * rng.standard_normal()))
        if rng.random() < 0.3:
            add(y, _ticks("hook")[rng.integers(40)], t + 0.006, 0.15)
    sweep = band(noise(len(y), rng), 700, 3500) * np.clip(wander(len(y), 20, rng), 0, 2) * np.hanning(len(y))
    return rasp(norm(y + 0.004 * sweep, 0.22))


def cylinder_turn(rng: Rng, dur: float = 0.22) -> np.ndarray:
    """Catch takes the corner, the prism creaks round under the hammer, clack, and the cards follow."""
    y = np.zeros(seconds(dur + 0.75))
    small = bar("iron", 0.008, 0.07, rng, 0.2, top=14000, held=16)
    add(y, norm(modal(pulse(0.0003), merge((small, 0.7), (prism(rng), 1.0)), 0.15), 0.16), 0.0)
    add(y, creak(dur * 0.8, rng, 60, 130, prism(rng), 0.0009), dur * 0.1, 0.035)
    add(y, catch_click(rng), dur, 0.9)
    add(y, card_fold(rng, rng.integers(5, 9)), dur + 0.03, 1.0)
    return rasp(y)


def shuttle_run(rng: Rng, dur: float = 0.29, land: bool = True) -> np.ndarray:
    """Boxwood skimming over the lower threads and the race, then the box."""
    y = np.zeros(seconds(dur + 0.4))
    u = np.linspace(0, 1, 60)
    speed = np.clip(np.minimum(u / 0.08, 1) * (1 - 0.35 * u), 0, 1)
    body = merge((bar("boxwood", 0.025, 0.25, rng, 0.2, top=9000, wide=0.035, held=2.5), 1.0), (bar("board", 0.03, 1.2, rng, 0.3, top=4000, held=2.5), 0.9))
    add(y, rub(dur, rng, speed, body, 2600, 0.45), 0.0, 0.16)
    n = seconds(dur)
    hiss = band(noise(n, rng), 1800, 7500, 1) * np.interp(np.linspace(0, 1, n), u, speed) ** 2 * (1 + 0.5 * wander(n, 90, rng))
    add(y, hiss, 0.0, 0.007)  # silk under the shuttle
    add(y, norm(modal(pulse(0.0028), body, 0.2), 0.14), 0.0)  # the hand lets go
    if land:
        add(y, shuttle_catch(rng), dur, 1.0)
    return rasp(y)


def shuttle_catch(rng: Rng) -> np.ndarray:
    box = merge((bar("boxwood", 0.025, 0.25, rng, 0.05, top=9000, wide=0.035, held=2.2), 1.0), (bar("board", 0.018, 0.32, rng, 0.3, top=5000, wide=0.09, held=2.0), 1.1), (bar("board", 0.024, 0.55, rng, 0.2, top=4000, wide=0.12, held=2.4), 1.0), (frame_body(rng), 0.35))
    y = np.zeros(seconds(0.35))
    add(y, norm(modal(pulse(rng.uniform(0.0006, 0.0010)), box, 0.25), 0.42), 0.0)
    add(y, norm(modal(pulse(0.0016), box, 0.2), 0.13), rng.uniform(0.035, 0.055))
    add(y, norm(modal(pulse(0.0007), bar("boxwood", 0.012, 0.09, rng, 0.2, top=9000, held=3), 0.1), 0.06), rng.uniform(0.012, 0.025))  # the quill shakes
    return rasp(y)


def beat(rng: Rng) -> np.ndarray:
    """Three kilos of walnut stopped by cloth: deep, short, with the brush of the reed and the frame answering."""
    y = np.zeros(seconds(0.7))
    add(y, norm(modal(pulse(rng.uniform(0.0075, 0.0095)), sley_body(rng), 0.6), 0.75), 0.004)
    add(y, norm(modal(pulse(0.0014), sley_body(rng), 0.4), 0.34), 0.0050)
    k = 130
    dents = scatter("dent", np.abs(rng.normal(0.004, 0.005, k)), np.exp(0.5 * rng.standard_normal(k)), 0.12, rng)
    add(y, norm(dents, 0.20), 0.0)
    add(y, norm(modal(pulse(0.004), frame_body(rng), 0.3), 0.16), rng.uniform(0.028, 0.045))
    n = seconds(0.09)
    add(y, band(noise(n, rng), 300, 1600) * np.hanning(n) * 0.02, 0.0)  # weft packed into silk
    return rasp(y)


def ratchet(rng: Rng) -> np.ndarray:
    pawl = bar("iron", 0.007, 0.075, rng, 0.1, top=15000, wide=0.02, held=10)
    y = np.zeros(seconds(0.2))
    add(y, norm(modal(pulse(0.00018), pawl, 0.15), 0.18), 0.0)
    add(y, norm(modal(pulse(0.001), bar("beam", 0.07, 0.5, rng, 0.2, top=3000, held=2), 0.15), 0.10), 0.0003)
    return rasp(y)


def lingo_rattle(rng: Rng, dur: float = 0.7) -> np.ndarray:
    n = 260
    t = dur * rng.beta(1.3, 2.4, n)
    y = scatter("lingo", t, np.exp(0.6 * rng.standard_normal(n)), dur + 0.1, rng)
    y += scatter("mail", dur * rng.beta(1.3, 2.4, 40), 0.35 * np.exp(0.6 * rng.standard_normal(40)), dur + 0.1, rng)
    return rasp(norm(y, 0.14))


def punch(rng: Rng) -> np.ndarray:
    """A steel punch through pasteboard over a hardwood block; the round chad falls."""
    y = np.zeros(seconds(0.4))
    board = bar("pasteboard", 0.0012, 0.2, rng, 0.4, top=6000, wide=0.062)
    n = seconds(0.012)
    add(y, norm(band(noise(n, rng), 600, 6000) * np.exp(-np.arange(n) / SR / 0.003), 0.28), 0.0)
    add(y, norm(modal(pulse(0.0007), board, 0.1), 0.4), 0.0)
    add(y, norm(modal(pulse(0.0022), bar("board", 0.05, 0.3, rng, 0.4, top=3500, wide=0.12, held=2), 0.2), 0.5), 0.0025)
    add(y, norm(modal(pulse(0.0002), bar("iron", 0.008, 0.10, rng, 0.05, top=12000, held=22), 0.08), 0.09), 0.0025)
    for t in (rng.uniform(0.13, 0.18), rng.uniform(0.2, 0.24)):
        add(y, _ticks("needle")[rng.integers(40)], t, 0.35)
    return rasp(y)


def cloth_turn(rng: Rng, dur: float = 1.8) -> np.ndarray:
    """A length of silk lifted and turned: scroop, the dry whisper of silk, over a slow breath of air."""
    n = seconds(dur)
    env = np.sin(np.linspace(0, np.pi, n)) ** 1.2
    whisper = band(noise(n, rng), 2200, 9000, 1) * np.clip(0.4 + wander(n, 14, rng), 0, 2) ** 1.5
    air = band(noise(n, rng), 120, 700, 1)
    return norm((whisper * 0.5 + air * 0.8) * env, 0.12)


def room_tone(dur: float, rng: Rng) -> np.ndarray:
    """Stereo: still air in a stone room, a breath of wind outside, wood settling now and then."""
    n = seconds(dur)
    out = np.zeros((n, 2))
    both = noise(n, rng)
    for c in (0, 1):
        x = 0.7 * both + 0.7 * noise(n, rng)
        low = band(x, 40, 220, 1) * 1.0 + band(x, 200, 1200, 1) * 0.12
        wind = band(noise(n, rng), 180, 520, 2) * (0.5 + 0.5 * np.clip(wander(n, 0.25, rng), -1, 1)) * 0.35
        out[:, c] = low + wind
    out *= db(-52) / np.sqrt((out**2).mean())
    t = rng.uniform(2, 6)
    while t < dur - 1:
        tick = norm(modal(pulse(rng.uniform(0.0008, 0.002)), bar("beam", 0.08, rng.uniform(0.6, 1.8), rng, rng.random(), top=2600, held=1.3), 0.2), db(rng.uniform(-48, -40)))
        wet = reverb(tick, "workshop") * 0.8
        add(out, wet + pan(np.pad(tick, (0, len(wet) - len(tick))), rng.uniform(-0.7, 0.7)), t)
        t += rng.uniform(4, 11)
    return out


# ---------------------------------------------------------------- one whole pick
def render_pick(pick_seconds: float = 1.7, hooks: int = 200, blanks: int = 200, direction: int = 1, seed: int | None = None,
                wet: float = 0.35, cues: dict | None = None) -> np.ndarray:
    """A full pick laid out on the phases of loomlib/cycle.py. Stereo, starts at phase 0; longer than the pick by its tail.

    direction: 1 = the shuttle runs to the right. cues: gain per part, to leave some out or bring them near.
    """
    rng = np.random.default_rng(seed)
    T = pick_seconds
    c = {"treadle": 1, "griffe-up": 1, "cylinder-turn": 1, "shuttle": 1, "beat": 1, "card-press": 1, "griffe-down": 1, "ratchet": 1} | (cues or {})
    bed = np.zeros((seconds(T + 1.2), 2))
    left, up = -0.45, -0.12
    add(bed, pan(treadle_down(rng, min(0.9, 0.30 * T)), 0.1), 0.0, c["treadle"])
    add(bed, pan(griffe_up(rng, hooks, min(1.4, 0.29 * T)), up), 0.05 * T, c["griffe-up"])
    turn = min(0.9, 0.13 * T)
    add(bed, pan(cylinder_turn(rng, turn), left), 0.12 * T, c["cylinder-turn"])
    for k in range(3):
        add(bed, pan(ratchet(rng), 0.25), (0.10 + 0.07 * k) * T, 0.5 * c["ratchet"])
    run = 0.17 * T
    s = shuttle_run(rng, run)
    path = np.interp(np.arange(len(s)) / SR, [0, run], [-0.75, 0.75]) * direction
    add(bed, pan(s, path), 0.38 * T, c["shuttle"])
    add(bed, pan(treadle_up(rng, min(0.9, 0.28 * T)), 0.1), 0.60 * T, c["treadle"])
    add(bed, pan(beat(rng), 0.0), 0.75 * T, c["beat"])
    add(bed, pan(card_press(rng, blanks), left), 0.81 * T, c["card-press"])
    down = min(1.2, 0.30 * T)
    add(bed, pan(griffe_down(rng, hooks, down), up), 0.90 * T - down, c["griffe-down"])
    room = reverb(bed, "workshop")
    out = 0.7 * (np.pad(bed, ((0, len(room) - len(bed)), (0, 0))) + wet * room)
    return out


# ---------------------------------------------------------------- checks
def decay_time(x: np.ndarray, lo: float, hi: float) -> float:
    """T60 (s) from the slope between -5 and -25 dB of the backward-integrated energy in a band."""
    y = band(x, lo, hi, 3)
    e = np.cumsum(y[::-1] ** 2)[::-1]
    d = 10 * np.log10(e / e[0] + 1e-15)
    a, b = np.argmax(d < -5), np.argmax(d < -25)
    return 3 * (b - a) / SR


ALL = {"treadle_down": treadle_down, "treadle_up": treadle_up, "rope": lambda r: 0.2 * rope(r, 0.6), "griffe_up": griffe_up, "griffe_slide": griffe_slide, "hooks_tick": hooks_tick, "one_hook": lambda r: hooks_tick(r, 1), "griffe_land": griffe_land, "cylinder_out": cylinder_out, "griffe_down": griffe_down,
       "hooks_drop": hooks_drop, "card_press": card_press, "catch_click": catch_click, "card_fold": card_fold, "cylinder_turn": cylinder_turn,
       "shuttle_run": shuttle_run, "shuttle_catch": shuttle_catch, "beat": beat, "ratchet": ratchet, "lingo_rattle": lingo_rattle, "punch": punch, "cloth_turn": cloth_turn}

if __name__ == "__main__":
    import soundfile as sf
    out = Path(__file__).resolve().parents[1] / "build/sound/sfx"
    out.mkdir(parents=True, exist_ok=True)
    for name, make in ALL.items():
        x = make(np.random.default_rng(3))
        sf.write(out / f"{name}.wav", x, SR)
        spec = np.abs(np.fft.rfft(x)) ** 2
        f = np.fft.rfftfreq(len(x), 1 / SR)
        share = [100 * spec[(f >= a) & (f < b)].sum() / spec.sum() for a, b in ((0, 200), (200, 800), (800, 3000), (3000, 20000))]
        print(f"{name:14s} {len(x) / SR:4.2f}s peak {np.abs(x).max():.2f} centroid {(f * spec).sum() / spec.sum():6.0f} Hz  "
              f"<200 {share[0]:3.0f}%  200-800 {share[1]:3.0f}%  0.8-3k {share[2]:3.0f}%  >3k {share[3]:3.0f}%  "
              f"T60 low {decay_time(x, 60, 300):.2f} mid {decay_time(x, 500, 2000):.2f} high {decay_time(x, 3000, 10000):.2f}")
    demo = np.zeros((seconds(8 * 1.7 + 2), 2))
    for k in range(8):
        add(demo, render_pick(1.7, seed=k, direction=1 if k % 2 == 0 else -1), 1.7 * k)
    sf.write(out / "eight_picks.wav", demo, SR)
    print("eight picks: peak", round(np.abs(demo).max(), 2))
    ir = reverb(np.r_[1.0, np.zeros(10)], "workshop")[:, 0]
    print("workshop T60 by band", [round(decay_time(ir, a, b), 2) for a, b in ((90, 180), (350, 700), (1400, 2800), (5600, 11000))])
    ir = reverb(np.r_[1.0, np.zeros(10)], "hall")[:, 0]
    print("hall T60 by band", [round(decay_time(ir, a, b), 2) for a, b in ((90, 180), (350, 700), (1400, 2800), (5600, 11000))])
