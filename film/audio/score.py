"""The score, composed in code and played by instruments.py. Follows timing.json, so it moves with the film.

The idea. A card column has eight rows, and a harness of eight strings hangs under them: a hole sounds its string.
Three things are read that way.
  1. The ground. The cloth of this film is tied by an eight-end satin: its cards hold the holes 1 4 7 2 5 8 3 6, one a
     pick. Read down the cards of flowers-and-leaves.deck.json that is a rolling arpeggio, and it runs under everything.
     The chord is the harness: change the strings and the same cards play a new harmony.
  2. The tune. Eight bars, one hole at a time, on the eight steps D to D.
  3. The two faces. Turn the cards over and row 1 becomes row 8: the tune stands on its head. The whole film plays the
     BACK, which falls, in B minor. At "This is the front" the same cards are turned: it climbs, in D major.

    uv run python audio/score.py [--shot s05]     -> build/sound/score.wav, music.json, theme-card.json
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import instruments as ins
from dsp import SR, add, band, db, pan, reverb, seconds

HERE = Path(__file__).resolve().parent
FILM = HERE.parent
OUT = FILM / "build/sound"

# ---------------------------------------------------------------- the material
STEPS = [62, 64, 66, 67, 69, 71, 73, 74]  # the eight strings of the tune, low to high; the top row of a card is the top string
FRONT = [  # (step 1..8, length in eighths), one list per bar
    [(1, 3), (2, 1), (3, 4)], [(5, 3), (6, 1), (5, 4)], [(6, 2), (5, 2), (8, 4)], [(7, 4), (6, 4)],
    [(1, 3), (2, 1), (3, 2), (5, 2)], [(6, 3), (5, 1), (6, 2), (8, 2)], [(4, 2), (5, 2), (6, 2), (7, 2)], [(8, 8)]]
BACK = [[(9 - s, n) for s, n in bar] for bar in FRONT]  # the card turned over
FRONT_CHORDS = ["D", "A/C#", "Bm", "G", "D/F#", "G", "A7s>A", "D"]
BACK_CHORDS = ["Bm", "Em", "D/F#", "A>F#m", "G", "D/F#", "Em", "Bm"]
HARNESS = {  # eight strings per chord, low to high
    "Bm": [47, 54, 59, 61, 62, 66, 71, 73], "G": [43, 50, 57, 59, 62, 66, 69, 71], "D": [38, 50, 57, 62, 64, 66, 69, 74],
    "D/F#": [42, 50, 57, 62, 64, 66, 69, 74], "A/C#": [49, 52, 57, 61, 64, 69, 71, 73], "A": [45, 52, 57, 59, 61, 64, 69, 73],
    "A7s": [45, 52, 57, 59, 62, 64, 67, 71], "Em": [40, 47, 55, 59, 62, 64, 66, 71], "F#m": [42, 49, 57, 61, 64, 66, 69, 73],
    "F#s": [42, 49, 54, 59, 61, 64, 66, 71], "F#7": [42, 49, 54, 58, 61, 64, 66, 70], "C": [48, 55, 59, 62, 64, 66, 71, 74],
    "Dhigh": [50, 57, 62, 66, 69, 74, 78, 81]}


def read_deck() -> list[list[list[int]]]:
    """cards[pick][column] = the rows with a hole, 0 = top."""
    deck = json.loads((FILM.parent / "shared/decks/flowers-and-leaves.deck.json").read_text("utf-8"))
    return [[[r for r in range(8) if b >> (7 - r) & 1] for b in bytes.fromhex(c["holes"])] for c in deck["cards"]]


CARDS = read_deck()
SATIN = [CARDS[k][0][0] for k in range(8)]  # the ground, as punched
assert sorted(SATIN) == list(range(8)), "the ground of the deck is not the satin any more"


class Score:
    def __init__(self) -> None:
        self.notes: list[tuple] = []
        self.bars: list[dict] = []
        self.timing = json.loads((HERE / "timing.json").read_text("utf-8"))
        self.shot = {s["id"]: s for s in self.timing["shots"]}
        self.rng = np.random.default_rng(1804)
        self.now = ""

    # places in the film
    def line(self, lid: str) -> dict:
        s, n = lid.split("_")
        return self.shot[s]["lines"][int(n) - 1]

    def word(self, lid: str, word: str, nth: int = 1, end: bool = False) -> float:
        hits = [w for w in self.line(lid)["words"] if w["word"].lower() == word.lower()]
        return hits[nth - 1]["filmEnd" if end else "filmStart"]

    def sent(self, lid: str, n: int, end: bool = True) -> float:
        return self.line(lid)["sentences"][n - 1]["filmEnd" if end else "filmStart"]

    # notes
    def play(self, inst: str, t: float, midi: int, vel: float, dur: float, where: float = 0.0, loose: float = 0.008, **kw) -> None:
        t += float(self.rng.normal(0, loose))
        vel = float(np.clip(vel * (1 + self.rng.normal(0, 0.05)), 0.05, 1))
        self.notes.append((self.now, inst, t, midi, round(vel * 40) / 40, round(dur, 1) if dur > 1 else round(dur, 2), where, kw))

    def mark(self, t: float, length: float, name: str) -> None:
        self.bars.append({"shot": self.now, "t": round(t, 3), "seconds": round(length, 3), "what": name})

    def chord(self, inst: str, t: float, notes: list[int], vel: float, dur: float, roll: float = 0.0, spread: float = 0.35, **kw) -> None:
        for i, m in enumerate(notes):
            x = spread * (2 * i / max(1, len(notes) - 1) - 1)
            self.play(inst, t + roll * i, m, vel * (0.92 + 0.08 * (i in (0, len(notes) - 1))), dur - roll * i, x, **kw)

    def satin(self, t: float, bar: float, chord: str, vel: float, first: int = 0, rows: int = 8, count: int = 8, inst: str = "pluck",
              up: int = 0, arc: float = 0.12, **kw) -> None:
        """One bar of the ground: pick k has its hole in row SATIN[k]. rows < 8: only that many strings are hung yet."""
        names = chord.split(">")
        for k in range(count):
            row = SATIN[(first + k) % 8]
            string = 7 - row  # row 0 is the top hole, the highest string
            if string >= rows:
                continue
            h = HARNESS[names[min(len(names) - 1, k * len(names) // 8)]]
            m = h[string] + up
            v = vel * (1 + arc * np.sin(np.pi * k / 8) + (0.12 if k == 0 else 0))
            self.play(inst, t + k * bar / 8, m, v, bar * (0.9 if m > 55 else 1.4), (string - 3.5) / 7, loose=0.005, take=(first + k) % 3, **kw)

    def pad(self, t: float, bar: float, chord: str, vel: float, voices=(0, 2, 4, 5), swell: float = 0.0, air: float = 0.35, attack: float = 0.45, over: float = 0.25, players: int = 4) -> None:
        names = chord.split(">")
        for i, c in enumerate(names):
            d = bar / len(names)
            for j, v in enumerate(voices):
                m = HARNESS[c][v]
                self.play("bow", t + i * d, m, vel * (1.0 if j else 1.08), d + over, (j - 1.5) * 0.28, players=players, swell=swell, air=air, attack=min(attack, d * 0.4), vib=0.8)

    def tune(self, t: float, bar: float, phrase, inst: str, vel: float, up: int = 0, where: float = 0.0, legato: float = 1.0, shape=None, **kw) -> None:
        for b, notes in enumerate(phrase):
            x = 0
            for s, n in notes:
                v = vel * (shape[b] if shape else 1) * (1.06 if x == 0 else 0.96 if n > 1 else 0.86)
                self.play(inst, t + (b + x / 8) * bar, STEPS[s - 1] + up, v, n * bar / 8 * legato + (0.06 if inst == "bow" else 0), where, **kw)
                x += n

    def bass(self, t: float, bar: float, chord: str, vel: float, inst: str = "bow", low: bool = False, **kw) -> None:
        names = chord.split(">")
        for i, c in enumerate(names):
            m = HARNESS[c][0]
            while m > 50 or (low and m > 43):
                m -= 12
            d = bar / len(names)
            args = dict(players=3, vib=0.4, attack=0.12) | kw if inst == "bow" else kw
            self.play(inst, t + i * d, m, vel, d * 0.98, -0.1, **args)


# ---------------------------------------------------------------- the piece, shot by shot
def grid(s: Score, shot: str, near: float) -> tuple[float, int, float]:
    """Start, number of bars and bar length, so that bars of about `near` seconds fill the shot exactly."""
    a = s.shot[shot]
    n = max(1, round(a["duration"] / near))
    s.now = shot
    for k in range(n):
        s.mark(a["start"] + k * a["duration"] / n, a["duration"] / n, "bar")
    return a["start"], n, a["duration"] / n


def s01(s: Score) -> None:
    """Dark. One low fifth breathing; the first three notes of the back; the title opens like a door."""
    s.now = "s01"
    t0, end = 0.0, s.shot["s01"]["end"]
    title = s.sent("s01_3", 2) + 0.7
    for a, d, v in ((1.2, 11.5, 0.22), (11.0, title - 11.0, 0.27)):
        s.play("bow", t0 + a, 35, v, d, -0.15, players=3, air=0.6, attack=2.4, vib=0.2, swell=0.5)
        s.play("bow", t0 + a + 0.8, 42, v * 0.85, d - 0.8, 0.15, players=3, air=0.6, attack=2.4, vib=0.2, swell=0.5)
    s.play("bow", 11.8, 54, 0.18, title - 12.0, 0.3, players=3, air=0.7, attack=3.0, vib=0.3, swell=0.8)
    for at, notes in ((2.4, ((86, 0.0), (85, 1.05), (83, 1.4))), (s.sent("s01_1", 3) + 0.35, ((79, 0.0), (78, 0.9), (79, 1.2))),
                      (s.sent("s01_2", 1) + 0.3, ((78, 0.0), (74, 0.7)))):
        for m, dt in notes:
            s.play("piano", at + dt, m, 0.30, 3.2, 0.2)
    s.mark(title, end - title, "title")
    s.chord("piano", title, [35, 47, 54], 0.44, 6.0, 0.02)
    s.chord("bow", title, [47, 54, 61, 62, 66], 0.40, end - title + 0.2, players=4, air=0.25, attack=0.9, swell=-0.45)
    step = 0.27
    for k in range(16):  # the ground is heard for the first time, two octaves, slowing
        s.play("pluck", title + 0.12 + step * k * (1 + 0.012 * k), HARNESS["Bm"][7 - SATIN[k % 8]] + (12 if k >= 8 else 0), 0.42 - 0.012 * k, 1.8, (3.5 - SATIN[k % 8]) / 6)
    s.play("piano", title + 1.9, 85, 0.36, 3.5, 0.25)
    s.play("piano", title + 2.9, 78, 0.30, 3.5, 0.2)


def s02(s: Score) -> None:
    """Curious, sparse: the tune in pieces, a finger at a time, with room between."""
    t, n, b = grid(s, "s02", 3.3)
    chords = ["Bm", "Em", "D/F#", "A>F#m", "G", "D/F#", "Em", "A7s", "Bm", "G", "F#s", "Bm"]
    melody = {1: BACK[0], 3: BACK[1], 5: BACK[2], 6: BACK[3], 8: BACK[4]}
    for k in range(n):
        c, x = chords[k % 12], t + k * b
        h = HARNESS[c.split(">")[0]]
        s.play("piano", x, h[0], 0.34, b * 1.1, -0.3)
        s.play("piano", x + b * 0.25, h[2], 0.24, b * 0.9, -0.1)
        s.play("piano", x + b * 0.5, h[4], 0.22, b * 0.7, 0.0)
        if k in melody:
            s.tune(x, b, [melody[k]], "piano", 0.38, up=12, where=0.25, legato=1.3)
        elif k % 2 == 0:
            for j, m in ((5, h[6]), (6, h[7])):
                s.play("pluck", x + b * j / 8, m, 0.36, 1.2, 0.45)
    s.pad(t + 4 * b, b * 2, "G", 0.18, (0, 2, 4), swell=0.5, attack=1.4)
    s.pad(t + 6 * b, b * 2, "Em", 0.18, (0, 2, 4), swell=-0.4, attack=1.4)
    q = s.sent("s02_4", 4) + 0.15  # the question hangs
    s.play("piano", q, 73, 0.34, 2.0, 0.2)
    s.play("piano", q + 0.42, 78, 0.36, 2.4, 0.3)


def s03(s: Score) -> None:
    """Plain weave is two notes for ever. A flower is not. Then the draw boy's long day."""
    start = s.shot["s03"]["start"]
    s.now = "s03"
    flower, before, end = s.sent("s03_2", 1, False), s.sent("s03_3", 1, False), s.shot["s03"]["end"]
    step = (flower - start - 0.5) / 24
    for k in range(24):  # odd threads, even threads
        odd = k % 2 == 0
        for m in ((59, 66) if odd else (57, 64)):
            s.play("pluck", start + 0.25 + k * step, m, 0.40 if k % 8 == 0 else 0.33, 0.25, -0.5 if odd else 0.5, mute=0.7, take=k % 3)
        if k % 4 == 0:
            s.play("tick", start + 0.25 + k * step, 0, 0.35, 0.1, 0.4)
    n = max(3, round((before - flower) / 2.5))
    b = (before - flower) / n
    column = 13  # read down one column of the real deck, through the first flower
    for k in range(n * 8):
        c = ["G", "D/F#", "Em", "A7s"][k // 8 % 4]
        rows = CARDS[20 + k][column]
        for r in {rows[0], rows[-1]} if rows else ():
            s.play("pluck", flower + k * b / 8, HARNESS[c][7 - r] + (12 if len(rows) > 2 else 0), 0.30 + 0.03 * min(4, len(rows)), 1.0, (3.5 - r) / 5, take=k % 3)
    s.pad(flower, b * 2, "G>D/F#", 0.20, (0, 2, 4), swell=0.4, attack=0.8)
    s.pad(flower + 2 * b, b * (n - 2), "Em", 0.20, (0, 2, 4), swell=0.2, attack=0.6)
    line = [(59, 0.0), (57, 0.2), (55, 0.36), (54, 0.55), (52, 0.74), (49, 0.88)]  # a tired descent
    d = end - before
    for i, (m, a) in enumerate(line):
        nxt = line[i + 1][1] if i + 1 < len(line) else 1.04
        s.play("bow", before + a * d, m, 0.44, (nxt - a) * d + 0.08, -0.25, players=1, attack=0.22, air=0.1)
    for a, m in ((0.0, 47), (0.36, 40), (0.74, 42)):
        s.play("bow", before + a * d, m - 0, 0.26, d * 0.36, 0.1, players=3, attack=0.7, air=0.4)
    s.mark(start, flower - start, "plain weave"); s.mark(flower, before - flower, "flower"); s.mark(before, d, "draw cords")


def s04(s: Score) -> None:
    """One thread, one bow. It sinks with the weight, climbs the cord, and stops at a hook."""
    t, n, b = grid(s, "s04", 3.2)
    eye, below, above = s.word("s04_2", "It"), s.word("s04_2", "Below"), s.word("s04_2", "Above")
    climb, there, q = s.word("s04_3", "The"), s.word("s04_3", "There"), s.word("s04_4", "So")
    end = s.shot["s04"]["end"]
    path = [(t + 0.4, 66), (t + 2.6, 64), (eye, 66), (eye + 2.2, 67), (below, 64), (below + 1.6, 59), (below + 3.0, 54), (above, 59), (above + 1.5, 62)]
    span = there - climb
    path += [(climb + span * f, m) for f, m in ((0, 61), (0.14, 64), (0.28, 66), (0.42, 69), (0.56, 71), (0.72, 73), (0.86, 76))]
    path += [(there, 78), (there + 3.2, 74), (q, 71), (q + 2.4, 69), (q + 4.4, 66)]
    path.sort()
    for (a, m), (z, _) in zip(path, path[1:] + [(end - 0.6, 0)]):
        s.play("bow", a, m, 0.46 if m < 73 else 0.42, z - a + 0.10, -0.1, players=1, kind="viola", attack=0.14, air=0.05, loose=0.0)
    chords = ["Bm", "Em", "G", "Em", "F#s", "Bm", "D/F#", "G", "A", "G", "Em", "F#s"]
    for k in range(n):
        c, x = chords[k * 12 // n], t + k * b
        h = HARNESS[c]
        s.play("piano", x, h[0], 0.30, b * 1.2, -0.35)
        for j, v in ((3, 3), (5, 5)):
            s.play("pluck", x + b * j / 8, h[v], 0.27, 1.4, 0.35)
        if k >= n // 3:
            s.pad(x, b, c, 0.15, (0, 2, 3), attack=0.9)
    q = s.sent("s04_4", 3) + 0.15
    s.play("piano", q, 73, 0.32, 2.0, 0.2)
    s.play("piano", q + 0.42, 78, 0.34, 2.6, 0.3)


def s05(s: Score) -> None:
    """Held breath. A chord without a third, hardly there; the mechanism itself plays the notes."""
    a, end = s.shot["s05"]["start"], s.shot["s05"]["end"]
    s.now = "s05"
    card, solid, hole, both = (s.sent(f"s05_{k}", 1, False) for k in (5, 6, 7, 8))

    def hold(t0, t1, notes, vel, swell=0.0, att=1.8):
        for i, m in enumerate(notes):
            s.play("bow", t0, m, vel, t1 - t0 + 0.5, (i - 1) * 0.35, players=3, air=0.75, attack=att, vib=0.35, swell=swell)
    say_no = s.sent("s05_3", 2, False)
    needle = s.sent("s05_4", 1, False)
    hold(a + 0.2, s.sent("s05_2", 1, False), [47, 54, 61], 0.20, 0.4)
    hold(s.sent("s05_2", 1, False), say_no, [47, 54, 61, 66], 0.21)
    hold(say_no, needle, [40, 54, 61, 67], 0.22, 0.3, 0.8)  # something must say no: the chord leans
    hold(needle, card - 0.4, [43, 50, 57, 66], 0.20, -0.2)
    s.play("piano", a + 0.5, 78, 0.30, 4.0, 0.2)
    for w, notes in ((s.word("s05_2", "rises"), (66, 71, 73)), (s.sent("s05_2", 3) - 0.35, (71, 73, 78))):  # knife up, hook up
        for i, m in enumerate(notes):
            s.play("pluck", w + 0.13 * i, m, 0.34 + 0.03 * i, 2.2, 0.1 * i)
    s.play("piano", s.sent("s05_3", 2) + 0.05, 42, 0.34, 3.0, -0.2)
    for i, m in enumerate((69, 66, 69, 66)):  # a needle: thin, straight, sprung
        s.play("pluck", s.sent("s05_4", 2) + 0.2 + 0.2 * i, m, 0.26 - 0.03 * i, 0.5, 0.3, spot=0.08)
    s.play("piano", s.sent("s05_5", 1) + 0.35, 71, 0.36, 3.4, 0.0)  # the card arrives: one note, then nothing
    # solid
    hold(solid + 0.4, hole - 1.0, [35, 47, 53], 0.19, 0.3, 1.2)
    push = s.word("s05_6", "back", end=True)
    s.play("pluck", push + 0.05, 47, 0.52, 1.2, -0.3, mute=0.85)
    s.play("pluck", push + 0.05, 53, 0.44, 1.2, -0.3, mute=0.85)
    s.play("pluck", s.word("s05_6", "knife", end=True) + 0.1, 41, 0.50, 1.2, 0.1, mute=0.8)
    for i, m in enumerate((62, 61, 59)):
        s.play("piano", s.word("s05_6", "down", end=True) + 0.1 + 0.36 * i, m, 0.32 - 0.03 * i, 2.4, -0.1)
    # hole
    hold(hole + 0.2, s.word("s05_7", "up") + 0.2, [43, 57, 62], 0.19, 0.5, 1.5)
    s.play("pluck", s.sent("s05_7", 1) + 0.1, 81, 0.32, 2.5, 0.2, spot=0.3)
    up = s.word("s05_7", "up")
    for i, m in enumerate((62, 66, 69, 74, 78)):  # and up it goes: the first major chord of the film
        s.play("pluck", up + 0.05 + 0.15 * i, m, 0.36 + 0.03 * i, 3.0, -0.3 + 0.15 * i)
    hold(up + 0.2, both + 0.4, [50, 57, 66, 69], 0.27, -0.3, 0.7)
    s.play("piano", up + 0.95, 81, 0.36, 3.2, 0.3)
    # both, side by side
    s.play("pluck", s.word("s05_8", "rises", end=True) + 0.05, 69, 0.38, 2.0, -0.3)
    s.play("pluck", s.word("s05_8", "rises", end=True) + 0.22, 74, 0.42, 2.0, -0.2)
    s.play("pluck", s.word("s05_8", "stays", end=True) + 0.10, 45, 0.46, 1.2, 0.35, mute=0.8)
    hold(s.sent("s05_8", 3, False), end - 0.8, [43, 50, 59, 66], 0.21, 0.2, 1.6)
    s.chord("piano", s.sent("s05_8", 5) + 0.25, [43, 55, 62, 66], 0.36, 3.6, 0.03)


def s06(s: Score) -> None:
    """The strings are hung one by one. Each bar one more row of the satin sounds, until the pattern is whole; then one push."""
    s.now = "s06"
    a, end = s.shot["s06"]["start"], s.shot["s06"]["end"]
    for w, m in (("needle", 59), ("hook", 66), ("choice", 74)):
        s.play("pluck", s.word("s06_1", w, end=True) + 0.02, m, 0.42, 1.6, 0.0)
    first = s.sent("s06_1", 2) + 0.35
    push = s.sent("s06_4", 1) + 0.45
    n = round((push - first) / 2.3)
    b = (push - first) / n
    chords = ["Bm", "Bm", "G", "G", "D/F#", "D/F#", "Em", "A7s", "Bm", "G", "D/F#", "Em", "F#s", "F#7"]
    chords = chords[-n:] if n <= len(chords) else ["Bm"] * (n - len(chords)) + chords
    for k in range(n):
        x, c, grow = first + k * b, chords[k], k / (n - 1)
        s.mark(x, b, "bar")
        s.satin(x, b, c, 0.36 + 0.20 * grow, rows=min(8, k + 1))
        if k >= 3:
            s.pad(x, b, c, 0.14 + 0.24 * grow, (0, 2, 4, 5)[: 2 + min(2, k // 4)], attack=0.4, swell=0.2)
        if k >= 5:
            for j in (0, 3, 6):
                s.play("wood", x + b * j / 8, 59 if j else 47, 0.18 + 0.18 * grow, 0.4, 0.3, take=j)
        if k >= 7:
            s.bass(x, b, c, 0.28 + 0.2 * grow)
            s.satin(x, b, c, 0.20 + 0.16 * grow, first=4, up=12)
    s.mark(push, end - push, "the single push")
    s.play("thump", push, 0, 0.85, 1.0)
    s.chord("pluck", push, [m for m in HARNESS["Bm"]] + [78], 0.62, 3.0, 0.006, 0.7)
    s.chord("bow", push, [35, 47, 54, 62, 66, 74], 0.62, end - push + 0.1, players=4, attack=0.06, swell=-0.75)
    s.chord("piano", push, [35, 47, 62, 66], 0.62, 3.0)


def s07(s: Score) -> None:
    """Order. A quarter turn a bar: four faces, four chords, a wooden step under them, and the tune comes in when the block turns."""
    t, n, b = grid(s, "s07", 2.34)
    faces = ["Bm", "G", "D/F#", "A"]
    turn = s.word("s07_3", "turns") + 0.1
    enter = max(4, min(n - 9, int(np.ceil((turn - t) / b)) - 2))
    for k in range(n):
        x = t + k * b
        c = BACK_CHORDS[k - enter] if enter <= k < enter + 8 else faces[k % 4]
        level = 0.75 if k < 2 else 1.0 if k < n - 1 else 0.6
        s.satin(x, b, c, 0.36 * level)
        s.bass(x, b, c, 0.52 * level, "pluck", low=True, mute=0.25)
        s.play("thump", x + 0.75 * b, 0, 0.30 * level, 0.5, 0.0)
        s.play("wood", x, 47, 0.30 * level, 0.4, -0.3, take=k % 3)
        s.play("wood", x + b * 0.375, 59, 0.24 * level, 0.3, 0.35, take=k % 3)
        s.play("tick", x + b * 0.25, 0, 0.55 * level, 0.1, -0.4, take=k % 4)  # the catch: a quarter of the way through the pick
        if k % 2:
            s.play("wood", x + b * 0.625, 62, 0.18 * level, 0.3, 0.2, take=k % 3)
        if k >= 4:
            s.pad(x, b, c, 0.22 * level, (2, 4, 5), attack=0.3)
    s.tune(t + enter * b, b, BACK, "bow", 0.44, where=-0.2, players=1, kind="viola", attack=0.10, shape=[.9, .92, .95, .95, 1, 1.02, 1, .9])
    s.tune(t + enter * b, b, BACK, "piano", 0.30, up=12, where=0.25, legato=1.1, shape=[.9, .92, .95, .95, 1, 1.02, 1, .9])


def s08(s: Score) -> None:
    """Stillness. The loom has the floor; music only marks the breath of the pick, and is silent while the shuttle crosses."""
    a, end = s.shot["s08"]["start"], s.shot["s08"]["end"]
    s.now = "s08"
    down, cross, up, last = (s.sent(f"s08_{k}", 1, False) for k in (3, 4, 5, 6))
    for i, m in enumerate((47, 54, 62)):
        s.play("bow", a + 0.1, m, 0.24, down - a - 0.5, (i - 1) * 0.4, players=3, air=0.6, attack=1.5, vib=0.4)
    s.play("piano", a + 0.6, 78, 0.32, 4.0, 0.2)
    s.play("piano", s.sent("s08_1", 1) + 0.3, 74, 0.28, 3.5, 0.1)
    s.play("piano", s.sent("s08_2", 1) + 0.0, 73, 0.24, 3.0, 0.1)
    s.play("piano", s.sent("s08_3", 1) + 0.05, 43, 0.36, 5.0, -0.3)
    rise = s.sent("s08_3", 2) + 0.05
    for i, m in enumerate((59, 62, 66, 69)):
        s.play("pluck", rise + 0.2 * i, m, 0.30, 3.0, -0.3 + 0.2 * i)
    for i, m in enumerate((43, 57, 62, 66)):
        s.play("bow", rise + 0.2, m, 0.24, s.sent("s08_3", 4) + 0.5 - rise, (i - 1.5) * 0.3, players=3, air=0.6, attack=1.6, vib=0.4, swell=0.5)
    s.play("piano", s.sent("s08_5", 2) + 0.2, 54, 0.30, 3.5, -0.2)
    s.play("piano", s.sent("s08_5", 2) + 0.8, 50, 0.28, 3.5, -0.2)
    beat = s.sent("s08_5", 3) + 0.05
    for i, m in enumerate((40, 55, 62, 66)):
        s.play("bow", beat + 0.3, m, 0.25, end - beat - 0.2, (i - 1.5) * 0.3, players=3, air=0.5, attack=1.0, vib=0.5, swell=0.3)
    s.play("piano", s.sent("s08_6", 1) + 0.3, 73, 0.34, 2.8, 0.2)
    s.play("piano", s.sent("s08_6", 1) + 1.0, 71, 0.30, 2.8, 0.2)


def s09(s: Score) -> None:
    """One choice, made three times: a canon in three octaves, a bar apart."""
    t, n, b = grid(s, "s09", 2.35)
    chords = ["G", "D/F#", "Em", "Bm", "G", "A7s", "Bm", "G"]
    phrase = [[(6, 3), (7, 1), (8, 4)], [(6, 4), (5, 4)], [(4, 3), (5, 1), (6, 4)]]
    for k in range(n):
        s.satin(t + k * b, b, chords[k % 8], 0.30)
        s.pad(t + k * b, b, chords[k % 8], 0.17, (0, 2, 4), attack=0.5)
    for i, (inst, up, where, vel) in enumerate((("piano", 0, -0.4, 0.34), ("pluck", 12, 0.0, 0.40), ("piano", 24, 0.4, 0.26))):
        s.tune(t + (i + 1) * b, b, phrase, inst, vel, up=up, where=where, legato=1.2)


def s10(s: Score) -> None:
    """Lamplight and squared paper: warm, in G. A line of eight becomes one column: eight notes, then the same eight as a chord."""
    t, n, b = grid(s, "s10", 2.8)
    s.play("piano", s.sent("s10_1", 1) + 0.1, 74, 0.32, 1.4, 0.2)
    s.play("piano", s.sent("s10_1", 1) + 0.45, 79, 0.32, 1.8, 0.2)
    cut, stand = s.sent("s10_3", 1) + 0.05, s.sent("s10_3", 2) + 0.05
    trick, tied, chain = s.sent("s10_5", 1, False), s.word("s10_5", "once"), s.sent("s10_6", 1, False)
    chords = ["G", "D/F#", "Em", "G", "C", "D/F#", "G", "A7s"]
    for k in range(n):
        x = t + k * b
        if cut - b < x < stand + 1.0:
            continue
        c = chords[k % 8]
        h = HARNESS[c]
        calm = trick - 0.5 < x < tied
        s.play("piano", x, h[0], 0.32, b * 1.1, -0.35)
        for j, v in ((2, 2), (4, 4), (6, 3)):
            s.play("piano", x + b * j / 8, h[v], 0.20 if calm else 0.24, b * 0.6, -0.1)
        s.pad(x, b, c, 0.16, (0, 2, 4), attack=0.6)
    draw = s.sent("s10_2", 1, False)
    k = int(np.ceil((draw - t) / b))
    s.tune(t + k * b, b, [[(6, 3), (7, 1), (8, 2), (7, 2)], [(6, 3), (5, 1), (6, 4)], [(4, 3), (5, 1), (6, 2), (5, 2)]], "bow", 0.36, where=0.15, players=2, attack=0.14, air=0.15)
    eight = [59, 62, 66, 67, 69, 71, 74, 78]
    for i, m in enumerate(eight):
        s.play("pluck", cut + 0.11 * i, m, 0.36, 1.2, -0.6 + 0.17 * i)
    s.chord("pluck", stand, eight, 0.50, 3.0, 0.0, 0.1)
    s.chord("piano", stand, [43, 59, 66, 74], 0.34, 3.0)
    s.play("piano", s.sent("s10_4", 1) + 0.15, 81, 0.28, 2.0, 0.3)
    step = b / 8  # tied once in every eight: a single stitch, then the whole ground
    k0 = int(np.ceil((tied - t) / b))
    for k in range(k0, n):
        x = t + k * b
        s.satin(x, b, chords[k % 8], 0.27 + 0.02 * (k - k0), rows=8 if x > tied + b else 2)
        if x >= chain:
            s.play("tick", x + 2 * step, 0, 0.4, 0.1, -0.4)
            s.play("wood", x, 55, 0.20, 0.4, 0.2)
    k = int(np.ceil((chain - t) / b))
    if n - k >= 3:
        s.tune(t + k * b, b, [[(4, 3), (5, 1), (6, 4)], [(5, 3), (6, 1), (7, 4)], [(6, 3), (7, 1), (8, 4)]], "piano", 0.34, up=12, where=0.25, legato=1.2, shape=[.9, 1, 1.1])


def s11(s: Score) -> None:
    """The loom runs. One bar is one pick, and each is a little shorter than the last."""
    s.now = "s11"
    a, end = s.shot["s11"]["start"], s.shot["s11"]["end"]
    s.play("bow", a + 0.1, 35, 0.34, s.sent("s11_2", 1, False) - a, 0, players=4, attack=1.2, swell=0.9, air=0.3)
    s.play("bow", a + 0.1, 42, 0.30, s.sent("s11_2", 1, False) - a, 0.2, players=4, attack=1.2, swell=0.9, air=0.3)
    calls = [s.sent("s11_2", k, False) for k in (1, 2, 3, 4)]
    s.play("thump", calls[0], 0, 0.45, 0.5)
    s.play("whisk", calls[1], 0, 0.9, 0.4, -0.3)
    s.play("thump", calls[2], 0, 0.75, 0.5)
    s.play("tick", calls[3], 0, 1.0, 0.1, -0.4)
    s.play("knock", calls[3] + 0.01, 0, 0.5, 0.1, -0.4)
    for t, m in zip(calls, (47, 54, 59, 66)):
        s.play("pluck", t, m, 0.5, 1.0, 0.0)
    go = calls[3] + (calls[3] - calls[0]) / 3
    stop = end - 0.55
    n = 12  # the picture (shots/s11.py) computes the same bars: go, stop, n and ratio must agree
    ratio = 0.72  # length of the last pick against the first
    lens = np.linspace(1, ratio, n)
    lens *= (stop - go) / lens.sum()
    starts = go + np.concatenate([[0], np.cumsum(lens)])
    chords = BACK_CHORDS[:4] + BACK_CHORDS[:7] + ["F#s>F#7"]  # half the tune to find the step, then all of it
    lapse = 6  # from this bar the picture is a time lapse
    talk = (s.sent("s11_3", 1, False), s.line("s11_3")["filmEnd"])
    column = 14
    for k in range(n):
        x, b, c, g = starts[k], lens[k], chords[k], k / (n - 1)
        s.mark(x, b, "pick")
        soft = 0.62 if talk[0] < x + b / 2 < talk[1] else 0.8 + 0.2 * g  # the voice speaks here
        s.play("thump", x + 0.75 * b, 0, (0.55 + 0.35 * g) * soft, 0.5, take=k % 5)
        s.play("wood", x, 42, 0.45 * soft + 0.1 * g, 0.4, -0.1, take=k % 3)
        s.play("tick", x + 0.25 * b, 0, 0.8 * soft, 0.1, -0.45, take=k % 4)
        s.play("whisk", x + 0.38 * b, 0, 0.9 * soft, round(0.17 * b, 2), 0.4 if k % 2 else -0.4, take=k % 4)
        s.play("knock", x + 0.55 * b, 0, 0.7 * soft, 0.1, 0.5 if k % 2 else -0.5, take=k % 5)
        for j, m in ((3, 59), (5, 62), (7, 59)):
            s.play("wood", x + b * j / 8, m, 0.28 * soft, 0.3, 0.4, take=j % 3)
        for j in range(8):  # eight cards of the real deck to a bar: ground, and flowers where they stand
            rows = CARDS[(24 + k * 8 + j) % len(CARDS)][column]
            names = c.split(">")
            h = HARNESS[names[min(len(names) - 1, j * len(names) // 8)]]
            for r in {rows[0], rows[-1]} if rows else ():
                s.play("pluck", x + b * j / 8, h[7 - r] + (12 if len(rows) > 2 and r < 4 else 0), (0.40 + 0.05 * min(3, len(rows) - 1)) * (0.7 + 0.3 * soft + 0.1 * g), 0.7, (3.5 - r) / 5, loose=0.004, take=j % 3)
        if k >= lapse:  # a second shed of notes between the first: twice the cards, not twice the speed
            for j in range(8):
                h = HARNESS[c.split(">")[0 if j < 4 else -1]]
                s.play("pluck", x + b * (j + 0.5) / 8, h[7 - SATIN[(j + 4) % 8]] + 12, (0.24 + 0.14 * g) * (0.7 + 0.3 * soft), 0.6, -(3.5 - SATIN[(j + 4) % 8]) / 5, loose=0.004, take=j % 3)
        s.bass(x, b * 0.5, c.split(">")[0], (0.55 + 0.2 * g) * soft, attack=0.05, low=True)
        s.bass(x + b * 0.5, b * 0.5, c.split(">")[-1], (0.50 + 0.2 * g) * soft, attack=0.05, low=True)
        s.pad(x, b, c, (0.30 + 0.24 * g) * soft, (2, 4, 5), attack=0.12, air=0.15)

    def sing(first, bars, inst, vel, up, where, shape, **kw):
        for i in range(bars):
            s.tune(starts[first + i], lens[first + i], [BACK[i]], inst, vel, up=up, where=where, shape=[shape[i]], **kw)
    sing(0, 4, "bow", 0.55, -12, -0.3, [.76, .8, .85, .9], players=4, attack=0.07)
    sing(4, 7, "bow", 0.66, 0, -0.25, [.8, .85, .9, .95, 1, 1.05, 1.1], players=5, attack=0.06)
    sing(4, 7, "bow", 0.58, 12, 0.3, [.6, .7, .85, .95, 1, 1.08, 1.15], players=5, attack=0.06)
    sing(4, 7, "piano", 0.5, 12, 0.1, [.8, .85, .9, .95, 1, 1.05, 1.1])
    for up, v in ((0, 0.66), (12, 0.6)):
        for j, m in ((0, 66), (4, 70)):
            s.play("bow", starts[-2] + lens[-1] * j / 8, m + up, v, lens[-1] / 2 + 0.05, 0.1, players=5, attack=0.06)
    s.play("thump", stop, 0, 1.0, 0.8)
    s.chord("pluck", stop, [35, 47, 54, 59, 66, 71], 0.7, 1.4, 0.004)
    s.chord("bow", stop, [35, 47, 54, 59, 66, 78], 0.62, 0.35, players=4, attack=0.04)
    s.mark(stop, end - stop, "stop")


def s12(s: Score) -> None:
    """After the noise, the room. Names and dates over slow strings; the two faces of the tune together; silence; the front."""
    s.now = "s12"
    a, end = s.shot["s12"]["start"], s.shot["s12"]["end"]
    ada, last, reveal = s.sent("s12_2", 1, False), s.sent("s12_3", 1, False), s.sent("s12_4", 1) + 0.30
    n = max(3, round((ada - a) / 3.6))
    b = (ada - a) / n
    slow = ["Bm", "G", "D/F#", "Em", "G", "F#s"]
    for k in range(n):
        c = slow[(k + max(0, 6 - n)) % 6] if n <= 6 else slow[k % 6]
        s.mark(a + k * b, b, "bar")
        s.pad(a + k * b, b, c, 0.24, (0, 2, 3, 5), attack=1.0, air=0.4)
        s.play("piano", a + k * b + 0.05, HARNESS[c][0], 0.30, b, -0.3)
        for j, v in ((2, 5), (3, 6), (5, 4)):
            s.play("piano", a + k * b + b * j / 8, HARNESS[c][v] + (12 if j == 3 else 0), 0.24, b * 0.7, 0.2)
    stop = s.sent("s12_2", 2) + 1.0
    n = max(4, round((stop - ada) / 2.5))
    b = (stop - ada) / n
    algebra = ["G", "D/F#", "Em", "Bm", "G", "A7s", "D/F#", "G"]
    weave = s.word("s12_2", "It", 2)
    for k in range(n):  # the engine: the ground, high and small, with its own mirror image
        x, c = ada + k * b, algebra[k % 8]
        s.mark(x, b, "bar")
        s.satin(x, b, c, 0.24, up=12)
        s.pad(x, b, c, 0.19, (0, 2, 4), attack=0.6, swell=0.1)
        if x + b > weave:
            for j in range(8):
                s.play("piano", x + b * (j + 0.5) / 8, HARNESS[c][SATIN[j]] + 12, 0.17, 0.8, -(3.5 - SATIN[j]) / 6)
    # one last thing: the back of the tune, its last four bars, alone
    down = s.sent("s12_3", 1) + 0.3
    back = s.sent("s12_3", 3) + 0.2
    for i, m in enumerate((40, 55, 62)):
        s.play("bow", down, m, 0.22, back - down, (i - 1) * 0.35, players=3, air=0.6, attack=2.0, vib=0.3, swell=-0.5)
    s.play("piano", down, 79, 0.28, 3.0, 0.2)
    s.play("piano", s.sent("s12_3", 2) + 0.2, 78, 0.28, 3.0, 0.2)
    for i, (m, dt) in enumerate(((69, 0), (67, 0.42), (66, 0.9), (64, 1.5))):  # falls, and does not land
        s.play("piano", back + dt, m, 0.32 - 0.025 * i, 1.6 if i < 3 else 2.2, 0.0)
    # the front
    s.mark(reveal, end - reveal, "reveal")
    tail = 4.6
    lens = np.array([1.02, 1, 1, 1, 1, 1, 1.05, 1.14])  # broadening into the last bar
    lens *= (end - reveal - tail) / lens.sum()
    starts = reveal + np.concatenate([[0], np.cumsum(lens)])
    for i, m in enumerate(HARNESS["Dhigh"]):  # the cloth turns
        s.play("pluck", reveal - 0.34 + 0.043 * i, m, 0.42 + 0.02 * i, 3.0, -0.7 + 0.2 * i, loose=0.002)
    grow = [0.92, 0.94, 0.98, 1.00, 1.03, 1.09, 1.18, 1.24]
    # under the second half the back is still there, falling while the front climbs
    under = [[(5, 4), (8, 4)], [(4, 4), (6, 4)], [(5, 4), (4, 4)], [(3, 8)]]
    for k in range(8):
        x, b, c, g = starts[k], lens[k], FRONT_CHORDS[k], grow[k]
        s.mark(x, b, "bar")
        s.satin(x, b, c, 0.46 * g)
        s.satin(x, b, c, 0.28 * g, first=4, up=12)
        s.pad(x, b, c, 0.40 * g, (0, 2, 3, 5), attack=0.35, air=0.1, swell=0.1, players=5)
        s.bass(x, b, c, 0.50 * g, low=True, players=4)
        s.play("piano", x, HARNESS[c.split(">")[0]][0], 0.46 * g, b, -0.3)
        s.play("piano", x, HARNESS[c.split(">")[0]][2], 0.36 * g, b, -0.2)
        s.play("thump", x + 0.75 * b, 0, 0.26 * g, 0.5)
        s.play("wood", x, 50, 0.20 * g, 0.4, 0.0)
        s.tune(x, b, [FRONT[k]], "bow", 0.60 * g, where=-0.25, players=5, attack=0.12)
        s.tune(x, b, [FRONT[k]], "piano", 0.50 * g, up=12, where=0.2, legato=1.2)
        for j in (0, 3, 5):  # light on the harness: the glass eyes ring with the ground
            s.play("glass", x + b * j / 8, HARNESS[c.split(">")[-1 if j > 3 else 0]][7 - SATIN[j] if j else 7] % 12 + (86 if j else 98) // 12 * 12, 0.34 * g, 1.8, 0.5 - 0.3 * j, take=j)
        if k >= 4:
            s.tune(x, b, [FRONT[k]], "bow", 0.50 * g, up=12, where=0.3, players=5, attack=0.12)
            s.tune(x, b, [under[k - 4]], "bow", 0.42 * g, where=0.05, players=3, attack=0.2)
    f = starts[-1]
    s.mark(f, tail, "last chord")
    s.chord("bow", f, [38, 50, 57, 66, 74, 81], 0.50, tail - 1.3, players=5, attack=0.3, swell=-0.6, air=0.25)
    s.chord("piano", f, [38, 50, 57, 62, 66, 74], 0.46, tail - 0.4, 0.02)
    for i, m in enumerate((62, 66, 69, 74, 78, 81, 86)):
        s.play("pluck", f + 0.35 + 0.24 * i * (1 + 0.05 * i), m, 0.36 - 0.02 * i, 3.0, -0.5 + 0.16 * i)


SECTIONS = {f.__name__: f for f in (s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11, s12)}

# ---------------------------------------------------------------- playing it
LEVEL = {"piano": 1.45, "pluck": 0.95, "bow": 1.0, "wood": 2.0, "thump": 1.5, "knock": 0.7, "glass": 1.0, "tick": 0.8, "whisk": 0.8}
WET = {"piano": 0.42, "pluck": 0.45, "bow": 0.60, "wood": 0.40, "thump": 0.30, "knock": 0.40, "glass": 0.7, "tick": 0.40, "whisk": 0.40}


SHOT_DB = {"s02": 3.0, "s08": 1.5, "s10": 2.0, "s11": -1.8}  # last balance between the shots


def sound(inst: str, midi: int, vel: float, dur: float, kw: dict) -> np.ndarray:
    if inst == "piano":
        return ins.piano(midi, vel, dur, **kw)
    if inst == "pluck":
        return ins.pluck(midi, vel, dur, **kw)
    if inst == "bow":
        return ins.bow(midi, vel, max(0.12, dur), **kw)
    if inst in ("wood", "glass"):
        return getattr(ins, inst)(midi, vel, **kw)
    if inst == "whisk":
        return ins.whisk(vel, dur, **kw)
    return getattr(ins, inst)(vel, **kw)


def render(notes: list[tuple], length: float) -> np.ndarray:
    dry = np.zeros((seconds(length + 8), 2))
    send = np.zeros_like(dry)
    jobs = {}
    with ThreadPoolExecutor(12) as pool:
        for _, inst, t, midi, vel, dur, where, kw in notes:
            key = (inst, midi, vel, dur, tuple(sorted(kw.items())))
            if key not in jobs:
                jobs[key] = pool.submit(sound, inst, midi, vel, dur, kw)
    for shot, inst, t, midi, vel, dur, where, kw in notes:
        x = db(SHOT_DB.get(shot, 0.0)) * pan(jobs[(inst, midi, vel, dur, tuple(sorted(kw.items())))].result(), float(np.clip(where, -1, 1)) * 0.75) * LEVEL[inst]
        add(dry, x, t)
        add(send, x, t, WET[inst])
    wet = reverb(send, "hall", pre=0.018)[: len(dry)]
    out = dry + wet
    out = band(out, 32, None, 2)
    air = band(out, 4200, None, 1)
    return (out + 1.7 * air)[: seconds(length)]


def compose(shots: list[str] | None = None) -> Score:
    s = Score()
    for name, f in SECTIONS.items():
        if not shots or name in shots:
            f(s)
    return s


def theme_card() -> dict:
    """The tune as punched card columns, one column an eighth note, front side; the back is the same card turned over."""
    cols = []
    for bar in FRONT:
        for step, n in bar:
            cols += [f"{1 << (step - 1):02x}"] + ["00"] * (n - 1)
    return {"about": "The tune of the film. One column = one eighth note, high bit = top row = highest string (D5), low bit = D4.", "columns": len(cols), "holes": "".join(cols)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", nargs="*")
    args = ap.parse_args()
    s = compose(args.shot)
    total = s.timing["duration"]
    x = render(s.notes, total)
    OUT.mkdir(parents=True, exist_ok=True)
    name = "score.wav" if not args.shot else f"score_{'_'.join(args.shot)}.wav"
    if args.shot:
        a, z = s.shot[args.shot[0]], s.shot[args.shot[-1]]
        x = x[seconds(a["start"]): seconds(z["end"])]
    else:
        (HERE / "music.json").write_text(json.dumps({
            "_doc": "Where the bars of the score fall, film seconds. In s07 and s11 one bar is one pick: phase 0 (foot) on the bar, reed at 0.75.",
            "bars": s.bars}, indent=0), "utf-8")
        (HERE / "theme-card.json").write_text(json.dumps(theme_card(), indent=1), "utf-8")
    sf.write(OUT / name, x.astype(np.float32), SR, subtype="FLOAT")
    print(f"{len(s.notes)} notes, {len(x) / SR:.1f} s, peak {np.abs(x).max():.2f}")


if __name__ == "__main__":
    main()
