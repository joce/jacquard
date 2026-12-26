"""Pictures of a deck, computed from the holes only.

  uv run python patterns/render.py flowers-and-leaves             all previews
  uv run python patterns/render.py birds --only cloth --zoom 3

paper : point paper (mise en carte), one square = one hook x one pick
cards : physical cards, laced
cloth : simulated yarns, upper side in the loom or under side
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from binding import tie_order  # noqa: E402
from deck import read_deck  # noqa: E402

PREVIEW = Path(__file__).parent / "preview"


def rgb(s):
    return np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32) / 255


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def unlin(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def lay_out(d, holes, across=None, along=1.0):
    """Full cloth: every warp thread, `along` times through the cards."""
    order = tie_order(holes.shape[1], d["tie"])
    n = across or d["repeats"]
    cols = np.tile(order, n)
    if d["tie"] == "point":
        cols = np.append(cols, order[0])
    rows = np.arange(int(round(holes.shape[0] * along))) % holes.shape[0]
    sh = np.array([c.get("shuttle", 0) for c in d["cards"]])[rows]
    return holes[rows][:, cols], sh


def cloth(d, cells, shuttle, px=6, under=False, light=(-0.45, 0.55, 0.75), relief=1.0):
    """cells[pick][thread]; returns an image with the first pick at the bottom.
    Each yarn is a flattened tube whose centre line rises and dips with the
    holes; the higher yarn is seen. Silk shine is computed along the yarn."""
    up = cells.astype(np.float32) * 2 - 1
    if under:                                   # turn the cloth over: mirror, swap
        up = -up[:, ::-1]
    P, H = up.shape
    warp = lin(rgb(d["warp"])).astype(np.float32)
    wefts = np.stack([lin(rgb(s["color"])) for s in d["shuttles"]]).astype(np.float32)
    L = np.array(light, dtype=np.float32); L /= np.linalg.norm(L)
    V = np.array([0, 0, 1], dtype=np.float32)
    Hv = (L + V) / np.linalg.norm(L + V)
    amp = 0.20 * relief

    def swell(u, ax):                            # yarn spreads on long floats
        s = (u > 0).astype(np.float32)
        a = np.minimum(np.roll(s, 1, ax), s); b = np.minimum(np.roll(s, -1, ax), s)
        return 0.96 + 0.30 * (a + b) * 0.5 * s

    f = (np.arange(px, dtype=np.float32) + 0.5) / px - 0.5
    out = np.zeros((P * px, H * px, 3), dtype=np.float32)
    block = 64
    rng = np.random.default_rng(7)
    jit_w = 1 + 0.05 * rng.standard_normal(H).astype(np.float32)
    jit_f = 1 + 0.05 * rng.standard_normal(P).astype(np.float32)
    sw, sf = swell(up, 0), swell(-up, 1)

    def centre(u, ax, t):
        """height and slope of the centre line at offset t (cells) from the middle"""
        nb = np.where(t < 0, np.roll(u, 1, ax)[..., None], np.roll(u, -1, ax)[..., None])
        q = np.abs(t); s = q * q * (3 - 2 * q); ds = 6 * q * (1 - q) * np.sign(t)
        base = u[..., None]
        # a float bows up gently in its middle
        bow = (np.roll(u, 1, ax) + np.roll(u, -1, ax) + 2 * u)[..., None] * 0.045
        return amp * (base + (nb - base) * s) + bow * (1 - q), amp * (nb - base) * ds

    zw, dw = centre(up, 0, f)                    # [P,H,px] along y
    zf, df = centre(-up, 1, f)                   # [P,H,px] along x
    for p0 in range(0, P, block):
        p1 = min(P, p0 + block); n = p1 - p0
        best = np.full((n, px, H, px), -9, dtype=np.float32)
        col = np.zeros((n, px, H, px, 3), dtype=np.float32)

        def lay(z0, slope, width, off, colour, along_y, jit):
            r = np.clip(1 - (2 * off / width) ** 2, 0, None)
            hit = r > 0
            r = np.sqrt(r)
            z = np.where(hit, z0 + 0.20 * r, -9)
            seen = z > best
            nx = (2 * off / width) * 0.8                                    # across the yarn
            nz = np.sqrt(np.clip(1 - nx * nx, 0.05, 1))
            il = 1 / np.sqrt(1 + slope * slope)
            if along_y:
                ndl = nx * L[0] + (-slope * il) * L[1] * nz + nz * il * L[2]
                th = il * Hv[1] + slope * il * Hv[2]
                ac = nx * Hv[0] + nz * Hv[2]
            else:
                ndl = nx * L[1] + (-slope * il) * L[0] * nz + nz * il * L[2]
                th = il * Hv[0] + slope * il * Hv[2]
                ac = nx * Hv[1] + nz * Hv[2]
            spec = np.clip(1 - th * th, 0, 1) ** 14 * np.clip(ac, 0, 1) ** 6
            occ = np.clip(0.62 + (z + 0.1) * 1.05, 0.30, 1.12)
            lum = (0.20 + 0.95 * np.clip(ndl, 0, 1)) * occ * jit
            c = colour * lum[..., None] + (0.55 * colour + 0.10) * (spec * 0.75 * occ)[..., None]
            col[seen] = c[seen]
            best[seen] = z[seen]

        fy = f[None, :, None, None]; fx = f[None, None, None, :]
        shp = (n, px, H, px)
        for k in (-1, 0, 1):
            z0 = np.roll(zw, -k, 1)[p0:p1].transpose(0, 2, 1)[..., None]
            sl = np.roll(dw, -k, 1)[p0:p1].transpose(0, 2, 1)[..., None]
            wd = np.roll(sw, -k, 1)[p0:p1][:, None, :, None]
            lay(np.broadcast_to(z0, shp), np.broadcast_to(sl, shp), wd,
                np.broadcast_to(fx - k, shp), warp, True, np.roll(jit_w, -k)[None, None, :, None])
        for k in (-1, 0, 1):
            idx = (np.arange(p0, p1) + k) % P
            z0 = zf[idx][:, None]; sl = df[idx][:, None]
            wd = sf[idx][:, None, :, None]
            c = wefts[shuttle[idx]][:, None, None, None, :]
            lay(np.broadcast_to(z0, shp), np.broadcast_to(sl, shp), wd,
                np.broadcast_to(fy - k, shp), c, False, jit_f[idx][:, None, None, None])
        out[p0 * px:p1 * px] = col.reshape(n * px, H * px, 3)
    return out[::-1]                              # last pick at the top


def to_image(a, size=None):
    """linear light -> sRGB, averaged down in linear light."""
    if size:
        h, w = a.shape[:2]
        k = max(1, w // size)
        a = a[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k, 3).mean((1, 3))
    img = Image.fromarray((unlin(a * 1.15) * 255 + 0.5).astype(np.uint8))
    if size and img.width != size:
        img = img.resize((size, round(img.height * size / img.width)), Image.LANCZOS)
    return img


def paper(d, holes, sq=8, picks=None, hooks=None):
    h = holes[slice(*(picks or (0, None))), slice(*(hooks or (0, None)))]
    P, H = h.shape
    im = Image.new("RGB", (H * sq + 1, P * sq + 1), "#F1ECDD")
    dr = ImageDraw.Draw(im)
    sh = [c.get("shuttle", 0) for c in d["cards"]][slice(*(picks or (0, None)))]
    for p in range(P):
        y = (P - 1 - p) * sq
        for x in range(H):
            col = d["warp"] if h[p, x] else d["shuttles"][sh[p]]["color"]
            dr.rectangle([x * sq + 1, y + 1, x * sq + sq - 1, y + sq - 1] if sq > 1 else [x, y, x, y], fill=col)
    if sq >= 4:
        for x in range(0, H + 1):
            dr.line([(x * sq, 0), (x * sq, P * sq)], fill="#7a6a4e" if x % 8 == 0 else "#d8cfb8")
        for p in range(0, P + 1):
            y = (P - p) * sq
            dr.line([(0, y), (H * sq, y)], fill="#7a6a4e" if p % 8 == 0 else "#d8cfb8")
    return im


def cards(d, holes, first=0, count=6, mm=3.0):
    """Physical cards, 416 x 62 mm, card 1 at the top, laced with crossed cords."""
    W, Hh, gap = 416, 62, 3
    ss = 2
    k = mm * ss
    im = Image.new("RGB", (int((W + 24) * k), int((count * (Hh + gap) + 21) * k)), "#0E1420")
    dr = ImageDraw.Draw(im)

    def disc(x, y, r, c):
        dr.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=c)

    pitch = 6.85
    x0 = 12 + (W - (49 * pitch + 14)) / 2
    lace = [12 + 7, 12 + W / 2 + 0.5, 12 + W - 7]
    colx = [x0 + c * pitch + (14 if c >= 26 else 0) for c in range(50)]
    lace[1] = (colx[25] + colx[26]) / 2
    pegs = [x0 - 14, colx[-1] + 14]
    for i in range(count):
        n = (first + i) % holes.shape[0]
        y = 12 + i * (Hh + gap)
        dr.rounded_rectangle([12 * k, y * k, (12 + W) * k, (y + Hh) * k], 2 * k, fill="#D9C49A")
        for x in pegs:
            disc(x, y + Hh / 2, 4.5, "#0E1420")
        for x in lace:
            for yy in (y + 6, y + Hh - 6):
                disc(x, yy, 2, "#0E1420")
        bits = holes[n].reshape(-1, 8)
        for c, col in enumerate(bits):
            for r, v in enumerate(col):
                if v:
                    disc(colx[c], y + Hh / 2 + (r - 3.5) * pitch, 2.25, "#0E1420")
        dr.text(((12 + 9) * k, (y + Hh / 2 - 3) * k), str(n + 1), fill="#5a4326", font_size=int(6 * k))
    for i in range(count - 1):
        y = 12 + i * (Hh + gap) + Hh
        for x in lace:
            for s in (-1, 1):
                dr.line([((x - s * 1.2) * k, (y - 6) * k), ((x + s * 1.2) * k, (y + gap + 6) * k)],
                        fill="#EFE6D0", width=int(1.1 * k))
    return im.resize((im.width // ss, im.height // ss), Image.LANCZOS)


def previews(slug, only=None, zoom=None, across=None, along=None):
    d, h = read_deck(slug)
    PREVIEW.mkdir(exist_ok=True)
    made = []

    def save(img, tag):
        f = PREVIEW / f"{slug}.{tag}.png"
        img.quantize(128, dither=Image.Dither.NONE).save(f, optimize=True); made.append(f)

    P, H = h.shape
    if not only or only == "paper":
        save(paper(d, h, 12 if max(P, H) <= 64 else 4 if P <= 600 else 1), "paper")
    if not only or only == "cards":
        save(cards(d, h, 0, min(max(P, 2), 6)), "cards")
    if not only or only == "cloth":
        al = along or max(1.0, 96 / P)
        c, s = lay_out(d, h, across, al)
        px = zoom or (3 if c.shape[1] > 500 else 4 if c.shape[1] > 200 else 8)
        a = cloth(d, c, s, px)
        save(to_image(a, min(1600, a.shape[1])), "cloth")
        b = cloth(d, c, s, px, under=True)
        save(to_image(b, min(1600, b.shape[1])), "under")
        # close look: 96 threads of the middle
        m = min(96, c.shape[1]); x = (c.shape[1] - m) // 2; q = min(72, c.shape[0]); y = (c.shape[0] - q) // 2
        save(to_image(cloth(d, c[y:y + q, x:x + m], s[y:y + q], 14)), "close")
    return made


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--only", choices=["paper", "cards", "cloth"])
    ap.add_argument("--zoom", type=int)
    ap.add_argument("--across", type=int)
    ap.add_argument("--along", type=float)
    a = ap.parse_args()
    for f in previews(a.slug, a.only, a.zoom, a.across, a.along):
        print(f)
