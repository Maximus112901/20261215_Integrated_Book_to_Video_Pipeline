# Plan: dog rig, video approvals and case backgrounds

Status: approved by the owner (16:9 backgrounds, owner signs each, video use on the Apache-2.0 tag). Date: 2026-12-08. Decision record: [ADR 0042](../decisions/0042-companion-rig-and-video-art.md).

The owner chose on 2026-12-08: a separate video licence file, backgrounds for cases 1 and 2 only, colour, an edit of each scene draft, and six dog poses.

## Stages
1. **Video records:** `designs/<slug>/video/LICENCES.toml`, approvals for ghost dog scenes 1 and 2, pack format 5.
2. **Dog rig:** dog part set, `poses.toml`, parts cut from the signed master, sprite sheet, `companion` in the pack.
3. **Backgrounds:** two colour vector pictures, 16:9, with a 1920x1080 PNG each in the pack.
4. **Documents:** ADR row in ARCHITECTURE §9, FR-81, the rig rule in CLAUDE.md, fixtures, skill and tool notes.

**Not doing:** a walk or a side view, dog expressions with names, the dog in posed scenes, figure positions in the pack, backgrounds for `book_only` cases, any change to the book, its export or its `interior/` and `companion/` folders.

## Image limits
- Dog: cut the signed master first, with no new picture. If a leg or the tail cannot be cut cleanly, make a new A-pose with at most 8 seeds and 2 prompt rounds.
- Backgrounds: at most 8 seeds and 3 prompt rounds for each of the 2 cases.
- A background fails if it has a person or an animal, any part of one, text or a logo, no open floor for the figures, a different room, a likeness to a known work or place, or a hint at the case solution.
- A pose fails if the sheet shows a gap or a stray shape at a joint. Fix the part, or drop the pose and report it.

## Acceptance criteria

| # | Criterion | Check | Judge |
|---|---|---|---|
| 1 | The dog rig passes its gate: dog parts, a record for each file, `video_use` true | tests, command | |
| 2 | The rest figure looks like the signed master | side by side picture | owner |
| 3 | Six poses compose with no gap at a joint | sheet on a loud background | owner |
| 4 | `video-pack` refuses an unsigned dog rig, or a rig cut from another master | tests | |
| 5 | A `video` case picture with no approval, or changed since it, stops `video-pack` with nothing written | tests | |
| 6 | Cases 1 and 2 each have a colour vector background with no person or animal | look at each picture | owner |
| 7 | A case pack holds only its own background and approval | tests, updated fixtures | |
| 8 | The ghost dog export stays current, and `interior/` and `companion/` do not change | `status`, `git status` | |
| 9 | A real `video-pack` run writes both packs with the dog and the backgrounds | command, look at the PNGs | owner |
| 10 | The gate passes | `uv run python scripts/check.py` | |

Criterion 9 needs the owner's records, so it can be checked only after they are signed.

## Owner gates that remain after the build
- Approve the dog sheet and the two backgrounds before any file goes into `puzzlebook/assets/` or `designs/`.
- Sign the likeness record on the dog's full figure and on each background. An agent never signs them.
- Give the format 5 fixtures and packs to the video project, and run its loader.
