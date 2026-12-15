# Factory request: the book stays on the coat in the Auburn Curls rig

Paste everything below the line into a session of the Puzzle Book Factory project. Written for the agent or person who re-exports the rig. Found 2026-12-06, see the owner note in [ROADMAP](../../../docs/HISTORY.md#video-status-log). This tool never edits the pack art.

---

Task: fix a rig art defect in the character "Auburn Curls" (id `auburn-curls`). Then re-export the video pack.

## Background

- The video tool turns the 14 rig parts about their pivots from `assets.characters` in `video_pack.json`.
- In the full drawing (`character_full.svg`) the left hand holds a cream book. The colour is `#D9C7A3`.
- In the rig the book is part of `torso.svg`, not of `forearm_left.svg`.
- When the left arm moves away, the hand leaves and the book stays on the coat. The opening scene shows this.
- The viewbox is 0 0 1024 1536.

## Required change

Pick one option. Option A is preferred.

1. **Option A:** move the book into `forearm_left.svg`, so it follows the hand. Remove it from `torso.svg`. Fill the part of the coat that the book covered, so no hole shows when the arm moves away.
2. **Option B:** remove the book from `torso.svg` and from `character_full.svg`. The character holds no book.

Then:

1. Keep unchanged: part names, parents, z order, viewbox, pivots, swap groups and `format_version`.
2. Keep the rest pose the same. In option A, a frame of `character_full.svg` must not change in a way the owner can see.
3. Update each changed file's `sha256` in `assets.characters`. Keep or update the licence entries.
4. Re-export `video_pack.json` and `character_full.svg`.
5. Do not combine this with other art changes. The armpit fix in [factory-armpit-prompt.md](factory-armpit-prompt.md) is a separate request. Both may go in one export.

## Acceptance check

- Turn `arm_left` and `forearm_left` through their usual swing range, in 5 degree steps.
- Composite the parts in z order over a transparent background.
- In option A, the book moves with the hand at every angle, and no cream pixel stays on the torso at the book's old place.
- In option B, no `#D9C7A3` pixel remains in any part.
- Send the before and after frames at 0, +15 and -15 degrees.
