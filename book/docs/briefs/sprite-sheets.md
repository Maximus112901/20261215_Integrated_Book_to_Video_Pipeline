# Plan: Run 7, sprite sheets and posed scenes

Status: approved by the owner. Likeness: the kit is signed once. Views: front only. Suspects: invented samples. Video use: on the Apache-2.0 tag. Date: 2026-12-07. Decision record: [ADR 0040](../decisions/0040-sprite-sheets-suspect-kit-posed-scenes.md).

## Stages
1. **Detective** (C1, C1b): finer rig parts, 8 poses, 9 expressions, composer, video pack format 4, sprite sheets.
2. **Suspect kit** (C2): 4 base figures, kit choice in the case notes, suspects in the case packs.
3. **Posed scenes** (C3): composer tool for `scene-<n>.svg`, on a scratch book only.

Poses: stand, wave, point, think, shrug, present, hands on hips, startled.
Expressions: neutral, happy, sad, angry, surprised, scared, disgusted, thinking, suspicious.

**Not doing:** side or back views, crouch or walk, animation, rigs on covers, any change to a published or submitted book.

## Image limits
- At most 8 seeds and 3 prompt rounds for each of the 4 kit figures. The detective needs no new model picture.
- A picture fails if it has: text or a logo, a wrong number of limbs, arms that touch the body, a view that is not front, or a likeness to a known character or a real person.
- A pose fails if the sheet shows a gap or a stray shape at a joint. Fix the part, or drop the pose and report it.
- An expression fails if Claude cannot name it from the face alone at 160 px.

## Acceptance criteria

| # | Criterion | Check | Judge |
|---|---|---|---|
| 1 | The detective rig has hands, upper and lower legs, feet and brows, and passes `load_rig` | tests, command | |
| 2 | 8 poses compose with no gap at a joint | sprite sheet on a loud background | owner |
| 3 | 9 expressions are distinct and readable | sheet of faces | owner |
| 4 | The composer is deterministic and refuses unknown parts, states and path commands | tests | |
| 5 | The kit makes at least 5 visibly different suspects from the 4 figures | sheet of suspects | owner |
| 6 | A suspect choice that is missing or unknown stops `video-pack`, and nothing is written | tests | |
| 7 | Format 4 packs hold the figures, poses and expressions, and a case pack holds only its own suspects | tests, updated fixtures | |
| 8 | `video-pack` renders the sprite sheets on a scratch copy of a book | command, look at the PNGs | owner |
| 9 | One scratch book page shows a posed scene: six greys, no raster, same page count, face readable | `check_pdf.py`, rendered page | owner |
| 10 | Published and submitted books and the real `out/` are unchanged | `git status`, `status` | |
| 11 | The gate passes | `uv run python scripts/check.py` | |

## Owner gates that remain after the build
- Approve the art sheets before any file goes into `puzzlebook/assets/`.
- Sign the likeness records. An agent never signs them.
- Give the new fixtures to the video project and run its loader.
- No Print Previewer or printed proof check of a posed scene exists until a real book uses one.
