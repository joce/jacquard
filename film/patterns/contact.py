"""contact.py tag out slug... : side by side previews"""
import sys; from pathlib import Path
from PIL import Image
P = Path(__file__).parent / "preview"
tag, out, *sl = sys.argv[1:]
ims = [Image.open(P / f"{s}.{tag}.png") for s in sl]
h = 480; w = 800
c = Image.new("RGB", (w * 2 + 10, (h + 10) * ((len(ims) + 1) // 2)), "white")
for i, im in enumerate(ims):
    k = max(w / im.width, h / im.height); im = im.resize((int(im.width * k + 1), int(im.height * k + 1))).crop((0, 0, w, h)); c.paste(im, ((i % 2) * (w + 10), (i // 2) * (h + 10)))
c.save(P.parents[1] / f"build/patterns/{out}.png")
