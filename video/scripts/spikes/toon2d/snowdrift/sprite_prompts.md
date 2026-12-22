# Object sprite sheets for the Snowdrift video (made in Gemini by the owner)

Status 2026-12-22: the one-image sheet is in (`sprites/sheet2.jpg`, 24 objects, cut cleanly) and waits for its licence entry. Sheet 1 is made (`sprites/sheet1.jpg`), the cutter is built (`cut_sprites.py`) and
four of its objects are in the video (`sprites/LICENCES.toml`, approved by the owner). The app makes no call to
Gemini. What each scene needs is in [render_plan.md](render_plan.md).

## Why

The owner watched the staged puzzle 1 draft: "looks good so far", but some objects are badly built
or incomplete. In a close-up of the 14 code-drawn objects (`engine/toon2d/trainprops.py`) the scarf
reads as a loaf, the cane has a kink, the violin case is a blob and the teapot is crude. The plate,
magnifier and lantern hold up. Moving or glowing things (flames, snow, steam, lamps, handprints) and
simple shapes stay code-drawn. Characters stay the figgen cast.

## Steps

1. A render plan from the script: [render_plan.md](render_plan.md).
2. The owner runs one prompt per sheet, six objects at most, with a still from the video attached.
3. A cutter: remove the green, crop and name each object, mark the hand grip, tint to the scene's
   light. The code drawing stays as the fallback for any missing picture.
4. The owner approves. Each file gets a `LICENCES.toml` entry (tool, prompt, terms page and access
   date). Disclosure for images stays "yes". Re-read Google's policy after its 2027-01-05 update.

## Sheet 1 (test the style first)

```text
Match the art style of the attached cartoon: thick, even, dark plum outlines, flat colours, one simple shadow tone, rounded friendly shapes. Draw a sprite sheet of 6 separate Victorian objects in a grid of 3 columns and 2 rows, one centred in each cell, with wide empty space around each. Straight-on side view, same outline thickness for all, each object complete and not cropped.
Top row: a folded red knitted scarf with cream stripes and a fringe; a brown wooden walking cane with a curved handle and brass tip, standing upright; a closed dark brown violin case standing upright with brass latches and a handle.
Bottom row: a silver tea tray with a white teapot and one cup; a brass luggage cart with three stacked suitcases; an iron fireplace poker with a brass knob, standing upright.
Background: one solid flat bright green (#00FF00) everywhere. No shadows on the background, no green in the objects, no grid lines, no text, no labels, no people.
```

Save the PNG at the largest size Gemini offers.

## Sheet 1 result

The style matches the cast. Kept: cane, violin case, tea tray, luggage cart. Redo: the scarf reads as
a hat, and the poker reads as a crutch, too close to the cane (two of the five items). Both follow
the shapes of the code drawings in the attached still, so attach a still without them.

## All in one (sheets 1b to 4 as one image)

Try this first. Attach `style-still.png`. Save it as `sheet2.png`. If objects are missing, merged or
badly drawn, run only the matching sheet below for those.

```text
Match the art style of the attached cartoon: thick, even, dark plum outlines, flat colours, one simple shadow tone, rounded friendly shapes. Use the picture for style only, not for object shapes. Draw one landscape sprite sheet of exactly 24 separate Victorian objects in a strict grid of 6 columns and 4 rows. All cells are the same size. One object is centred in each cell and fills no more than two thirds of it, so there is wide empty space between objects and nothing touches or overlaps. Straight-on side view, same outline thickness for all, each object complete and not cropped.
Row 1: a long red knitted scarf with cream stripes hanging in a loose U shape with both fringed ends down, not a hat; a black iron fireplace poker standing upright with a brass ring handle and a small hook at its tip, not a walking stick; a glass wine decanter with a stopper, half full of red wine; a white cloth napkin folded into a standing triangle; a small bundle of kindling sticks tied with string; a black coal shovel with a wooden handle, standing upright.
Row 2: a closed silver dome food cover with a brass knob and no tray; one round golden biscuit on a small white dish; a brass wall-lamp bracket with a flat wall plate and one curved arm, no lamp; a neat stack of three folded pale blue flannel cloths; a pair of plum wool gloves side by side; a brass bugle with one loop.
Row 3: a low black iron fireplace grate with pointed bars and a round ornament; a brass fireside stand holding one black iron poker; a black iron railway coupling made of two buffers joined by a chain link; a golden crumpet with small holes; a triangular sandwich with a white filling; an empty white saucer with a blue ring, seen slightly from above.
Row 4: a tied mustard-yellow cloth bundle with a knot on top; a square wooden crate with a diagonal brace; a dark blue carpet holdall with two brown leather straps; a closed plum travel trunk with brass corners and a plain front; a white dinner plate with a blue ring standing on its edge; a brass magnifying glass standing upright with its wooden handle at the bottom.
Background: one solid flat bright green (#00FF00) everywhere. No shadows on the background, no green in the objects, no grid lines, no borders, no text, no labels, no numbers, no people.
```

## Sheet 1b

Attach a still that shows the cast and none of these objects (the suspects standing in the lounge).

```text
Match the art style of the attached cartoon: thick, even, dark plum outlines, flat colours, one simple shadow tone, rounded friendly shapes. Use the picture for style only, not for object shapes. Draw a sprite sheet of 6 separate Victorian objects in a grid of 3 columns and 2 rows, one centred in each cell, with wide empty space around each. Straight-on side view, same outline thickness for all, each object complete and not cropped.
Top row: a long red knitted scarf with cream stripes, hanging in a loose U shape with both fringed ends hanging down, nothing inside it, not a hat; a black iron fireplace poker standing upright, with a brass ring handle at the top and a pointed tip with one small upward hook at the bottom, clearly not a walking stick; a glass wine decanter with a stopper, half full of red wine.
Bottom row: a white folded cloth napkin standing in a triangle; a small bundle of kindling sticks tied with string; a black coal shovel with a wooden handle, standing upright.
Background: one solid flat bright green (#00FF00) everywhere. No shadows on the background, no green in the objects, no grid lines, no text, no labels, no people.
```

## Sheets 2 to 4

With 1b, these cover every still object in the video. Attach the same still each time
(`style-still.png`: two of the cast, none of the objects).

### Sheet 2

```text
Match the art style of the attached cartoon: thick, even, dark plum outlines, flat colours, one simple shadow tone, rounded friendly shapes. Use the picture for style only, not for object shapes. Draw a sprite sheet of 6 separate Victorian objects in a grid of 3 columns and 2 rows, one centred in each cell, with wide empty space around each. Straight-on side view, same outline thickness for all, each object complete and not cropped.
Top row: a polished silver dome food cover with a brass knob, closed, with no tray under it; one round golden biscuit on a small white dish; a brass wall-lamp bracket with a flat wall plate and one curved arm, with no lamp on it.
Bottom row: a neat stack of three folded pale blue flannel cloths; a pair of plum wool gloves side by side, cuffs down; a brass bugle with one loop, seen from the side.
Background: one solid flat bright green (#00FF00) everywhere. No shadows on the background, no green in the objects, no grid lines, no text, no labels, no people.
```

### Sheet 3

```text
Match the art style of the attached cartoon: thick, even, dark plum outlines, flat colours, one simple shadow tone, rounded friendly shapes. Use the picture for style only, not for object shapes. Draw a sprite sheet of 6 separate Victorian objects in a grid of 3 columns and 2 rows, one centred in each cell, with wide empty space around each. Straight-on side view, same outline thickness for all, each object complete and not cropped.
Top row: a low black iron fireplace grate with pointed bars and a round ornament in the middle; a brass fireside stand holding one black iron poker with a ring handle and a small hook at its tip; a black iron railway coupling made of two buffers joined by a short chain link.
Bottom row: a golden crumpet with small holes on top; a triangular sandwich with a white filling edge and no leaves; an empty white saucer with a blue ring, seen slightly from above.
Background: one solid flat bright green (#00FF00) everywhere. No shadows on the background, no green in the objects, no grid lines, no text, no labels, no people.
```

### Sheet 4

```text
Match the art style of the attached cartoon: thick, even, dark plum outlines, flat colours, one simple shadow tone, rounded friendly shapes. Use the picture for style only, not for object shapes. Draw a sprite sheet of 6 separate Victorian objects in a grid of 3 columns and 2 rows, one centred in each cell, with wide empty space around each. Straight-on side view, same outline thickness for all, each object complete and not cropped.
Top row: a tied mustard-yellow cloth bundle with a knot on top; a square wooden crate with plank slats and one diagonal brace; a soft dark blue carpet holdall with two brown leather straps and handles.
Bottom row: a closed plum travel trunk with brass corner straps and one brass latch, its front plain; a white dinner plate with a blue ring, standing on its edge facing forward; a brass magnifying glass with a wooden handle, standing upright with the handle at the bottom.
Background: one solid flat bright green (#00FF00) everywhere. No shadows on the background, no green in the objects, no grid lines, no text, no labels, no people.
```

## Kept as code drawings

A picture cannot move its parts, so these stay drawn by code: lantern, gas lamp, lamplight, stove,
flue pipe, brake lever, piston, ticket punch, flag, semaphore, snowman and the chalk mark.

## Adding a sheet

1. Save it in `sprites/`, list its cells in `sprites/sheets.toml`.
2. Open the terms page, then add its `[[file]]` entry to `sprites/LICENCES.toml` (`path`, `licence`,
   `source` with the tool and prompt and terms URL, `commercial_use`, `video_use`, `accessed`).
