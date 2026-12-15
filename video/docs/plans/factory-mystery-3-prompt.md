# Factory request: film Ghost Dog mystery 3

Paste everything below the line into a session of the Puzzle Book Factory project. Written for the agent or person who runs the factory's video pack export. Needed for the [silhouette cold open](silhouette-cold-open.md) run, which targets mystery 3 as the video tool's episode `case-005`. This tool never edits the factory or its packs.

---

Task: add mystery 3 of the Ghost Dog book to the filmed cases. Then re-export the book's video packs in format 5.

## Background

- The book is "Ghost Dog Murder Mystery Word Search" (slug `ghost_dog_murder_mystery_word_search`). It has 6 mysteries.
- Mysteries 1 and 2 are filmed. Their packs are `video_pack/case-001.json` and `video_pack/case-002.json`, `format_version` 5. Both videos are published, so their content must not change.
- The video tool allows at most 3 filmed mysteries for this book. Mystery 3 takes the last slot. Mysteries 4 to 6 stay book-only.
- The video tool merges the case packs of one book. The `book` block, the `export` hashes and `assets.characters` must be equal in all of them. A difference is an error. So all three packs must come from one export.

## Required change

1. Mark mystery 3 as filmed, in the place where the factory selects the filmed mysteries for this book.
2. Re-export the book's video packs, all from the same export:
   - `case-001.json` (mystery 1), `case-002.json` (mystery 2) and a new `case-003.json` (mystery 3)
   - `format_version` 5, as before
   - `case.book_only_remaining` is 3 in every pack
3. Give `case-003.json` the same blocks that `case-002.json` has:
   - `case`: number, chapters, the 10 clues, `notes` (setting, mood, era, motif, rooms, and the suspects with age, head, body, clothing, feature and colour), and the solution
   - `puzzles`: the 10 puzzles of mystery 3, each with its clue, grids, words and missing word
   - `story.cases`: the story of mystery 3 only. No finale text.
   - `assets.backgrounds` and `assets.case_art` for mystery 3, each with its PNG, `sha256` and licence entry
4. Set `video_use` for the mystery 3 background and case picture. The owner approves video use in the factory. Set `true` only after that approval. Otherwise set `false`, and say so in your report.
5. Keep mysteries 1 and 2 unchanged: the same clues, puzzles, words, grids, story text, notes and solution. Only `book_only_remaining` and the export hashes may change.
6. Include no data of mysteries 4, 5 and 6 in any pack: no words, grids, clues, story, notes or solution.
7. Do not combine this with other changes. These open requests are separate: figure positions and the floor line for the case rooms, a pointer from `case_art` to its video approval, likeness records, and the book text hint "Add them to the cleared". They may go in a later export.

## Acceptance check

- The export holds exactly three case packs: `case-001.json`, `case-002.json` and `case-003.json`.
- In all three, the `book` block, the `export` hashes and `assets.characters` are byte-equal after JSON parsing.
- A field-by-field compare of the old and new `case-001.json` and `case-002.json` finds no difference except `book_only_remaining` and the `export` hashes.
- `case-003.json` has 10 puzzles and 10 clues. Every clue names only suspects, places and items of mystery 3. The solution names one suspect, one place and one item of its own notes.
- Each `sha256` in `assets` matches its file, and each PNG background is 1920x1080.
- No string from mysteries 4 to 6 appears in any pack. Check the words of those mysteries against the three files.
- Report the `video_use` value for each mystery 3 picture, and who approved it.

## After the export (video tool owner)

In the video tool, at the repository root, in PowerShell:

```powershell
uv run kdp_longform check-pack <factory video_pack folder>
uv run kdp_longform import-book <factory video_pack folder> --force
```

Then set `video_mysteries` to `[1, 2, 3]` in `config/book-themes.json`, and start the cold open run (see [silhouette-cold-open-prompt.md](silhouette-cold-open-prompt.md)).
