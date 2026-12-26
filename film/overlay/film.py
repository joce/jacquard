"""What is written over each shot. s01(v, c, t): v = Canvas, c = Clock (word times), t = seconds in the shot."""
from __future__ import annotations
import math
from shots.timing import smooth, heavy, window, clamp
from .canvas import INK, GOLD, RED, BLUE, DIM


def s01(v, c, t):
    w = c.w; v.picture(); on = w(3, "works", end=True) + .55
    a = smooth(on, on + 1.1, t) * (1 - smooth(c.dur - .7, c.dur - .1, t))
    if a > 0:
        v.shade_v(.30, .95, .86 * a)
        v.text(.5 * v.W, .760 * v.H, "The Loom That Reads", 150, INK, a, "Title", "center", track=1)
        v.text(.5 * v.W, .835 * v.H, "How a Jacquard loom works", 56, INK, a * smooth(on + .7, on + 1.5, t), "Sans-Regular", "center")


def s02(v, c, t):
    w = c.w; v.picture()
    v.label("warp", "warp", w(1, "warp"), w(1, "loom", end=True) + .4, -150, -150, size=46)
    v.label("shed", "shed", w(2, "shed"), w(2, "shuttle"), -210, -230, size=46)
    v.label("shuttle", "shuttle", w(2, "shuttle"), w(2, "thread"), 60, -170, size=46)
    v.label("weft", "weft", w(2, "weft"), w(2, "gap", 2, True) + .5, 150, 190, BLUE, 46)
    v.label("reed", "reed", w(3, "reed"), w(3, "threads"), -150, -170, size=46)
    a, b = v.at("selv0"), v.at("selv1"); on = w(4, "one"); al = window(on, w(4, "next") - .2, t, .3)
    if a and b and al > 0:
        g = heavy(on, on + .8, t); v.line(a, b, 7, INK, al, g); v.label("selv1", "one pick", w(4, "pick"), w(4, "next") - .2, 120, -70, size=46)
    v.note("Which threads go up?", w(4, "which"), c.dur + 1, .90, 54)


def s03(v, c, t):
    w = c.w; v.picture(); S = v.S; row = S.get("row")
    if row:
        n, start = S["n"], S["start"]; a = smooth(w(1, "odd") - .6, w(1, "odd"), t)
        for i, q in enumerate(row):                       # a mark over every thread: gold = up
            P = v.at(f"m{i}")
            if P: v.dot((P[0], P[1] - 34 * v.k), 6.5, GOLD if q == "1" else 0x2B3038, a); v.dot((P[0], P[1] - 34 * v.k), 6.5, INK, a * .5, True, 1.4)
        import json                                       # the lines so far, as a drawing of squares
        s = 27 * v.k; x0, y0 = v.W * .968 - 24 * s, v.H * .885; rows = grid_rows(c); first = 90 if n < start else start
        lines = [k for k in range(max(first, n - 40), n + 1)]
        v.rect(x0 - 14 * v.k, y0 - len(range(24)) * s * 1.02 - 6 * v.k, 24 * s + 28 * v.k, 24 * s * 1.02 + 22 * v.k, 0x0A0E15, .90 * a, 6)
        lines = lines[-24:]
        for r, k in enumerate(lines):
            for i, q in enumerate(rows[k]):
                now = k == n; v.rect(x0 + i * s + .8, y0 - (r + 1) * s + .8, s - 1.6, s - 1.6, GOLD if q else 0x39424F, a * (1 if now else .78), 1)
            if k == n: v.rect(x0 - 3 * v.k, y0 - (r + 1) * s - 1, 24 * s + 6 * v.k, s + 2, INK, a, 2, 2)
        b = window(w(1, "odd"), w(1, "two"), t)
        v.text(x0 + 12 * s, y0 + 54 * v.k, "gold: up     dark: down", 40, DIM, a, "Sans-Regular", "center")


_rows = None


def grid_rows(c):
    global _rows
    if _rows is None:
        from loomlib import deck as DK
        from shots.timing import FILM
        f = DK.load(FILM.parent / "shared/decks/little-flower.deck.json"); _rows = {k: [(k + j) % 2 == 0 for j in range(24)] for k in range(0, 100)}
        for k in range(100, 148): _rows[k] = [bool(x) for x in f.row(k - 100)]
    return _rows


def s04(v, c, t, images=None):
    w = c.w; v.picture()
    v.label("mail", "mail", w(2, "eye"), w(2, "below") - .1, 150, -110, size=46)
    v.label("weight", "lead weight", w(2, "lead"), w(2, "above"), 150, 60, size=46)
    v.label("cord", "cord", w(2, "cord"), w(3, "climbs"), 150, -110, size=46)
    v.label("board", "comber board", w(3, "drilled"), w(3, "order", end=True) + .2, 170, 120, size=46)
    v.label("hook", "hook", w(3, "hook"), w(4, "lift") + .2, -170, -90, GOLD, 46)
    a = v.S.get("inset", 0)
    if images and a > 0: v.inset(images.get("thread"), .665, .53, .30, .42, a, "the same thread, below")
    v.note("Which hooks go up?", w(4, "which"), c.dur + 1, .90, 54)


def s05(v, c, t, pedal=None, images=None):
    from shots.s05 import SPLIT, FOOT, TOUCH, IN_, THREAD
    w = c.w
    if SPLIT <= t < FOOT:                                 # one half each; below, one weft for both
        im = images or {}; v.pane(im.get("hole"), 0, 0, .5, .64); v.pane(im.get("blank"), .5, 0, .5, .64); v.pane(v.pic, 0, .64, 1, .36)
        v.line((.5 * v.W, 0), (.5 * v.W, v.H), 2, INK, .35, shadow=False); v.line((0, .64 * v.H), (v.W, .64 * v.H), 2, INK, .35, shadow=False)
        for x, s1, s2, on, col in ((.025, "Hole", "the thread rises", w(8, "hole"), GOLD), (.525, "No hole", "it stays", w(8, "hole", 2) - .25, RED)):
            a = window(on, FOOT + .5, t); v.text(x * v.W, .095 * v.H, s1, 96, col, a); v.text(x * v.W, .165 * v.H, s2, 56, INK, a, "Sans-Regular")
        return
    v.picture()
    if t >= FOOT: return
    a = window(w(2, "presses") - .7, w(3, "no") - .3, t, .5)
    if pedal and a > 0: v.inset(pedal(v.S["phase"] % 1), .705, .045, .27, .36, a, "the pedal")
    a = v.S.get("panel", 0)
    if images and a > 0: v.inset(images.get("thread"), .725, .50, .25, .44, a, "its thread, 1.7 m below")
    v.label("hookmid" if t > 3 else "foot", "hook", w(1, "hook"), w(2, "in"), 130, -120, size=46)
    v.label("knife", "knife", w(2, "knife"), w(2, "when") + .2, -210, 60, size=48)
    v.label("needle", "needle", w(4, "needle"), w(4, "wraps") - .2, 60, -150, size=46)
    v.label("spring", "spring", w(4, "spring"), w(5, "now") - .3, -110, -330, size=46)
    v.label("card", "card", w(5, "card"), w(6, "where") + .2, -420, 60, size=46)
    v.ring("tip", 46, w(6, "solid"), TOUCH + .1, RED, 5); v.ring("tip", 46, w(7, "hole"), IN_ + .2, GOLD, 5)
    v.label("crook", "off the knife", w(6, "off"), w(6, "knife", 2) - .1, 170, -60, RED, 46)
    v.label("knife", "misses", w(6, "without") - .1, w(6, "down", end=True), -190, 90, RED, 46); v.label("crook", "caught", w(7, "goes") - .1, SPLIT - .3, -230, 40, GOLD, 46)


def s06(v, c, t):
    w = c.w; v.picture()
    on, off = w(2, "wrapped"), w(2, "touches"); a = window(on, off, t, .5)
    if a > 0:                                             # the diagonal of eyes
        P = [v.at(f"eye{r}") for r in range(1, 9)]; g = heavy(on, w(2, "hook"), t)
        if all(P): v.line(P[0], P[-1], 2.2, INK, a * .55, g)
        for r, p in enumerate(P):
            if p: v.dot(p, 12, INK, a * smooth(on + r * .14, on + r * .14 + .3, t), True, 3)
    v.label("eye1", "top needle", w(2, "top"), w(2, "bottom") - .1, -170, -170, GOLD, 46, sub="nearest hook"); v.label("eye8", "bottom needle", w(2, "bottom"), w(2, "and"), 130, 190, GOLD, 46, sub="farthest hook")
    from shots.s06 import MARCH
    if t > MARCH[0]:
        k = clamp((t - MARCH[0]) / (MARCH[1] - MARCH[0])); n = 8 * max(1, round(1 + 49 * k)); a = window(MARCH[0], w(4, "all"), t)
        v.text(.955 * v.W, .885 * v.H, f"{n}", 120, INK, a, "Title", "right"); v.text(.955 * v.W, .935 * v.H, "hooks", 56, DIM, a, "Sans-Regular", "right")


def s07(v, c, t):
    w = c.w; v.picture()
    v.label("face", "the cylinder", w(1, "cylinder"), w(1, "each"), 160, -150, size=46)
    v.label("bore", "room for the needle", w(1, "finds"), w(1, "go", end=True) + .95, -40, 250, size=44)
    v.label("roller", "curved track", w(2, "curved"), w(3, "on") - .4, -190, 70, size=46, sub="the swan-neck")
    v.label("catch", "catch", w(3, "catch"), w(3, "moving"), 170, -130, size=46); v.ring("corner", 24, w(3, "top"), w(3, "turns") + .4, INK)
    v.note("a quarter turn", w(3, "quarter"), w(4, "pedal") - .4, .90, 50); v.label("needles", "next card, facing the needles", w(3, "facing"), w(4, "pedal"), 120, 190, size=42)


def s08(v, c, t, images=None):
    from shots.s08 import IN, STAGE
    w = c.w; v.picture(); I = v.S.get("insets", {}); G = v.S.get("stage", {}); P = v.S["phase"] % 1
    if t > c.dur - .3: P = 1.0
    a0 = max(I.values()) if I else 0
    if a0 > 0:
        v.shade(.36, .52, .66 * a0)
        X, W, g = .425, .56, .012; big = (X, .03, W, .62); sw = (W - g) / 2; small = [(X, .672, sw, .298), (X + sw + g, .672, sw, .298)]
        now = max((q for q in STAGE if t >= q[0]), key=lambda q: q[0])[1]; prev = [q[1] for q in STAGE if t >= q[0]]
        order = [n for n in ("treadle", "machine", "shed")]
        def places(cur): r = [n for n in order if n != cur]; return {cur: big, r[0]: small[0], r[1]: small[1]}
        pa = places(prev[-2] if len(prev) > 1 else now); pb = places(now); t0 = [q[0] for q in STAGE if t >= q[0]][-1]; k = heavy(t0, t0 + .8, t) if len(prev) > 1 else 1.0
        names = {"machine": "the machine", "shed": "the shed", "treadle": "the pedal"}
        for n in sorted(order, key=lambda n: G.get(n, 0)):
            r = [x + (y - x) * k for x, y in zip(pa[n], pb[n])]; v.inset((images or {}).get(n), *r, I.get(n, 0), names[n])
    v.phase_ring(P, a0, .062, .885, 66)
    for s, on, off in (("Foot down", w(3, "foot"), w(4, "the")), ("Shuttle", w(4, "shuttle"), w(5, "foot") - .3), ("Foot up", w(5, "foot"), w(5, "reed") - .1), ("Reed", w(5, "reed"), w(6, "and")), ("Next card", w(6, "next"), c.dur + 1)):
        a = window(on, off, t, .25); v.text(.112 * v.W, .900 * v.H, s, 70, INK, a)


def s09(v, c, t):
    w = c.w; v.picture(); v.label("hook", "one hook", w(1, "hook"), w(1, "cords"), 150, -60, GOLD, 46)
    for i in range(3):                                    # the three threads, drawn over the picture as light
        P = [v.at(f"w{i}_{j}") for j in range(4)]; r = v.A.get(f"w{i}_0", [0, 0, 0])[2] * (1 - smooth(w(2, "one"), w(2, "made"), t))
        for p, q in zip(P, P[1:]):
            if p and q and r > .01: v.glow(p, q, GOLD, r)
    for i, wd in enumerate(("three", "three", "three")): v.label(f"b{i}", str(i + 1), w(1, "three", 2) + i * .28, w(1, "cloth") + .4, 40, -56, GOLD, 46)
    for i in range(3): v.ring(f"rose{i}", 112, w(2, "three") + .22 * i, c.dur - .6, GOLD, 4)
    v.note("made three times", w(2, "made"), w(2, "that") - .1, .92, 50)


def s10(v, c, t):
    from shots import s10 as Z
    w = c.w; v.picture(); st = v.S.get("set")
    if st == "paper":
        a = window(w(2, "column"), w(2, "line") - .2, t); v.poly(["c0", "c1", "c2", "c3"], GOLD, a, .18, 4); b = window(w(2, "line"), Z.LIFT, t); v.poly(["l0", "l1", "l2", "l3"], INK, b, .25, 4)
        v.note("one column = one hook", w(2, "column"), w(2, "line") - .2, .91, 48); v.note("one line = one pick = one card", w(2, "line"), Z.LIFT, .91, 48)
        a = window(w(3, "groups"), w(4, "that"), t)
        for k in range(0 if t > Z.STAND else 4):
            p, q = v.at(f"g{k}"), v.at(f"g{k+1}")
            if p and q:
                gx = (q[0] - p[0]) * .80; y = p[1] - 14 * v.k; v.line((p[0], y), (p[0] + gx, y), 3, INK, a); v.text(p[0] + gx / 2, y - 14 * v.k, "8", 58, INK, a, align="center")
        a = window(Z.STAND + .45, w(4, "why"), t); turned = smooth(Z.PUNCH - .2, Z.PUNCH + .2, t)
        for r in range(1, 9):
            p = v.at(f"s{r}" if turned < 1 else f"h{r}")
            m = smooth(Z.STAND, Z.STAND + .8, t)
            if p: v.text(p[0] - 44 * v.k * m, p[1] + (-24 + 37 * m) * v.k, str(r), 44, INK, a, align="center")
        v.note("the picture", w(4, "looks"), w(5, "there") + .1, .10, 44, x=.5); v.label("card", "the same line, as a card", w(4, "card"), w(5, "there") + .1, 130, 190, size=42)
    elif st == "ties":
        v.label("loose", "loose threads", w(5, "loose"), w(5, "so"), -330, -150, size=44)
        for q in range(6): v.ring(f"tie{q}", 20, w(5, "tied") + .15 * q, w(5, "picks", end=True) + .8, INK, 3.5)
        v.note("tied once every 8 picks", w(5, "once"), w(6, "then") - .5, .91, 48)
    else:
        v.note("the last card is laced to the first", w(6, "last"), w(6, "longer") - .1, .91, 46); v.note("480 cards: one garden of flowers", w(6, "longer", 2), c.dur + 1, .91, 46)


def s11(v, c, t):
    w = c.w; v.picture(); from shots import s11 as Z
    for s, wd, off in (("Foot", "foot", Z.W2 - .15), ("Shuttle", "shuttle", Z.W3 - .15), ("Reed", "reed", Z.W4 - .15), ("Card", "card", Z.B - .1)):
        a = window(w(2, wd) - .08, off, t, .16); v.plate(.06 * v.W, .82 * v.H, v.width(s, 104, "Title"), 110 * v.k, .5 * a); v.text(.06 * v.W, .90 * v.H, s, 104, INK, a, "Title")
    a = window(w(3, "four"), w(3, "nearly") - .2, t); v.plate(.06 * v.W, .82 * v.H, v.width("480 cards", 104, "Title"), 110 * v.k, .55 * a); v.text(.06 * v.W, .90 * v.H, "480 cards", 104, INK, a, "Title")
    a = window(w(3, "nearly"), w(3, "each") - .1, t); v.plate(.06 * v.W, .82 * v.H, v.width("192,000 choices", 104, "Title"), 110 * v.k, .55 * a); v.text(.06 * v.W, .90 * v.H, "192,000 choices", 104, INK, a, "Title")


def s12(v, c, t):
    w = c.w; from shots import s12 as Z; v.picture(bloom=.42 if t < Z.CLOTH else .30)
    def name(a, big, small, y=.80):
        v.plate(.06 * v.W, (y - .070) * v.H, max(v.width(big, 82, "Title"), v.width(small, 48, "Sans-Regular")), .150 * v.H, .50 * a); v.text(.06 * v.W, y * v.H, big, 82, INK, a, "Title"); v.text(.06 * v.W, (y + .062) * v.H, small, 48, INK, a, "Sans-Regular")
    v.shade_v(.45, 1.1, .62 * window(w(1, "joseph"), w(3, "one") - 1.2, t, 1.0))
    name(window(w(1, "jacquard") - .4, w(1, "bouchon") - .3, t), "Joseph-Marie Jacquard", "1752 to 1834")
    off = w(1, "in") - .2
    for i, (n, y, wd) in enumerate((("Basile Bouchon", "1725, paper roll", "bouchon"), ("Falcon", "1728, cards in a chain", "falcon"), ("Vaucanson", "about 1745, hooks on top", "vaucanson"))):
        a = window(w(1, wd) - .1, off, t); X = (.05 + .29 * i) * v.W; v.plate(X, .725 * v.H, max(v.width(n, 66, "Title"), v.width(y, 42, "Sans-Regular")), .140 * v.H, .50 * a); v.text(X, .79 * v.H, n, 66, INK, a, "Title"); v.text(X, .848 * v.H, y, 42, INK, a, "Sans-Regular")
    name(window(w(1, "1804") - .1, w(1, "one"), t), "1804", "Paris, then Lyon")
    name(window(w(2, "1843") - .1, w(2, "weaves") - .4, t), "Ada Lovelace, 1843", "on Babbage's Analytical Engine")
    a = window(w(2, "weaves") - .1, w(3, "one") - 1.2, t, .6)
    if a > 0:
        v.plate(.06 * v.W, .655 * v.H, v.width("just as the Jacquard-loom weaves", 70, "Title-Italic"), .245 * v.H, .45 * a); v.text(.06 * v.W, .725 * v.H, "\u201c\u2026 weaves algebraical patterns", 70, INK, a, "Title-Italic"); v.text(.06 * v.W, .800 * v.H, "just as the Jacquard-loom weaves", 70, INK, a * smooth(w(2, "just"), w(2, "just") + .5, t), "Title-Italic"); v.text(.06 * v.W, .875 * v.H, "flowers and leaves.\u201d", 70, INK, a * smooth(w(2, "flowers"), w(2, "flowers") + .5, t), "Title-Italic")
    v.note("the back", w(3, "back"), w(4, "this") - 1.5, .93, 46); v.note("the front", w(4, "front"), w(4, "front", end=True) + 3.5, .93, 46)
    e = c.dur - 10.5; a = smooth(e, e + 1.6, t)
    if a > 0:
        v.veil(.62 * a, 0x05080E); v.text(.5 * v.W, .50 * v.H, "The Loom That Reads", 150, INK, a, "Title", "center", track=1)
        v.text(.5 * v.W, .585 * v.H, "Every thread of this cloth was computed from its 480 cards.", 50, INK, smooth(e + 1.6, e + 2.8, t), "Sans-Regular", "center")
    v.veil(smooth(c.dur - 1.6, c.dur - .2, t))
