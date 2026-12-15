# Factory request: armpit spikes in the Auburn Curls rig

Paste everything below the line into a session of the Puzzle Book Factory project. Written for the agent or person who re-exports the rig. Found 2026-12-06, see the owner note in [ROADMAP](../../../docs/HISTORY.md#video-status-log).

---

Task: fix a rig art defect in the character "Auburn Curls" (id `auburn-curls`). Then re-export the video pack.

## Background

- The video tool turns the 14 rig parts about their pivots from `assets.characters` in `video_pack.json`.
- When `arm_left` or `arm_right` turns, a double spike shows under the armpit. At rest the armpit looks right: one dark wedge between the sleeve and the coat.
- The viewbox is 0 0 1024 1536.

## Cause (checked by rendering the parts and by compositing them offline)

- `torso.svg` has a fixed armpit notch. At row y=590 the torso is opaque only up to x=627. At row y=620 only up to x=614.
- `arm_left.svg` has a vertical inner edge at x=608 from y=447 to y=590. Below that it ends in a sharp inner tip near (611, 638).
- At rest the tip of the arm and the tip of the notch line up, so you see one wedge.
- When the arm turns about its pivot (652, 450), the arm tip moves sideways and the notch tip stays. You see two spikes. The tip moves about 16 art units at 5 degrees.
- With the swing near 0 degrees, one clean wedge shows. The pivots are in the shoulder, so they are not the cause.
- The left side was measured in numbers. The right side shows the same spike in rendered frames, so assume `arm_right` has the same fault and check it.
- `forearm_left` and `forearm_right` add only small nicks at the elbow. They are not part of this task.

## Required change

1. Make the visible armpit wedge come from one part only. The notch edge and the arm tip must not both draw it.
   - Option A (preferred): extend `torso.svg` so the coat continues under the sleeve down to the arm tip. The arm's inner edge alone forms the wedge.
   - Option B: trim the sharp inner tip of each arm part so it does not extend below the torso notch.
2. Do the same on both sides.
3. Keep the rest pose the same. A frame of `character_full.svg` must not change in a way the owner can see.
4. Keep unchanged: part names, parents, z order, viewbox, pivots, swap groups and `format_version`.
5. Update each changed file's `sha256` in `assets.characters`. Keep or update the licence entries. Re-export `video_pack.json` and `character_full.svg`.

## Acceptance check

- Turn each arm part by +5 and -5 degrees about its pivot. Keep the forearm at rest.
- Composite the parts in z order over a transparent background.
- At both angles, no pixel next to the armpit that is covered at rest may become transparent, apart from the arm's own wedge edge. You must see no second spike.
- Send the before and after frames at +5 and -5 degrees for both sides.

## Context on the video tool side

The tool's upper-arm swing was cut from 5 to 1 degree to hide the spikes, and a test holds it at 1.5 degrees or less. When the fixed pack arrives, the owner imports it with `import-book --force` and the swing goes back up.
