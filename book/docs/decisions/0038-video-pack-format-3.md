# ADR 0038: Video pack format 3, one pack per video case

Status: accepted (owner, 2026-12-07). Date: 2026-12-07. Amends [ADR 0027](0027-video-pack-export.md), [ADR 0034](0034-video-pack-format-2.md) and [ADR 0036](0036-character-rigs-in-video-pack.md). Requirement: FR-81. Plan: [video-pack-format-3](../briefs/video-pack-format-3.md).

## Context
The video project sent its needs list on 2026-12-07. It makes one video per case. It guesses settings and suspect looks, and it cannot link to the book. The owner wants half of the cases kept for the book. This is a **Decision**: a stored format that a second project reads changes, a new owner-edited file appears, and the per-book artifacts rule in CLAUDE.md changes.

## Decision
- `format_version` is 3. A book with cases gets one pack per case marked `video`, in `out/<slug>/video_pack/`. A book with no cases keeps one `video_pack.json`.
- A case pack holds nothing of another case. Of the finale it keeps only the `detective` name and the `prologue` (owner's choice). The rest of the finale and its outline tell the other cases and the final phrase.
- The owner marks each case `video` or `book_only` in `designs/<slug>/case_notes/case-<n>.toml` (TOML [126]). At most half may be `video`. An unmarked case stops the command.
- The same file holds the owner's notes. The tool prefills only what the saved case holds. The notes enter no prompt and no book, so they change no disclosure answer.
- `amazon_url` comes from the ASIN of `mark-published`. No ASIN, no pack. `series_line` is stored in `assets/characters/<id>/series.toml`.
- Each pack records hashes of the export it describes, and `status` compares them.
- Each case picture is also rendered to a 1920x1080 PNG with Edge (ADR 0015) [127] [128]. The whole picture is kept, with white bands at the sides, because the scenes are 4:3.
- Checks run before anything is written, and nothing is repaired [108].

## Alternatives rejected
- One pack per book with all cases. A `book_only` case would reach the video project.
- Marks and notes in the database. It needs a migration, and the owner would edit them through new commands.
- Notes in `out/<slug>/`. A new export or pack could overwrite the owner's text.
- The series line in `character.toml` or in the story pack. The first makes the ghost dog export out of date, and a used pack is never edited.
- Crop the 4:3 scene to 16:9. It removes a quarter of the height.
- Leave the finale out, or keep it whole. The first drops the video's introduction, and the second spoils the book.

## Trade-off accepted
- A format 2 reader cannot read a new pack. Existing format 2 packs stay on disk, out of date.
- The era book and the ghost dog book get no new pack until the owner adds an ASIN, notes and marks.
- The command deletes pack files of a case that is no longer `video`, and those of a `book_only` case even when it then refuses. A copy already given away stays given away.
- The kept `prologue` can name another case's setting. The ghost dog prologue names the first case's theatre.
- PNG bytes can differ between Edge versions, so a real pack is not byte-stable across an update.
- `designs/<slug>/case_notes/` sits in the design folder. The cover-folder test must ignore it.

## Sources and gaps
[126] TOML v1.0.0: UTF-8, no duplicate keys. [127] YouTube Help: 16:9 and 1920x1080. It advises against padding in a video file. That argues against the bands if the video project uses the picture as a whole frame. [128] Chrome Headless reference: `--screenshot` and `--window-size`. It is about Chrome, not Edge, and no official page documents these flags for Edge (ADR 0015). [108] RFC 9413 covers refusing bad input. [82] covers the JSON.

**Gaps.** No page that we opened states the form `amazon.com/dp/<ASIN>`: the KDP help topic that a search named returned 404 on 2026-12-07. The owner must open one real link. No paper or standard covers a pack for a video pipeline. The licence records of the case pictures have no `video_use` key (only the rig has one, ADR 0036). The packs have given these SVG files to the video project since format 1.
