# ADR 0019: Read video pack format 5

- **Status:** Accepted (2026-12-08). The owner approved the plan before any code.
- **Size:** Decision (see `CLAUDE.md`). It reads a new version of a stored format and changes the licence gate.

## Context

The factory writes `format_version` 5 (its ADR 0042). This project read formats 2 to 4, so it refused every new pack. Format 5 adds the companion dog as a rig, a colour room for a case with no figures in it, and a `video_use` flag on case pictures.

## Decision

1. **We read formats 2, 3, 4 and 5.** Any other version is an error (owner choice). Both imported books keep working.
2. **The dog is a figure with role `companion`.** All case packs of a book must give the same dog. It has no expressions, and we do not require any.
3. **For a format 5 case picture, the pack's `video_use: true` clears it for video** (owner choice). The record still needs `commercial_use` and, if it has a likeness result, `unlike`. A record that says `video_use = false` still refuses. Format 4 keeps `config/art-approvals.toml`.
4. **A picture with `video_use: false` is left out** with a note.
5. **A background is used as the factory's PNG.** Its SVG passes the gate first. The PNG must match the pack's `sha256` and be 1920x1080.
6. **A case with no background gets none.** It never gets the room of another case.
7. **`infrastructure/room_composer.py` places figures on a room.** The caller passes height, centre and floor line, because the pack gives none.
8. **Themed case screens use the room and the dog** (added the same day, as a Slice). The room is the case backdrop. The dog takes the places a case's recurring character has: the title card and two clue scenes. `room_behind_puzzles` and `dog_pose` in `config/video.toml` set this. ADR 0018 item 9 no longer applies to a format 5 book. Item 8 still holds.

## Domain rule changes

| Rule | Change |
|---|---|
| Untrusted input | The video pack versions become 2, 3, 4 and 5 |
| Licence gate | Adds: in a format 5 pack, `video_use = true` in the pack clears a case picture for video |

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: trust the pack flag | The owner approves once, in the factory | The permission rests on a file we do not verify against the approval itself |
| Keep the format 4 gate | The permission is read from a record or from the owner's file | The owner approves each new scene twice |
| Read the factory's `video/LICENCES.toml` approvals | Reads the real approval | The pack does not name that file for a case picture, so we would guess its path |
| Read format 5 only | Less code | The historical book (format 2) stops loading |

## What the sources do not establish

- [69] shows that a producer can state permissions to a consumer in data. The part read says nothing on whether the consumer may rely on them. No source supports decision 3. It is the owner's choice about the owner's own two projects.
- [65] asks for validation of partner data at a trust boundary. We validate the type of the flag, not its truth.
- [67] covers rotation about a point and nested transforms, not cut-out figures.
- No paper or standard covers a video approval record.

## Consequences

- A factory fault that writes `video_use: true` for an unapproved picture is not caught here.
- The background PNG has no licence entry of its own. Nothing proves that it was rendered from the cleared SVG.
- The composer matched the factory's sheet for all six dog poses (test `test_every_dog_pose_matches_the_sheet`).
- `tests/fixtures/dog_rig/` holds a copy of the dog art, its record and its sheet (about 570 KB).

## References

[64], [65], [67] and [69] in `docs/REFERENCES.md`. See also ADR 0017 and 0018.
