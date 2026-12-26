"""A few honest things a weaver keeps in the room. Metres, world axes. Returns {name: Geo}."""
from __future__ import annotations
import math
import numpy as np
from . import dims as D
from .light import LAMP_AT
from .mesh import Geo, X, Y, Z, frame, unit, along


def _turn(a):
    return np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])


def place(x, y, z=0.0, a=0.0):
    u, v = _turn(a)
    return frame((x, y, z), u, v, Z)


def lamp():
    """brass oil lamp with a glass chimney on an iron bracket, on the front right post."""
    g = Geo(301); x, y, z = LAMP_AT; b = z - .125
    M = frame((x, y, b))
    g.lathe([(0, -.012), (.030, -.012), (.034, -.006), (.030, 0), (.016, .006), (.014, .014), (.030, .024), (.043, .042), (.043, .054), (.030, .070), (.016, .076), (.016, .088), (.021, .090), (.021, .098), (.010, .100), (0, .100)], M, 40, "brass", 50)
    g.lathe([(.018, .092), (.0225, .100), (.030, .125), (.031, .142), (.024, .172), (.018, .205), (.0175, .265)], M, 40, "clear", 80)
    g.tube([(.655, y, b - .10), (.70, y, b - .10), (.76, y, b - .085), (x, y, b - .035), (x, y, b - .010)], .005, 10, "iron")
    g.tube([(.655, y, b + .03), (.70, y, b + .025), (.76, y, b - .005), (.80, y, b - .045)], .004, 10, "iron")
    g.box((.006, .035, .20), frame((.654, y, b - .035)), .001, "iron")
    g.lathe([(.036, -.014), (.040, -.014), (.040, -.010), (0, -.010)], M, 32, "iron")
    f = Geo(302)
    f.lathe([(0, -.012), (.0045, -.006), (.0062, .002), (.0045, .014), (.0018, .026), (0, .034)], frame(LAMP_AT), 16, "flame", 80)
    return g, f


def warp_brake():
    """rope wound round the warp beam, pulled by a stone: it keeps the warp tight."""
    g = Geo(303); y, z, _ = D.WARP_BEAM
    for s in (-1, 1):
        x = s * .465; r = D.WARP_BEAM[2] - .012 + .006
        p = [(x + s * .012 * (q / (2 * math.pi) - 1), y + r * math.cos(q), z + r * math.sin(q)) for q in np.linspace(math.pi, 5 * math.pi, 70)]
        p = [(p[0][0], y - r, .34)] + p[::1] + [(p[-1][0], y - r - .0, .52), (p[-1][0], y - r, .50)]
        g.tube(p, .0055, 8, "rope")
        v = np.random.default_rng(3 + s)
        prof = [(0, -.10), (.055, -.10), (.075, -.07), (.078, .02), (.058, .075), (.02, .09), (0, .09)]
        g.lathe(prof, frame((p[0][0], y - r, .26)), 11, "stone", 20)
        g.box((.05, .035, .05), frame((p[-1][0], y - r, .475)), .004, "iron")
    return g


def card_bundle(g, M, n, rng, length=.416, width=.0596, t=.0014):
    """a set of cards, tied with string; thin plates, slightly out of true."""
    for i in range(0, n, 2):                         # plates of two cards
        dx, dy, a = rng.normal(0, .0012), rng.normal(0, .0016), rng.normal(0, .006)
        g.slab((length, width, 2 * t * .86), M @ frame((dx, dy, (i + 1) * t)) @ np.block([[np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]), np.zeros((3, 1))], [0, 0, 0, 1]]), "card", 0)
    h = n * t
    for x in (-.12, .13):
        w = width / 2 + .0025
        g.tube([(x, -w, -.001), (x, w, -.001), (x, w, h + .001), (x, -w, h + .001)], .0011, 5, "linen", True, M)


def rack():
    """open shelves against the back wall with tied sets of cards."""
    g = Geo(310); c = Geo(311); rng = np.random.default_rng(8)
    y0 = D.ROOM_Y[1]; x0, x1, d = .85, 2.25, .46
    for x in (x0, x1):
        for y in (y0 - .04, y0 - d):
            g.beam((x, y, 0), (x, y, 1.95), .05, .05, up=Y, bevel=.004)
    for z in (.32, .78, 1.24, 1.70):
        g.box((x1 - x0 + .10, d + .02, .026), frame(((x0 + x1) / 2, y0 - d / 2 - .02, z)), .003, "walnut", 0)
        x = x0 + .08
        while x < x1 - .10:
            if rng.random() < .86:
                hgt = 0
                for _ in range(rng.integers(1, 4)):
                    n = int(rng.integers(26, 64))
                    if hgt + n * .0014 > .30: break
                    M = place(x, y0 - .245 + rng.normal(0, .008), z + .013 + hgt, math.pi / 2 + rng.normal(0, .03))
                    card_bundle(c, M, n, rng); hgt += n * .0014 + .002
            x += rng.uniform(.072, .095)
    return g, c


def quill(g, M, mat, r=.0065):
    g.lathe([(.0016, -.052), (.0032, -.052), (.0034, -.046), (r * .8, -.038), (r, -.02), (r, .014), (.0034, .040), (.0030, .052), (.0016, .052)], M, 14, mat, 40)


def table():
    """work table by the window: quills in a tray, bobbins, a jug, a knife, squared paper."""
    g = Geo(320); q = Geo(321); rng = np.random.default_rng(4)
    M = place(-2.12, .78, 0, .03); top = .74
    g.box((.62, 1.05, .035), M @ frame((0, 0, top - .0175)), .005, "walnut", 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            g.box((.05, .05, top - .035), M @ frame((sx * .25, sy * .45, (top - .035) / 2)), .004, "walnut", 2)
        g.box((.022, .86, .09), M @ frame((sx * .25, 0, top - .085)), .003, "walnut", 1)
    # tray
    T = M @ place(-.02, -.22, top, .12)
    g.box((.24, .34, .008), T @ frame((0, 0, .004)), .001, "wood_light", 1)
    for s in (-1, 1):
        g.box((.008, .34, .035), T @ frame((s * .12, 0, .0175)), .0015, "wood_light", 1); g.box((.24, .008, .035), T @ frame((0, s * .17, .0175)), .0015, "wood_light", 0)
    for i in range(44):
        a = rng.normal(0, .25); u, v = _turn(a)
        P = T @ frame((rng.uniform(-.09, .09), rng.uniform(-.105, .105), .015 + .012 * (i // 18)), -Z, v, u)
        quill(q, P, "weft" if rng.random() < .72 else "wood_light")
    # jug and cup
    g.lathe([(0, 0), (.045, 0), (.062, .03), (.066, .07), (.050, .125), (.036, .150), (.042, .175), (.039, .176), (.032, .150), (0, .02)], M @ frame((.14, .34, top)), 40, "clay", 85)
    h = [(.045 + .040 * math.sin(k), 0, .115 + .045 * math.cos(k)) for k in np.linspace(.25, 2.9, 12)]
    g.tube(h, .0055, 8, "clay", False, M @ place(.14, .34, top, 2.2))
    # scissors-like weaver's nippers and a spare shuttle are on the sheet of squared paper
    g.box((.34, .26, .0008), M @ place(.02, .13, top + .0006, -.14), .0002, "paper", 0)
    return g, q


def stool():
    g = Geo(330); M = place(-1.62, 1.05)
    g.lathe([(0, .43), (.15, .43), (.158, .437), (.158, .458), (.150, .466), (0, .468)], M, 40, "walnut", 30)
    for k in range(3):
        a = 2 * math.pi * k / 3 + .4; c, s = math.cos(a), math.sin(a)
        g.rod(np.array([-1.62 + .10 * c, 1.05 + .10 * s, .44]), np.array([-1.62 + .19 * c, 1.05 + .19 * s, 0]), .016, "walnut", 14, r1=.013)
    return g


def winder():
    """quill-winding wheel in the far corner."""
    g = Geo(340); M = place(2.45, -.55, 0, 1.75)
    g.box((.90, .16, .05), M @ frame((0, 0, .42)), .006, "walnut", 0)
    for x in (-.36, .36):
        for s in (-1, 1):
            p = (M @ np.array([x, s * .05, .41, 1]))[:3]; q = (M @ np.array([x * 1.15, s * .17, 0, 1]))[:3]
            g.beam(p, q, .038, .038, up=Y, bevel=.003)
    for s in (-1, 1):
        g.box((.05, .028, .50), M @ frame((-.20, s * .055, .68)), .004, "walnut", 2)
    W = M @ frame((-.20, 0, .90), X, Z, -Y); R = .36
    g.lathe([(R - .018, -.018), (R, -.018), (R, .018), (R - .018, .018), (R - .018, -.018)], W, 72, "walnut", 25)
    g.lathe([(.008, -.045), (.030, -.040), (.034, 0), (.030, .040), (.008, .045)], W, 28, "walnut", 50)
    for k in range(10):
        a = 2 * math.pi * k / 10; g.rod((W @ np.array([.03 * math.cos(a), .03 * math.sin(a), 0, 1]))[:3], (W @ np.array([(R - .012) * math.cos(a), (R - .012) * math.sin(a), 0, 1]))[:3], .0075, "walnut", 10)
    g.rod((W @ np.array([0, 0, -.12, 1]))[:3], (W @ np.array([0, 0, .16, 1]))[:3], .006, "iron", 12)
    g.tube([(0, 0, .155), (.03, 0, .160), (.10, 0, .160), (.10, 0, .24)], .0055, 8, "iron", False, W)
    g.box((.05, .09, .20), M @ frame((.33, 0, .54)), .004, "walnut", 2)
    S = M @ frame((.33, 0, .645), X, Z, -Y)
    g.rod((S @ np.array([0, 0, -.07, 1]))[:3], (S @ np.array([0, 0, .16, 1]))[:3], .003, "iron", 10)
    quill(g, S @ frame((0, 0, .11)), "weft", .010)
    # cord from wheel to spindle
    a = math.atan2(.645 - .90, .53); p = []
    for q in np.linspace(math.pi / 2 + a, 3 * math.pi / 2 + a, 30): p.append((-.20 + (R + .002) * math.cos(q), 0, .90 + (R + .002) * math.sin(q)))
    for q in np.linspace(-math.pi / 2 + a, math.pi / 2 + a, 9): p.append((.33 + .010 * math.cos(q), 0, .645 + .010 * math.sin(q)))
    g.tube(p, .0016, 6, "linen", True, M)
    return g


def everything():
    a, f = lamp(); r, c = rack(); t, q = table()
    return {"PropLamp": a, "PropLampFlame": f, "PropWarpBrake": warp_brake(), "PropRack": r, "PropRackCards": c, "PropTable": t, "PropQuills": q, "PropStool": stool(), "PropWinder": winder()}
