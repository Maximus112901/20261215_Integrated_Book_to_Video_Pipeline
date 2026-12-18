# ADR 0028: HyperFrames draws every scene and story screen

- **Status:** Accepted by the owner (2026-12-19), before any code, with the [plan](../plans/hyperframes-scenes.md).
- **Size:** Decision (see `CLAUDE.md`). It changes [ADR 0007](0007-video-engine.md), [ADR 0011](0011-character-scenes.md) and decision 3 of [ADR 0024](0024-gsap-engine-for-detective-and-story-screens.md). It adds no dependency.

## Context

The first Wintermere pilot drew its moment scene with Pillow. The owner saw it as flat: poses snap, the detective slides and little happens. ADR 0024 moved only the character scenes and the clue scenes to HyperFrames. On 2026-12-19 the owner asked for HyperFrames as the main engine for all scenes.

## Decision

1. **HyperFrames with GSAP draws every moment scene and every story screen.** It uses the pinned install in `work/hf_cold` (HyperFrames 0.10.30, GSAP 3.14.2), with local files only.
2. **Puzzle rounds stay on Pillow.** A puzzle round is any frame that shows printed grid cells: the grid, word bank, timer, highlights, the coordinate break and the spot-the-difference break.
3. **Python keeps the facts and the layout.** For a story screen, Python lists the layers: a picture, its box, its start time and its entrance. One shared page plays the list. The page holds no rule and no text of its own.
4. **A moment has its own page.** Python computes the pose of the rig for every frame and eases between keyframes. GSAP moves the camera, the light, the particles and the props.
5. **The Pillow composers stay.** A screen's composer draws the layers of its page, so each fact has one drawing path. The Pillow moment renderer also stays, for the loop check, stills and tests without the HyperFrames install.
6. **Ace Attorney touches, used lightly:** slanted panels, burst lines and a close-up cut-in, only at the discovery, the vote and the reveal. The art is our own.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: all scenes and story screens on HyperFrames, puzzles on Pillow | One motion toolkit. Exact grid reveals stay in tested Python | Longer renders. More of the video depends on Node, Chrome and the GSAP licence |
| Everything on HyperFrames, grids too | One engine | Reveal exactness and the phone letter check would need browser tests. The owner's task keeps puzzle rounds on Pillow |
| Better easing in Pillow | No new reach of GSAP | Rewrites easing, particles and light by hand. The owner asked for HyperFrames |

## What the sources do not establish

No new source was read for this record. The tool facts come from the sources of ADR 0023, [78] to [80] in `docs/REFERENCES.md`, for the same versions.

- GSAP's licence covers commercial use and does not mention rendered video [79]. This change widens that gap to most of each video.
- A deterministic render needs `--docker` according to the documents [80]. ADR 0011 saw identical frames without it on an older version.
- The render time of a full video with all story screens on HyperFrames was never measured.
- Python cannot measure the line breaks of browser text. A story screen therefore keeps its text as pictures that Python draws.

## Consequences

- Text on story screens looks as before. The motion changes, not the typography.
- A change to the shared page changes every screen.
- Renders take longer. The scheduler counts each HyperFrames segment as its worker count.
- The rig still cannot walk with real steps, turn, kneel, hold or pick up a prop, or lip-sync. New rig work needs the owner's likeness approval, so this change does none.
