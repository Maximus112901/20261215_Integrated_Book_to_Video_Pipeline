# Plan: living characters, a better letter game, hooks and outlier packaging

Size: **Decision**. It changes a domain rule and two stored formats. It adds no dependency and no network call.

**Changed while building (owner, 2026-12-08):**
- The detective stands in the foreground with the lower half cropped. A figure on the stairs seemed to hover.
- Hand props are removed.
- No difficulty label is shown. All ten printed grids of mystery 2 are rated medium.
- `breaks[].word` is optional.

## Context

The owner watched the `case-004` draft (mystery 2). The detective and the dog float. The close-up detective ends in a hard edge. Only 3 of 9 faces appear. The suspects are still images. The changed letters in "spot the difference" mean nothing. The owner also supplied an outlier packaging method and a swipe file with 26 rows. `case-004` waits for all of these changes.

Causes found in the code:
- Clue scenes slide the whole figure picture (`clue_scene_composer.py:144-151`).
- Opening and solution scenes move `torso`. The legs are children of `torso`, so the feet move too (`domain/character_scene.py:79`).
- `_expressions` (`case_planner.py:556`) picks only 4 faces. The gasp cannot occur when the hunch is the culprit.

## Owner decisions (this session)

| Topic | Decision |
|---|---|
| Motion | Planted feet and full acting: breathing, blink, mouth while speaking, one gesture. The dog wags and blinks. |
| Cut-off | Close-ups run to the bottom screen edge. The badge draws on top. |
| Faces and poses | The script names one face and one pose per clue scene. |
| Suspects | Idle motion for all. Relief when a clue clears a suspect. |
| Spot the difference | 4 or 5 changed letters spell a word of that puzzle. |
| Titles | Honest hooks only. No fail rates. |
| In-video | "Who is the killer?" cold open, the book's difficulty rating, self-counted score with ranks. |
| Timing | All of this goes into `case-004` before upload. |

## First step

Copy this plan to `docs/plans/living-scenes-and-outlier-packaging.md`. Write ADR 0020. Follow `.claude/rules/research.md`. Then build the slices in order. Run `.\check.ps1` after each slice.

## Slice 1: living detective and dog

- `domain/character_scene.py`: remove the `torso` shift. Move only `head` and the arms for breathing. Test that the foot matrices stay identity.
- `domain/figure.py`: let `figure_parts` take extra swap picks (mouth, eyes) and a blend from `stand` to a target pose.
- `clue_scene_composer.py`:
  - Remove `bob` for the detective and the dog.
  - Draw frames with `figure_composer.draw_figure`. Cache each state. Quantize the gesture into a few steps.
  - Reuse `MOUTH_CYCLE` and the blink settings from `domain/character_scene.py`.
  - Extend a close-up to the stage bottom. Paint the badge and the bar after the figure.
  - Draw the hand prop only in the `stand` pose, because its position assumes that pose.
- `case_planner.clue_scene`: pass the speaking window of the case note into `CaseScreenPlan`.
- Spec: add optional `rounds[].scene` with `expression` and `pose` (`application/case_spec.py`). Reject a name that the rig does not have. Without the key, the current automatic choice applies.
- The dog uses the pack poses `stand` and `tail_wag`, and `eyes_closed`.

## Slice 2: living suspects

- `case_files._suspect_portraits`: draw 3 states per suspect (neutral, blink, relieved with the pack face `happy`).
- Animate the cards on the opening, case board, clue scene and lineup screens (`screen_composer.py`, `clue_scene_composer.py`).
- A suspect changes to relieved only when the board crosses them out.
- Motion timing depends only on the card position. This code never receives the solution. Add a test for this.

## Slice 3: spot the difference spells a word

- `mini_games.changed_crop`: change one cell per letter, in reading order. Each new letter differs from the old letter.
- Spec: `breaks[].word` is required for this game. It is a 4 or 5 letter word placed in that puzzle's grid. It is not a spotlight word and not part of the answer (move `_gives_away` from `packaging.py` to the domain and reuse it).
- The reveal shows the word.
- Update the "Reveals are exact" rule in `CLAUDE.md` from "3 changed letters" to this rule.
- Older specs `case-002` and `case-003` have no `word`. Keep 3 random changes when `word` is absent.

## Slice 4: hooks inside the video

- **Cold open:** a new `lines.cold_open` plays over the five suspect cards before the first signature line. Update `config/detective-bible.md`: signature line 1 follows the cold open.
- **Difficulty:** each round screen shows the book's `difficulty` from the pack. Timing does not change.
- **Score:** each round asks "How many of 4 did you beat the clock on?". A rank card comes before the sign-off. Rank names and thresholds go in `config/video.toml`.
- Check the runtime. The warning starts at 25 min and the limit is 28 min.

## Slice 5: outlier packaging

- Copy the supplied file to `metadata/outlier-swipe.csv`. Parse it strictly. A row number identifies a row, so rows are only added at the end.
- Packaging format 3: add `borrowed_from`, 2 or 3 entries of row number and the piece taken. Format 2 files still read.
- Title variants (`config/release.toml`, `packaging.VARIANTS`): add "Who Is the Killer?", "Only Real Detectives..." and "Only Sharp Eyes...". Remove `one-percent`, because it is a fail rate. Keep the 60 character limit and the variety rules.
- `packaging-log.csv`: add `borrowed_from` and `winner`. Older logs still read.
- Winner: `views_7d` is at least 1.5 times the average of the 5 videos before it (all earlier videos while fewer than 5). Data comes from `output/release-log.csv`.
- Remix: `release` warns when a winner has no remix in the last 3 videos and no option remixes it.
- New `docs/packaging-procedure.md`, linked from `CLAUDE.md`:
  - Order: theme, demand check, titles and thumbnail, script. Flag weak options before the script.
  - Demand check: write "Demand check: N outliers on this theme in the swipe file (rows ...)" in `cases/<case_slug>/brief.md`. It warns and does not block. This is a manual step with no code.
  - Never add invented swipe rows.

## Slice 6: redo `case-004`

- Write `rounds[].scene` for 10 scenes, the cold open line and the spot-the-difference word.
- Write 3 titles and the thumbnail spec from 2 or 3 swipe rows.
- Run `plan`, then `generate` a draft. The owner reviews, then runs `approve`, `generate` and `release`.

## Verification

- `.\check.ps1` passes.
- Thorough tests: spec and packaging parsers, swipe CSV parser, changed-letter placement, winner and remix rules, foot matrices, suspect timing without the solution. No full MP4 render in tests.
- `still` and `clip` on a clue scene, the opening, the case board and the letter game. Look for planted feet, mouth movement, the gesture and the badge over the close-up.
- A `case-004` draft render. Record render time, runtime and loudness.

## Documents

ADR 0020, `docs/ARCHITECTURE.md`, `docs/REQUIREMENTS.md`, `docs/ROADMAP.md`, `config/detective-bible.md`, `CLAUDE.md`.
