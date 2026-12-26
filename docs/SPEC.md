# Build spec

Two products from one loom: a film (`film/`) and a playable loom (`app/`). Read `docs/MECHANISM.md` first: sections 2, 3, 4, 9 and 10 are binding. If this file and MECHANISM.md disagree on mechanics, MECHANISM.md wins and you tell the lead.

## Principles
1. **True.** Nothing may move in a way the real machine could not. All motion comes from `film/loomlib/cycle.py` (or its TypeScript port, proven against `shared/cycle-vectors.json`). All sizes come from `shared/loom.json`.
2. **Woven, not painted.** Every cloth shown is computed from a deck of cards by the rule *hole = warp on the upper side*. No fake textures of patterns.
3. **Beautiful.** This should look like a lit film set, not a CAD viewer. Judge your own output by looking at rendered images, not by the code running.
4. **One language of colour.** Warp gold = lifted, hole, yes. Raymond blue = weft. Madder red = a blank pushing back, no. Do not use madder or gold glow for anything else.

## World
Metres in Blender and three.js. Origin: floor, under the fell, centre of the cloth. Blender: +X weaver's right, +Y back of the loom, +Z up. glTF/three.js: (x, z, -y), so the weaver stands at +Z and looks towards -Z.
Cards and cylinder are at the weaver's LEFT (-X). The hook and needle section is seen from the front; the shed is seen from the side.

## Hooks, threads, cards
- Column c = 1..50 (1 nearest the weaver), row r = 1 (top, hook nearest the cylinder) .. 8. Hook n = (c-1)*8 + r. Straight tie: hook n lifts ends n, n+H, n+2H... counted from the weaver's left (H = hooks in use). Point tie: 1..H..1, turning threads not doubled.
- The machine always has 8 x 50 places. A design may use only the first C columns; unused places are blank and their hooks carry no thread.
- One card = one pick. Fewer than 8 cards: the set is repeated until the physical chain has at least 8.

### Deck file (`*.deck.json`)
```json
{ "format": "jacquard-deck", "version": 1, "name": "Flowers and leaves", "about": "one sentence",
  "columns": 50, "tie": "straight", "repeats": 3,
  "warp": "#E3A93B", "shuttles": [{ "name": "Raymond blue", "color": "#1D3E73" }],
  "cards": [{ "holes": "80ff...", "shuttle": 0 }] }
```
`holes` = 2 hex digits per column, column 1 first; the high bit is row 1 (top), the low bit row 8. 1 = hole. `shuttle` may be omitted (0).

## Loom model contract
`film/loomlib/` builds the loom in Blender with Python only (no hand-made .blend). `film/export_glb.py` writes `app/public/models/loom.glb`. Object names are API; origin of each moving part = its real pivot; rest pose = phase 0 with every hook down:
- Static: `Room*`, `LoomFrame*`, `MachineFrame*`, `RestBoard`, `NeedleBoard`, `SpringBox`, `ComberBoard`, `LeaseRods`, `CardCradle`, `Bench`
- Moving: `Griffe` (up), `AntiTwistGrid` (up), `CardBatten` (swings about its top pivot, contains the swan-neck) with child `Cylinder` (turns about its axis), `Catch`, `Hammer`, `TopShaft` (turns), `Treadle` (turns about its back hinge), `Sley` (turns about its top pivot; contains reed and race), `Shuttle`, `WarpBeam`, `ClothBeam`, `Ratchet`
- Prototypes, one each, for instancing: `proto_hook`, `proto_needle_1`..`proto_needle_8`, `proto_spring`, `proto_mail`, `proto_lingo`, `proto_card` (plain card; app cuts holes in the shader)

## Threads and cloth
Warp path: warp beam, lease rods, mail (rest 45 mm under the cloth line, lifted 45 mm above), reed, fell, cloth, cloth beam. Weights below the mails. Cords from hook to comber board to mail.

## Working rules for the team
- Stay in the files you were given. Never commit, push, or touch git. Never install system software; npm/uv packages inside the project are fine. No paid services of any kind. No assets whose licence you have not read; prefer making them.
- Python: `uv run python` inside `film/`. Blender: `"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P script.py -- args`. Do not use the Blender MCP tools (that is the user's own Blender).
- One GPU, 8 GB, shared by everyone. Run every Blender render through `uv run python gpu.py -- <command>` (in `film/`), which queues. Keep each queued job short (about 2 minutes at most unless told otherwise) so others are not starved. Test at low resolution.
- Stop only processes you started. Temporary files go in `film/build/<yourname>/` or `app/build/<yourname>/`.
- Look at your images with the Read tool, criticise them honestly, and iterate. Report what is not good yet.
