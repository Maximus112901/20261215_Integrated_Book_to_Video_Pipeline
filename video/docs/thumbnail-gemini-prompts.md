# Thumbnail variety with Gemini: brand rules, layout plan and prompts

Status: draft for the owner (Run D, 2026-12-15). Nothing here is built into the composer. The app makes no call to Gemini. The owner runs each prompt in Gemini by hand and returns the picture.

## 1. Brand rules that every thumbnail keeps

The values come from `[thumbnail]` in [config/release.toml](../config/release.toml). Change the config, not this text.

| Rule | Value |
|---|---|
| Size | 1280 x 720 px, at most 2,000,000 bytes |
| Phone check | It must still read at 168 x 94 px |
| Font | `inter-display-black` for all letters, text and badge |
| Text | At most 3 words, or a "?" badge. The text never repeats a title word |
| Detective | The same series detective: long curly auburn hair, thin burgundy glasses, purple stand-collar coat, burgundy gloves, brown cross-body bag |
| Grid card | A cream card (`#fff7e4`) tilted 5 degrees with a crop of at most 7 x 6 letters and **one** circled word. The circled word is never part of the answer |
| Colours | Dark backdrop from one hue (`night_purple`, `teal`, `deep_blue`, `wine_red`). Yellow text `#ffd60a`, red marker and badge, gold lens rim |
| Light | A glow behind the detective. A soft shadow under each main part |
| Honesty | The picture shows no culprit, weapon or room of the answer |

## 2. Layout, angle, pose and mood

Today there are 2 layouts (`grid-left`, `grid-right`) and 1 pose. The plan adds these. Each is a new choice for the variety check, which compares layout, hue and face.

| Part | Today | Proposed new values |
|---|---|---|
| Layout | `grid-left`, `grid-right` | `grid-low` (card across the bottom, detective above it), `grid-close` (card small, detective face large), `grid-centre` (card in the middle, the detective at each side is not allowed: one detective only, half out of frame) |
| Camera angle | Front, level | `low-angle` (looks up at the detective), `three-quarter`, `over-shoulder` (the detective looks at the card) |
| Pose | Lens held up | `lean-in` (bends toward the card), `point` (points at the circled word), `hands-on-cheeks` (shock), `back-turned` (looks back at the viewer over the shoulder) |
| Mood | `gasp`, `side-eye`, `smug` | `suspicious`, `triumphant` |

The owner picks which of these to keep. The composer and the variety check change only for the chosen values.

## 3. Prompt blocks

A prompt is the **brand block**, then one block each for layout, angle, pose and mood. Paste the local detective picture or her master (`puzzlebook/assets/characters/auburn-curls/master.svg`, exported to PNG) as the reference image.

**Brand block (fixed)**

> Make a YouTube thumbnail, 1280 x 720 pixels, in a flat vector cartoon style with no outlines on shapes, no gradients on the figure and no photo look. Dark backdrop in {HUE} with a soft glow behind the detective. The detective is the adult woman in the reference image: long curly auburn hair, thin burgundy glasses, purple stand-collar coat, burgundy gloves, brown cross-body bag. Keep her face, hair, glasses and coat exactly as in the reference. A cream word-search card, tilted 5 degrees, shows a grid of capital letters with one word circled in red. Leave the top-left area clear for at most three words of text. Do not add any other person, any logo, any watermark or any readable text other than the grid letters.

**Layout block** (one of)

- `grid-low`: The card runs across the bottom third. The detective stands behind it and fills the upper two thirds.
- `grid-close`: The card is small in a lower corner. The detective's face and shoulders fill the frame.
- `grid-centre`: The card is in the middle. The detective is cut by the right edge, half out of frame.

**Angle block** (one of)

- `low-angle`: The camera is low and looks up at her.
- `three-quarter`: She is turned three quarters toward the card.
- `over-shoulder`: The camera is behind her shoulder. She looks at the card.

**Pose block** (one of)

- `lean-in`: She bends forward toward the card.
- `point`: She points one gloved finger at the circled word.
- `hands-on-cheeks`: Both hands are on her cheeks.
- `back-turned`: She looks back at the viewer over her shoulder.

**Mood block** (one of)

- `gasp`: Wide eyes, open mouth, raised brows.
- `side-eye`: Closed mouth, brows low on one side, eyes pushed to one side.
- `smug`: Closed smile, one brow raised.
- `suspicious`: Narrow eyes, flat mouth.
- `triumphant`: Wide smile, chin up.

## 4. Polish prompt for a local picture (covers and thumbnails only)

This step comes after a local ComfyUI picture. It never applies to rig parts, case scenes, the series character master or a companion master.

**Polish block**

> Clean up this picture. Keep the composition, the colours, every shape and every word exactly where they are. Only smooth rough edges, remove stray specks and even out flat colour areas. Do not add, remove or move any object. Do not add text. Keep the style flat, with no outlines and no gradients.

Return the polished picture. For a cover, the next step is to trace it to vectors, so the cover stays vector art.

## 5. What the owner does, and what the app records

1. Open the tool's own terms page. Check what it says about commercial use of its output. Record the address and the access date.
2. Run the brand block plus one block each, or the polish block, in Gemini. The app never calls Gemini.
3. Save each picture you want to keep. Give Claude the file.
4. For a cover picture, Claude adds a `[asset.part.polish]` record to `LICENCES.toml` with the tool name, `run_by = "owner"`, the polished image in `reference/`, the prompt, the terms address and the access date. The build refuses a polish record with a missing image or a non-https terms address.
5. For a thumbnail picture, Claude writes the source, the prompt and the terms access date beside the file. The licence gate for thumbnails is not built yet.
6. The owner adds the likeness record. An agent never signs it.

## 6. Open items

- The terms page of the tool has not been opened yet. No Gemini picture ships until it is.
- The composer and the variety check do not know the new layouts. Add them after the owner chooses.
- The sample sheet at 1280 x 720 and 168 x 94 needs the owner's chosen values and returned pictures.
