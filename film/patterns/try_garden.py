"""test bed: one plant, sketch and woven, both faces -> build/patterns/try.png"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
from PIL import Image
from botany import Sheet, weave
from render import cloth, to_image
from garden import *
def bed(draw, W=200, H=200, out="try", px=4):
    sh = Sheet(W, H, 4); draw(sh)
    lv, kd, fg = sh.point_paper(); h = weave(lv, kd)
    d = dict(warp="#E3A93B", shuttles=[dict(color="#1D3E73")], tie="straight")
    a = [np.asarray(Image.fromarray(sh.picture()).resize((W*px, H*px)))]
    for u in (False, True):
        a.append(np.asarray(to_image(cloth(d, h, np.zeros(H, int), 6, under=u), W*px).resize((W*px, H*px))))
    Image.fromarray(np.concatenate(a, 1 if W<=H else 0)).save(Path(__file__).parents[1] / f"build/patterns/{out}.png")
if __name__ == "__main__":
    bed(lambda s: eval(sys.argv[1], globals(), {"sh": s}), *map(int, sys.argv[2:4]))
