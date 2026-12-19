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
