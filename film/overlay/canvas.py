"""Crisp 2D over the picture, drawn with Skia. All sizes are written for a picture 1080 high and scale with it."""
from __future__ import annotations
import json, math
from pathlib import Path
import numpy as np
import skia
from shots.timing import smooth, heavy, window, clamp, mix

HERE = Path(__file__).parent
INK, GOLD, RED, BLUE, DIM = 0xFFF4EEDF, 0xFFF2BC4B, 0xFFE8604C, 0xFF7FA8E8, 0xFFB9B2A2
_F = {}
_K = [1.0]                                           # scale of the picture being drawn (1 = 1080 high)


def font(name, size):
    if name in ("Title", "Title-Italic") and size < 118 * _K[0]: name += "-Small"      # hairlines vanish at small sizes: a heavier text cut
    if name not in _F:
        _F[name] = skia.Typeface.MakeFromFile(str(HERE / "fonts" / f"{name}.ttf"))
    f = skia.Font(_F[name], size); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); f.setHinting(skia.FontHinting.kNone)
    return f


def rgba(c, a=1.0):
    return skia.Color((c >> 16) & 255, (c >> 8) & 255, c & 255, int(255 * clamp(a)))


class Canvas:
    def __init__(self, pic, data, t, W, H):
        self.W, self.H, self.t, self.k = W, H, t, H / 1080; _K[0] = self.k
        self.d = data; self.S = data.get("state", {}) if data else {}
        self.A = data["views"].get("main", {}) if data else {}
        self.surf = skia.Surface(W, H); self.c = self.surf.getCanvas(); self.c.clear(skia.ColorBLACK)
        self.pic = pic

    # -- picture
    true = False                                         # a picture from Cycles has its finish already (overlay/grade.py)

    def picture(self, bloom=.42, vignette=.26):
        if self.true: bloom, vignette = 0, vignette * .25
        im = self.pic; q = skia.SamplingOptions(skia.CubicResampler.Mitchell()); R = skia.Rect.MakeWH(self.W, self.H)
        self.c.drawImageRect(im, R, q)
        if bloom:                                        # light spills from what is really bright: nothing else glows
            a = 2.6; o = -1.75
            m = skia.ColorFilters.Matrix([a, 0, 0, 0, o, 0, a, 0, 0, o, 0, 0, a, 0, o, 0, 0, 0, 1, 0])
            for r, g in ((7, .5), (26, .5)):
                p = skia.Paint(ImageFilter=skia.ImageFilters.Blur(r * self.k, r * self.k, skia.TileMode.kClamp, skia.ImageFilters.ColorFilter(m)), BlendMode=skia.BlendMode.kPlus, Alphaf=bloom * g)
                self.c.drawImageRect(im, R, q, p)
        if vignette:
            p = skia.Paint(Shader=skia.GradientShader.MakeRadial((self.W / 2, self.H / 2), self.W * .62, [rgba(0, 0), rgba(0, 0), rgba(0, vignette)], [0, .55, 1]))
            self.c.drawRect(R, p)

    def veil(self, a, col=0):
        if a > .002: self.c.drawColor(rgba(col, a))

    def shade(self, x0, x1, a=.55, side="right"):
        """a soft dark band behind text: from x0 (clear) to x1 (dark)."""
        p = skia.Paint(Shader=skia.GradientShader.MakeLinear([(x0 * self.W, 0), (x1 * self.W, 0)], [rgba(0x05080E, 0), rgba(0x05080E, a)])); self.c.drawRect(skia.Rect.MakeWH(self.W, self.H), p)

    def fade_up(self, x0, x1, y0, y1, a=.8):
        """darkens one part of the frame towards its lower edge, to carry words."""
        p = skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, y0 * self.H), (0, y1 * self.H)], [rgba(0x05080E, 0), rgba(0x05080E, a)]))
        self.c.drawRect(skia.Rect.MakeLTRB(x0 * self.W, y0 * self.H, x1 * self.W, y1 * self.H), p)

    def shade_v(self, y0, y1, a=.55):
        p = skia.Paint(Shader=skia.GradientShader.MakeLinear([(0, y0 * self.H), (0, y1 * self.H)], [rgba(0x05080E, 0), rgba(0x05080E, a)])); self.c.drawRect(skia.Rect.MakeWH(self.W, self.H), p)

    # -- positions: a name of an anchor, or (x, y) as shares of the picture
    def at(self, p):
        if isinstance(p, str):
            q = self.A.get(p)
            return None if q is None else (q[0] * self.W, q[1] * self.H)
        return p[0] * self.W, p[1] * self.H

    def width(self, s, size, f="Text-Strong", track=0):
        return font(f, size * self.k).measureText(s) + track * self.k * len(s)

    def text(self, x, y, s, size=38, col=INK, a=1.0, f="Text-Strong", align="left", track=0, shadow=True):
        """x, y in pixels of this picture; y = baseline."""
        if a <= .003: return
        fo = font(f, size * self.k); w = self.width(s, size, f, track)
        x -= w * {"left": 0, "center": .5, "right": 1}[align]
        def draw(p, dx=0, dy=0):
            if track:
                q = x + dx
                for ch in s:
                    self.c.drawString(ch, q, y + dy, fo, p); q += fo.measureText(ch) + track * self.k
            else: self.c.drawString(s, x + dx, y + dy, fo, p)
        if shadow:
            for r, al in ((9, .75), (3, .55)):
                draw(skia.Paint(Color=rgba(0x04070C, a * al), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, r * self.k)))
        draw(skia.Paint(Color=rgba(col, a), AntiAlias=True))
        return w

    def line(self, p, q, w=2.2, col=INK, a=1.0, grow=1.0, shadow=True):
        if a <= .003: return
        q = (p[0] + (q[0] - p[0]) * grow, p[1] + (q[1] - p[1]) * grow)
        if shadow: self.c.drawLine(p, q, skia.Paint(Color=rgba(0x04070C, a * .6), StrokeWidth=(w + 4) * self.k, AntiAlias=True, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 3 * self.k)))
        self.c.drawLine(p, q, skia.Paint(Color=rgba(col, a), StrokeWidth=w * self.k, AntiAlias=True, StrokeCap=skia.Paint.kRound_Cap))

    def glow(self, p, q, col=GOLD, a=1.0, w=3.0):
        """a line of light."""
        for r, al in ((12, .35), (4, .55)):
            self.c.drawLine(p, q, skia.Paint(Color=rgba(col, a * al), StrokeWidth=(w + r * .8) * self.k, AntiAlias=True, BlendMode=skia.BlendMode.kPlus, MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, r * self.k)))
        self.c.drawLine(p, q, skia.Paint(Color=rgba(0xFFFFE2A0, a * .85), StrokeWidth=w * self.k, AntiAlias=True))

    def dot(self, p, r=5, col=INK, a=1.0, ring=False, w=2.4):
        if a <= .003: return
        pt = skia.Paint(Color=rgba(col, a), AntiAlias=True)
        if ring: pt.setStyle(skia.Paint.kStroke_Style); pt.setStrokeWidth(w * self.k)
        self.c.drawCircle(p[0], p[1], r * self.k, pt)

    def plate(self, x, y, w, h, a=.5):
        """a soft dark patch behind words."""
        if a <= .003: return
        g = 22 * self.k; self.c.drawRoundRect(skia.Rect.MakeXYWH(x - g * .5, y - g * .35, w + g, h + g * .7), g, g, skia.Paint(Color=rgba(0x04070C, a), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, g * .62)))

    def label(self, p, s, on, off, dx=120, dy=-90, col=INK, size=40, sub=None):
        """name of a part: a dot on it, a thin line, the word. on/off in seconds; dx, dy: where the word stands from the point."""
        a = window(on - .15, off, self.t, .35)
        P = self.at(p)
        if a <= .003 or P is None: return
        a *= self.inside(P)                              # a part that has left the picture has no name in it
        size *= 1.5; dx *= 1.12; dy *= 1.12
        g = heavy(on - .15, on + .35, self.t); dx, dy = dx * self.k, dy * self.k
        w = max(self.width(s, size), self.width(sub, size * .62, "Text") if sub else 0); h = size * self.k; m = 26 * self.k
        qx = clamp(P[0] + dx, m if dx > 0 else m + w, self.W - m - w if dx > 0 else self.W - m); qy = clamp(P[1] + dy, m + h, self.H - m)
        side = 1 if dx > 0 else -1; e = (qx - side * 12 * self.k, qy)
        self.plate(qx if side > 0 else qx - w, qy - h * .55, w, h * (1.95 if sub else 1.1), .50 * a * smooth(on, on + .35, self.t))
        self.dot(P, 7, col, a); self.line(P, e, 3.0, col, a * .85, g)
        b = a * smooth(on + .05, on + .35, self.t)
        self.text(qx, qy + h * .34, s, size, INK if col == INK else col, b, align="left" if side > 0 else "right")
        if sub: self.text(qx, qy + h * 1.18, sub, size * .62, DIM, b, "Text", "left" if side > 0 else "right")

    def inside(self, P, m=.012):
        """1 for a point well inside the frame, 0 at its edge."""
        d = min(P[0] / self.W, 1 - P[0] / self.W, P[1] / self.H, 1 - P[1] / self.H); return smooth(0, m, d)

    def ring(self, p, r, on, off, col=GOLD, w=4):
        a = window(on, off, self.t, .3); P = self.at(p)
        if P is None or a <= .003: return
        g = 1 + .5 * (1 - heavy(on, on + .5, self.t)); self.dot(P, r * g + 1, 0x04070C, a * .5, True, w + 4); self.dot(P, r * g, col, a, True, w)

    def poly(self, pts, col=GOLD, a=1.0, fill=0.0, w=3.5):
        P = [self.at(p) for p in pts]
        if any(p is None for p in P) or a <= .003: return
        b = skia.PathBuilder() if hasattr(skia, "PathBuilder") else None
        path = skia.Path(); path.moveTo(*P[0]); [path.lineTo(*p) for p in P[1:]]; path.close()
        if fill: self.c.drawPath(path, skia.Paint(Color=rgba(col, a * fill), AntiAlias=True))
        self.c.drawPath(path, skia.Paint(Color=rgba(col, a), AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w * self.k))

    def rect(self, x, y, w, h, col, a=1.0, r=0, stroke=None):
        if a <= .003: return
        p = skia.Paint(Color=rgba(col, a), AntiAlias=True)
        if stroke: p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke * self.k)
        self.c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r * self.k, r * self.k, p)

    def note(self, s, on, off, y=.90, size=44, col=INK, x=.5, align="center", f="Text-Strong"):
        a = window(on - .1, off, self.t, .35); size *= 1.42; tw = self.width(s, size, f)
        self.plate(x * self.W - tw * {"left": 0, "center": .5, "right": 1}[align], y * self.H - size * self.k * .86, tw, size * self.k * 1.16, .5 * a)
        self.text(x * self.W, y * self.H + (1 - heavy(on - .1, on + .4, self.t)) * 10 * self.k, s, size, col, a, f, align)

    def inset(self, im, x, y, w, h, a, title=None):
        """a second picture in a thin frame. x, y, w, h as shares of the picture."""
        if a <= .003 or im is None: return
        g = heavy(0, 1, a); X, Y_, W, H = x * self.W + (1 - g) * 30 * self.k, y * self.H, w * self.W, h * self.H; R = skia.Rect.MakeXYWH(X, Y_, W, H); r = 6 * self.k
        self.c.drawRoundRect(R.makeOutset(10 * self.k, 10 * self.k), r, r, skia.Paint(Color=rgba(0, .55 * a), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 14 * self.k)))
        self.c.save(); self.c.clipRRect(skia.RRect.MakeRectXY(R, r, r), True)
        s = max(W / im.width(), H / im.height()); w_, h_ = im.width() * s, im.height() * s
        self.c.drawImageRect(im, skia.Rect.MakeXYWH(X + (W - w_) / 2, Y_ + (H - h_) / 2, w_, h_), skia.SamplingOptions(skia.CubicResampler.Mitchell()), skia.Paint(Alphaf=a)); self.c.restore()
        self.c.drawRoundRect(R, r, r, skia.Paint(Color=rgba(INK, .55 * a), Style=skia.Paint.kStroke_Style, StrokeWidth=1.8 * self.k, AntiAlias=True))
        if title: self.text(X + 16 * self.k, Y_ + H - 16 * self.k, title, 40, INK, a)

    def pane(self, im, x, y, w, h, bloom=.42):
        if self.true: bloom = 0
        """a picture that fills one part of the frame."""
        if im is None: return
        R = skia.Rect.MakeXYWH(x * self.W, y * self.H, w * self.W, h * self.H); q = skia.SamplingOptions(skia.CubicResampler.Mitchell()); self.c.save(); self.c.clipRect(R); s = max(R.width() / im.width(), R.height() / im.height())
        D_ = skia.Rect.MakeXYWH(R.centerX() - im.width() * s / 2, R.centerY() - im.height() * s / 2, im.width() * s, im.height() * s); self.c.drawImageRect(im, D_, q)
        a, o = 2.6, -1.75; m = skia.ColorFilters.Matrix([a, 0, 0, 0, o, 0, a, 0, 0, o, 0, 0, a, 0, o, 0, 0, 0, 1, 0])
        for r in (7, 26):
            self.c.drawImageRect(im, D_, q, skia.Paint(ImageFilter=skia.ImageFilters.Blur(r * self.k, r * self.k, skia.TileMode.kClamp, skia.ImageFilters.ColorFilter(m)), BlendMode=skia.BlendMode.kPlus, Alphaf=bloom * .5))
        self.c.restore()

    def phase_ring(self, p, a, x, y, r=54, marks=(0, .38, .60, .75)):
        """where we are in the pick: a slim ring with the four things that happen."""
        if a <= .003: return
        cx, cy, R = x * self.W, y * self.H, r * self.k; box = skia.Rect.MakeXYWH(cx - R, cy - R, 2 * R, 2 * R)
        st = lambda col, al, w: skia.Paint(Color=rgba(col, al), Style=skia.Paint.kStroke_Style, StrokeWidth=w * self.k, AntiAlias=True, StrokeCap=skia.Paint.kRound_Cap)
        self.c.drawArc(box, 0, 360, False, st(INK, .28 * a, 3)); self.c.drawArc(box, -90, 360 * (p % 1 if p % 1 or p == 0 else 1), False, st(INK, a, 5))
        q = math.radians(-90 + 360 * (p % 1)); self.dot((cx + R * math.cos(q), cy + R * math.sin(q)), 8, INK, a)
        for ph in marks:                                 # foot down, shuttle, foot up, reed
            q = math.radians(-90 + 360 * ph); self.line((cx + R * .84 * math.cos(q), cy + R * .84 * math.sin(q)), (cx + R * 1.16 * math.cos(q), cy + R * 1.16 * math.sin(q)), 2.5, INK, .7 * a, shadow=False)

    def image(self):
        return self.surf.makeImageSnapshot()

    def array(self):
        a = np.empty((self.H, self.W, 4), np.uint8)
        self.surf.makeImageSnapshot().readPixels(skia.ImageInfo.Make(self.W, self.H, skia.kRGBA_8888_ColorType, skia.kOpaque_AlphaType), a, self.W * 4, 0, 0)
        return a[..., :3]
