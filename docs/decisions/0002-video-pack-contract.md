# ADR 0002: Books enter through a versioned `video_pack.json` exported by the KDP project

- **Status:** Accepted (2026-11-29, owner decision during planning). The field list below is v1. [ADR 0009](0009-case-file-mode.md) (2026-12-03) moves the pack to `format_version` 2. This project reads format 2 only (built 2026-12-05, owner decision). The factory writes it since 2026-12-06.
- **Size:** Decision (see `CLAUDE.md`).

## Context

The reveal needs each word's grid position. The KDP project's `book.json` (format 3) holds word lists and seeds, but no filled grids and no coordinates. The grid and placements (`row`, `col`, `dr`, `dc`) exist only in memory, in `puzzlebook/puzzles/wordsearch.py` and `casefile.py` (`Puzzle.data`). Without a decision, the pipeline cannot show a solution.

## Decision

> **Note (2026-12-07, [ADR 0017](0017-video-pack-format-3.md)):** this project also reads `format_version` 3, where a book with cases is one pack for each video case.

> **Note (2026-12-06, ADR 0011):** the optional `assets.characters[]` block is read and its files are copied by `import-book`. The render gate also checks `video_use` and the owner's likeness record for a rig.

The KDP project gets a new CLI command, `puzzlebook video-pack <slug>`. It writes `out/<slug>/video_pack.json`. This project copies that file and the assets it names into `input/books/<slug>/` with `import-book`. It never writes into the KDP project.

v1 fields (sorted keys, UTF-8):

- `format_version`: 1.
- `book`: `slug`, `title`, `theme`, `grid_size`, `difficulty`, `seed`.
- `puzzles[]`: `position`, `type` (`wordsearch` or `casefile`), `subtheme`, `words` (display forms, in printed order), `grids[]`.
- `puzzles[].grids[]`: `grid_id`, `source` (`print` or `video`), `size`, `difficulty`, `seed`, `rows` (list of row strings), `placements[]` (`word`, `row`, `col`, `dr`, `dc`). `placements[].word` is the grid form, without spaces. The loader maps it to the display form.
- Each puzzle has one `print` grid, the one in the book. It also has `video` grids made by the same generator: 12 cells easy, 13 medium, 15 hard and 17 hard (changed 2026-11-29, [ADR 0005](0005-quiz-challenge-mode.md)). The longest book word has 12 letters.
- `story` (optional): `pack`, `cases[]` with the case fields as in `book.json`, and the finale.
- `assets`: relative paths in the KDP project for the cover PDF, cover art and case art, each with its sha256 and the path of the `LICENCES.toml` that covers it.

Format 2 changes (2026-12-05):

- `format_version`: 2. The loader rejects 1.
- Each `casefile` puzzle adds `mystery` (from 1), `missing_word` (as in `words`) and `clue` (the sentence as written).
- `story` is required when a `casefile` puzzle exists, and the loader checks it ([ARCHITECTURE §3](../ARCHITECTURE.md#3-data-and-stored-formats)).
- `assets.cover_art` is optional, because the factory omits it for some cover designs.
- `assets.cover_pdf.licence` may be JSON `null` (owner decision 2026-12-05). The factory has no licence record for the cover of a published book whose export is out of date. The key stays required, and every other asset needs a licence path. The loader warns, and `import-book` copies the cover, checks its hash and copies no licence file for it. No render code draws a pack asset today. A later cover thumbnail must refuse an asset with no licence.

The loader rejects an unknown `format_version` and any placement whose cells do not spell its word. An unknown key is a warning, not an error (owner decision 2026-12-02), so a new factory field does not stop a run. `skipped[]` lists video grids the factory could not place. The loader treats them as absent. The file records no hash of the export, so the tool always warns that it cannot tell whether the pack is current.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: new KDP export | Exact match with the printed book; one versioned contract; both sides testable with one shared fixture | Needs a change in the KDP repo, which adds a seventh file to its six-file export contract (a Decision there) |
| Import `puzzlebook` as a library and rebuild from seeds | No KDP change | Pulls FastAPI, SQLModel and ReportLab into this project; ties the two codebases together |
| Parse `interior.pdf` | No KDP change | Fragile: page layouts, solution pages and fonts can break it silently |

## What the sources do not establish

No external source applies. This is an internal data contract between two of the owner's projects. The design follows the KDP project's own export pattern (sorted keys, `format_version`).

## Consequences

- Easier: the reveal is exact, and the contract can be tested on both sides.
- Harder: a change on either side needs a `format_version` bump and a matching loader change.
- The KDP change is made in a session in that repo, under its own rules.

## References

None.
