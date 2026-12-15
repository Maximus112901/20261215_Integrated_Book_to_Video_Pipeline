# ADR 0011: Rigged character scenes

- **Status:** Accepted by the owner (2026-12-06): spike first with a Pillow fallback, install in `work/` only, two scenes (opening and solution) that add no text. The spike passed, so HyperFrames stays (see Spike result). The offline render is still open.
- **Size:** Decision (see `CLAUDE.md`). Plan: [art-d-character-scenes.md](../plans/art-d-character-scenes.md).

## Context

[ADR 0007](0007-video-engine.md) accepted two engines: Pillow for puzzles and HyperFrames for character and story segments. [ADR 0010](0010-book-art-in-videos.md) phase D adds the first character segment. The factory now exports 14 layered SVG parts for `auburn-curls` and `import-book` copies them. No code draws them.

## Decision

1. Add a `character_scene` segment. HyperFrames draws it as a whole clip. ffmpeg joins it with the Pillow clips.
2. Python computes the pose of every part for every frame (pure function, tested). The HTML page only plays this data.
3. Pin exact versions of HyperFrames, GSAP (if used), Chrome and Node. Set every network opt-out. Use local assets only.
4. Extend the licence gate to rig files.
5. Run a spike first. If it fails a gate in the plan, reopen this ADR and consider the Pillow rig fallback.

## Spike result (2026-12-06)

One 8 s scene of `auburn-curls` (14 parts), 1920x1080, 30 fps. HyperFrames 0.10.15 (exact pin), Chrome headless shell 158.0.8127.88, Node 22.22.3, no GSAP. The page holds the pose numbers from `domain/character_scene.py` and plays them on `hf-seek`. Scripts: `scripts/spikes/hyperframes/character_*`.

| Measure | Limit | Result |
|---|---|---|
| Output format | same as Pillow clips | h264 High, yuv420p, bt709 tv, 30 fps. After the Pillow re-encode, `concat -c copy` joined it with a Pillow clip (360 frames) |
| Render time, 4 workers | within 3 times the clip | 20 s in HyperFrames, 24 s with the meter, 24.9 s through `clip` (8 s clip) |
| Peak working set | 8,000 MB or less | 2,812 MB, 38 processes |
| Disk growth | 20 GB or less | 103 MB |
| Frames identical, two renders, 4 workers | all | 240 of 240 |
| Longest identical run | 3 frames or less | 1 frame |
| Background colour against the Pillow path | no step | 0 to 2 of 255 on a gradient (the ADR 0007 trial had a step on a solid colour) |
| Sockets other than loopback | none | none seen (polling, so a very short call could be missed) |
| Offline render | works | **Not run.** The owner must switch the network off |
| Look and motion | owner judges | **Open** |

ADR 0007 rules: 1 pinned (yes). 2 opt-outs set in `HyperFramesRunner`, Chrome from a cache folder filled by a setup step, local assets only, offline render open. 3 no camera layer is used, the rig is moved by transforms in a fixed frame. 4 colour match shown above. 5 not repeatable one-worker render: not seen with 4 workers, the 1-worker case was not rerun. 6 GSAP is not used, so its licence gap does not apply to scenes. 7 pose maths is Python only.

## Choices made while building

- **Placement.** A scene sits first in the Opening chapter and first in the Solution chapter. It says the spec's `intro` line and `solution` line. The screen after it no longer says that line. No new text, no new chapter. With no such line the scene is silent.
- **Mouth.** The mouth cycles through fixed shapes while a line plays. It is not lip-sync.
- **Safe zone.** The rig box fits the safe area (`safe_area_share`, start value 1.0). A character is not text, but ADR 0010 gives every foreground art layer a box.
- **Licence gate.** Each rig file needs its entry, `commercial_use = true`, `video_use = true` and a matching hash. The full file needs the owner's likeness record with result `unlike`. A rig that fails is not drawn and the render prints why. This is softer than a scene (which stops the render), like the cover.
- **Tool folder.** `config/video.toml [character] hyperframes_home` (start value `work/hf_char`) holds `node/`, `cache/` and `config/`. The render never downloads Chrome.
- **No segment cache.** The renderer has none today. A scene renders each run (about 25 s for 8 s).
- **Scene cost** in render slots equals its capture workers (4).

## Findings from the sources (accessed 2026-12-06)

- HyperFrames newest release is v0.10.15 (2026-12-04) and is Apache-2.0 [51]. The ADR 0007 trial used 0.9.106, so versions must be pinned again. Recent notes mention Windows capture, file locking and a font fetch retry. They do not mention telemetry or determinism. The note for v0.10.11 was cut off in the page, so later items may be missing.
- GSAP licence, effective 2025-04-30, modified 2025-05-30: commercial use is covered, and "Permitted Uses" lists websites, web applications and digital interfaces. Rendered video is not named [52]. The gap from ADR 0007 is still open.
- Pillow 13.0.0 documents `Image.rotate(angle, resample, expand, center, translate, fillcolor)`, with a rotation centre [53]. Only part of that page was read verbatim.

## Not established

- Rig effort, look, render time and memory. No character was built in either engine.
- Whether the factory's part licences cover video use.
- Whether the offline render works. It never ran.
- The v0.10 line was not tested here.

## Alternatives

| Option | For | Against |
|---|---|---|
| HyperFrames (ADR 0007) | Owner's choice, HTML and SVG fit rigs | Node, Chrome, about 400 MB, GSAP gap, fast releases |
| Pillow rig | No new dependency, one language, tested pure functions, no network | Reopens ADR 0007, we write easing and layout |
| Skip characters | No cost | Owner wants them |

## References

[51]–[53] in `docs/REFERENCES.md`.
