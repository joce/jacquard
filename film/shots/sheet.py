"""contact sheet: uv run python shots/sheet.py out.png cols width img..."""
import sys
from PIL import Image, ImageDraw
from pathlib import Path
out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); fs = sys.argv[4:]
ims = [Image.open(f).convert("RGB") for f in fs]; h = max(round(w * i.height / i.width) for i in ims)
S = Image.new("RGB", (cols * w, -(-len(ims) // cols) * h), "#222")
for k, i in enumerate(ims):
    i = i.resize((w, round(w * i.height / i.width)), Image.LANCZOS); S.paste(i, (k % cols * w, k // cols * h))
    ImageDraw.Draw(S).text((k % cols * w + 4, k // cols * h + 2), Path(fs[k]).stem, fill="#fff")
S.save(out)
