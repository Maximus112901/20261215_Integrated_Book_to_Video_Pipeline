# ADR 0036: Character rig sets in the video pack

Status: proposed. Date: 2026-12-06. Amends [ADR 0027](0027-video-pack-export.md) and [ADR 0034](0034-video-pack-format-2.md). Requirement: FR-81. Plan: the owner's plan file of 2026-12-06 (approved).

## Context
The video project animates the series character between puzzle rounds. It needs her as separate SVG parts: head, torso, arms, eye states and mouth states. The scene SVGs are flat, and the character folder holds only a colour master and grey poses. This is a **Decision** for four reasons:
- It adds a new kind of art, a set of parts split from a model-traced figure.
- It adds an optional key to a stored format that a second project reads.
- It adds two licence keys, `video_use` and `video_use_basis`.
- It adds a line to the domain rules about art.

## Decision
**Art.** One rig per series character, in `puzzlebook/assets/rigs/<character id>/`. It is outside `designs/` and `characters/` on purpose. The companion loader rejects unknown files, and the cover fingerprint hashes the design folder. Only `auburn-curls` gets a rig. The rig holds `character_full.svg`, one SVG per part, `rig.toml`, `LICENCES.toml` and `reference/rig-pose.png`.
- Method: one new neutral front A-pose from FLUX.2 klein 4B with `master.png` as the reference, at most 8 seeds and 3 prompt rounds. It is traced with the character's `colour_anchors`, then split into parts with the tool-only script `tools/image_art/split_rig.py` (`uv run --with shapely`). The app gets no dependency.
- Claude draws the hidden areas (infill), `eyes_closed` and three mouths by hand in the anchor colours. Those parts are `claude-drawn`. The traced parts are `model-traced`.
- The name "Auburn Curls" comes from the owner, because pack `haunted.v1` gives none. `rig.toml` records `name_source = "owner"`.

**Format.** `video_pack.json` gains an optional `assets.characters[]`, present only when the book's pack names a character that has a rig. `format_version` stays 2. Each entry has `id`, `name`, `name_source` (`"pack"` or `"owner"`), `viewbox`, `full` (`path`, `sha256`, `licence`) and `parts[]` sorted by `z`, then by `part`. Each part has `part`, `path`, `sha256`, `licence`, `pivot`, `parent`, `z`, `swap` and `rest`.
- `parent` forms one tree with one root. `pivot` is a point in `viewbox`.
- Parts with the same `swap` value are alternatives. Exactly one per group has `rest: true`. Without these two fields a reader would draw both eye states and all three mouths at once.
- Paths are relative to the project root, with forward slashes.

**Checks before writing.** Any failure stops the write. Nothing is repaired.
- Document checks, pure, in `video_pack_checks.py`: (1) every required part exists; (2) `viewbox` values are equal; (5) parents form one tree and each swap group has one rest part; (6) every pivot is inside the viewbox.
- File checks, in `puzzlebook/design/rig.py`, run by `write_video_pack`: (2) each SVG's `viewBox` equals the character's; (3) each sha256 matches and each licence file has an entry for its file; (4) `commercial_use` and `video_use` are true, and the likeness record on `character_full.svg` is signed by the owner; (7) the `<path>` elements of `character_full.svg` equal those of the `rest: true` parts in `z` order after whitespace normalisation. The allowed difference is **0 pixels**: the geometry is identical, so the app needs no rasteriser. A raster diff (pymupdf, 1024 px, at most 0.1% of pixels differ by more than 8/255) is a review step only.
- The existing SVG gate also runs: path elements only, no raster, no `<image>`. No part holds a background rectangle.

**Licence records.** The same `[[asset]]` and `[[asset.part]]` format as the character folder, with two new keys on every `[[asset]]`, read only by the rig loader: `video_use` (true or false) and `video_use_basis` (the licence text and access date it rests on). Hand-drawn parts are a second `[[asset.part]]` with `licence = "claude-drawn"`. `character_full.svg` has an `[asset.likeness]` record that **the owner signs**, because it is a new master drawing of a series character (ADR 0029). An agent never signs it. Each part record points to it.

**Domain rule.** One sentence in CLAUDE.md: a rig is art for the video pack only, needs a signed likeness record on its full figure, and the build refuses a rig whose licence is not `video_use = true`.

**Real books.** The ghost dog book gets `assets.characters` when `status` shows its export as current. The era book's pack names no character, so it gets no key, and nothing is written to its `out/`. Its pack must not change, because the book is published.

**Fixture.** `story.video_pack.json` gains an invented `test-figure` with circle and rectangle parts and made-up hashes. It is a contract change, and the video project copies it.

## Alternatives rejected
- **Each part from the image model.** Scale, colour and style drift between parts, and the parts need hand alignment. A likeness check per part is weak.
- **Draw the whole figure by script.** It is cheap, but it looks simpler than the traced scenes. The likeness check is still needed.
- **Store the rig in `designs/<slug>/` or `characters/`.** It breaks the companion loader or makes the ghost dog export read stale. A per-book copy would repeat one character.
- **Draw every part and leave the reader to pick eye and mouth states.** The reader cannot tell the rest pose from the alternatives.
- **A raster check with a tolerance in the app.** It needs a rasteriser in the app, and a tolerance hides a real difference.
- **A shapely dependency in the app.** Only the split script needs it.

## Trade-off accepted
- The video project must read a new optional block and the `swap` and `rest` rules. Its loader has not read one yet.
- Check 7 proves that the parts and the full figure share their paths. It does not prove that the figure looks right when parts move. The owner's review sheet judges that.
- The hand-drawn parts are not traced from the model, so the figure mixes two licence kinds.
- Two projects now depend on the fixture.
- The likeness record rests on the owner's own search for look-alikes. No tool can check it.

## Sources and gaps
[115] SVG 1.1: the `viewBox` maps a user-space rectangle to the viewport. [116] SVG 1.1: a `path` holds its outline in `d`. The page does not say that equal data gives equal geometry. That is our inference. [117] Spine User Guide: a bone hierarchy with a single root, and one visible attachment per slot. This is a loose analogue. The pages state no pivot and do not describe swapping eyes or mouths. [118] FLUX.2 klein 4B model card, read 2026-12-06: Apache-2.0, "available for commercial use". Responsible AI item 7 also names "Self-Hosted Commercial License Terms" and a Usage Policy. The card does not reconcile them with the Apache tag and does not say who owns outputs. [119] Apache-2.0: no clause on outputs. **Gap:** nothing read settles `video_use` for outputs. The builder must set `video_use = false` until the owner decides, and check 4 then stops the export. All pages were read through a fetch agent on 2026-12-06. The end of [116] was read only through a summary. No source covers 2D rig formats for a pack of this kind.
