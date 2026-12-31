"""The photographic finish of the final film: light spills a little round bright edges, a lens with soft corners, fine grain.
Gentle on purpose: the light and the colours come from the render.   uv run python -m overlay.grade in.png out.png ..."""
import sys
import numpy as np
from scipy.ndimage import gaussian_filter, zoom

W = np.array([.2126, .7152, .0722], np.float32)


def _blur(x, s):
    """wide blur, worked out small."""
    k = max(1, int(s // 3)); y = x[: x.shape[0] // k * k, : x.shape[1] // k * k].reshape(x.shape[0] // k, k, x.shape[1] // k, k).mean((1, 3)) if k > 1 else x
    y = gaussian_filter(y, s / k); return zoom(y, (x.shape[0] / y.shape[0], x.shape[1] / y.shape[1]), order=1, mode="nearest", grid_mode=True)


def finish(a, seed=1, grain=.0085, glow=.10):
    x = (a.astype(np.float32) / 255) ** 2.2; h, w = x.shape[:2]
    hi = np.clip(x - .60, 0, None); x = x + glow * np.stack([_blur(hi[..., c], w * s) for c, s in ((0, .009), (1, .007), (2, .006))], 2)
    L = (x @ W)[..., None]; warm = np.clip((x[..., 0] - x[..., 2]) / (x[..., 0] + 1e-4), 0, 1)[..., None]; x = L + (x - L) * (1 - .08 * warm)
    y = np.clip(x, 0, 1) ** (1 / 2.2); y = .010 + .985 * y
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32); u, v = (X - w / 2) / (w / 2), (Y - h / 2) / (w / 2); r2 = (u * u + v * v)[..., None]
    soft = np.stack([gaussian_filter(y[..., c], w / 1920 * 1.1) for c in range(3)], 2); m = np.clip(r2 * .7, 0, .8); y = (y * (1 - m) + soft * m) * (1 - .10 * r2)
    g = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32); g = gaussian_filter(g, .65); q = y.mean(2, keepdims=True); y = y + (g / g.std())[..., None] * grain * (.5 + 2 * q * (1 - q))
    return (np.clip(y, 0, 1) * 255 + .5).astype(np.uint8)


if __name__ == "__main__":
    from PIL import Image
    for i, o in zip(sys.argv[1::2], sys.argv[2::2]): Image.fromarray(finish(np.asarray(Image.open(i).convert("RGB")))).save(o)
