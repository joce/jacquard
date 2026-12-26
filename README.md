# jacquard

How did the Jacquard loom work? Two answers, built from one carefully researched model of the machine:

- **A playable loom** (`app/`): punch any number of cards, run the loom, and watch the cloth grow thread by thread, in 3D in the browser.
- **A film** (`film/`): *The Loom That Reads*, an animated explanation of the mechanism, made entirely with Blender and Python. Work in progress.

A hole in a card lifts a warp thread; no hole leaves it down. Every cloth shown, in both, is computed from its cards by that rule.

## Play the loom

Needs Node.js.

```
cd app
npm install
npm run dev
```

Then open http://localhost:5180. So far it has been tested in Chrome on a desktop only.

`npm test` runs the unit tests, `npm run e2e` drives the app in an installed Chrome.

## What is where

| Folder | Content |
|---|---|
| `docs/MECHANISM.md` | How the machine works: parts, geometry, timing and common mistakes, with sources. Marks what is documented and what is inferred |
| `docs/SPEC.md` | Conventions shared by the film and the app |
| `shared/` | Dimensions, the motion test vectors and the pattern decks |
| `app/` | The playable loom: TypeScript, three.js, Vite |
| `film/loomlib/` | The loom and its workshop, modelled in Blender 5.3 by script |
| `film/patterns/` | The silk designs, drawn in code and turned into punched cards |
| `film/audio/` | Narration, score and loom sounds, all synthesised |

The film's Python side uses [uv](https://docs.astral.sh/uv/). Narration needs the Kokoro speech model files in `film/models/`, which are not in the repository.

## Credits

Built with [Claude Code](https://claude.com/claude-code). Fonts: Bodoni Moda and Atkinson Hyperlegible Next, both under the SIL Open Font License.

## Licence

MIT, see [LICENSE](LICENSE). The fonts keep their own SIL Open Font License; the copies in `film/overlay/fonts/` have it beside them.
