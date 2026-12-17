---
name: cover-designer
description: Design or redraw a book's cover art and look, as vector SVG (hand-written, with optional traced local-model objects) plus a design.toml, checked on a scratch build at full size and thumbnail size. Use when asked to design, redraw, restyle or review a cover, or when a book's design folder needs art.
---

<!-- Ideas borrowed in our own words from two MIT-licensed skills, neither installed:
     nimadorostkar/Claude-Skills-collection (visual-design: hierarchy, grid, palette limits, thumbnail test)
     code-katz/claude-illustrate-skill (render, look, refine in at most three passes). -->

# Cover designer

Covers are Jinja HTML/CSS templates (`story`, `pop`, `full`) printed by Edge, with per-book art in `assets/books/<slug>/` (ADR 0015, ADR 0020). You write the art and `design.toml`; the code owns geometry, licence checks and disclosure. Read the status of the root `docs/ROADMAP.md` first.

## Hard limits (do not relax)

- **Vector only.** Compose `art.svg` yourself. No hosted image API, no raster in the art, no outside image, no downloaded art. The SVG gate in `puzzlebook/design/design_folder.py` refuses `<image>`, `<script>`, `<foreignObject>`, event attributes and outside URLs; fix the SVG, never loosen the gate.
- **The local model draws single objects** (ADR 0023) **or a whole-cover composition draft** (ADR 0028, below), through `tools/image_art/` with the weights its README pins. The draft reaches the cover only as vector art, traced or redrawn. You set the colours and add the story cue. A prompt holds subject and style words only: no personal data, brand, trademark, living artist or real person. Check each object for model flaws (a second handle, extra rope) and for a likeness to a known mark or character; redraw or drop it.
- **Record every traced object and composition draft.** Save its reference image in `assets/books/<slug>/reference/`, set the art's `licence = "model-traced"`, and add one `[[asset.part]]` per object or draft (below). Never label traced art `claude-drawn`.
- **Numbers come from the project, not from this skill.** Trim, bleed, spine, safe areas and the barcode box come from `cover_geometry` and `config.toml`. Colour is RGB (ADR 0015). Do not apply a generic "3 mm bleed", "CMYK" or "300 DPI" rule from any design advice.
- **Fonts only from `assets/fonts/fonts.toml`** (`atkinson-bold`, `bebas-neue`, `oswald-bold`). A new font is a licence check first (CLAUDE.md), not a design choice.
- **Licence entry for every asset** in `assets/books/<slug>/LICENCES.toml` (`licence = "claude-drawn"` for art wholly written by you). The build refuses an asset without one.
- **Disclosure stays images = YES.** Claude-drawn and model-traced art both go through `export --chatbot "Claude Code (<model id>)"`, which calls `record_cover_design`. Never relabel it human.
- **Nothing else's look:** no other brand's mark or trademark, no living artist's style, no real person.
- **Never upload or open KDP.** The Print Previewer is the owner's step.

## Design checklist

1. One focal point on the front, in this order: title, art, subtitle, count badge.
2. Art stays inside the front panel's safe area (`full` art may run to the bleed); nothing sits in the barcode zone on the back.
3. Two to three palette colours plus neutrals. A new book's cover is `pop` with `style = "flat"` (no outlines, no art card) unless the owner asks otherwise: follow the `colour-palette` skill. `design.toml` without a `style` key renders `outlined`, so write the key. An `outlined` cover (the older books) uses the thick dark outline and four to five solid colours.
4. At most two fonts; the title font is a `title_font` id in `design.toml`.
5. Look different from AI-looking shelf covers: bold shapes, no gradient mush, no tiny detail that disappears when small.

## Owner's cover preferences

From the owner's comments on the era murder mystery cover (2026-11-28). Apply them to new covers and to refinements.

- **Shapes look natural.** Objects assembled from rectangles and circles were rejected. Use a clear centrepiece and trace the objects that are hard to draw by hand.
- **Refine, do not redesign.** A refinement keeps about 70 to 80% of the cover: palette, retro look, composition, centrepiece, supporting objects and count badge.
- **One cohesive title.** Little letter-spacing, and no three competing text treatments (`type_tracking = "tight"`).
- **Genre leads the title.** The genre phrase (here "Murder Mystery") is the strongest line, the lead word stays distinct and the puzzle type stays clearly readable (`title_emphasis`).
- **Simple, legible banner.** Prefer concise copy. The banner prints the listing subtitle, so shorter cover-only wording is a change to ask about first; on this book the owner kept the subtitle and had it set larger.
- **Balance without clutter.** Even spacing between the centrepiece, supporting objects, badge and title; no extra illustrations beyond the one that carries the theme.
- **Subtle mystery detail.** An evidence marker, case-file motif or muted crimson accent; no gore and nothing overly dark. `flat` allows no shadows.
- **Finish.** A vintage illustrated detective-puzzle look: intriguing, sophisticated, approachable, and eye-catching at thumbnail size.

## Composition styles the owner likes

From the A1b spike (2026-12-03). All are liked: none replaces the others. Choose by the book's story, and vary them between books. Each is a starter design in `assets/styles/`: `keyhole-arch`, `keyhole-shape`, `keyhole-plate`, `manor` and `lantern`.

Shared: flat colour with no outlines, a plain title zone in the upper part, one large focal scene in the lower part, a warm light against dark shapes, and one red accent.

| Style | Composition | Draft seeds |
|---|---|---|
| **Keyhole** | A street seen through a keyhole: lamp post, cobbles, a lone figure in a long coat and hat, a red shadow or wall. Surround: a yellow arch (701, 703), a yellow keyhole outline (702), or a full-width yellow plate (704) | keyhole 701–704 |
| **Manor** | A house seen from the front against a large cream moon, dark walls, lit yellow windows, one red door | manor 703 |
| **Lantern and clock** | A silhouetted figure holding a lantern before a very large cream clock face with a dark rim, tick marks and a red hand | lantern 703 |

- Keep a new composition unlike any other book's cover. A keyhole, a lit house and a hatted figure are common devices.
- A starter is for books that start after ADR 0028. Never opt a published book in. Reusing a starter may make two books look alike, so tell the owner which books use it.

## Compositions on the `full` template

`full` puts one composition over the whole front, with the title over a plain upper zone (ADR 0028). `pop` stays the template for covers built from several objects.

1. **Start from a starter** when its scene fits: copy its folder to a candidate folder. It already holds its part records and reference images, so do not stage them again. It needs only the owner's likeness record (step 5). Go to step 6.
2. **Draft.** Write one brief per scene in a TOML file (`name = "scene"`), then run `make_jobs.py --style composition --colours "<palette in words>" --field "<zone colour>" --seeds 4 --first-seed <n> --to <jobs.json>`, then `generate.py`. A brief never describes another book's cover.
3. **Pick** after looking at every draft: the upper 45% is empty, no letters, no wrong hands or objects.
4. **Vector.** Try `trace_scene.py` with an anchors file per draft (`colour-palette` skill). Add `--lift <n>` to move the art up. When the trace breaks up (geometric frames did), redraw it by hand as flat paths over the draft, as `redraw_keyhole.py` does. Give the SVG `preserveAspectRatio="xMidYMax slice"`; a 1024 × 1536 view box fits.
5. **Records.** Stage each draft with `stage_art.py --kind cover --scope composition --tracer "<script or who redrew>"` (add `--method redraw`). Record every draft that shaped the art. The build needs the owner's `[asset.likeness]` record. **Never fill it in yourself**, and never copy one to another book. A scratch build needs the owner's say before you write a trial record. Write traits of other books' covers in words only, and never trace one or give it to the image model.
6. **`design.toml`:** `template = "full"`, `style = "flat"`, `art`, `art_palette`, and usually `title_accent = true` with `title_emphasis = "<the genre words>"`. Optional: `title_zone` (0.30 to 0.50 of the front's height, default 0.42), `badge` (`right`, `left`, `none`), `author_ground = true` (a field strip under the author name), `rays = false` (rays are on by default), `type_tracking`. `full` refuses `layout`, `title_tilt` and `title_extrude`.
7. **Build and read the output.** Errors: art in the title zone, or a light colour behind the subtitle or author name. The author line sits near art units 1380 to 1440 of 1536, so lift the art or set `author_ground`. `Warning:` lines name art at the trim edges or the spine fold. Art that bleeds on purpose warns too: say which warnings are intended.
8. **Look** at full size and at 160 px, then show the owner.

## Art brief

Write it before any art, show it in chat, and keep it as the comment at the top of `art.svg`.

1. **Story:** one sentence saying what happened or is about to happen.
2. **Focal point:** one object, the largest shape, readable at 160 px.
3. **Three depth layers:** a back shape (window, door, map, moon), the centrepiece, and one to three front objects that overlap it. Separate the layers by light-to-dark steps (`colour-palette` flat rule).
4. **Clue:** one object in `art_clue`, and nothing else in that colour.
5. **Richer objects:** trace the centrepiece and any object with a natural shape (ADR 0023). Keep two or three inner shades per traced object so it has volume. Drop a detail that disappears at 160 px.

## Candidates

For a new cover or a redraw, make **two or three** candidates before refining one. A refinement of an approved cover needs one only.

- Each candidate is its own folder under the scratchpad, with `design.toml`, `art.svg` and `LICENCES.toml`. Build it with `--design`.
- Vary something that shows at thumbnail size: palette, focal object, or `layout`. Not only a shade.
- Compare them with `cover_compare.py --new <a.pdf> <b.pdf> <c.pdf> --to <scratch folder>` (add `--old` for an earlier cover). Read the sheets, say which one you would pick and why, and let the owner choose.
- Copy only the chosen folder to `assets/books/<slug>/`.

## Model-traced objects

1. Generate several seeds of one object (`tools/image_art/make_jobs.py --style flat`, then `generate.py`; see `tools/image_art/README.md`), and look at them all.
2. Trace the chosen ones (`trace.py`, which uses `cutout` mode for single objects).
3. Run `uv run python .claude/skills/interior-art/scripts/stage_art.py --kind cover --jobs <jobs.json> --to assets/books/<slug> "<part name>=<job name>" ...`. It copies each chosen PNG to `assets/books/<slug>/reference/` and prints its `[[asset.part]]` table, after checking seed and prompt against the image's saved workflow.
4. Snap the colours (`colour-palette` skill), then compose the scene in `art.svg`. Draw windows, ground and the clue yourself.
5. Record the parts: paste the printed tables under the art's entry. Do not retype a seed or prompt. The shape:

```toml
[[asset]]
file = "art.svg"
source = "Composed by Claude Code from traced local-model objects"
licence = "model-traced"
commercial_use = true

[[asset.part]]
name = "liner"
model = "FLUX.2 klein 4B fp8"
model_licence = "Apache-2.0"
seed = 502
prompt = "..."
reference = "liner.png"
tracer = "vtracer 0.6.15"
```

Changing an existing book to flat or to traced art is the owner's choice. Show a scratch cover first.

## Series character

The series detective's art is in `assets/characters/auburn-curls/` (ADR 0029): a colour master and six grey poses. `uv run python -m puzzlebook.cli check-character --id auburn-curls` runs its gate. Only the owner adds the master's likeness record. Case scenes are built. For a cover, set the character's master paths inside `art.svg`, add each fill to `art_palette`, and give the part `character = "auburn-curls"` in `LICENCES.toml`. A scratch candidate is in `previews/`. The owner signs the cover's likeness record.

## Badges beside the count (pop only)

`badges = ["format", "solutions"]` in `design.toml` adds small stickers beside the count badge. The words come from the built book: the puzzle type's name, and "Solutions Included" (every built book has solution pages). `"large-print"` adds "Large Print". Put it first on a large print book; the build refuses it on any other book. Never type a count, a page number or a claim into a sticker. `card-top` puts them in the gap between the card and the ribbon. `stack` puts them over the card's lower edge. The build refuses a row that cannot reach the minimum type size. At 160 px the stickers do not read, so the title and the art must carry the thumbnail. A design with no `badges` key prints exactly as before.

## Polish in Gemini (cover and thumbnail only)

After a local draft, the owner may polish it in Gemini (Nano Banana) by hand. The app never calls it. The prompt is in [video/docs/thumbnail-gemini-prompts.md](../../../../video/docs/thumbnail-gemini-prompts.md). Never polish a rig part, a case scene, the series character master or a companion master. Steps:

1. Open the tool's terms page. Record its address and the access date.
2. The owner runs the polish prompt and returns the picture. Save it in `reference/`.
3. Trace the polished picture to vectors, so the cover stays vector art. For a detailed flat picture, use `tools/image_art/trace_polished.py`, which keeps the picture's own colours.
4. Add `[asset.part.polish]` under the part: `tool`, `run_by = "owner"`, `image`, `prompt`, `terms_url`, `terms_accessed`. The build refuses a missing image, a non-https address, and a polish on a scene, character or companion part.
5. Compare the polished picture with the local one. Check that the likeness, the shapes and the words held. At most 2 polish rounds for each picture. The owner signs the likeness record.

## Reusing a design

A book may use a folder not named after it (`--design`; `book.json`'s `cover.design` names it). **Before reusing or exporting an existing design, report its style to the owner:** run `uv run python .claude/skills/cover-designer/scripts/design_report.py assets/books/<folder>`, which prints the folder, `template`, `style` (no key means `outlined`), `layout`, each art licence and whether the build gate passes. An `outlined` design is reused only after the owner says so.

When replacing a look, compare old and new at full size and thumbnail size: copy the old `cover.pdf` into the scratch folder (the script refuses `out/`), then

```powershell
uv run --with pymupdf --with pillow python .claude/skills/cover-designer/scripts/cover_compare.py --old <copy.pdf> --new <scratch cover.pdf> --to <scratch folder>
```

It writes the wrap, the fronts, the author line, and thumbnails 500 and 160 px tall. `--new` takes up to three files, labelled A, B and C, and `--old` is optional. Read them all.

## Several writers

The writer field (`--chatbot`) holds at most 40 characters. Name who drew the final art. Join several only when they fit, for example `Claude Code (Opus 5.5 + Sonnet 5.5)`. Otherwise name the main one there, and name the others in the art's `source` line in `LICENCES.toml` and in your report. Never drop the AI name or use a person's: images stays YES.

## Procedure

1. Read the book's `assets/books/<slug>/design.toml`, its `art.svg` if any, and the matching `template.toml`; report the style (above). Write the art brief and plan the candidates (above). Pick `template` (`story` dark, `pop` bright flat objects, `full` one composition, see above) and `palette`. `pop` also takes `layout` (`stack`: title on top; `card-top`: art card high, title below), `title_accent`, `title_tilt` (-6 to 6 degrees) `title_extrude` (not with flat), `type_tracking` (`wide` or `tight` letter-spacing) and `title_emphasis` (whole title words set on their own largest line, which takes the accent); vary them so books do not look alike.
2. Write or edit `art.svg` with a short comment on what it shows. Keep it flat shapes.
3. Build a **scratch** cover (`run-app` skill: scratch folder, `--db` and `--out` on scratch paths; `html-cover` or `export --design` as `content` Step 4 shows). Never write into the real `out/`.
4. Render the front: `.\scripts\render-pages.ps1 -Pdf <scratch cover.pdf> -Pages 1`. Read the PNG.
5. **Thumbnail look.** Amazon shows a cover about 160 px and 500 px tall. `cover_compare.py` (above) writes both; a book with no earlier cover needs only `--new`. Read them: can you read the title, and is the focal point clear? Say so if you could not run it.
6. Refine, at most **three** passes (steps 2 to 5), each fixing something you saw. Then stop and show the owner.
7. Fill `LICENCES.toml`, then build once more and check the `Licence:` line per asset in the output.

## Report

Short: template, palette and fonts chosen; what you looked at (full size, thumbnail) and what you saw; the licence lines printed; the images answer (YES); what you did not run (Print Previewer, real print). The owner approves the look before upload.
