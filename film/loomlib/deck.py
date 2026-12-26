"""Deck files -> hole arrays. Pure numpy."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np


class Deck:
    """holes: bool [cards, columns, 8]; hook n-1 = (c-1)*8 + (r-1)."""

    def __init__(self, holes, warp="#E3A93B", shuttles=None, shuttle=None, repeats=3, tie="straight", name="deck"):
        self.holes = np.asarray(holes, bool)
        self.n, self.columns = self.holes.shape[:2]
        self.warp, self.shuttles = warp, shuttles or [{"name": "Raymond blue", "color": "#1D3E73"}]
        self.shuttle = np.zeros(self.n, int) if shuttle is None else np.asarray(shuttle, int)
        self.repeats, self.tie, self.name = repeats, tie, name

    @property
    def hooks(self):
        return self.columns * 8

    def row(self, k):
        """bool per hook in use, for card k (any integer)."""
        return self.holes[k % self.n].reshape(-1)

    def full(self, k, columns=50):
        """bool [columns*8] over the machine; unused places are blank."""
        out = np.zeros(columns * 8, bool)
        r = self.row(k)[: columns * 8]
        out[: len(r)] = r
        return out

    def end_hook(self):
        """hook index (0-based) of every warp end from the weaver's left."""
        h = np.arange(self.hooks)
        if self.tie == "point":
            one = np.concatenate([h, h[-2:0:-1]])
            return np.concatenate([np.tile(one, self.repeats), h[:1]])
        return np.tile(h, self.repeats)

    @property
    def physical(self):
        """cards in the physical chain: the set repeated until at least 8."""
        return self.n * max(1, -(-8 // self.n))


def load(path):
    d = json.loads(Path(path).read_text("utf-8"))
    cols = d["columns"]
    raw = np.array([list(bytes.fromhex(c["holes"].ljust(cols * 2, "0"))) for c in d["cards"]], np.uint8)
    holes = np.unpackbits(raw[:, :cols, None], axis=2).astype(bool)
    return Deck(holes, d.get("warp", "#E3A93B"), d.get("shuttles"), [c.get("shuttle", 0) for c in d["cards"]],
                d.get("repeats", 3), d.get("tie", "straight"), d.get("name", ""))


def from_picture(figure, **kw):
    """figure: bool [picks, hooks] (hooks a multiple of 8) -> damask: figure warp satin, ground weft satin."""
    fig = np.asarray(figure, bool)
    p, h = fig.shape
    tie = (np.arange(h)[None, :] * 3 + np.arange(p)[:, None]) % 8 == 0
    return Deck(np.where(fig, ~tie, tie).reshape(p, h // 8, 8), **kw)


def rosette(picks=400, hooks=400):
    """A stand-in flower for look tests: petals, a ring of leaves, half-drop sprigs."""
    y, x = np.mgrid[0:picks, 0:hooks]
    third = np.pi / 3

    def flower(cx, cy, r, n, a0=0.0):
        dx = (x - cx + hooks / 2) % hooks - hooks / 2
        dy = (y - cy + picks / 2) % picks - picks / 2
        d, a = np.hypot(dx, dy), np.arctan2(dy, dx) + a0
        petal = d < r * (0.62 + 0.38 * np.abs(np.cos(n * a / 2)))
        vein = (np.abs(np.sin(n * a / 2)) < 0.07) & (d > r * .35)
        eye = d < r * .24
        dots = (d < r * .16) & ((np.floor(dx / 5) + np.floor(dy / 5)) % 2 == 0)
        return (petal & ~vein & ~((d > r * .24) & (d < r * .31))) | (eye & ~dots)

    f = flower(hooks / 2, picks / 2, hooks * .27, 6, .26)
    f |= flower(0, 0, hooks * .15, 5)
    dx, dy = (x - hooks / 2), (y - picks / 2)
    d, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    for k in range(6):  # leaves
        b = a - (k * third + third / 2 - .26)
        b = np.arctan2(np.sin(b), np.cos(b))
        q = (d - hooks * .335) / (hooks * .095)
        f |= (np.abs(b * d) < hooks * .045 * np.clip(1 - q * q, 0, 1)) & (np.abs(b * d) > 1.5)
    return f


def test_deck():
    return from_picture(rosette(), name="Rosette (look test)")


def random_deck(cards=24, columns=50, seed=1, density=.5, **kw):
    return Deck(np.random.default_rng(seed).random((cards, columns, 8)) < density, **kw)
