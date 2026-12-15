# ADR 0044: A `made` mark for cases whose video exists

Status: accepted (owner, 2026-12-10). Date: 2026-12-10. Requirements: FR-81, FR-82. Amends [ADR 0038](0038-video-pack-format-3.md) and [ADR 0043](0043-cold-open-fact-sheet.md). Plan: [made-case-mark](../briefs/made-case-mark.md).

## Context

A case note marks a case `video` or `book_only` (ADR 0038). `video-pack` writes every `video` case again on each run. Since ADR 0043, each run also needs a passing cold open sheet for every `video` case, or it writes nothing.

The owner has made videos of ghost dog cases 1 and 2 from their earlier packs (owner, 2026-12-10). Those cases need no cold open and no new pack. Case 2 is a fake-out, and its clues keep all four innocent suspects away from the crime scene, so no sheet for it can pass. While case 2 stays `video`, no other case can get a pack.

This is a **Decision**: it changes the marks that ADR 0038 defines and the scope of the check in ADR 0043.

## Decision

- A case note may say `use = "made"`. It means the case's video exists, so its pack stays as it is.
- `video-pack` writes no pack for a `made` case and does not check its sheet. It neither rewrites nor removes the case's files in the pack folder.
- A `made` case counts as a video case for the limit of at most half the cases.
- `status` never calls a `made` case's pack out of date or missing.
- `cold-open` writes no sheet for a `made` case and does not check its sheet.
- The pack format does not change.

## Alternatives rejected

- Mark a made case `book_only`. That deletes the files the video came from, and it records something that is not true.
- Relax check 7 for fake-outs. That is a separate story question, and it would still re-pack videos that are done.
- A `--case` option for `video-pack`. It leaves `status` calling done packs out of date, and every run needs the right option.

## Trade-off accepted

- A `made` pack can fall behind the book. For example, a later re-export or a new rig does not reach it. That is intended: the pack records what the video used.
- The owner sets the mark by hand. The tool cannot tell whether a video exists.

## Sources and gaps

No outside source applies. This is a state of the owner's own files, and the design follows ADR 0038 and ADR 0043. No paper or standard covers it.
