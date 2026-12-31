# jacquard

How did the Jacquard loom work? Two answers, built from one carefully researched model of the machine:

- **A playable loom** (`app/`): punch any number of cards, run the loom, and watch the cloth grow thread by thread, in 3D in the browser.
- **A film** (`film/`): *The Loom That Reads*, an animated explanation of the mechanism, nine minutes long, made entirely with Blender and Python. Watch it on [YouTube](https://youtu.be/TZpFlw3Tqto).

A hole in a card lifts a warp thread; no hole leaves it down. Every cloth shown, in both, is computed from its cards by that rule.

## Play the loom

Play it at https://jocelyn.legau.lt/jacquard/, or run it yourself. That needs Node.js.

```
cd app
npm install
npm run dev
```

Then open http://localhost:5180. So far it has been tested in Chrome only: on a desktop, and in its simulated phone.

`npm run build` writes plain files that work from any folder of a web site.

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
| `film/audio/` | Narration timing, score and loom sounds, all synthesised |

The film's Python side uses [uv](https://docs.astral.sh/uv/). Narration needs the Kokoro speech model files in `film/models/`, which are not in the repository. The finished film is spoken by an ElevenLabs voice instead, fitted to the same timing with `film/audio/narrate.py --takes FOLDER --fit`; those recordings are not in the repository either.

## Credits

Built with [Claude Code](https://claude.com/claude-code). Fonts: Bodoni Moda and Atkinson Hyperlegible Next, both under the SIL Open Font License.

## Licence

MIT, see [LICENSE](LICENSE). The fonts keep their own SIL Open Font License; the copies in `film/overlay/fonts/` have it beside them.
