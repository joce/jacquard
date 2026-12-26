# loomlib: the loom in Blender

```python
sys.path.insert(0, ".../film")
from loomlib import build, pose, light, bake, mats, deck
mats.MODE = "tiled"                     # before building: repeating images instead of noise (EEVEE, wide shots)
build.reset()
L = build.build_loom(deck=deck.load("shared/decks/flowers-and-leaves.deck.json"))
light.workshop_light(exposure=.35); bake.use_light(L)      # baked bounce, EEVEE only
light.settings("EEVEE", samples=24); light.camera((2.35, -3.2, 1.55), (-.18, .45, 1.95), lens=24)
pose.pose(L, phase=.45, pick=105)
```

- `build_loom(parts, columns, rows, deck, detail, cutaway, cloth_width, room_front, yarn)`: see its docstring. Fewer than 50 columns, or `cutaway=True`, saws boards, prism and cards open along the first column. A deck with few hooks gives few, thick threads. `yarn=(ends, picks[, x])` puts real interlaced yarn at the fell.
- `pose(L, phase, pick, deck, show, show_columns, glow_hooks, glow_ends)`: a pure function of its arguments, 0.05 to 0.3 s for the full loom. `show="state"`: lifted = gold, pushed = madder.
- `L.ob[name]` Blender objects, `L.cloud[name]` thin parts (`Cloud.set`, `Tubes.update/values/tint`), `L.show(name, on=False)`, `L.lift`, `L.end_x`, `L.end_y`, `L.hook_*`.
- `pose.dim_except(L, ends=[i], amount=.92)`: everything but the parts of warp end i sinks into the dark (attribute `dim`, 0..1, on every Cloud and Tubes).
- `cloth.panel(deck, picks)`: a free piece of cloth with both faces. `cloth.fold_over(panel, t, radius, angle)` turns it over, `cloth.hero(obj)` gives it more gloss (nodes `silk shine`, `silk roughness`). `mats.set_colour("warp" | "weft", "#hex")`, `mats.set_glow(factor)`.
- `light`: `workshop_light(sun, sky, lamp_power, fill, volume, exposure, rim)`, `section_light(target, width, key, exposure)`, `haze` (costs about 0.6 s per frame), `camera`, `settings`, `look`.
- `bake.use_light(L)` needs the room built with `room_front=True` (the bake belongs to that mesh).
- `chain.chain(N, pick, phase)`: statics of the card chain, 8 to 480+ cards. `linkage`: swan-neck groove, catch.
- `uv run python -m loomlib.check`: collisions at 18 phases and MECHANISM.md section 9.

Rebuild the images after changing materials, lights or static parts: `tiles.bake()`, `bake.bake_light(L, groups=[...])`, then `film/export_glb.py` for the browser.

Motion blur: Blender calls `frame_change_pre` at the sub-frames in both engines, so call `pose` from such a handler with `scene.frame_current_final` (tested on the flying shuttle).

## Seconds per frame, 1920 x 1080, RTX 4070 Laptop, with pose and saving

| | EEVEE | Cycles + OptiX denoiser |
|---|---|---|
| Wide workshop, whole loom, 480 cards | 1.55 (16 samples), 1.8 to 2.2 (24) | 5.9 to 7.5 (24) |
| Section, 8 columns | 0.75 to 0.85 (48) | 1.5 to 1.65 (48) |
| Macro at the fell, 1200 ends + yarn 260 x 90 | 1.8 to 2.0 (32) | 8.8 to 10.3 (32) |

The machine slows by 10 to 20% when it is hot or when a browser draws at the same time. Haze costs about 0.6 s, the cool rim 0.15 to 0.2 s, `mats.clear_glass(True)` 0.5 s (EEVEE).
