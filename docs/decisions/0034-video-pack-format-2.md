# ADR 0034: Video pack format 2 carries the case fields

Status: accepted. Date: 2026-12-05. Amends [ADR 0027](0027-video-pack-export.md). Requirement: FR-81. Plan: [video-pack-format-2](../briefs/video-pack-format-2.md).

## Context
The video project (kdp_longform) makes videos from case file books. For each puzzle it needs the mystery number, the missing word and the clue sentence. Format 1 holds none of them per puzzle. This is a **Decision** because a stored format that a second project reads changes. It also changes when `video-pack` may write a pack.

The owner passed the video project the proposed format 2 and brought its answers back on 2026-12-05. It accepted the format and listed the rules of its loader.

The historical book is published and its export is out of date, because its cover design folder changed after the export. `video-pack` refuses it. A new export would write a cover that differs from the published one.

## Decision
**Format**
- `format_version` is 2 in every pack.
- Each `puzzles[]` entry of type `casefile` gains `mystery` (the `position` of its entry in `story.cases[]`), `missing_word` and `clue`. `wordsearch` entries gain nothing. `story` and `assets` keep their shape.
- The values come from the `BookSpec` that the build uses. One puzzle has one `missing_word` and one `clue` for all its grids.
- The pack gains no `assets.characters[]` and no `mystery` key on `case_art`.

**Checks before writing** (the rules are listed in the plan)
- A new pure module, `puzzlebook/video_pack_checks.py`, checks the finished document. A failure writes nothing. Nothing is repaired.
- Where the video project's rule and ours differ, the pack must pass both.

**A published book with a changed cover** (the video project's option C)
- `video-pack` also accepts a book when all three are true:
  1. The book has a publish record.
  2. The saved cover would not be rebuilt (`cover_change` gives a cause).
  3. Every other part that `status` compares still matches the export.
- `assets.cover_pdf` then has the path and sha256 of the `cover.pdf` on disk, and `licence` is null.
- The pack omits `cover_art`.
- `case_art` stays, because the interior art record still equals the exported one.
- The command prints that it used this path, and why.
- `status` does not change. An unpublished book with a stale export is still refused.

**Fixtures**
- `small.video_pack.json` (plain, format 2) and `story.video_pack.json` (new: invented story, narrative, 2 mysteries) in `tests/fixtures/video_pack/` are byte-exact. The video project copies them. A change to either is a contract change.

This answers open question 3 of ADR 0027. It answers open question 1 only for the three fields. `clue_cells`, the final-puzzle boxes and open question 2 stay open.

## Alternatives rejected
- Stay at format 1 and add the keys. The video project requires keys that old packs lack, so a reader must tell the two apart.
- Let the video project derive the fields from `story`. It would repeat the build's order and clue rendering.
- Export the historical book again, to another folder or from a database copy. The path and sha256 of `cover_pdf` would not match, and the video project's import fails. An export to another folder also adds an event to the real provenance log.
- Make no pack for the historical book. The video project then cannot use it.
- Accept any stale export of a published book. Changed lists or cases would then describe a book that was never printed.
- Trust the reply checks of ADR 0019 and add none. Saved content can predate a rule.

## Trade-off accepted
- A format 1 reader cannot read a new pack.
- Several checks repeat the reply door's checks and the video project's loader. All must change together.
- **Nothing stores a hash of the published `cover.pdf`.** The pack describes the file on disk. The tool cannot prove that KDP received that file. The owner must confirm it. For the historical book, the file is dated 2026-11-28, before the recorded submission on 2026-12-02.
- A pack for such a book names no cover art and no cover licence.
- The byte-exact fixtures show that output changed, not that it is correct [110]. The checks and their tests carry correctness.

## Sources and gaps
[108] RFC 9413, an Informational IAB document: "ignoring faulty or ambiguous input is almost always the incorrect solution to the problem", and it describes choosing fatal errors over recovery. It writes about Internet protocols, not a file shared by two local programs. [109] Semantic Versioning 2.0.0: a backward incompatible change to a public API raises the major number, and new compatible functionality raises the minor one. This argues partly against the new number, because the keys are additive for a reader that ignores unknown keys. `format_version` is a single integer, and the video project requires the new keys. [110] A 2026 preprint on snapshot tests in Jest projects: they detect differences without verifying that the current state is correct. It studies another test tool. [80] and [82] (ADR 0027) still cover the JSON output. No source covers the rule for a published book. [108] to [110] were read through a fetch agent on 2026-12-05, [110] only in part.
