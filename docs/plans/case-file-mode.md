# Plan: case file mode

> **Status:** approved by the owner on 2026-12-03. C1, C2 and C3 are built (2026-12-05). C0 is not. The decision and its sources are in [ADR 0009](../decisions/0009-case-file-mode.md).

## The video

One video solves one mystery. All story text comes from the pack.

| Part | On screen | Start length |
|---|---|---|
| 1. Opening | The mystery's opening text, then the board: suspects, places, items | about 30 s |
| 2. Puzzle (10 times) | See below | 100 to 130 s each |
| 3. Case board | All clues and crossed-out names | 20 s |
| 4. Hint 1, hint 2 | The book's two hints, each with a countdown to think | 25 s each |
| 5. Solution | Culprit, place and item, then the book's reveal text | about 35 s |
| 6. Outro | Title badge and a line that points to the other mysteries in the book | 12 s |

The estimate is about **22 minutes** for 10 puzzles. It is arithmetic from the start values, not a measured render.

The book's third hint states the answer. The video uses it as the headline of the solution.

### One puzzle round

| Step | What happens | Start value |
|---|---|---|
| Establish | Grid and the full word list appear | 4 s |
| Solve | Timer runs. The viewer finds the words and spots the missing one | 60 s on 12 and 13 cells, 90 s on 15 and 17 cells |
| Word reveal | Each placed word is highlighted | 1.5 s per word |
| Missing word | The one word left is called out | 4 s |
| Hidden clue | The unused cells light up in reading order and build the sentence | 6 s |
| Case note | The book's story line for this puzzle. The board updates | reading time, at least 6 s, plus 2 s |

- Reading time is `words / 180 per minute`. Narration can later lengthen it, never shorten it.
- Grids rise in size across the mystery: puzzles 1 to 3 use 12 cells, 4 and 5 use 13, 6 to 8 use 15, 9 and 10 use 17. A skipped grid falls back to the nearest smaller size, else the nearest larger one (owner, 2026-12-06). The solve time follows the size of the grid shown.
- Every value is in `config/profiles/case_file.toml`.
- Colours come from a theme file in `config/themes/`. In C3, the spec's `style_id` picks the theme, so each story can have its own.

### Chapters

Opening, Puzzles 1 to 10, Case board, Hint 1, Hint 2, Solution. No chapter title names the culprit, place or item. A viewer can jump to a hint level or to the solution.

## Data

**Pack v2** adds to each `casefile` puzzle:

```json
{"mystery": 1, "missing_word": "SQUIRE", "clue": "The Jester was in the Chapel."}
```

**Episode spec** (`input/episodes/<slug>/<episode>.json`):

```json
{
  "format_version": 1,
  "mode": "case_file",
  "book_slug": "historical_murder_mystery_word_search",
  "episode_id": "case-001",
  "profile": "case_file",
  "audience": "general",
  "style_id": "parchment_gold",
  "seed": 8812,
  "mystery": 1,
  "title": "TODO: video title",
  "hook": "TODO: hook line",
  "rounds": [{"puzzle": 1, "grid_id": "p1-v12-easy", "lines": {}}],
  "lines": {}
}
```

The rounds must be exactly the puzzles of that mystery, in book order. `TODO:` lines stay unfilled until video export. The test video uses a spec with obvious dummy text.

## Order of work

| Slice | Where | Delivers | Accept |
|---|---|---|---|
| C0 | KDP repo, separate session | `video-pack` writes v2 and runs on the real book | A v2 pack of the real book, 6 mysteries |
| C1 | here | Loader for pack v2 and `story`, clue and missing-word checks | `check-pack` passes on a v2 fixture and rejects a wrong clue |
| C2 | here | Puzzle round with missing word and clue reveal, in `still` and a short render | You see the right cells spell the clue |
| C3 | here | Case spec parser, `plan --mystery N`, opening, board, hints, solution, chapters | A full draft MP4 of one mystery |
| Next | here | Sound, then narration (Q5, ADR 0003) | Before any upload |

C1 can start on a hand-made fixture before C0 is done. C2 and C3 use the sample pack until the real pack exists.

**Tests.** Thorough: pack v2 and `story` parser, clue cells, missing word, case spec parser, board marks, timings, chapters, finale never shown. Light: drawing.

## Reused and dropped

- **Reused:** renderer, scheduler, grid geometry, highlights, timer, approval, chapter rules, badge, safe zone.
- **Dropped:** the five other quiz round types, mini-rounds and the `marathon` profile move to the backlog.
- **Later, not in this plan:** a video for the finale, story rewriting, animated story scenes (ADR 0007), Shorts.

## Owner answers (2026-12-05, C3)

1. **Board:** a short board (6 s) also shows after each puzzle, with the new clue and any new cross-out.
2. **Spec text on screen:** the hook above the opening text, and the outro line. The title is not drawn. Per-round host lines wait for narration.
3. **Test video:** the 2-puzzle factory sample, rendered from a temporary root. A 10-puzzle video waits for C0.

## Owner answers (2026-12-03)

1. **Solve timer:** 90 s for the harder puzzles. The agent reads "harder" as the 15 and 17-cell grids, and keeps 60 s for 12 and 13 cells.
2. **Not ready to upload** until narration exists. A silent video with story cards risks YouTube's templated-content rule (ADR 0009). Accepted.
3. **Real book export:** the imported pack is the factory's sample with 2 puzzles. A real video needs C0. Accepted.
