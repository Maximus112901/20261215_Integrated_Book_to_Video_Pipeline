# ADR 0020: Characters act in themed scenes, the letter game spells a word, packaging borrows from outliers

- **Status:** Accepted (2026-12-08). The owner approved [the plan](../plans/living-scenes-and-outlier-packaging.md).
- **Amended by [ADR 0022](0022-silhouette-cold-open.md) (2026-12-10):** the planner also gives the culprit's name to the cold open, its flash, the board card and the replay. The acting and card motion code still never receives it.
- **Size:** Decision (see `CLAUDE.md`).

## Context

The owner watched the `case-004` draft. The detective and the dog slid up and down. A close-up detective ended in a hard edge. Few faces appeared. The suspects stood still. The changed letters of "spot the difference" meant nothing. The owner also gave a packaging method that borrows from outlier videos of other channels.

## Decision

1. **Feet never slide.** Breathing moves the head and the arms only. Themed scenes stage the detective in the foreground, with the lower half below the screen edge. Clue scenes draw the detective from the rig, with blink, mouth cycle and one gesture. Hand props are removed, because a posed hand leaves them behind.
2. **The script names the acting.** `rounds[].scene` states one face and one pose. The parser rejects a name that the rig does not have.
3. **Suspects move alike.** Every card breathes and blinks. A crossed-out suspect looks relieved. The motion code never receives the solution.
4. **The letter game spells a word.** "Spot the difference" changes 4 or 5 letters that spell a placed word of that puzzle. This replaces the domain rule of 3 changed letters.
5. **Hooks in the video.** A cold open asks who the killer is. The viewer counts their own score and reads a rank at the end. No difficulty label is shown: every printed grid of mystery 2 is rated medium.
6. **Outlier packaging.** `metadata/outlier-swipe.csv` holds rows that the owner adds. A packaging file (format 3) names the 2 or 3 rows it borrows from.
7. **No fail rates.** The `one-percent` title variant is removed. Titles stay true to the video [70], [71].

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: draw rig frames with Pillow and PyMuPDF | No new dependency. The faces and poses of the pack work at once. | Each new state costs one raster. |
| HyperFrames for every clue scene | One motion system. | Slower, and the clue panel is drawn with Pillow. |
| Copy outlier titles with fail rates | Many outliers use them. | The video cannot support the claim [71]. |
| Show each grid's difficulty rating | A stronger hook. | The owner dropped it. All ten printed grids of mystery 2 are rated medium. |

## What the sources do not establish

- No source says that borrowing from outliers raises views. The swipe rows are a small sample that was picked by hand.
- The outlier scores compare old videos with recent uploads, so they can overstate.
- No source says that more character motion keeps viewers longer.
- No paper or standard was found for title or thumbnail wording. Only vendor pages are cited.

## Consequences

- A script needs more writing: faces, poses, a cold open and a game word.
- Packaging files of format 2 still read. Older logs still read.
- Revisit the packaging method when 5 videos have 7-day numbers.

## References

[70], [71] in `docs/REFERENCES.md`.
