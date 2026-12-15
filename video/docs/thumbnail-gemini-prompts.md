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
| Colours | Backdrop from one hue: dark (`night_purple`, `teal`, `deep_blue`, `wine_red`) or bright (`sky_blue`, `candy_pink`, `mint_green`, `sunset_orange`). Yellow text `#ffd60a`, red marker and badge, gold lens rim |
| Light | A glow behind the detective. A soft shadow under each main part |
| Honesty | The picture shows no culprit, weapon or room of the answer |

## 2. Layout, angle, pose and mood

The composer has 5 layouts: `grid-left`, `grid-right` and the three built from this plan, `grid-low`, `grid-close` and `evidence-close`. They are drawn in code from `[thumbnail.layouts.*]` in the config. They need no Gemini picture. The variety check compares layout, hue and face, and a layout may not repeat the last video's. Angle, pose and mood need a Gemini picture and are not built.

| Part | Today | Proposed new values |
|---|---|---|
| Layout | `grid-left`, `grid-right`, `grid-low` (card across the bottom, detective above it), `grid-close` (card small, detective face large), `evidence-close` (the lens fills the frame, the detective peeks from a corner) | `grid-centre` was not chosen |
| Camera angle | Front, level | `low-angle` (looks up at the detective), `three-quarter`, `over-shoulder` (the detective looks at the card) |
| Pose | Lens held up | `lean-in` (bends toward the card), `point` (points at the circled word), `hands-on-cheeks` (shock), `back-turned` (looks back at the viewer over the shoulder) |
| Mood | `gasp`, `side-eye`, `smug` | `suspicious`, `triumphant` |

The owner chose the layouts above and the poses `point` and `lean-in` (2026-12-15). The composer and the variety check cover the layouts only.

## 3. Prompt blocks

**Superseded for Gemini (2026-12-15).** The first Gemini test drew its own grid letters and its own detective, and the owner judged it far from the target. Gemini now makes **scene backgrounds only**. Use section 8. The blocks below still describe the code-drawn layouts and the wording of mood, pose and angle. Do not paste them into Gemini.

A prompt was the **brand block**, then one block each for layout, angle, pose and mood.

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

The order depends on the picture ([ADR 0006](../../docs/decisions/0006-owner-polish-in-gemini-for-covers-and-thumbnails.md), amendment 1):

| Picture | Order |
|---|---|
| Cover | Local picture, polish, then trace to vectors |
| Thumbnail | Local picture, trace, then polish. The result stays a PNG |

For a thumbnail, the picture that goes to Gemini holds the scene or the suspects only. It holds no detective. A pose or angle of the detective is never generated or polished. It comes from the rig, and the composer places it on top of the polished layer. A scene that shows the pack's room is a case scene and is not polished.

**Polish block**

> Clean up this picture. Keep the composition, the colours, every shape and every word exactly where they are. Only smooth rough edges, remove stray specks and even out flat colour areas. Do not add, remove or move any object. Do not add text. Keep the style flat, with no outlines and no gradients.

Return the polished picture. For a cover, the next step is to trace it to vectors, so the cover stays vector art. A polished thumbnail layer goes to the composer as it is.

## 5. What the owner does, and what the app records

1. Open the tool's own terms page. Check what it says about commercial use of its output. Record the address and the access date.
2. In Gemini, upload the three `thumbnail_type_*.png` pictures from [assets/thumbnail_references/](../../assets/thumbnail_references/). Then paste one prompt that Claude wrote for you (section 8). The app never calls Gemini.
3. Save each picture you want to keep. Give Claude the file.
4. For a cover picture, Claude adds a `[asset.part.polish]` record to `LICENCES.toml` with the tool name, `run_by = "owner"`, the polished image in `reference/`, the prompt, the terms address and the access date. The build refuses a polish record with a missing image or a non-https terms address.
5. For a thumbnail picture, Claude writes the source, the trace step, the prompt and the terms access date beside the file. The licence gate for thumbnails is not built yet.
6. The owner adds the likeness record. An agent never signs it.

## 6. Open items

- **Terms pages read on 2026-12-15 (not yet enough to clear a picture).** A fetch tool read two pages. The owner has not read them.
  - [Generative AI Additional Terms of Service](https://policies.google.com/terms/generative-ai?hl=en-US), "Last Modified: August 9, 2023". Its top notice says it no longer applies to most users since the May 22, 2024 update. It has nothing on ownership or commercial use.
  - [Google Terms of Service](https://policies.google.com/terms?hl=en-US), "Effective July 30, 2026". It says "Google won't claim ownership over that content" for content that a user generates. It has no sentence on commercial use of generated output. It bans "misleading others into thinking that generative AI content was created by a human". It bans using AI output to develop machine learning models.
  - [Service-specific terms](https://policies.google.com/terms/service-specific?hl=en-US), no date shown. The "Gemini Apps" row links only to the Terms of Service, the Prohibited Use Policy and the agentic calling terms. It has no sentence on output ownership or commercial use. The Gemini API is not listed and has its own terms.
  - [Generative AI Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy?hl=en-US), "Last Modified: December 17, 2024". It says an update takes effect on 5 January 2027. Section 4.2 bans impersonating a person "in order to deceive". Section 4.5 bans claiming content was made "solely by a human, in order to deceive". It has no rule on likeness alone and no general duty to disclose AI use.
  - **Result:** no page states a right or a ban on commercial use of Gemini Apps output. The pages ban nothing that a flat cartoon thumbnail or cover does. **Owner decision, 2026-12-15: this is enough.** The terms gate is cleared for pictures made before 5 January 2027. Read the policy update when it takes effect and record whether the decision still stands. The terms access date for every record is 2026-12-15.
  - Disclosure stays "yes" for images made or polished with Gemini.
- The sample sheet at 1280 x 720 and 168 x 94 needs the owner's chosen values and returned pictures.

## 7. Layout families from the owner's sample pictures (2026-12-15)

**Banners and bright themes (built).** The owner's second set of references showed a bar with the question, in many colours, over bright scenes. The composer now has a `banner` option for every layout. It is set in the packaging file as `thumbnail.banner`. The key is optional, and an older file has none. The styles are in `[thumbnail.banners.*]` of the config:

| Style | Bar | Words | Keyword |
|---|---|---|---|
| `red-yellow` | Top, red | White | Yellow |
| `magenta-yellow` | Top, magenta | White | Yellow |
| `purple-yellow` | Top, purple | White | Yellow |
| `teal-yellow` | Top, teal | White | Yellow |
| `orange-white` | Top, orange | White | Pale yellow |
| `yellow-black` | Top, yellow | Black | Red |
| `red-yellow-low`, `purple-yellow-low` | Bottom, kept left of YouTube's time stamp | White | Yellow |

- The longest word is the keyword. A tie goes to the later word.
- A banner needs the thumbnail text. With no text, only the "?" badge shows and the bar is not drawn.
- The text limit stays at 3 words. Some references use 4 or 5. Raise `text_max_words` in the config if you want that.
- The circled word always stays clear of the bar.
- A test checks that each style has a contrast of at least 3.0 for its words and its keyword.
- The release log has no banner column yet, so the rotation check does not compare banners.

The owner gave three sample thumbnails and a sheet of 16 niche thumbnails. This section turns their patterns into families. A family is a layout type. Two thumbnails in a row never use the same family. They must also differ in at least 2 of: bar position, detective place, scale or angle, pose.

**Patterns every family keeps** (they match section 1)

- A question of 2 to 4 words, for example "WHO IS GUILTY?" or "WHOSE FOOTPRINTS?". One keyword is yellow. The "?" ends the line.
- Flat, saturated cartoon. Big faces with a clear emotion. A white sticker outline round each figure.
- Labelled choices (A/B/C or 1/2/3) when the picture shows suspects.
- One odd detail that raises the question: a footprint, a stain, a missing item.
- It reads at 168 x 94 px.

**Families**

| Family | Built in the composer | What it shows | Where it comes from |
|---|---|---|---|
| `grid-left`, `grid-right` | Yes | Card on one side, detective on the other | Code |
| `grid-low`, `grid-close` | Yes | Card across the bottom, or a small card and a large face | Code |
| `evidence-close` | Yes | The lens fills the frame over the grid card, detective in a corner | Code |
| `banner-top` | No | Red bar across the top with white words and one yellow keyword. Any family below sits under it | Code (text only). Add as an option to every layout |
| `banner-low` | No | The same bar across the bottom, or a tilted tag over a corner | Code. Same option, other place |
| `scene-lineup` | No | A scene behind 3 or 4 labelled suspects. The detective stands at one end | Gemini picture |
| `scene-clue` | No | A scene with one clue in a large lens, for example a footprint. The detective looks on | Gemini picture |
| `face-lineup` | No | Close faces of the suspects in a row with labels, the detective at one end | Gemini picture |
| `split` | No | Two halves, A against B. The detective stands at the seam | Gemini picture |

**Rotation rule.** Do not repeat a family in two videos in a row. The variety check already refuses the same layout twice in a row. It does not yet know the banner option or the Gemini families.

**Prompt blocks for the Gemini families (superseded by section 8, kept for the layout ideas).** These used the brand block of section 3 with these changes. Remove the card sentence. Allow other people, because the suspects are people. Keep the rule that the picture shows no culprit, no weapon and no room of the answer.

> Scene block, `scene-lineup`: A {SETTING} scene fills the picture. Three labelled suspects, A, B and C, stand in a row in the middle. Each shows a different worried face. The detective stands at the right edge, with her hand at her chin. No suspect looks guilty.

> Scene block, `scene-clue`: A {SETTING} scene fills the picture. One clue lies in the foreground and a large magnifying glass shows it close up. A red "?" sits beside the glass. The detective stands at the right edge.

> Scene block, `face-lineup`: Four close faces in a row, labelled A, B, C and D, on a plain dark ground. The detective is the fourth figure. Each face has a different worried look.

> Scene block, `split`: The picture is split in two halves with a thin line. Both halves show the same setting with one small difference. The detective stands over the line at the centre.

The words go on in the composer or in the editor, not in Gemini: Gemini must not draw readable text other than the labels A, B, C, D or 1, 2, 3.

**Open items for these families**

- The suspects of a Gemini picture are one-off pictures. The suspect kit and likeness rules in AGENTS.md cover rig suspects. The owner decides whether a Gemini suspect in a thumbnail needs a likeness record too. Until then no such picture ships.
- Scenes with the pack's room need the owner's background approval (ADR 0042). A Gemini scene of another setting does not use the pack's room.
- The thumbnail licence gate is not built (section 5, step 5).
- The Gemini families need a detective layer from the rig. The composer cannot yet place the detective over a full scene picture. That is a later Slice.
- The ComfyUI Python environment and the tracing step for thumbnails are not built.

## 8. Reference-based scene prompts (2026-12-15)

**What the owner does:** in Gemini, upload the three `thumbnail_type_*.png` pictures in [assets/thumbnail_references/](../../assets/thumbnail_references/). Then paste one prompt below. Claude writes the prompts. The owner does not edit them.

**What Gemini makes:** a scene background only, in the style of the two references. It draws no detective, no grid card, no banner, no text and no letters. The composer adds all four on top. This keeps the grid letters from the pack, keeps the one detective of the series, and keeps the series character out of the polish step (ADR 0006, amendment 1).

**Style block.** Every prompt starts with it.

> Reference pictures are attached. They are finished YouTube thumbnails. Copy only their art style: flat cartoon shapes, saturated colours, soft glow behind the main subject, small star specks in the air, soft shadows and no photo look. Do not copy the woman, the red bar, the words or the letter grid. Make a new picture, 1920 x 1080 pixels, 16:9. Draw no person unless the prompt below asks for one. Draw no text, no numbers, no logo and no watermark. Draw no letters, except the single labels A, B and C if the prompt below asks for them.

**Scene prompts.** `{HUE}` is one of the config hues. `{SETTING}` is a plain place that does not match any room of the answer.

- `scene-clue` (clue close-up, like case 004):
  > {Style block} A {SETTING} at night with a {HUE} glow. A plain empty table fills the lower half. The upper half shows a blurred room. One odd clue lies on the table, for example a footprint, a stain or a dropped key. Leave the right third and the whole top strip empty and calm.

- `scene-lineup` (suspects):
  > {Style block} A {SETTING} with a {HUE} wall. Three people stand in a row in the middle, each with a different worried face, in plain clothes. No one looks guilty. Each has a white circle on the chest with one capital letter, A, B or C, as in the references. Leave the right third and the top strip empty.

- `scene-glow` (clean backdrop):
  > {Style block} An empty {SETTING} in {HUE} with a strong soft glow in the right half and a darker left half. No objects in the glow. Add a few star specks.

- `scene-split` (two halves):
  > {Style block} One {SETTING} split by a thin vertical line into two halves. The halves match except for one small object that is missing on the right. Leave the centre of the line free.

**After the owner returns a picture:**

1. Claude checks it: no text or letters, no detective, empty zones where the card, the banner and the detective go, and it reads at 168 x 94 px.
2. Claude writes the source, the prompt and the terms access date beside the file (section 5, step 5).
3. A suspect face needs the owner's likeness record before the picture ships.
4. The composer needs a background-image option for these scenes. It is not built, so the picture waits for a Slice.
