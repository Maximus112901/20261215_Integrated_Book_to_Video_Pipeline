# ADR 0043: Cold open fact sheet per video case

Status: accepted (owner, 2026-12-10). Date: 2026-12-10. Requirement: FR-82. Amends [ADR 0038](0038-video-pack-format-3.md). Plan: [cold-open-facts](../briefs/cold-open-facts.md). Replaces P3 of Run 9 ([silhouette-prologue](../briefs/silhouette-prologue.md)).

## Context

Each video case gets a cold open: a short, wordless scene from the point of view of a hidden figure. The video project makes the pictures, camera, text and sound. It needs exact case facts that agree with the book (owner, 2026-12-10). The Run 9 spec planned a `cold-open.md` with a silhouette detail and a two-meaning line for the book prologue. The owner now wants a fact sheet only, in a fixed `FIELD: value` format that the video project parses.

The saved case holds the culprit, item, place, clues and story text. It holds no victim name, time, secret act or person seen leaving. Those facts must be added without changing a clue.

This is a **Decision**, as in ADR 0038: a second project reads a new file, and a new file appears that Claude drafts and the owner approves.

## Decision

- The source sheet is `designs/<slug>/cold_open/case-<n>.md`. Claude drafts it and the owner approves it, as with the case notes. A command `cold-open` writes the missing sheets for video cases, prefilled from the saved case, and checks every sheet. It never overwrites a sheet.
- `video-pack` checks the sheet of each video case and refuses the run when a sheet is missing or fails. It copies the sheet byte for byte to `out/<slug>/video_pack/case-<nnn>-cold-open.md`. The file goes with the case's other pack files: it is removed when the case becomes `book_only`.
- The pack JSON does not change, and `format_version` stays 5. `status` reports a case pack as out of date when its copied sheet differs from the source.
- The checks are listed in the plan. They compare the sheet with the solution, the suspects and the place clues. They also refuse gendered pronouns, production words and a trait only the POV figure has in the motive and reaction lines.
- Fake-outs are cases 2, 5, 8 and so on. That gives about 1 in 3, never case 1 and never two in a row. The pick counts all printed cases.
- VICTIM holds the victim's role only, as the case text gives it (owner, 2026-12-10). It must appear in the opening or reveal unless it is marked `(added)`.
- A fact that the case does not hold ends with `(added)`. An added fact must change no clue or answer. The owner checks this, because the code cannot.

The sheet enters no book and no prompt, so it changes no disclosure answer. Its text is model-written. Any disclosure that the video needs is the video project's concern.

## Alternatives rejected

- Fields in the case notes TOML. The video project wants the fixed text format, and one file that is both input and output is simpler to review.
- The sheet inside the case JSON. That changes the pack format for a reader that wants a separate text file.
- A reply door through `content/llm.py`. The sheet is not book content. A prompt and a stored item would add a migration for text that never prints.
- A seeded fake-out pick per book. It is harder to explain, and the fixed rule already meets the spacing rule.

## Trade-off accepted

- The checks are mechanical. They cannot tell if an added fact or a planted clue fits the story. The owner reviews each sheet.
- Silhouette traits must use the same words on every line. That makes the sheet stiffer to write, but it lets the code check the shared traits.
- The fake-out pattern repeats in every book, so a regular viewer could learn it.

## Sources and gaps

No outside source applies. The format is the owner's spec of 2026-12-10, and the file layout follows ADR 0038. No paper or standard covers this design.
