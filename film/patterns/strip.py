"""strip.py slug px panels : a long deck cut into panels side by side -> build/patterns/strip.png"""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from render import *
d, h = read_deck(sys.argv[1]); px = int(sys.argv[2]); n = int(sys.argv[3])
sel = [int(a) for a in sys.argv[4:]] or range(n)
sh = np.array([c.get("shuttle", 0) for c in d["cards"]]); k = len(h) // n
ims = [np.asarray(to_image(cloth(d, h[i * k:(i + 1) * k], sh[i * k:(i + 1) * k], 4), h.shape[1] * px)) for i in sel]
Image.fromarray(np.concatenate([np.pad(a, ((0, 0), (0, 12), (0, 0)), constant_values=255) for a in ims], 1)).save(Path(__file__).parents[1] / "build/patterns/strip.png")
