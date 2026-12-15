# ADR 0027: A video pack export for the video project

Status: accepted (format 1 as built; three questions below stay open). Date: 2026-12-02.

## Context
A separate project, kdp_longform, makes YouTube videos from finished books. It needs each printed grid, its word placements, the story text and the asset paths. Today that data exists only in memory during a build: `book.json` holds the lists and seeds, but no grids. The video project must read a file. It never writes here, and this project never imports it. Adding a file to `out/<slug>/` changes the export contract (FR-80, ARCHITECTURE §8) and the per-book rule in CLAUDE.md, so it is a Decision. Requirement: FR-81.

## Decision
- `puzzlebook video-pack --book <slug> [--out <folder>]` writes `video_pack.json`, format 1, into the export folder. It is a seventh file, written only by this command. `export` still writes six.
- **Precondition.** The export must be current (`export_state` in `stage.py`: the same comparison `status` uses). The pack then describes the files the owner uploads.
- **Print grids** come from `generate_puzzles`, the function the build uses, with the stored seeds. The command then reads `interior.pdf` with pypdf and compares each puzzle page's letters with the rebuilt grid, cell for cell. A difference stops the command. This catches a Python or code change that moves a grid.
- **Video grids** (12 easy, 13 medium, 15 hard, 17 hard) use the same plugin and the same input (`plugin_input` in `core/build.py`). Each has its own seed (`video_seed`, a separate hash stream, so printed puzzles never move).
- **Checks before writing.** Every placement must spell its word from its cells, stay inside the grid, use one of the 8 directions, and cover exactly the puzzle's words (a case file's missing word has no placement). One failure stops the command.
- A video grid that cannot be placed is left out and listed in `skipped[]` with its reason (owner's choice). In the books built so far this only happens at 12 easy, in about 1 of 4 lists of the plain book.
- **Output.** `json.dumps` with sorted keys, `ensure_ascii=False`, `allow_nan=False`, written as UTF-8 bytes with LF, through a temporary file. Same database and code give the same bytes.
- **Contents.** `book`, `puzzles[]` (with `grids[]` and `placements[]`), `skipped[]`, `story` for a story book (`pack`, `cases[]` as in `book.json`, `finale`), and `assets` (cover PDF, cover art, case art: path from the project root, sha256, path of the covering `LICENCES.toml`). Words are display forms in printed (alphabetical) order. Nothing is invented: every value comes from the book data.
- A fixture, `tests/fixtures/video_pack/small.video_pack.json`, is a byte-exact copy of a small pack. The video project copies it into its own tests. A change to it is a contract change.

## Alternatives rejected
- Put grids and placements into `book.json`: grows the upload-side record and its format 3, and `status` compares it.
- The video project imports `puzzlebook` and rebuilds grids: couples two projects and leaves each to repeat the seed rules.
- Rebuild from seeds without reading the PDF: cannot show that the grid is the printed one.
- Fail the whole command when 12 easy does not fit: some books would get no pack.

## Trade-off accepted
- A seventh file sits beside the files to upload. It is not for KDP.
- The PDF check depends on ReportLab drawing the grid row by row and on pypdf's text order. A renderer change can make a correct book refuse. It cannot let a wrong grid pass.
- Python does not promise that `randrange` and `choice` give the same numbers in later versions [81]. A new Python may move every grid, in print too (NFR-2). The check then refuses.
- A pack goes stale after a re-export. The file holds no hash of the export, and `status` does not look at it.
- The file carries no provenance. Story text is AI-generated, and any video disclosure is the video project's work.

## Open, for the owner (not decided here)
1. **The sentence task of the murder-mystery book** (clue sentence, `clue_cells`, final-puzzle boxes): in `puzzles[]` per puzzle, in a `story` block, or split with the grid-dependent cells in `grids[]`.
2. **More story structure** (scenes, clue order, hint levels): pass `value` through, add derived `scenes[]`, or leave it to the video project.
3. **`format_version`**: stay at 1 and fold the additions in before the first real use, or make it 2 when they land.

Smaller gaps: fonts in the cover PDF are covered by `fonts.toml`, not named in `assets`. Pack tag art on case pages is not listed. A source hash for staleness is absent.

## Sources and gaps
[80] Python `json` documentation: the default encoder writes NaN and Infinity, "not JSON specification compliant"; `allow_nan=False` raises. [81] Python `random` documentation, "Notes on Reproducibility": only `random()` with the compatible seeder is guaranteed; "most of the random module's algorithms" may change. [82] RFC 8259: UTF-8 is required between systems, NaN and Infinity are not permitted, names SHOULD be unique. No paper covers this choice. [80] and [81] are the vendor's own pages; [82] is a standard. All three were read through a fetch agent on 2026-12-02.
