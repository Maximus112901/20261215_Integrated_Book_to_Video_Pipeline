# ADR 0041: Kit groups and rounded joints

Status: accepted (owner, 2026-12-08). Date: 2026-12-08. Amends [ADR 0040](0040-sprite-sheets-suspect-kit-posed-scenes.md). Requirements: FR-81.

## Context
The owner saw two faults in the candidate art. Bent joints showed notches and knobs. The kit put any head on any body, so some suspects looked wrong. The second fix narrows a domain rule: the owner signed a sheet of "every head on every body". That makes this a **Decision**.

## Decision
- **Groups.** `kit.toml` puts each figure in `male` or `female`, exactly once. A suspect takes head and body from one group. Another pair stops `video-pack` and `pose_scene.py`.
- **Sheet.** The owner signs a sheet of every allowed pair. The sheet records the groups, so a changed group voids the signature.
- **Joints.** `split_rig.py` gives the parts at a joint a circle centred on the pivot, as wide as the limb there. A circle looks the same at any turn.
- **Sleeves.** An arm keeps its drawn outline, wrapped with its round ends, so a bite in an edge is filled. The cuff stays as drawn. A hand sits under it, with a half circle behind the wrist that shows nothing at rest.
- **Licence.** A part shaped on joints read off the model picture stays `model-traced`.

The video pack stays format 4: a suspect's entry does not change. No kit is installed yet, so no stored file needs a migration.

## Alternatives rejected
- A sheet of all 16 pairs with only 8 usable. The owner would sign pairs that no suspect can be.
- Traced sleeve art laid over the circles as cut. The cuts carried slivers of the body, which showed as spikes under a raised arm.
- Plain tapered arms with no drawn outline. Built first; the owner wants the drawn sleeve.
- A group for each head or body part. The kit swaps whole heads and whole bodies, so a figure's group is enough.

## Trade-off accepted
- Each group has 2 heads, 2 bodies and 4 colours: 16 looks. A book with 30 suspects repeats faces often. More kit figures would fix this.
- A wrapped outline is straighter than the drawing where a sleeve curves inward.

## Sources and gaps
No source bears on the group rule. It rests on the owner's preference. The joint circle is plain geometry. [135] covers moving a drawn figure by parts and joints, and says nothing on the shape of a cut end.
