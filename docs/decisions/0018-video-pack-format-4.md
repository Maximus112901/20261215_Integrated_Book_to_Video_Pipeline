# ADR 0018: Read video pack format 4 and draw the pack's figures

- **Status:** Accepted (2026-12-08). The owner approved the plan before any code.
- **Size:** Decision (see `CLAUDE.md`). It reads a new version of a stored format, changes two domain rules and changes how characters are drawn.

## Context

The factory writes `format_version` 4 (its ADR 0040 and 0041). This project read formats 2 and 3, so it refused every new pack. Format 4 adds five suspects to each case pack, built from kit parts, with 8 poses and 9 expressions. The new detective rig has separate hands, legs, brows and mouths. The old thumbnail code cut brows out of the head, so it cannot draw that rig.

## Decision

1. **We read formats 2, 3 and 4.** Any other version is an error.
2. **The detective is shared, suspects are per case.** All case packs of a book must give the same detective.
3. **Figures are built from the SVG parts** (`domain/figure.py`, `infrastructure/figure_composer.py`). The composer reads only `path` elements with `M`, `L`, `Z` and a hex fill. It moves the coordinates itself and applies `recolour`.
4. **Sprite sheets are imported for reference only.** No video draws them.
5. **A suspect part is cleared** by `video_use = true` and by a `likeness_of` entry that the owner marked `unlike`.
6. **A format 4 case scene needs `video_use = true`**, or an entry in `config/art-approvals.toml` for exactly those bytes. A record that says `false` is never overridden. The file holds the owner's approvals of the case 1 and case 2 scenes (2026-12-08).
7. **Suspects get equal treatment.** Every card uses `stand`, `neutral` and one crop. The function that draws the cards does not receive the solution.
8. **The grey scene and the colour figures are never in one frame** (owner choice).
9. **No drawn dog for a format 4 book.** The dog appears only in the scene picture until the factory exports dog art.
10. **A correct hunch stays allowed** (owner choice). The detective bible does not change.

## Domain rule changes

| Rule | Change |
|---|---|
| Untrusted input | "video packs: 2 and 3" becomes "video packs: 2, 3 and 4" |
| Licence gate | Adds: a case scene of a format 4 pack needs `video_use`, or the owner's entry in `config/art-approvals.toml` |

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: compose from parts | Any pose and face, at any size. Matches the factory sheets | A second implementation of the factory's drawing rules |
| Cut pictures from the sprite sheets | No drawing code | Labels, white ground, one small size |
| Let PyMuPDF apply SVG transforms | Less code | Depends on a renderer's transform support, which we did not test |
| Keep the old drawn portraits | No work | The cards would not show the suspects the owner chose |

## What the sources do not establish

- [67] defines rotation about a point and the effect of nested transforms. It says nothing on cut-out figures.
- [68] warns that XML from untrusted sources can be abused. Our rule to accept only plain paths goes further and rests on our own choice.
- No source covers the licence rule, the approval file or the equal treatment of suspects.
- Only two sources are new. [64] to [66] apply as in ADR 0017.

## Consequences

- The composer matched the factory's sprite sheets for all 12 figures of cases 1 and 2, in 8 poses and 9 faces (checked 2026-12-08 by a one-off script, not by a test).
- A suspect with no cleared figure stops a themed render.
- The factory's likeness records cover the kit figures. No record in the pack covers a mixed head and body or a new colour.
- Format 2 rigs keep the old drawing code. Revisit when no imported book is format 2.

## References

[64] to [68] in `docs/REFERENCES.md`. See also ADR 0010, 0011, 0016 and 0017.
