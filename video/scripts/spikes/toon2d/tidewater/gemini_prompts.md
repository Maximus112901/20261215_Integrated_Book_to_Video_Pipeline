# Tidewater background prompts (for Gemini, run by the owner)

Five pictures, PNG, 16:9, the largest size Gemini gives (3840x2160 if offered). Save them under
these names in one folder, then `apply_plates.py <project> <folder>` swaps them in. A missing file
keeps that scene's painted set.

| File | Scenes that use it |
|---|---|
| `bakery_counter.png` | open, clue 1, lineup |
| `bakery_kitchen.png` | suspects, clue 2, vote |
| `harbor_path_night.png` | clue 3 |
| `harbor_deck.png` | reveal |
| `bakery_front.png` | finale |

Layout rules the engine needs (they are in every prompt):

- The floor the cast stands on runs the full width and its far edge sits about 70% of the way down.
  The bottom 30% is plain floor, empty.
- Straight-on, eye-level view. No people, animals or readable text.
- The detective and suspects are flat vector figures with no outlines, so the pictures use the same
  flat solid colour blocks. Make the first picture, then ask Gemini for the rest "in exactly the
  same style as the previous image".

The record for each picture (tool, the prompt, the terms page with its access date) goes in a
`LICENCES.toml` entry before any of this joins the real pipeline. Disclosure for images stays "yes".

## The prompts

Paste them in this order. Start prompts 2 to 5 with "Use exactly the same style as the previous image."

### Prompt 1 (run first): `bakery_counter.png`

```text
Minimal flat vector illustration, shapes defined only by solid colour blocks with crisp edges, absolutely no outlines, no line art, no strokes, no gradients, no shading, no shadows. 16:9 widescreen, straight-on eye-level view. The inside of a tiny cozy seaside bakery in early morning, warm soft light. Against the back wall: a wooden service counter with a glass pastry case, shelves of loaves, hanging copper pans, a small window showing a harbor. A pie fair bunting garland across the top. The counter and shelves stay against the back wall. The plain warm wooden floor in front runs the full width, its far edge about 70% of the way down the picture, and the bottom 30% of the picture is empty floor. No people, no animals, no readable text or letters anywhere.
```

### Prompt 2 (same style as the previous image): `bakery_kitchen.png`

```text
Same flat vector style, 16:9, straight-on eye-level view. The back kitchen of the same seaside bakery. Against the back wall: a large black oven, a floury worktable, flour sacks, a tall cooling rack on the left with a small brass button lying on the floor under it, and a back door on the right standing slightly open to a bright harbor path. A thin trail of white flour dust runs along the floor from the middle toward the back door. The floor in front runs the full width, its far edge about 70% of the way down the picture, and the bottom 30% of the picture is empty floor. No people, no animals, no readable text or letters anywhere.
```

### Prompt 3: `harbor_path_night.png`

```text
Same flat vector style, 16:9, straight-on eye-level view. A fishing village harbor path at night. A wooden boardwalk across the full width. Behind it: moored fishing boats, a low sea wall, small cottages with warm lit windows, a few lanterns on posts, a big moon and stars, deep blue and indigo palette with warm lantern glow. The boardwalk in front runs the full width, its far edge about 70% of the way down the picture, and the bottom 30% of the picture is empty floor. No people, no animals, no readable text or letters anywhere.
```

### Prompt 4: `harbor_deck.png`

```text
Same flat vector style, 16:9, straight-on eye-level view. The wooden deck of a small fishing boat at golden hour. Behind: a low rail, a coil of rope, a stack of fish crates with a small empty pie plate with crumbs on one crate, a ship's anchor leaning on the rail, an unlit lantern hanging from a post, and a glowing orange sunset over the harbor. The plank deck in front runs the full width, its far edge about 70% of the way down the picture, and the bottom 30% of the picture is empty floor. No people, no animals, no readable text or letters anywhere.
```

### Prompt 5: `bakery_front.png`

```text
Same flat vector style, 16:9, straight-on eye-level view. The outside of a tiny seaside bakery cottage at golden hour, with a striped awning, a round blank hanging sign (no letters), pie fair bunting, flower boxes, a harbor with boats behind it. The cobbled quay in front runs the full width, its far edge about 70% of the way down the picture, and the bottom 30% of the picture is empty floor. No people, no animals, no readable text or letters anywhere.
```
