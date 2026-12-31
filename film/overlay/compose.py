"""picture + data + overlay -> one finished frame."""
from __future__ import annotations
import json, sys, inspect
from functools import lru_cache
from pathlib import Path
FILM = Path(__file__).resolve().parents[1]
if str(FILM) not in sys.path: sys.path.insert(0, str(FILM))
import skia
from shots.timing import Clock, FPS
from overlay import film
from overlay.canvas import Canvas


TRUE = ("true",)                                      # qualities rendered in Cycles


@lru_cache(None)
def clock(sid): return Clock(sid)


def load(p):
    return skia.Image.open(str(p)) if p.exists() else None


def finished(p, seed):
    """a picture from Cycles with the finish of overlay/grade.py."""
    if not p.exists(): return None
    import numpy as np; from PIL import Image; from overlay.grade import finish
    q = finish(np.asarray(Image.open(p).convert("RGB")), seed=seed); return skia.Image.fromarray(np.ascontiguousarray(np.dstack([q, np.full(q.shape[:2], 255, np.uint8)])), colorType=skia.kRGBA_8888_ColorType)


@lru_cache(None)
def pedal_table(quality):
    """the pedal at 400 phases of the pick (shots/pedal.py): used as an inset in s05 and s07."""
    return [(int(p.stem) / 400, p) for p in sorted((FILM / "renders" / ("pedal_true" if quality in TRUE else "pedal")).glob("?????.png"))]


def frame(sid, f, quality="draft", size=(960, 540), step=1, draw=True):
    """f: frame in the shot; the nearest rendered frame at or before it is used."""
    d = FILM / "renders" / quality / sid; g = f
    while g > 0 and not (d / f"{g:05d}.png").exists(): g -= 1
    pic = load(d / f"{g:05d}.png")
    if pic is not None and quality in TRUE: pic = finished(d / f"{g:05d}.png", clock(sid[:3]).f0 + f)      # the photographic finish goes under the lettering
    if pic is None:
        pic = skia.Surface(*size).makeImageSnapshot()
    j = d / f"{g:05d}.json"; data = json.loads(j.read_text()) if j.exists() else {"views": {}, "state": {}}
    v = Canvas(pic, data, g / FPS, *size); fn = getattr(film, sid, None); v.true = quality in TRUE
    if draw and fn:
        kw = {}
        if "images" in inspect.signature(fn).parameters:
            kw["images"] = {p.stem.split("_", 1)[1]: load(p) for p in d.glob(f"{g:05d}_*.png")}
            if sid == "s08" and "loom" not in kw["images"]: q_ = d.parent / "s08l" / f"{g:05d}.png"; kw["images"]["loom"] = finished(q_, f + 5) if quality in TRUE else load(q_)
        if "pedal" in inspect.signature(fn).parameters:
            tab = pedal_table(quality)
            if tab: kw["pedal"] = lambda p: load(min(tab, key=lambda q: abs(q[0] - p))[1])
        fn(v, clock(sid), g / FPS, **kw)
    else: v.picture()
    return v


if __name__ == "__main__":                              # compose.py shot quality step cols width out : contact sheet with overlay
    import numpy as np
    from PIL import Image, ImageDraw
    sid, q, step, cols, w, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    a, b = (int(x) for x in sys.argv[7].split(":")) if len(sys.argv) > 7 else (0, clock(sid).frames)
    fr = [int(p.stem) for p in sorted((FILM / "renders" / q / sid).glob("?????.png")) if a <= int(p.stem) < b and (int(p.stem) - a) % step == 0]
    h = w * 9 // 16; S = Image.new("RGB", (cols * w, -(-len(fr) // cols) * h))
    for k, f in enumerate(fr):
        im = Image.fromarray(frame(sid, f, q).array()).resize((w, h), Image.LANCZOS); ImageDraw.Draw(im).text((4, 2), f"{f} {f/24:.1f}s", fill="#fff"); S.paste(im, (k % cols * w, k // cols * h))
    S.save(out)
