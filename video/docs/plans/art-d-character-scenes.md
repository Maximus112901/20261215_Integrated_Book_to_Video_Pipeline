# ART-D plan: rigged character scenes (draft, not approved)

Size: **Decision** (new dependencies Node, Chrome and HyperFrames, a second render engine, a new clip type, a licence gate for rig files). Draft ADR: [0011](../decisions/0011-character-scenes.md). Built on [ADR 0007](../decisions/0007-video-engine.md) and [ADR 0010](../decisions/0010-book-art-in-videos.md).

## State today

- The factory exports `assets.characters[]`. The ghost dog pack holds one character, `auburn-curls`, with 14 SVG parts (viewbox 1024 x 1536). `import-book` copies the files and checks their hashes. The loader reads them into `Book.characters`.
- Nothing draws the character. The licence gate does not check rig files.
- The ADR 0007 trial pinned HyperFrames 0.9.106. The newest release is 0.10.15 (2026-12-04). Pins must be chosen again.

## Scope

A `character_scene` is a short clip (4 to 10 s) of the detective in 16:9. It plays as a whole segment, never over a puzzle frame (ADR 0007). Motion comes from the rig: head turn, arm move, blink (eye swap), mouth swap, idle sway. There is no lip-sync. The mouth swaps on a fixed rhythm while a line plays.

Where a scene goes in a case file video (first build): one scene at the opening and one at the solution. Both reuse the existing narration lines. The scene adds no new text.

## Steps

1. **Spike (go or no-go).** One 8 s scene of `auburn-curls` in HyperFrames with pinned versions. Measure render time, memory, colour match to a Pillow clip and the offline render. Stop here if a gate fails.
2. **Rig data in Python.** A pure function turns the pack's parts and a pose track into a per-frame list of transforms (angle, offset, swap choice). Python tests cover it. The page only plays the data (ADR 0007 rule 7).
3. **Licence gate for rig files.** The render refuses a part with no valid licence entry, no `commercial_use`, a wrong hash or a failed likeness check. Same rules as scene art (ADR 0010 item 2).
4. **HyperFrames adapter.** One composition per scene, written to `work/`, rendered with all network opt-outs and local assets only. Output matches the Pillow clips in size, frame rate, codec and colour.
5. **Segment type and cache.** A new `character_scene` segment in the planner. Cache key holds the pack hashes, the pose data, the engine pins and the config.
6. **Wire into case file `plan` and `generate`.** `still` and `clip` take `--screen scene`.
7. **Documents.** ADR 0001, ADR 0002, PLAN §2 and §11, ARCHITECTURE, RISKS, `CLAUDE.md` Stack line, ROADMAP.

## Acceptance criteria

| # | Criterion | How checked |
|---|---|---|
| 1 | Spike scene renders at 1920x1080, 30 fps, inside the budget | Command and timing in the ADR |
| 2 | Render works with the network disconnected | `offline.ps1` run |
| 3 | HyperFrames and Pillow clips join with no colour step | Frame sample compare |
| 4 | Same inputs give the same frames, or the ADR records the difference | Hash compare, 2 runs |
| 5 | Pose function is pure and tested: swaps, pivots, parent chain, easing | `pytest` |
| 6 | A bad hash, missing licence or `commercial_use` false refuses the render | `pytest` |
| 7 | No frame holds still longer than 3 frames | Frame check |
| 8 | Safe zone check covers the scene | `pytest` |
| 9 | A scene adds no text that is not in an approved spec | `pytest` and review |
| 10 | No outbound connection during render | Socket log and offline run |
| 11 | Pinned versions recorded, GSAP licence entry present | Files |
| 12 | Gate `.\check.ps1` passes | Command |
| 13 | The character looks right and moves well | **Owner judges** |
| 14 | The GSAP licence covers rendered monetized video | **Owner judges** (Webflow answer) |

## Risks

- ADR 0007 skipped a character spike. Effort and look are unknown. Step 1 fixes that.
- GSAP's licence names websites, applications and interfaces. It does not name rendered video. A CSS-only or hand-written animation (no GSAP) avoids the question.
- HyperFrames moves fast (0.9.106 to 0.10.15 in 6 days). Pin exact versions.
- The licence record for the parts may not cover video use. The factory prompt asks for a statement.
- Fallback if the spike fails: draw the rig in Pillow. Pillow `Image.rotate(angle, center=pivot, translate=...)` rotates around a pivot [53]. PyMuPDF already rasterises the parts. This needs no Node, no Chrome and no new dependency. It reopens ADR 0007 and needs the owner's choice.
