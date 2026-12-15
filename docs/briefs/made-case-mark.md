# Plan: the `made` case mark

Status: approved and built, 2026-12-10. ADR: [0044](../decisions/0044-made-case-mark.md). Amends [ADR 0038](../decisions/0038-video-pack-format-3.md) and [ADR 0043](../decisions/0043-cold-open-fact-sheet.md). Requirements: FR-81, FR-82.

## Why

The owner made videos of ghost dog cases 1 and 2 from their packs. Case 2 is a fake-out. Its clues keep every innocent suspect away from the Boat Shed, so no cold open sheet for case 2 can pass check 7. `video-pack` refuses the whole run while a video case fails, so the case 3 pack (puzzles 21 to 30) cannot be written. A made video also needs no new sheet and no new pack.

## What changes

A case note may say `use = "made"`: the video of this case exists, so keep its pack as it is.

| Where | Change |
|---|---|
| `puzzlebook/case_notes.py` | Accept `made`. The template comment names it. |
| `puzzlebook/video_pack.py` | A `made` case gets no new pack and no sheet check. Its files on disk are neither rewritten nor removed. It counts toward the "at most half are video" limit. A run with only `made` cases and no `video` case is refused: there is nothing to write. |
| `puzzlebook/video_status.py` | A `made` case's pack is never called out of date, and a `made` case with no pack is not called missing. The status line names the kept cases. |
| `puzzlebook/cli.py` | `cold-open` writes no sheet for a `made` case, does not check its sheet and says so. `video-pack` prints the kept cases. |
| Tests | `test_case_notes.py`, `test_video_pack.py`, `test_cold_open.py`, the status tests |
| Documents | ADR 0044, ARCHITECTURE §8 and §9, FR-81 and FR-82, ROADMAP status |

Changing the mark later:

- `made` to `video`: the next run writes the pack again and needs a passing sheet.
- `made` to `book_only`: the next run removes the files, as for any `book_only` case.
- `video` to `made`: the files stay as the last run wrote them.

The pack JSON does not change, and `format_version` stays 5. `book_only_remaining` still counts `book_only` cases only.

## Not doing

- No check that a `made` pack still matches the book. It records what the video used.
- No date or link to the video in the notes.
- The blank `cold_open/case-2.md` prefill stays on disk. Nothing reads it while case 2 is `made`.
- The fake-out rule (check 7) does not change.
