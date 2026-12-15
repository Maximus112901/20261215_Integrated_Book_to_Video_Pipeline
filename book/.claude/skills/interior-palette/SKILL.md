---
name: interior-palette
description: Choose greys for black-ink interior pictures - the five-grey palette, which grey does which job, keeping objects visible on white paper without outlines, turning colour or traced art into greys, and prompting the image model for art that survives greyscale. Use when asked to pick, fix or review greys, grayscale pictures, or interior illustrations. Not for covers (use colour-palette).
---

# Interior grey palette

For pictures printed in **black ink** inside a book. Covers belong to `colour-palette`.

**State (2026-11-28):** for a story pack's tag objects, `tools/image_art/trace.py --grey` snaps to these greys by lightness and the build refuses any other fill (ADR 0024). The build does not check which grey forms the outer edge, the two-step rule or the black share. Case pictures use the same greys and gate.

## The palette

| Name | Hex | Ink | L* | Job |
|---|---|---|---|---|
| ink | `#000000` | 100% | 0 | small details: a keyhole, an edge of shadow, an eye of a rope |
| dark | `#595959` | 65% | 38 | the main body of a heavy object; parts that must read first |
| mid | `#949494` | 42% | 61 | the default body colour and the lightest allowed outer edge |
| light | `#C7C7C7` | 22% | 80 | a second face, a highlight area inside a darker shape |
| tint | `#E5E5E5` | 10% | 91 | a large soft area inside a darker shape, such as paper or glass |
| paper | `#FFFFFF` | 0% | 100 | small highlights and cut-outs, only inside a darker shape |

L* is computed from the screen (sRGB) value. It ranks the greys; it is not a measurement of print.

## Rules

1. **Judge by lightness only.** Colours that differ only in hue turn into the same grey and the shape between them disappears [70].
2. **Silhouette in mid or darker.** There are no outlines, so the outer edge of an object must stand off the page by itself. `mid` on paper is 3.0:1, the figure WCAG asks of graphics needed to understand content [69]; `light` (1.7:1) and `tint` (1.3:1) are not enough.
3. **Touching shapes sit two steps apart** (for example dark beside light, mid beside tint). `light`, `tint` and `paper` are neighbours that merge easily.
4. **Nothing lighter than `tint`** except paper. KDP recommends at least 10% for grey fills [68].
5. **At most four greys per object**, large shapes first. Black stays under about a tenth of the object, so the picture does not outweigh the puzzle or the text.
6. **Expect it to print darker.** In an uncoated offset condition black gains about 22 points at mid tones [71], which is why the dark end is spread wide: do not add a grey between `dark` and `ink`. KDP prints another way and publishes no figure we have read.
7. **Behind text or a puzzle grid:** nothing but paper.
8. **On a grey ground** (the envelope or the wooden table of the desk scene) `mid` falls to about 1.5:1. Put the object on bare paper, or make its silhouette `ink`, and look.

## Choosing greys for an object

Say what must be recognised first, give that part the strongest step against paper, then work inward.

| Object | Silhouette | Inside | Detail |
|---|---|---|---|
| key | dark | light bow hole shown as paper | ink notch |
| knife | mid blade, dark handle | light blade face | ink rivets |
| candlestick | dark holder | tint candle on a mid edge, light flame | ink wick |
| bottle | dark glass | tint label | ink cap |

These are starting points, not tested on printed art.

## Prompting the image model

Ask for the tones, not for "grayscale" alone. Add to the object prompt of `tools/image_art/README.md`:

`only black, dark grey, mid grey and white, strong light and dark contrast, large simple shapes`

Keep the plain bright green background. The prompt still holds the object and style only: no personal data, brand, living artist or real person.

Trace with `trace.py --grey`. It keys out the green ground wherever it shows.

## Colour to grey

`trace.py --grey` maps each pixel and fill to the palette step with the **nearest lightness**, never the nearest hue (`greys.py`). `colour-palette`'s `snap.py` uses CIEDE2000, which weighs hue and chroma too: do not use it for this. To change a grey afterwards, edit fills by hand in a copy of the file; the traced file and its reference image stay as made.

## Case scenes and the series character (ADR 0029)

A whole scene uses the same six greys. It is traced by `tools/image_art/trace_case_scene.py`, not `trace.py --grey`:

- Scenes snap by region, not by pixel (ADR 0033): a flat area halfway between two greys splotches into both. A whole region can then take the lighter grey and a faint shape, such as a pale comet, can vanish. Look for that.
- Black is kept for L* below 7. `trace.py --grey` would turn a dark coat into a black hole.
- Where the scene leaks one of the character's colours, it takes her grey from `[grey_anchors]` in her `character.toml`. A near-white anchor never tints a white wall.
- Aim for at most a tenth black (`black_share.py`).
- Prompt for a high key (the fixed text `scene-image.v1`): pale walls, floor and sky, only the character and a few objects dark.
- Check her face, glasses and any white paper against the wall. Where they merge, change that fill by hand in a copy and note it in `source`.

Her pose files in `assets/characters/<id>/` are traced by `trace_character.py <character.toml> grey`, so each of her colours takes the same grey in every picture. White paper there is `#E5E5E5`: pure white vanishes on the page.

## Review checklist

1. Fills come from the table only; no strokes, gradients or see-through fills.
2. At the size it prints (about 20 to 90 pt for a prop), the object is named at a glance.
3. Squint or blur it: the silhouette still reads.
4. No two touching shapes have merged.
5. No part could be mistaken for an answer to the case, or for a known brand or character.
6. Judge it on the book's own pages at print size, not only on a sheet (`interior-art`, step 6).
7. Say that no printed proof or Print Previewer check was run, unless one was.

## Sources

[68]-[71] in `docs/REFERENCES.md`. The step values, the two-step rule, the four-grey limit and the one-tenth black share are this project's judgement, with no source.
