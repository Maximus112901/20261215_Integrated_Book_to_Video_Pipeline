# Plan: video pack format 2

Status: approved and built. Date: 2026-12-05. Decision record: [ADR 0034](../decisions/0034-video-pack-format-2.md).

## What gets built
1. `FORMAT_VERSION = 2` in `puzzlebook/video_pack.py`.
2. `mystery`, `missing_word` and `clue` on each `casefile` puzzle entry.
3. A new pure module, `puzzlebook/video_pack_checks.py`, with the rules below.
4. The rule for a published book with a changed cover (ADR 0034). It lives in `video_pack.py`. `stage.py` gets one public function that compares everything except the cover.
5. A `licence` of null on `cover_pdf` when its design folder has no licence file. A path to a missing file is never written.
6. The two shared fixtures.

Not built: character art in the pack, `mystery` on `case_art`, `clue_cells`, final-puzzle boxes, PNG or 16:9 art.

## Rules checked before a pack is written

**Every pack**
- `assets.cover_pdf` is present. Every asset has a `licence` key. Only `cover_pdf` may have a null licence.
- An absent `cover_art` is omitted, never null. Asset paths are unique.
- `position` and `grid_id` are unique. A skipped `grid_id` is not also present.
- Each puzzle has exactly one print grid. Video sizes are 12, 13, 15 and 17.
- Words are unique by grid form (no spaces or hyphens, upper case).
- Rows are square and A-Z. Each placement spells its word. No word is placed twice.
- The file is UTF-8 JSON with no duplicate keys and no `NaN`.

**Every grid of a case file puzzle**
- Every word except `missing_word` has a placement.
- `missing_word` is exactly one of `words`. Its grid form is A-Z only, has no placement, and reads nowhere in the 8 directions.
- The clue letters (A-Z, upper case) are N letters. The first N cells without a placement, in reading order, spell them.

**Story**
- A case file book without a story is refused.
- `story.pack`, `story.cases` and `story.finale` (an object) are present.
- Case positions run 1 to N in order.
- `opening`, `beats` and `reveal` are all present in every case of a narrative pack, and all absent otherwise.

**Each mystery**
- `value.port` is not empty.
- Its puzzles are consecutive. The puzzle, `clues` and `missing_words` counts are equal and at least 1. `beats` too, for a narrative pack.
- Puzzle k has `value.missing_words[k]`, compared exactly.
- Each fact kind is in `FACT_SLOTS`, with the matching number of names.
- Each fact name matches a name on its own board list exactly, and appears exactly in the clue sentence.
- No `not_culprit`, `not_weapon` or `not_scene` fact names the solution.
- Each solution name matches a name on its own board list exactly.
- No board name is blank. No board name repeats across the three lists, ignoring case and extra spaces.
- Each missing word is a board name, ignoring case and extra spaces.
- `value.hints` has 3 entries. Hint 3 names the culprit, place and item, ignoring case.

## Tests
- Thorough: each new rule has a passing and a failing case.
- Thorough: the published-book path (accepted; refused when unpublished; refused when lists changed too).
- Light: the story book command test asserts the three new keys.
- Both fixtures are compared byte for byte, and both pass the checker.

## After the build
1. Run the gate. Run `/simplify` and `/code-review`.
2. Update ARCHITECTURE §8 and its §9 row, FR-81, and the ROADMAP status. Set ADR 0034 to accepted.
3. Commit, including both fixtures.
4. Run `video-pack` for the ghost dog book and the historical book.
5. Report for the video project: the path of each fixture and pack, each fixture's sha256, the narrative fields per book, and every difference from the proposal.

## Checked on 2026-12-05, before the build
- Both books' `book.json` pass the per-mystery fact, solution, board, hint and missing-word rules (trial script).
- Both books have `opening`, `beats` and `reveal` in all 6 mysteries.
- On a database copy, the historical book differs from its export only in the cover design folder.
- Not yet checked on the real books: the new checker itself, which does not exist.
