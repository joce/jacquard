"""The hero silk: 400 hooks x 480 cards. Run: uv run python patterns/flowers_and_leaves.py"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from botany import Sheet, weave  # noqa: E402
from deck import check, write_deck  # noqa: E402
from garden import blossom, bud, leaf, leaflet, posy, rose, side_rose, spray, tendril, tulip  # noqa: E402

W, H = 400, 480
OUT = Path(__file__).parents[1] / "build" / "patterns"


def sx(y):
    """the main stem: one S per repeat"""
    return 200 + 85 * np.sin(2 * np.pi * np.asarray(y) / H)


def draw(ss=4):
    sh = Sheet(W, H, ss)
    # 1. thin things that pass behind
    tendril(sh, [(sx(172), 172), (302, 196), (322, 226)], r=11, sign=1)
    tendril(sh, [(sx(322), 322), (108, 324), (92, 330)], r=9, sign=-1)
    spray(sh, [(sx(48), 48), (290, 38), (334, 8), (356, -30)], 5, 24)
    spray(sh, [(sx(296), 296), (166, 320), (184, 350), (182, 378)], 4, 23)
    posy(sh, [(sx(118), 118), (258, 104), (226, 90), (204, 66)], [(214, 104, 15, 30, 150), (188, 82, 13, 35, 200), (206, 58, 5)], seed=1)
    posy(sh, [(sx(400), 400), (180, 424), (218, 428), (246, 443)], [(210, 454, 14, 30, 100), (246, 443, 13, 35, 0), (266, 474, 13, 40, 60), (236, 482, 5)], seed=11)
    posy(sh, [(sx(270), 270), (120, 276), (80, 264), (36, 262)], [(76, 292, 14, 30, 100), (36, 262, 14, 35, 200), (4, 284, 13, 40, 160), (16, 242, 5)], seed=21)
    # 2. stems: swelling at the node, thinner towards the top
    sh.stem([(sx(-30), -30), (146, -6), (112, 26), (100, 110)], 2.8, 2.0)             # to the rose
    sh.stem([(sx(222), 222), (244, 238), (284, 262), (297, 304)], 2.8, 2.0)           # to the tulip
    sh.stem([(sx(100), 100), (302, 120), (338, 132), (350, 164)], 2.1, 1.6)           # to the bud
    sh.stem([(sx(346), 346), (92, 350), (62, 344), (46, 368)], 2.3, 1.7)              # to the half-open rose
    y = np.linspace(0, 480, 400)
    f = lambda v: 2.1 + 2.3 * np.where(v < .07, np.sin(np.pi / 2 * v / .07) ** 2, 1 - (v - .07) / .93)
    sh.ribbon(sx(y), y, np.gradient(sx(y)), np.gradient(y), f, lambda U, V, h: np.where(U * h > h - 1.7, 4., 7.))
    # 3. leaves
    leaf(sh, [(146, 2), (112, -20), (74, -16), (26, -44)], 27, seed=.1, turn=[(0, .66, .2, 110)])
    leaf(sh, [(204, 2), (176, 14), (152, 44), (166, 78)], 19, seed=.2)
    leaf(sh, [(sx(146), 146), (242, 166), (212, 208), (160, 218)], 27, seed=.3)
    leaf(sh, [(sx(72), 72), (300, 62), (342, 82), (392, 66)], 25, seed=.4, turn=[(1, .5, .2, 110)])
    leaf(sh, [(270, 250), (300, 232), (346, 230), (392, 198)], 24, seed=.5)
    leaf(sh, [(sx(246), 246), (146, 250), (100, 240), (56, 208)], 25, seed=.6)
    leaf(sh, [(sx(384), 384), (146, 396), (196, 392), (232, 418)], 24, seed=.7, turn=[(0, .55, .2, 110)])
    leaf(sh, [(296, 286), (262, 288), (226, 312), (196, 300)], 21, seed=.8)
    # 4. flowers
    rose(sh, 92, 136, 84)
    tulip(sh, 298, 298, 128, towards=78)
    bud(sh, 350, 160, 64, towards=75)
    side_rose(sh, 46, 362, 72, towards=100, lean=66)
    return sh


def views(sh, name="hero"):
    """sketch of both faces, before weaving"""
    OUT.mkdir(parents=True, exist_ok=True)
    t = ((sh.tone - 1) / 6)[::-1]
    t = np.roll(t, sh.H * sh.ss // 4, 0)
    g, b = np.array([227, 169, 59.]), np.array([29, 62, 115.])
    up = np.tile(t, (1, 2))[..., None]; un = np.tile(t[:, ::-1], (1, 2))[..., None]
    for tag, im in (("up", b + (g - b) * up), ("under", g + (b - g) * un)):
        Image.fromarray(im.astype(np.uint8)).resize((1600, 960), Image.LANCZOS).save(OUT / f"{name}_{tag}.png")


def main(ss=4, sketch=False):
    sh = draw(ss)
    views(sh)
    lv, kd, fg = sh.point_paper()
    print(f"figure covers {fg.mean():.0%}")
    if sketch:
        return
    holes = weave(lv, kd)
    f = write_deck("flowers-and-leaves", "Flowers and leaves",
                   "A furnishing silk in the Lyon manner: 480 cards draw one garden, and the cloth repeats it without a seam.",
                   holes, repeats=3)
    print(check(f)[1])


if __name__ == "__main__":
    main(sketch="--sketch" in sys.argv)
