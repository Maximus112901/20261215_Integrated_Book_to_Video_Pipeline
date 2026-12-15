# ADR 0024: The detective uses the cold open engine (HyperFrames 0.10.30 with GSAP)

- **Status:** Accepted (2026-12-10), before any code. The owner answered the [plan](../plans/gsap-scenes.md)'s questions on 2026-12-10: the detective only (decisions 1, 2, 4 to 7), each case keeps its colours and gains the new motion, this run comes before Run B of ADR 0023, and `work/hf_char` goes once the scenes pass. Decision 3 (the other story screens) is **not** approved and is not built.
- **Size:** Decision (see `CLAUDE.md`). It changes [ADR 0007](0007-video-engine.md) (which engine draws which segment) and [ADR 0011](0011-character-scenes.md) (no GSAP, HyperFrames 0.10.15). It adds no new dependency: GSAP 3.14.2 and HyperFrames 0.10.30 are already pinned in `work/hf_cold` ([ADR 0023](0023-killer-pov-cold-open.md)).

## Context

On 2026-12-10 the owner viewed `case-005/cold-open/cold-open-masked.mp4` and asked to move the detective and the other video elements to the same engine.

The cold open engine is HyperFrames 0.10.30 with one paused GSAP 3.14.2 timeline, code-drawn SVG art in the page and rig matrices from Python drawn on `hf-seek`. Its tools are camera pushes, light pools, dust particles, a typed text box, rim light and cuts with flashes.

Today a case video uses three render paths:

| Element | Engine now |
|---|---|
| Cold open (ADR 0023, Run A) | HyperFrames 0.10.30 with GSAP, `work/hf_cold` |
| Character scenes: welcome, solution, sign-off (ADR 0011) | HyperFrames 0.10.15, a page of numbers, no GSAP, `work/hf_char` |
| Clue scenes with the detective, suspect cards, board, hints, break games, roadmap, solution, lineup, ranks, book mention, end screen, outro | Pillow (`screen_composer.py`, `clue_scene_composer.py`, `game_composer.py` and others) |
| Puzzle rounds: grid, word bank, timer, highlights, camera | Pillow (ADR 0001, 0004, 0007) |

If nothing is decided, the detective moves in two styles in one video. The Pillow screens keep their own easing code, and two HyperFrames installs stay.

## Decision

As accepted. Decision 3 is recorded but not approved.

1. **One HyperFrames engine.** All HyperFrames segments use `work/hf_cold` (HyperFrames 0.10.30, GSAP 3.14.2, local files only). `work/hf_char` (0.10.15) is removed after the character scenes pass on 0.10.30.
2. **The detective first (Run A).** The character scenes and the clue scenes are drawn by HyperFrames with a GSAP timeline. The detective rig keeps its Python pose maths (`domain/character_pose.py`, `domain/character_scene.py`, `domain/acting.py`). The page draws the matrices on `hf-seek`, as the cold open puppet does. GSAP moves the camera, light, particles, cards and text.
3. **Not approved (owner, 2026-12-10): the other story screens.** Opening, roadmap, board, hint, solution, lineup, ranks, book mention, end screen, outro and the break games that show no grid move one kind at a time. They stay on Pillow. The owner may ask for this later as a new run.
4. **Puzzle rounds stay on Pillow.** This covers the grid, word bank, timer, highlights, camera and every frame that shows printed grid cells, including the `spot_difference` crop. The reasons of ADR 0007 hold: exact reveals, the phone letter-size check, and tested geometry in Python.
5. **Data from Python.** Per segment, Python writes the timeline data, text, boxes and seeds into `case.js` or a variables file. Business rules stay in `domain/` and `application/`. The page only plays data.
6. **Shared page library.** The cold open's tools move into one shared script and stylesheet under `infrastructure/templates/stage/`. Every template uses them, so a change to the dust or the text box changes all scenes.
7. **The same gates for every page.** Text boxes come from Python and must sit inside the safe zone. Fonts load from local files with a `fonts.toml` entry. Rig files pass the ADR 0011 licence check. The network opt-outs of `HyperFramesRunner` apply.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Detective, then story screens, on HyperFrames with GSAP. Puzzles stay on Pillow (recommended, not chosen) | One look for all characters and story screens. One HyperFrames install. Puzzle rules keep their tests | Two engines remain. More of the video depends on Node, Chrome and the GSAP licence reading. Slower renders, size not measured |
| **Chosen:** detective only (character and clue scenes) | Smallest change. Fast to judge | Cards, board and games keep the Pillow motion beside a GSAP detective |
| Everything, puzzle rounds too | One engine | Reopens ADR 0007 in full. Reveal exactness and the phone check would need browser tests. The ADR 0007 trial found HyperFrames text motion steps and one non-repeatable render |
| Keep Pillow, copy the cold open's motion into Pillow | No new reach of GSAP | Rewrites easing, particles and light by hand. Not what the owner asked for |

## Findings from the sources

No new source was read. The facts about the tools come from sources read today for ADR 0023, for the same versions: HyperFrames 0.10.30 [78], the GSAP standard licence [79] and the HyperFrames CLI [80]. The other facts come from this project's own trials (ADR 0007, ADR 0011, the ADR 0023 Run A render).

- GSAP's licence covers commercial use and does not mention rendered video [79]. This change puts GSAP into most of each video, not only the cold open. The reading of ADR 0023 still applies, and the gap is wider in reach, not in kind.
- The docs say a deterministic render needs `--docker` [80]. ADR 0011 saw identical frames without Docker on 0.10.15. The plan checks this again on 0.10.30 with frame hashes.

## What the sources do not establish

- **Render time.** The time to draw a full video with most story screens in HyperFrames was never measured. ADR 0011 measured 25 s for an 8 s scene with 4 workers. Straight-line scaling of that figure to several minutes of story screens is an estimate, not a measurement.
- **Character scenes on 0.10.30.** They were tested on 0.10.15 only.
- **Offline render.** It has never run with the network switched off, on either version.
- **Look and motion.** Only the owner can judge them.
- **Text in HTML.** The browser lays out text, so Python cannot measure line breaks exactly as Pillow does. The plan fits text in boxes from Python and checks the boxes, not the glyphs.

## Consequences

- One motion toolkit for the cold open and every detective scene. Each case keeps its own palette: the cold open's noir look and rim light stay in the cold open.
- Cards, board, games and the other story screens keep their Pillow motion beside the new detective. The owner accepted this.
- `character_page.py` and `ClueSceneComposer` are replaced. Tests of pure maths stay.
- Renders take longer. The render scheduler counts each HyperFrames segment as its worker count (ADR 0011).
- Each new screen kind needs a still path (`still --screen <kind>`) through HyperFrames.
- Revisit if a HyperFrames segment fails the frame-hash, motion, safe-zone or render-time checks of the plan, or if Webflow states that rendered video is not a permitted use of GSAP.

## References

[78], [79], [80] in `docs/REFERENCES.md`.
