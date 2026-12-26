# The loom for the browser

Written by `film/export_glb.py`. three.js metres: x right, y up, z towards the weaver. **Node names, pivots and material names are stable.**

| File | What |
|---|---|
| `loom.glb` | 7 MB, 257k triangles. WebP textures, EXT_meshopt_compression (set `MeshoptDecoder` on the loader). Plain PBR, **no light baked into the colours** |
| `lightmaps.json`, `lm_room.webp`, `lm_loom.webp`, `lm_props.webp` | baked soft light of the static nodes, on TEXCOORD_1 |
| `room.hdr` | 1024 x 512 equirect of the empty room, taken at (0, 1.8, .3); the middle of the picture looks along -z |

## Light: what is baked, what must be lit live

- Lightmap: `reflected radiance = base colour * texel * gain` (texel decoded from sRGB, gain 4, brighter values clip in the window reveal). With `MeshStandardMaterial.lightMap` set `lightMapIntensity = gain * Math.PI`. It holds sky light from the window, the soft fills and all bounced light, including bounced sunlight.
- `room.hdr` is in the same unit (radiance). It shows the bright window and the sunlit patches on the walls. Use it for moving parts (diffuse and reflections) and for the reflections of static parts.
- **Live, never baked:** the sun, direction of travel (.90, -.20, -.38) normalised, colour about 4800 K, irradiance 36 in the same unit (three.js `DirectionalLight.intensity` = 36); and the lamp at (.83, 1.66, .60), about 2150 K, weak (Blender point light of 11 W).
- In the film a cool rim (9500 K, from (-1.75, 3.55, -1.75) towards the machine) reaches only iron, hooks and wires. It is not in the bake.
- Window: left wall x -2.6, y .9..3.7, z -.2..1.3. No glass sheet in it.
- `COLOR_0` multiplies the base colour (three.js does this by itself): 1 on worn edges and polished places, about .74 elsewhere.

Materials: `walnut wood_light floor plaster iron steel knife stone` have repeating colour, roughness/metal and normal images; `brass clay dark wire card linen rope lead glass clear paper weft warp` are plain values.

## Moving parts

Angles come from `cycle.frame(p)`; `n` = number of the pick.

| Node | Parent | Pivot (x, y, z) | Motion |
|---|---|---|---|
| `Griffe` + child `GriffeFront` | | (0, 2.994, -.350) | `position.y = 2.994 + griffe/1000` |
| `AntiTwistGrid` | | (0, 2.660, -.350) | `position.y = 2.660 + (highest hook lift)/1000`; stays down on an all-blank card |
| `CardBatten` + child `CardBattenFront` | | (-.1715, 3.339, -.350) | `rotation.z = -battenDeg` (0..11) |
| `Cylinder` + child `CylinderFront` (lantern) | `CardBatten` | (0, -.420, 0) in the batten | `rotation.z = -(90*n + cylAngle)` |
| `Hammer` | `CardBatten` | (0, -.385, .240) | `position.y = -.385 + hammer/1000` |
| `Catch` | | (-.1035, 3.007, -.350) | `rotation.z = -asin(lift/114)`; `lift` in mm: `catch_lift(p)` in film/loomlib/linkage.py |
| `TopShaft` | | (0, 3.395, -.290) | `rotation.x = +topShaftDeg` (0..92) |
| `Sley` | | (0, 1.950, -.040) | `rotation.x = atan2(reed/1000 - .040, .950)` |
| `Shuttle` | `Sley` | sole of the shuttle on the race | set only `position.x = dir*(2*shuttle - 1)*.525`, `dir = +1` when n is even. **Keep the y, z and rotation.x of the file**: the race slopes 18.6 degrees towards the reed so that it lies along the lower threads |
| `Treadle` | | (.120, .090, -1.600) | `rotation.x = -asin((.200 - .240*treadle)/1.9)` |
| `ClothBeam`, `Ratchet` | | (0 / .512, .800, .360) | `rotation.x = +advance/.075` (rad), advance = (n + takeup) x pick spacing |
| `WarpBeam` | | (0, .900, -1.750) | `rotation.x = +advance/.100` |

Static: `RoomWalls RoomFloor RoomCeiling RoomWindow LoomFrame LoomFrameStand LoomFrameStandFront BreastBeam LeaseRods ComberBoard Bench MachineFrame MachineFrameFront CardCradle CardCradleHigh`, `Prop*` (lamp, rope and stones on the warp beam, rack with card sets, table with quills, stool, winding wheel), all with a lightmap; and `RestBoard NeedleBoard NeedleRack SpringBox` without one (too many small faces: light them like moving parts).

Section view: hide `MachineFrameFront GriffeFront CylinderFront CardBattenFront Hammer Catch LoomFrameStandFront`; clip `Cylinder NeedleBoard SpringBox RestBoard AntiTwistGrid` at z = const.

## Where threads go

- Mails at rest: y = 1.000 - .1286 * |z|, so that all lower threads lie in one plane (front row z -.3185: .959, back row z -.3815: .951); lifted: + .090.
- Strap: from the back of the drum (z -.350) down to the eye of the griffe at y = 3.0915 + griffe/1000. Rope: from the weaver's side of the pulley (x .430, r .150) to the eye of the treadle, local (.310, .032, 1.865).
- Knives are 22 mm deep and 1.8 mm thick, as in shared/loom.json.
- `proto_*` are low-poly helpers at the origin (hook, needles 1..8, spring, mail, lingo, card); the app does not need them. Hook: shaft +y, crook towards -x, origin at the foot. Needle: point towards -x, origin on its axis at the front face of the needle board.

## Views that look good (position -> target, vertical field of view)

- Whole loom: (2.35, 1.55, 3.2) -> (-.18, 1.95, -.45), 46
- Cards and machine from the window side: (-2.35, 2.2, 1.7) -> (-.35, 2.35, -.4), 43
- Machine, close: (-1.15, 3.2, 1.05) -> (-.10, 2.90, -.28), 25
- Section: (-.04, 2.955, .83) -> (-.02, 2.87, -.172), 19
- Weaver's view: (.05, 1.75, 1.35) -> (0, 1.05, -.10), 35
- Cloth at the fell: (.24, 1.33, .62) -> (0, .99, .12), 23
