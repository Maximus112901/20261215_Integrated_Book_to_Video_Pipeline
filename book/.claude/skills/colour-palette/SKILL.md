---
name: colour-palette
description: Choose or adjust a cover's colours and apply the flat, outline-free style - field, art, accent, clue and text colours, the build's contrast and art-versus-background checks, and snapping traced art to the palette. Use when asked to pick, change or fix cover colours, make a cover flat, or colour traced art.
---

# Colour palette and flat style

For `pop` and `full` covers with `style = "flat"` in `assets/books/<slug>/design.toml` (ADR 0023, ADR 0028). The `cover-designer` skill owns the procedure; this one owns colour.

## The flat rule

Colour and shape only, over the **whole cover**:

- No outline or stroke, gradient, shadow, filter, mask, pattern or see-through fill.
- No card behind the art: it sits on the field, so its colours must separate it.
- Where two shapes touch, separate them by a clear light-to-dark step, not a line.
- Few, large shapes. A detail that disappears at 160 px is removed.
- In `pop` art, draw no full-width sky or sea rectangle: it would rebuild the card. A shape that grounds the scene (a wave, a floor) is fine if it reads as an object. A `full` composition may run to the edges (a ground, a plate), and the build warns about it.

## The palette

| Role | Where in `design.toml` | Share | Rule |
|---|---|---|---|
| Field | `colours.background` | about 60% | one saturated, dominant colour |
| Art main | `art_palette`, first | about 30% | the opposite temperature to the field (warm art on a cool field, or the reverse) |
| Accent | `colours.accent` | about 10% | ribbon, badge, one title line |
| Clue | `art_clue` (also in `art_palette`) | one object | a red-family colour used for the story cue and nothing else |
| Text | `colours.text`, `colours.on_accent` | | cream or white, and a near-black |

At most three hues, plus neutrals. The shares are a starting point, not a check.

## What the build checks (flat only)

- `text` on `background`, `on_accent` on `accent`, and the accent title line on `background`: contrast of 3:1 or more (the WCAG 2.2 large-text figure, used as a floor).
- The art's main colour differs from the field by CIEDE2000 20 or more. The number is this project's judgement, not a standard: blue on blue measured about 10, navy on that blue about 36.
- `art_clue` differs from the field, accent and text by 20 or more.
- Art fills come from `art_palette`; no stroke, gradient, filter, mask, pattern, `<style>`, `style=` or `class=`.

`full` adds (ADR 0028):

- In the art alone, 99.5% of the title zone is within CIEDE2000 2 of the field.
- Every colour covering 2% or more behind the subtitle or author line gives the text colour 3:1. Dark ground under the type passes; cream or yellow under white text fails.
- With rays on, the text pairs must also reach 3:1 on the ray colour (the field, 12% toward black).
- The badge has a field-colour ring, so it stays visible on art of the accent colour.

It does not check that the cover looks good, that other art colours separate from the field, or that the clue is used only once in the art. Look at it.

## Patterns seen on best sellers

From the owner's saved result pages (`research/inbox`), on word search and mystery books: one strong field colour (teal, black, red); a large white or cream title; one warm accent, often gold; a red cue such as a struck-through name or a stain; big shapes. Borrow the pattern. Never copy a particular cover's colours, layout, lettering or art.

## Starters

Each passes the checks; change them to fit the book. Paste the art keys **above** `[colours]`.

Sunny (cozy):

```toml
art_palette = ["#16265C", "#FFF6E0", "#1E6FB8", "#C8102E"]
art_clue = "#C8102E"

[colours]
background = "#FFB530"
accent = "#16265C"
text = "#1B1B1E"
on_accent = "#FFF6E0"
```

Teal (cozy mystery):

```toml
art_palette = ["#FFF6E0", "#FFC93C", "#0B2E33", "#E4572E"]
art_clue = "#E4572E"

[colours]
background = "#11656B"
accent = "#FFC93C"
text = "#FFFFFF"
on_accent = "#1B1B1E"
```

Night (noir):

```toml
art_palette = ["#F3E6D0", "#E8A13A", "#6B7A8F", "#D7263D"]
art_clue = "#D7263D"

[colours]
background = "#16181D"
accent = "#E8A13A"
text = "#F3E6D0"
on_accent = "#16181D"
```

Dossier (vintage detective):

```toml
art_palette = ["#F2E4C4", "#E0A526", "#0E1F19", "#D4462F"]
art_clue = "#D4462F"

[colours]
background = "#1F3D33"
accent = "#E0A526"
text = "#FFFFFF"
on_accent = "#14231D"
```

Oxblood (manor, theatre):

```toml
art_palette = ["#F4E9D0", "#E9B44C", "#2A0B10", "#FF7A45"]
art_clue = "#FF7A45"

[colours]
background = "#6E1F2A"
accent = "#E9B44C"
text = "#FFFFFF"
on_accent = "#1B1B1E"
```

Plum (evening, magic):

```toml
art_palette = ["#FFE7C2", "#F2A541", "#1C0F27", "#EF3E5B"]
art_clue = "#EF3E5B"

[colours]
background = "#3B2150"
accent = "#F2A541"
text = "#FFFFFF"
on_accent = "#1B1B1E"
```

Parchment (case file, light field):

```toml
art_palette = ["#1F3A4D", "#8A6A3B", "#B3261E"]
art_clue = "#B3261E"

[colours]
background = "#EBDDBA"
accent = "#1F3A4D"
text = "#1B1B1E"
on_accent = "#FFF6E0"
```

Powder (daytime, travel):

```toml
art_palette = ["#13315C", "#FFF6E0", "#C0262C"]
art_clue = "#C0262C"

[colours]
background = "#A9D6E5"
accent = "#13315C"
text = "#14213D"
on_accent = "#FFF6E0"
```

Pine (winter, holiday):

```toml
art_palette = ["#FFF4DC", "#F4C04A", "#082A16", "#E5383B"]
art_clue = "#E5383B"

[colours]
background = "#14532D"
accent = "#F4C04A"
text = "#FFFFFF"
on_accent = "#1B1B1E"
```

On Dossier, Oxblood, Plum and Pine the darkest art colour sits close to the field in lightness. Use it inside a lighter shape, never as an object's edge against the field. On Powder the cream is the faint one against the field, so keep it inside navy shapes.

## Colouring traced art

```powershell
uv run python .claude/skills/colour-palette/scripts/snap.py <traced.svg> <snapped.svg> --design assets/books/<slug>
```

Each fill goes to the nearest palette colour. Read the printed changes and look at the result: a shadow or a blotch can snap to the clue colour, so recolour or delete it by hand.

## Anchors for a composition trace

`trace_scene.py` needs one anchors file per draft, because drafts hold several teals that a fixed palette would merge.

1. List the draft's colours: `trace_scene.py --list <png>`.
2. Write `[anchors]` lines, `"<draft colour>" = "<cover colour>"`, or `= "field"` for the background.
3. Add an anchor for a mid tone that traces as a sliver, and map it to the shape it belongs to.
4. Trace, render, and look. Change the anchors until shapes that must stay apart do.

`assets/styles/manor/anchors.toml` and `lantern/anchors.toml` are worked examples. The cover colours must be in the design's `art_palette`.

## Print

The cover is RGB and KDP converts it, so strong blues and greens may print duller. Only a printed proof shows this; say it was not checked.
