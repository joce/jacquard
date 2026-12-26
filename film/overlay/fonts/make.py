"""Static fonts for the overlay, cut from the variable webfonts that npm installed for the app (both SIL OFL 1.1)."""
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
here = Path(__file__).parent; src = here.parents[2] / "app/node_modules/@fontsource-variable"
for out, f, ax in (("Sans-Regular", "atkinson-hyperlegible-next/files/atkinson-hyperlegible-next-latin-wght-normal.woff2", {"wght": 420}),
                   ("Sans-Medium", "atkinson-hyperlegible-next/files/atkinson-hyperlegible-next-latin-wght-normal.woff2", {"wght": 560}),
                   ("Title", "bodoni-moda/files/bodoni-moda-latin-standard-normal.woff2", {"wght": 440, "opsz": 40}),
                   ("Title-Italic", "bodoni-moda/files/bodoni-moda-latin-standard-italic.woff2", {"wght": 440, "opsz": 20})):
    t = TTFont(src / f); axes = {a.axisTag: a for a in t["fvar"].axes}
    t = instantiateVariableFont(t, {k: min(max(v, axes[k].minValue), axes[k].maxValue) for k, v in ax.items() if k in axes}); t.flavor = None; t.save(here / f"{out}.ttf"); print(out, list(axes))
