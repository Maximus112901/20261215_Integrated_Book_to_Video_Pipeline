# Plan: video pack contract fixes (V1) and format 3 (V2)

Status: approved and built (2026-12-07). Date: 2026-12-07. Decision record: [ADR 0038](../decisions/0038-video-pack-format-3.md). Requirement: FR-81.

## V1: contract fixes (Tweak, format stays 2)

1. `cover_pdf.path` follows the export folder. Inside the project, it is relative to the project root. Outside the project, it is `cover.pdf` (relative to the pack), and the command says so. A pack never holds an absolute path.
2. The hint 3 check collapses double spaces in the hint and the names.
3. The cases in the story fixture become solvable: the stored facts of each case leave exactly its solution. The fixture needs more puzzles per case.

## V2: format 3

### New commands and files
- `case-notes --book <slug>` writes `designs/<slug>/case_notes/case-<n>.toml`, one per case. It never overwrites a file. It prints each case's mark and blank fields.
- Prefilled: `setting` (the saved port), `rooms` (the saved places) and one `[[suspect]]` per saved suspect name.
- Blank for the owner: `use` (`"video"` or `"book_only"`), `mood`, `era`, `motif`, and each suspect's `age`, `clothing` and `feature`.
- The reader is strict: no unknown key, 3 to 5 rooms, exactly the saved suspect names, at most 300 characters per value. It repairs nothing.
- Only `video-pack` reads the notes. They enter no prompt and no book.

### What `video-pack` writes

| Book | Files in `out/<slug>/` |
|---|---|
| No cases | `video_pack.json`, as today |
| Cases | `video_pack/case-003.json` per `video` case, and `case-003.png` when the case has a picture |

- The command refuses when: the book has no recorded ASIN, a notes file is missing or bad, a case has no mark, more than half of the cases are `video`, or no case is `video`.
- It removes `case-*` files of cases that are no longer `video`. It leaves an old `video_pack.json` and says that it is out of date.

### Format 3 fields
- `book` gains `amazon_url` (`https://www.amazon.com/dp/<ASIN>`), `series_line` (null when the book's character has none), `puzzle_count` and `mystery_count`. Both counts describe the whole book.
- `export`: sha256 of `interior.pdf` and `book.json`. A case pack also records the sha256 of its notes file.
- A case pack gains `case`: `number`, `book_only_remaining`, `notes` (blank fields left out), `clues` (the sentences in reveal order), `solution` and `chapters`.
- `chapters` is built from stored story text only: the opening, one entry per puzzle (title, beat, clue), then the reveal.
- A case pack holds only its own puzzles (with their book positions), its own `story.cases` entry, and its own `case_art` entry.
- Its `story.finale.value` keeps only `detective` and `prologue`, when the book has them.
- Each `case_art` entry gains `mystery`, and `png` (path, sha256, licence): 1920x1080, rendered by Edge.

### Series line
Stored per series character in `puzzlebook/assets/characters/<id>/series.toml`. Not in `character.toml`: its bytes are part of the art hash, so the ghost dog export would read out of date. Not in the story pack: a used pack is never edited.

### `status`
A new line says when a written video pack no longer matches the export or its notes file.

## Not doing
Video grids stay as they are. No rig for another character. No notes form on the web page. No change to the book, the export or any prompt. No upload to the video project.

## Acceptance criteria

| # | Criterion | Check |
|---|---|---|
| 1 | V1: the cover path follows `--out` as in V1 item 1 | tests: inside and outside the project |
| 2 | V1: a hint 3 with double spaces passes, and a hint without a name still fails | test |
| 3 | V1: each story fixture case solves to exactly its solution | test with `story.solve` |
| 4 | `case-notes` writes one prefilled file per case and never overwrites | test |
| 5 | A bad notes file is refused, and nothing is written | test per rule |
| 6 | Each refusal in "What `video-pack` writes" works | test per refusal |
| 7 | A `book_only` case gets no pack, and no pack holds its story text | test searching the bytes |
| 8 | A case pack holds the format 3 fields, and it passes the checker | tests, 2 byte-exact fixtures |
| 9 | `status` reports a stale pack | test |
| 10 | Notes files and `series.toml` do not make an export out of date | test, and `status` on the ghost dog book |
| 11 | The PNG of each ghost dog scene is 1920x1080 and shows the whole scene | scratch run on copies, then I look. The owner judges the look |
| 12 | The gate passes | `uv run python scripts/check.py` |

## Owner gates that stay open after the build
1. Give the new packs and fixtures to the video project's loader. Ask it what it still lacks.
2. Add the ghost dog ASIN: `mark-published --book ghost_dog_murder_mystery_word_search --on 2026-12-06 --asin <ASIN>`. Give `--on`, or the date moves to today.
3. Fill the ghost dog case notes. Mark 2 more cases `video` (case 3 is one) and 3 `book_only`.
4. Open the `amazon_url` of a real pack once.
5. Look at the PNG pictures.

## After the build
1. Run `/simplify` and `/code-review`, then the gate.
2. Update ARCHITECTURE §3, §8 and §9, FR-81, CLAUDE.md "Per-book artifacts", and the ROADMAP status. Set ADR 0038 to accepted.
3. Run `case-notes` for the ghost dog book, so that its files are ready to fill.
