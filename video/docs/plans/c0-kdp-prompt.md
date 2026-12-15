# C0 prompt for the Puzzle Book Factory

Paste everything below the line into a new Claude Code session opened in the Puzzle Book Factory project.

---

Change `video_pack.json` to `format_version` 2 (ADR 0027, FR-81).

This is a Decision under this project's rules. It changes a stored format that a second project reads. Write the plan and the ADR first. Wait for my approval before you change code.

## Why

The video project will make one video per mystery of a case file book. It needs the mystery number, the missing word and the clue sentence of each puzzle. It must not derive them. The video project has already decided on format 2. This answers open question 3 of ADR 0027. It answers open question 1 only for the three fields below.

## Format 2

1. Set `format_version` to 2 in every pack.
2. Add these keys to each entry of `puzzles[]` whose `type` is `casefile`:

| Key | Type | Value |
|---|---|---|
| `mystery` | integer, from 1 | The `position` of the matching entry in `story.cases[]` |
| `missing_word` | string | The missing word, exactly as it appears in `words` |
| `clue` | string | The clue sentence of this puzzle, as written, with spaces and punctuation |

3. Add no new key to `wordsearch` puzzles.
4. Take each value from the data the build uses. Do not retype or rewrite text.
5. Keep `story` as it is now: `pack`, `cases[]` with every mystery, and `finale`.

One pack has one value per puzzle. The same `missing_word` and `clue` must hold for the print grid and for every video grid of that puzzle.

## Checks before writing

Stop and write nothing when a check fails. Repair nothing.

For every grid of a case file puzzle:

1. Remove every character of `clue` that is not A-Z or a-z, then use upper case. Call the length N.
2. Take the cells that no placement covers, in reading order (row by row, left to right).
3. The first N of those cells must spell those N letters.
4. `missing_word` must be in `words` and must have no placement.
5. The grid form of `missing_word` must read nowhere in the grid, in any of the 8 directions.

For each mystery:

1. Its puzzles are consecutive in book order.
2. The counts of its puzzles, `value.beats`, `value.clues` and `value.missing_words` are equal. Check `beats` only when the story pack has narrative fields.
3. Puzzle k of the mystery has the missing word `value.missing_words[k]`.
4. Puzzle k of the mystery has the clue that `value.clues[k]` renders to.
5. Every name in `value.clues[k].names` appears in that clue sentence.
6. No `not_culprit`, `not_weapon` or `not_scene` fact names the solution.
7. `missing_words[k]` is a name on the board (case ignored).
8. `value.hints` holds 3 hints, and hint 3 names the culprit, the place and the item.
9. No board name is blank, and no name is on the board twice (case ignored).

The video project rejects a pack that fails any of these. It accepts a pack without narrative fields only when `opening`, `beats` and `reveal` are all absent.

## Shared fixture

The video project copies one fixture byte for byte and tests its loader against it. Its current copy started as a file under `previews/`, which Git ignores, and was converted to format 2 by hand. Give it a committed fixture instead.

1. Add a small synthetic **story** book fixture in `tests/fixtures/video_pack/`, in format 2.
2. Use invented text only. Take no text from a real book.
3. Give it at least 2 mysteries, with the narrative fields (`opening`, `beats`, `reveal`).
4. Give it the video grid sizes 12, 13, 15 and 17.
5. Include `assets.cover_pdf`, `assets.cover_art` and at least one `assets.case_art` entry. Made-up hashes are fine.
6. Add a test that fails when the built bytes differ from the fixture.
7. Keep the plain (non-story) fixture and move it to format 2.

## Real books

I want a format 2 pack of a real book with 6 mysteries.

1. Run `video-pack` for `ghost_dog_murder_mystery_word_search`, if `status` shows its export as current.
2. Do not run `export` into `out/historical_murder_mystery_word_search/`. That book is published.

I also want a pack of `historical_murder_mystery_word_search`. The roadmap says `status` calls its export out of date, so `video-pack` will refuse. Do not work around this. Explain the options and their risks, and let me choose. Cover these points:

- An export into another folder: does it change the database, the provenance log or the publish record?
- `assets.cover_pdf.path` says `out/<slug>/cover.pdf` even with `--out`. The path and the sha256 may then describe different files. The video project checks both.
- How you would show that the grids in the new pack equal the grids in the published `interior.pdf`.

## Out of scope

- The final-puzzle boxes and any other new story structure (ADR 0027, open question 2).
- Any change to the interior, the cover or the other six export files.
- Any change in the video project.

## Report back

Give me this list so that I can paste it into the video project session:

1. The path of each format 2 pack and of each fixture, relative to the project root.
2. The sha256 of the story fixture.
3. For each real pack: the number of puzzles, the number of mysteries and the keys under `assets`.
4. For each real pack: the number of `skipped[]` grids per size, and the length N of the longest clue.
5. Any difference between what you built and this prompt.
