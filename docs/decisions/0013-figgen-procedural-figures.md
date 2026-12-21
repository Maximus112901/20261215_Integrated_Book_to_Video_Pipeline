# ADR 0013: figgen, a CPU-only procedural figure generator

- **Status:** Accepted (2026-12-21) by the owner's go-ahead on the plan. Phases 0 to 5 are built. The detective's rigs are regenerated to the reference proportions and wait for the owner's likeness record.
- **Size:** Slice. No new dependency, no outside call and no stored-format change: it writes the existing `rig.toml` shape later, and SVG now. It becomes a Decision if a phase needs a rasteriser or a dependency that the video package does not already have.
- **Replaces:** nothing. It sits beside the traced rigs.

## Context

The rigs in `assets/rigs/` were made with a GPU image model (FLUX, traced and cut into parts). That cannot run in a cloud session, which has no GPU. The rigs also take only front-view joint turns on an A-pose figure (8 poses in `poses.toml`). A sitting figure, a figure seen from behind, a 3/4 point or a held prop came only from the image model, and those frames drifted from one to the next.

## Decision

1. **A generator in `scripts/figgen/`, pure standard library, deterministic.** A character spec in TOML (proportions in head-heights, palette, hair, outfit, features) and a pose (joint turns, the rigs' own conventions) give flat SVG with no outlines, as in the kit. Same spec, pose and seed give the same bytes. The spec is parsed strictly: an unknown or missing key is an error.
2. **It reads the shared `assets/rigs/poses.toml` and the same expression names**, so a pose added there reaches both the traced rigs and the generated ones.
3. **PNG preview uses PyMuPDF, imported only when asked.** The video package already depends on it, so nothing is added. It ignores nested `<svg>` viewports, so sheets use clip paths and transforms.
4. **Output goes to `build/figgen/` (git-ignored) until a phase writes a rig.** It never writes into an existing rig folder, because a changed file voids its signed likeness record.
5. **The generated detective is a new character beside the traced one**, `auburn-curls-gen`, not a replacement. The traced one keeps the owner's likeness record.
6. **Licence.** Generated art is `claude-drawn` and needs a `LICENCES.toml` entry. A new character master needs the owner's likeness record, proposed through `factory approve` (kind `likeness`) and never signed by an agent (AGENTS.md; ADR 0003).

## Phases

| Phase | Result | Status |
|---|---|---|
| 0 | Spec, skeleton, limb geometry, flat figure, sheet, PNG preview | Built. About 0.2 s per figure with PNGs. |
| 1 | The 8 existing poses with hand states; parts and `rig.toml` export; all 9 faces | Built. `--rig` writes `<id>/` with 33 part SVGs, `character_full.svg`, `rig.toml`, `LICENCES.toml` |
| 2 | Sit, back view, 3/4 point, hold, walk cycle | Built. Views `side`, `back`, `three_quarter` (`--views`); side poses in `scripts/figgen/poses/side.toml`; walk is 8 frames. The hold pose has a closed hand and no prop yet |
| 3 | Props with named anchors (lantern, desk, chair, papers) | Built. `props.py` has a lantern, magnifier, mug, key, held sheet, papers, desk and chair. `--hold lantern@right` adds a held prop to a rig; `--scene` draws a seated figure at a desk and a props sheet |
| 4 | Sprite atlas PNG and manifest; `assets_index.py` support | Built. `--atlas` writes `<id>-<view>-atlas.png` and `.json`; with `--rig` they go into the rig folder as `atlas.png` and `atlas.json` |
| 5 | More hair, outfits and features; the detective and suspect specs; the owner's likeness question | Built. Hair `short`, `curly`, `curly_long`, `long`, `bun`, `bald`; outfits `jacket`, `sweater`, `coat`, `dress` (a coat or dress has a `skirt` part that follows the thighs); features `moustache`, `glasses`, `gloves`, `bag` (gloves, bag and optional `frames` need a palette colour). Specs: `auburn-curls-gen` (beside the traced `auburn-curls`), `suspect-bun-dress`, `suspect-bald-sweater`. `--install` writes rigs into `assets/rigs/` and refuses an existing folder; `--regenerate` rewrites only a rig that figgen generated |
| 7 | A script-to-spec prompt and a strict reply door | Built. `scripts/figgen_from_script.py prompt` renders the characters of a story (`suspects`: name and trait) and the allowed vocabulary into one prompt; `ingest` checks a reply and writes `<id>.toml` plus `<id>.provenance.json` to `build/figgen/specs/`. The app makes no model call: Claude Code or an outside chatbot writes the reply |

## Views and their poses (Phase 2)

Each view is its own rig (`<id>`, `<id>-side`, `<id>-back`, `<id>-three-quarter`) with the front rig's part names and swap groups. The side view faces right with a near (right) and far (left) limb, a profile head and one eye; a positive turn swings a limb back and a negative one forward. The back view is the front rig mirrored, with hair for a face, and its poses are the shared ones with every turn negated. The three-quarter view is the front body with a turned head (face slid and narrowed, a nose). A pose may also carry `drop_thighs` (a seated figure falls one thigh so the shins reach the floor), `flat_feet` (each sole stays level) and `shift`; `facing = "left"` mirrors the figure. A non-front rig folder holds its own `poses.toml`, as a dog rig does, and the shared `assets/rigs/poses.toml` is untouched, so toon2d's `rigactor` does not know these poses yet.

## Props (Phase 3)

A prop is a small flat drawing with named anchors (`grip`, `base`, `seat`, `surface_left`). A held prop (`name@right` or `name@left`) becomes a part of the forearm, `prop_<name>_<side>`, with its grip in the palm and its length along the arm, so it follows every pose. A prop with `level = true` (lantern, mug) is counter-turned by the sum of its ancestors' turns, so it hangs upright whatever the arm does; `rig.toml` records this as `level = true`. The desk scene computes the chair seat from the posed hips (`seat = hip + thigh radius`) and the desk top from the posed wrists (`top = wrist + hand radius`), so a taller or shorter figure gets a matching chair and desk. The scene is a review picture and is not written as an asset. A prop file is listed in the rig's `LICENCES.toml` like every other part.

Known weaknesses of Phase 3: toon2d's `rigactor` ignores `level`, so a lantern held in a rig would tilt with the arm there; props are drawn at one size and are small next to the figure; the scene has one layout; the desk and chair are side-view only.

## Sprite atlas (Phase 4)

`--atlas` draws every pose of a view (times `--expressions`, default neutral) once, on one fixed canvas, into one transparent PNG (frames 256 x 352 px at the default `--atlas-scale 0.25`, 2 px apart), and writes a JSON manifest: `format = "figgen-atlas"`, `version = 1`, the image name and size, the frame size, one `ground` point (where the feet touch, the same in every frame, so frames swap without the figure jumping), and per frame its `rect`, `pose`, `expression`, `ground` and `anchors` (head, both wrists and any held prop, in frame pixels, moved by the pose's `shift` and `drop_thighs` and mirrored for `facing = "left"`). Poses named `name_1`, `name_2` ... form an animation (`walk`, 8 frames, 8 fps, looping). `load_manifest` reads it strictly: an unknown key, a frame outside the image or of another size, two frames that overlap, a malformed point or an animation naming a missing frame is an error. In a rig folder the PNG is art and has a `LICENCES.toml` entry; the JSON is data and has none. `scripts/assets_index.py` shows an atlas manifest as a card (frame count and animations) and marks the full figure of a `claude-drawn` rig as "likeness not signed" until the owner signs. Tests check the manifest against the pixels: the feet of `stand` touch the ground point, every anchor lands on a drawn pixel, and a raised hand is above the head.

Known weaknesses of Phase 4: the atlas is raster at one scale (a larger scale is a new build); there is no trimming or rotation of frames, so it is not a tight pack; frames are not premultiplied or checked in an engine; and no video or game tool reads the manifest yet.

## toon2d cast (Phase 6)

toon2d draws its own big-headed, ink-outlined people from an archetype dict, with a fixed body, a fixed list of hair styles, hats and costume parts, and an engine that is a spike the owner has not yet decided (ADR 0029). `scripts/figgen/toon.py` turns a spec into that dict (colours, hair name, costume parts, `width`, glasses, moustache, gloves, bag); `figgen_cast.py` in the engine draws the new names through small registries added to `character.py` (`cast-hooks.patch`) and registers `fg-<spec id>` for every spec. A storyboard can use that name as a `type`. The same TOML therefore makes the kit-style rig and the toon2d cast member. The toon2d figure is code drawn, so no rig file is read and `rigactor`'s licence and likeness gate does not apply; say so if you want a signed record anyway. `cast_atlas.py` writes a sprite atlas of such a figure in the same manifest format as the rig atlases. Limits: the body proportions are toon2d's and a spec's `proportions` do not reach it; the atlas has a head anchor only; only stills and an atlas were produced, no video.

## Proportions from the reference sheets (Phase 5)

The first Phase 5 figures used a generic 7-head build and did not look like the reference sheets. `scripts/figgen/measure.py` reads a traced rig's pivots and the bounding boxes of its parts (numbers only, never outlines) and gives each landmark as a fraction of the figure's height. The four kit figures average: head 0.19, hip joint 0.58, knee 0.755, upper arm 0.125. The AI detective sheet, measured from its first panel, is a different build: head with hair 0.25, coat hem 0.72, legs the bottom 0.27. `skeleton.DEFAULTS` holds the kit mean, and a spec's optional `[proportions]` table (`head`, `shoulder`, `hip`, `knee`, `hem`, `skirt`, fractions of the height) overrides it, as `auburn-curls-gen` does. Figures are about 1250 canvas units tall (`height_heads` is that height in 150 unit steps), like the traced rigs. The head is drawn at a nominal 150 unit size and scaled about the neck pivot by `head_scale`, so every head, hair and face routine works at any head size; the scale is baked into the part SVGs, so an exported rig needs no new field.

Known gaps of the fit: the limb thickness and hand size do not scale with the figure; shoulder width is still `shoulder_heads` in sevenths of the height, not measured; the reference sheets are an AI picture and three kit sheets, so only their proportions were used, not their shapes.

## Characters and the likeness record (Phase 5)

`auburn-curls-gen` takes the traced detective's palette (curly long hair, coat, red gloves, bag, round glasses) and the reference sheet's build, and is installed as `assets/rigs/auburn-curls-gen/` (front) plus `-side`, `-back` and `-three-quarter`, each with an atlas. A rig's likeness record belongs to its exact pictures, so regenerating one drops it (`detective-gen-1` was voided by the proportion fit) and the owner is asked again. `--install` never overwrites a folder; `--regenerate` rewrites only one whose licence file says figgen generated it. The two suspect specs are samples, not installed.

Known weaknesses of Phase 5: the coat and dress are one flared shape with no sleeves or folds; the figures are still stiffer than the traced art; and `rigactor` has not loaded a generated rig.

## Script to spec (Phase 7)

Same rules as the book's reply door. The prompt holds only the story's own character text and the
allowed values. A reply is untrusted: one bare JSON array of `{name, basis, spec}`, no code fence,
names equal to the asked list in order, every spec through `parse_spec`, `spec.id` equal to the
name's slug. Any failure is a refusal, never a repair, and nothing is written. A written spec carries
a provenance file (story, character, drafter, date) and the note that it is AI-generated and not
reviewed by the owner, so disclosure stays "yes". An existing spec is never overwritten. Specs
written to `build/figgen/specs/` reach toon2d through `FIGGEN_SPEC_DIRS`. Tried on the Tidewater test
story: three suspects drafted by Claude Code, ingested, drawn in both styles. Seen: toon2d `long`
hair first drew as a wide hood that hid the torso (Marla); it is now two side locks round the head with the neck open, checked by eye on the sheet. Hair `short` still reads as a grey cap.

## Scope: the video side only

The owner put the book aside for the mobile phase. A generated rig targets the video's licence gate (`commercial_use`, `video_use`, the owner's likeness record). The book's `load_rig` is **not** satisfied and was not changed: it wants `character_full.svg` to be `model-traced`, parts of only `<path>` with absolute `M L C Q Z H V`, no stroke and no `moustache` part. Using a generated rig in a book case scene would be a Slice that amends that gate.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: parametric skeleton and limbs in pure Python | CPU only, deterministic, reviewable, poses are data | Stiffer and more generic than traced art |
| An image model in the cloud | Richer art | Needs a GPU; frames drift |
| Hand-written SVG per pose | Full control | Does not scale to poses, outfits and characters |
| Add skia or cairosvg | Better raster | A dependency, so a Decision |

## What the sources do not establish

No outside sources were read: the design uses no new dependency and no outside call. The look is only judged by eye. Phase 0's figures are visibly stiffer than the traced kit (square shoulders, tube limbs, plain hands). Whether a coat, curly hair and sitting poses can reach the traced rigs' quality is not yet shown. A back view and a 3/4 view are flat 2.5D, not 3D.

Known weaknesses of Phase 2: the near arm in a side view has the torso's colour and merges with it at rest; the curly side-view hair shows a skin band between the curls and the crown; sitting has no chair or desk (Phase 3); a 3/4 view is only a turned head; and the walk cycle is judged by eye, with no motion test.

## Consequences

- `scripts/` joins the pytest `pythonpath`. `tests/test_figgen.py` covers the spec, determinism, arm bone lengths in every pose and a render smoke test.
- Run: `uv run --project video python scripts/build_figures.py --png`.
- Verified: skia (installed for the check only, not added) parses all 35 SVGs of an exported rig and draws the rest pose. Not verified: the owner-signed gate path in `toon2d` (no likeness record exists, so it refuses by design), the video's pack path, and any look-alike check.
