"""Static fonts for the overlay, cut from the variable webfonts that npm installed for the app (both SIL OFL 1.1)."""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
here = Path(__file__).parent; src = here.parents[2] / "app/node_modules/@fontsource-variable"
# Everything on screen is set in one family of about 1800: Bodoni, the generation of Didot in Paris. Small sizes use the
# cut that was drawn for small text (opsz 6 to 11): sturdier hairlines, wider letters, more open spacing.
for out, f, ax in (("Text", "bodoni-moda/files/bodoni-moda-latin-standard-normal.woff2", {"wght": 520, "opsz": 6}),
                   ("Text-Strong", "bodoni-moda/files/bodoni-moda-latin-standard-normal.woff2", {"wght": 640, "opsz": 8}),
                   ("Text-Italic", "bodoni-moda/files/bodoni-moda-latin-standard-italic.woff2", {"wght": 540, "opsz": 6}),
                   ("Title", "bodoni-moda/files/bodoni-moda-latin-standard-normal.woff2", {"wght": 440, "opsz": 40}),
                   ("Title-Italic", "bodoni-moda/files/bodoni-moda-latin-standard-italic.woff2", {"wght": 440, "opsz": 20}),
                   ("Title-Small", "bodoni-moda/files/bodoni-moda-latin-standard-normal.woff2", {"wght": 640, "opsz": 6}),
                   ("Title-Italic-Small", "bodoni-moda/files/bodoni-moda-latin-standard-italic.woff2", {"wght": 560, "opsz": 6})):
    t = TTFont(src / f); axes = {a.axisTag: a for a in t["fvar"].axes}
    t = instantiateVariableFont(t, {k: min(max(v, axes[k].minValue), axes[k].maxValue) for k, v in ax.items() if k in axes}); t.flavor = None
    for n in t["name"].names:                            # a family name of its own, so that a player finds the subtitle font packed with the film
        if n.nameID in (1, 4, 16): n.string = "Loom " + out
        elif n.nameID == 6: n.string = "Loom" + out
    t.save(here / f"{out}.ttf"); print(out, list(axes))
