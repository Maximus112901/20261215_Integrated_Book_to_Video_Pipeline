# Object sprite sheets for the Snowdrift video (made in Gemini by the owner)

Status 2026-12-21: proposed, no sheet made yet. The app makes no call to Gemini.

## Why

The owner watched the staged puzzle 1 draft: "looks good so far", but some objects are badly built
or incomplete. In a close-up of the 14 code-drawn objects (`engine/toon2d/trainprops.py`) the scarf
reads as a loaf, the cane has a kink, the violin case is a blob and the teapot is crude. The plate,
magnifier and lantern hold up. Moving or glowing things (flames, snow, steam, lamps, handprints) and
simple shapes stay code-drawn. Characters stay the figgen cast.

## Steps

1. A render plan from the script: each object per scene, angle, size on screen, extra states (dome
   open and closed), and which ones would give an answer away if shown early.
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
