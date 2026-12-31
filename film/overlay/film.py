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
        v.text(.5 * v.W, .835 * v.H, "How a Jacquard loom works", 56, INK, a * smooth(on + .7, on + 1.5, t), "Text", "center")


def s02(v, c, t):
    w = c.w; v.picture()
    v.label("warp", "warp", w(1, "warp"), w(1, "loom", end=True) + .4, -150, -150, size=46)
    v.label("shed", "shed", w(2, "called") - .45, w(2, "the", 3), -210, -230, size=46)
    v.label("shuttle", "shuttle", w(2, "shuttle"), w(2, "carries"), 60, -170, size=46)
    v.label("weft", "weft", w(2, "weft"), w(3, "threads") + .1, 150, 190, BLUE, 46)
    v.label("reed", "reed", w(3, "reed"), w(3, "home", end=True), -150, -170, size=46)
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
        s = 27 * v.k; x0, y0 = v.W * .968 - 24 * s, v.H * .885; rows = grid_rows(c); first = 90
        lines = [k for k in range(max(first, n - 40), n + 1)]
        v.rect(x0 - 14 * v.k, y0 - len(range(24)) * s * 1.02 - 6 * v.k, 24 * s + 28 * v.k, 24 * s * 1.02 + 22 * v.k, 0x0A0E15, .90 * a, 6)
        lines = lines[-24:]
        for r, k in enumerate(lines):
            for i, q in enumerate(rows[k]):
                now = k == n; v.rect(x0 + i * s + .8, y0 - (r + 1) * s + .8, s - 1.6, s - 1.6, GOLD if q else 0x39424F, a * (1 if now else .78), 1)
            if k == n: v.rect(x0 - 3 * v.k, y0 - (r + 1) * s - 1, 24 * s + 6 * v.k, s + 2, INK, a, 2, 2)
        from shots import s03 as Z; b = window(Z.T0 - .05, Z.T1 + .1, t, .25)
        if b > 0: v.plate(.045 * v.W, .848 * v.H, v.width("time lapse", 48, "Text"), .075 * v.H, .50 * b); v.text(.045 * v.W, .90 * v.H, "time lapse", 48, INK, b, "Text")
        v.text(x0 + 12 * s, y0 + 54 * v.k, "gold: up     dark: down", 40, DIM, a, "Text", "center")


_rows = None


def grid_rows(c):
    global _rows
    if _rows is None:
        from loomlib import deck as DK
        from shots.timing import FILM
        f = DK.load(FILM.parent / "shared/decks/little-flower.deck.json"); _rows = {k: [(k + j) % 2 == 0 for j in range(24)] for k in range(0, 93)}
        for k in range(93, 141): _rows[k] = [bool(x) for x in f.row(k - 93)]      # shots/s03.py: PLAIN
    return _rows


def s04(v, c, t, images=None):
    w = c.w; v.picture()
    v.label("mail", "mail", w(2, "eye"), w(2, "below") - .1, 150, -110, size=46)
    v.label("weight", "lead weight", w(2, "lead"), w(2, "above"), 150, 60, size=46)
    v.label("cord", "cord", w(2, "cord"), w(3, "climbs"), 150, -110, size=46)
    v.label("board", "drilled board", w(3, "drilled"), w(3, "order", end=True) + .2, 170, 120, size=46, sub="the comber board")
    v.label("hook", "hook", w(3, "hook"), w(4, "lift") + .2, -170, -90, GOLD, 46)
    a = v.S.get("inset", 0)
    if images and a > 0:
        R = (.665, .53, .30, .42); v.inset(images.get("thread"), *R, a, "the same thread, below"); V = v.d["views"].get("thread", {})
        if a > .9 and "lease" in V:                       # the lit thread is hardly wider than a pixel in so small a picture: a line of light over it
            import skia
            P = {n: ((R[0] + R[2] * V[n][0]) * v.W, (R[1] + R[3] * V[n][1]) * v.H) for n in ("fell", "mail", "lease", "cord1") if n in V}; g = smooth(.9, 1, a)
            v.c.save(); v.c.clipRect(skia.Rect.MakeXYWH(R[0] * v.W, R[1] * v.H, R[2] * v.W, R[3] * v.H * .84))
            for p, q in (("fell", "mail"), ("mail", "lease"), ("mail", "cord1")):
                if p in P and q in P: v.glow(P[p], P[q], GOLD, g * .8, 2.4)
            v.c.restore()
    v.note("Which hooks go up?", w(4, "which"), c.dur + 1, .90, 54)


def s05(v, c, t, pedal=None, images=None):
    from shots.s05 import SPLIT, FOOT, TOUCH, IN_, PANE, CUT1, CUT2, NEW
    w = c.w; im = images or {}
    if SPLIT <= t < FOOT:                                 # one half each: the machine, and below it the same thread from the side
        v.pane(im.get("hole"), 0, 0, .5, PANE); v.pane(im.get("blank"), .5, 0, .5, PANE); v.pane(v.pic, 0, PANE, .5, 1 - PANE); v.pane(im.get("stays"), .5, PANE, .5, 1 - PANE)
        v.line((.5 * v.W, 0), (.5 * v.W, v.H), 2, INK, .35, shadow=False); v.line((0, PANE * v.H), (v.W, PANE * v.H), 2, INK, .35, shadow=False)
        down = w(8, "nothing")                            # what the thread does is written only while it does it
        for x, s1, s2, s3, on, col in ((.025, "Hole", "the thread rises", "weft under it", w(8, "hole"), GOLD), (.525, "No hole", "it stays", "weft over it", w(8, "hole", 2) - .25, RED)):
            a = window(on, FOOT + .5, t); v.text(x * v.W, .095 * v.H, s1, 96, col, a); v.text(x * v.W, .165 * v.H, s2, 56, INK, a * window(on, down, t), "Text")
            v.text(x * v.W, .955 * v.H, s3, 46, INK, window(w(8, "stays") + .4, down, t), "Text")
        return
    v.picture()
    if t >= FOOT: return
    a = window(w(2, "presses") - .7, CUT2, t, .5)
    if pedal and a > 0: v.inset(pedal(v.S["phase"] % 1), .655, .04, .325, .44, a, "the pedal")
    a = v.S.get("panel", 0)
    if a > 0: v.inset(im.get("thread"), .655, .52, .325, .44, a, "its thread, 1.7 m below")
    v.label("hookmid", "hook", w(1, "hook"), CUT1 - .05, 170, -60, size=46)
    v.label("knife", "knife", w(2, "knife"), w(2, "when") + .2, -210, 60, size=48)
    v.label("needle", "needle", w(4, "needle"), w(4, "wraps") - .2, 60, -150, size=46)
    v.label("spring", "spring", w(4, "spring"), NEW - .05, -110, -330, size=46)
    v.label("card", "card", w(5, "card"), w(6, "where") + .2, -170, -150, size=46)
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
    v.label("crook1", "nearest hook", w(2, "hook", 2), w(2, "bottom") - .1, 90, -90, GOLD, 46); v.label("cards", "the cards", w(2, "cards"), w(2, "bottom") - .1, -40, -150, size=46)
    v.label("tip1", "top needle", w(2, "top"), w(2, "hook", 2) - .2, -60, -130, GOLD, 46); v.label("end8", "bottom needle", w(2, "bottom"), w(2, "and"), 20, 190, GOLD, 34); v.label("crook8", "farthest hook", w(2, "farthest") - .1, w(2, "and") + .4, 70, -20, GOLD, 34)
    from shots.s06 import MARCH
    if t > MARCH[0]:
        k = clamp((t - MARCH[0]) / (MARCH[1] - MARCH[0])); n = 8 * max(1, round(1 + 49 * k)); a = window(MARCH[0], w(4, "all"), t)
        v.text(.955 * v.W, .885 * v.H, f"{n}", 120, INK, a, "Title", "right"); v.text(.955 * v.W, .935 * v.H, "hooks", 56, DIM, a, "Text", "right")


def s07(v, c, t, pedal=None):
    from shots.s07 import GAP
    w = c.w; v.picture()
    v.label("block", "the cylinder", w(1, "cylinder"), w(1, "each"), -130, 190, size=46)
    v.label("bore", "room for the needle", w(1, "finds"), w(1, "go", end=True) + .6, -40, 250, size=44)
    v.label("track", "curved track", w(2, "curved"), w(3, "on") - .3, -170, -90, size=46)
    v.label("catch", "catch", w(3, "catch"), w(3, "so") + .2, -120, -110, size=46); v.ring("corner", 30, w(3, "top"), w(3, "turn") + .2, INK, 3.5)
    v.note("a quarter turn", w(3, "quarter"), w(3, "facing") + .35, .91, 48); v.label("face", "the next card", w(3, "facing") + .60, w(4, "knives") - .2, 70, 250, size=46)
    a = window(w(4, "pedal") - .3, w(4, "block") - .1, t, .4)
    if pedal and a > 0: v.inset(pedal(v.S["phase"] % 1), .70, .05, .27, .36, a, "the pedal")


def s08(v, c, t, images=None):
    from shots import s08 as Z
    w = c.w; q = v.S.get("part", "whole")
    if q in ("whole", "end"):
        v.picture()
        if q == "end":
            v.plate(.03 * v.W, .82 * v.H, .22 * v.W, .13 * v.H, .5); v.phase_ring(.9999, 1, .052, .890, 58, Z.MARKS); v.text(.098 * v.W, .905 * v.H, "One pick", 62, INK)
        return
    x0 = 1 - Z.BIG; v.pane((images or {}).get("loom"), 0, 0, Z.SMALL, 1); v.pane(v.pic, x0, 0, Z.BIG, 1)       # two pictures side by side, both to the edges
    v.rect(Z.SMALL * v.W, 0, (x0 - Z.SMALL) * v.W, v.H, 0x05080E)
    v.A = {n: [x0 + a[0] * Z.BIG, *a[1:]] for n, a in v.A.items()}
    v.fade_up(0, Z.SMALL, .70, 1.0, .85)
    r = Z.ring(t); a = smooth(Z.TOUCH, Z.TOUCH + .4, t); v.phase_ring(r, a, .052, .890, 58, Z.MARKS)
    for s, on, off in (("Foot still up", Z.TOUCH, Z.T["pedal"]), ("Foot down", Z.T["pedal"], Z.T["shuttle"]), ("Shuttle", Z.T["shuttle"], Z.T["up"]), ("Foot up", Z.T["up"], Z.T["reed"]), ("Reed", Z.T["reed"], Z.T["next"]), ("Ready again", Z.T["next"], Z.T["end"])):
        if on <= t < off:                                 # as large as fits beside the ring, clear of the next picture
            z = min(62, 62 * (Z.SMALL - .098 - .010) * v.W / max(v.width(s, 62), 1)); v.text(.098 * v.W, .905 * v.H, s, z, INK, smooth(on, on + .25, t))
    name, same = {"read": ("the card, against the needles", 0), "pedal": ("the pedal", 0), "hooks": ("the hooks", 1), "card": ("the next card", 1), "shed": ("the shed", 1), "shuttle": ("the shuttle", 0),
                  "up": ("the pedal", 0), "weights": ("weights and threads", 1), "reed": ("the reed", 0), "next": ("the next card", 0)}[q]
    if q == "read" and t > w(2, "choice") - .1: name = "gold: chosen.  red: refused"
    on = Z.TOUCH if q == "read" else Z.T[q]; a = smooth(on, on + .3, t); X = (x0 + .022) * v.W; W = max(v.width(name, 60), v.width("at the same moment", 44, "Text") if same else 0)
    v.plate(X, .875 * v.H - (.05 * v.H if same else 0), W, .068 * v.H + (.05 * v.H if same else 0), .5 * a); v.text(X, .93 * v.H, name, 60, INK, a)
    if same: v.text(X, .873 * v.H, "at the same moment", 44, INK, a, "Text")


def s09(v, c, t):
    w = c.w; v.picture(); v.label("hook", "one hook", w(1, "so"), w(1, "three", 1) + .35, 170, -40, GOLD, 46)
    H = [v.at(f"h{j}") for j in range(3)]; r = v.A.get("h0", [0, 0, 0])[2]           # the hook and its neck cord, in one line with the three cords
    for p, q in zip(H, H[1:]):
        if p and q and r > .01: v.glow(p, q, GOLD, r)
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
        a = window(w(2, "column"), w(2, "line") - .2, t); v.poly(["c0", "c1", "c2", "c3"], GOLD, a, .18, 4); b = window(w(2, "line"), Z.LIFT + .45, t); v.poly(["l0", "l1", "l2", "l3"], INK, b, .25, 4)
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
        v.note("tied once every 8 picks", w(5, "once"), w(6, "then") - .5, .955, 40, x=.03, align="left")
    else:
        v.note("the last card is laced to the first", w(6, "last"), w(6, "longer") - .1, .91, 46); v.note("480 cards: one garden of flowers", w(6, "longer", 2), c.dur + 1, .91, 46)


def s11(v, c, t):
    w = c.w; v.picture(); from shots import s11 as Z
    def big(s, a, sub=None):
        W = max(v.width(s, 104, "Title"), v.width(sub, 50, "Text") if sub else 0); y = .84 if sub else .90
        v.plate(.06 * v.W, (y - .08) * v.H, W, (.165 if sub else .10) * v.H, .55 * a); v.text(.06 * v.W, y * v.H, s, 104, INK, a, "Title")
        if sub: v.text(.06 * v.W, (y + .062) * v.H, sub, 50, INK, a, "Text")
    for s, wd, off in (("Foot", "foot", Z.W2 - .1), ("Shuttle", "shuttle", Z.W3 - .1), ("Reed", "reed", Z.W4 - .1), ("Card", "card", Z.B - .1)):
        big(s, window(w(2, wd) - .08, off, t, .16))
    big("480 cards", window(w(3, "four"), w(3, "nearly") - .2, t)); big("192,000 choices", window(w(3, "nearly"), w(3, "each") - .1, t))
    a = window(Z.BARS[Z.LAPSE] + .15, c.dur - .3, t)      # time lapse, and which card is on the loom
    if a > 0: big(f"card {min(480, Z.START + int(round(Z.woven(t))))} of 480", a, "time lapse")


def s12(v, c, t, images=None):
    w = c.w; from shots import s12 as Z; v.picture(bloom=.42 if t < Z.CLOTH else .30)
    def name(a, big, small, y=.80):
        v.plate(.06 * v.W, (y - .070) * v.H, max(v.width(big, 82, "Title"), v.width(small, 48, "Text")), .150 * v.H, .50 * a); v.text(.06 * v.W, y * v.H, big, 82, INK, a, "Title"); v.text(.06 * v.W, (y + .062) * v.H, small, 48, INK, a, "Text")
    v.shade_v(.45, 1.1, .62 * (window(w(1, "joseph"), Z.PAST[0], t, .6) + window(Z.PAST[1], Z.QUOTE, t, .3)))
    name(window(w(1, "jacquard") - .4, Z.PAST[0], t), "Joseph-Marie Jacquard", "1752 to 1834")
    if Z.PAST[0] <= t < Z.PAST[1]:                        # three small pictures, each comes with its name and stays
        for i, (n, y, wd, q) in enumerate((("Basile Bouchon", "1725: a strip of punched paper", "bouchon", "bouchon"), ("Falcon", "1728: cards, laced in a chain", "falcon", "falcon"), ("Vaucanson", "about 1745: hooks, on top of the loom", "vaucanson", "vaucanson"))):
            a = smooth(w(1, wd) - .20, w(1, wd) + .15, t); X = .035 + .315 * i
            v.inset((images or {}).get(q), X, .09, .30, .60, a); v.text(X * v.W, .785 * v.H, n, 72, INK, a, "Title"); v.text(X * v.W, .845 * v.H, y, 35, INK, a, "Text")
    name(window(w(1, "1804") - .1, w(1, "one"), t), "1804", "Paris, then Lyon")
    v.text(.94 * v.W, .945 * v.H, "shown: the type used in Lyon in the 19th century", 36, INK, .85 * window(w(1, "1804") + .3, Z.QUOTE + .1, t), "Text", "right")
    if Z.QUOTE <= t < Z.TABLE:
        v.veil(.34, 0x05080E); a = window(w(2, "1843") - .1, w(2, "weaves") - .25, t)
        v.text(.5 * v.W, .50 * v.H, "Ada Lovelace, 1843", 116, INK, a, "Title", "center"); v.text(.5 * v.W, .585 * v.H, "on Charles Babbage\u2019s Analytical Engine", 52, INK, a, "Text", "center")
        for y, line, on in ((.40, "\u201c\u2026 weaves algebraical patterns", w(2, "weaves") - .05), (.52, "just as the Jacquard-loom weaves", w(2, "just") - .05), (.64, "flowers and leaves.\u201d", w(2, "flowers") - .05)):
            v.text(.5 * v.W, y * v.H, line, 104, INK, smooth(on, on + .6, t), "Title-Italic", "center")
    v.note("a finished length, cut from the loom", w(3, "last") - .1, w(3, "silk") + .3, .92, 46)
    v.note("the back", w(3, "back"), w(4, "this") - 1.5, .93, 46); v.note("the front", w(4, "front"), w(4, "front", end=True) + 3.5, .93, 46)
    e = c.dur - 10.5; a = smooth(e, e + 1.6, t)
    if a > 0:
        v.veil(.62 * a, 0x05080E); v.text(.5 * v.W, .50 * v.H, "The Loom That Reads", 150, INK, a, "Title", "center", track=1)
        v.text(.5 * v.W, .585 * v.H, "Every thread of this cloth was computed from its 480 cards.", 50, INK, smooth(e + 1.6, e + 2.8, t), "Text", "center")
    v.veil(smooth(c.dur - 1.6, c.dur - .2, t))
