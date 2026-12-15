# ADR 0040: Posed rigs, a suspect kit and posed case scenes

Status: accepted (owner, 2026-12-07). Date: 2026-12-07. Amends [ADR 0029](0029-series-character-and-case-scenes.md), [ADR 0036](0036-character-rigs-in-video-pack.md) and [ADR 0038](0038-video-pack-format-3.md). Requirements: FR-43, FR-81. Plan: [sprite-sheets](../briefs/sprite-sheets.md).

## Context
The owner wants many poses and common facial expressions for the detective and the suspects, more dynamic case scenes, and all of it in the video pack. Today one rig exists: 14 parts, 2 eye states, 3 mouth states, no brows, no hands of its own. Suspects exist only as names and blank notes. A book has about 30 suspects. This is a **Decision**: a stored format that a second project reads changes, and a domain rule changes.

## Decision
- **Poses and expressions are data, not drawings.** `assets/rigs/poses.toml` gives joint angles and hand states. `assets/rigs/expressions.toml` gives an eye, brow and mouth state. Every rig uses the same part names, so one file serves all.
- **The detective rig gets finer parts:** hands, upper and lower legs, feet and brows. Hands, eyes, brows and mouths are swap parts.
- **Suspects come from a kit** in `assets/rigs/kit/`: a few base figures whose heads and bodies share one neck pivot, plus colour variants. A suspect is a choice of body, head and colours, saved as optional keys in the owner's case notes.
- **Art method** as in ADR 0036: a neutral front A-pose from the local model, traced and split. Claude draws infill, hands, eyes, brows and mouths in anchor colours.
- **Composer.** A pure module turns the joint angles into new path coordinates. It adds no dependency and writes no `transform`.
- **Video pack format 4.** `assets.characters[]` also holds the suspects of that case, with poses and expressions. `video-pack` renders one sprite sheet PNG per figure with Edge (ADR 0015).
- **Posed scenes** for new books: a tool composes posed figures over a drawn background in the six greys, into `scene-<n>.svg`. The scene gate, the likeness record (ADR 0030) and the images disclosure stay as they are. Model scenes stay available.
- **Spoiler rule.** The pack and the scenes give no suspect a pose or expression that the others cannot have.
- **Domain rule.** "A rig is art for the video pack only" becomes "for the video pack and the case scenes of a book that is not yet published or submitted".

## Alternatives rejected
- One model picture for each pose. The figure drifts between pictures, and each needs its own likeness check.
- One rig per suspect. About 30 figures to draw and sign for each book (owner chose the kit).
- Pose SVG files in the repository. The full detective figure alone is 485 KB for each pose.
- Replace model scenes with posed scenes. The owner keeps both.

## Trade-off accepted
- Front view only. Turning joints gives a wave or a point. It does not give a crouch, a profile or a walk.
- Posed figures may look stiffer than model scenes. ADR 0029 saw this with a hand-built figure.
- Kit suspects can look related.
- The detective's full figure changes, so the owner signs it again.
- A format 3 reader cannot read format 4. The video project has not yet read format 3.

## Sources and gaps
[134] Ekman 1992: reports evidence for a distinct universal expression for anger, fear, enjoyment, sadness and disgust, and weaker evidence for surprise. Pages 169, 175 and 176 were read. It gives no support for "thinking" or "suspicious". Those are our own choice. [135] Smith et al.: animates a single drawn figure by body part groups and joints, with a draw order for parts. It warns that not every limb motion works on a flat plane (read in part, through a mirror). It is an analogue: it deforms a mesh, and we turn cut parts. [136] Spine User Guide: skins build a character from separate pieces on one skeleton. [137] SVG 1.1: rotation about a point, and nested transforms. [118] FLUX.2 klein 4B card: says nothing on who owns outputs.

**Gaps.** A paper that may argue against reading emotion from face shapes alone could not be opened, so it is not cited. No source covers the pose list, the kit size or the likeness records. Nothing read shows that a posed scene prints well.
