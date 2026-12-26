"""look.py slug x y w h px [under] : crop of the cloth, hooks x.., picks y.. (from the bottom), to build/patterns/look.png"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from render import *
def main(slug, x, y, w, h, px, under=False, out="look"):
    d, hs = read_deck(slug)
    order = tie_order(hs.shape[1], d["tie"])
    r = np.arange(y, y + h) % hs.shape[0]; c = order[np.arange(x, x + w) % len(order)]
    sh = np.array([k.get("shuttle", 0) for k in d["cards"]])[r]
    im = to_image(cloth(d, hs[r][:, c], sh, max(px, 6), under=under), w * px)
    im.save(Path(__file__).parents[1] / f"build/patterns/{out}.png")
if __name__ == "__main__":
    a = sys.argv; main(a[1], *map(int, a[2:7]), under=len(a) > 7)
