# ADR 0024: Model-traced art on story-book interior pages

Status: accepted (owner approved on 2026-11-28). Slice A (tag objects) code built the same day, with 14 owner-approved `eras.v1` objects. Slice B (case pictures) code built and owner-checked with stand-in art the same day; no real case art yet. Date: 2026-11-28. Amends ADR 0020 and ADR 0023.

## Context
A story book's case pages are one paragraph with grey props drawn in code and scattered by seed; nothing on the page shows that case. The owner wants model-drawn art there: one hero object per case opening, and drawn versions of the story tag props (key, blade, candle and so on). The generic desk props stay code-drawn. ADR 0023 covers cover art only, the interior has no art files and no licence gate, and no reply kind asks for an object to draw, so this is a Decision.

## Decision
- **Same outside tool.** `tools/image_art/` and its model, run by hand as in ADR 0023. The app calls no model and gains no dependency. The prompt rule is unchanged: object and style only.
- **Two homes for the art, each with its own `LICENCES.toml` and `reference/`:**
  - tag objects, shared by a story pack: `puzzlebook/assets/interior_art/<pack id>/<tag>.svg`;
  - case heroes, per book: `designs/<slug>/interior/case-<n>.svg`. They do not go in the cover's `LICENCES.toml`, whose bytes are part of the cover design hash. A `designs/<slug>/` folder holding only `interior/` does not count as a cover design.
- **One gate.** The interior loader reuses the ADR 0023 checks: a `model-traced` entry with one `[[asset.part]]` per object, an allowed model licence, a reference file, the SVG check and the flat check. An art file with no entry stops the build.
- **Grey palette.** The book prints in black ink, so fills come only from `#000000`, `#595959`, `#949494`, `#C7C7C7`, `#E5E5E5` and `#FFFFFF`. The lightest grey is about 10% ink, the minimum KDP recommends for grey fills [68]. The dark end is spread wide because mid tones print darker [71]. An object's outer edge is `#949494` (3.0:1 on white, a figure borrowed from [69]) or darker. Fills are mapped to greys by lightness, not by CIEDE2000, because hue is lost in grey [70]. The `interior-palette` skill holds the rules.
- **Drawn by our own code.** A small renderer turns the checked paths into ReportLab vectors (`M`, `L`, `C`, `Z` and `translate`, plus what the traced files turn out to need). Anything it does not understand stops the build; nothing is skipped silently. No raster enters the interior.
- **Opt-in per book.** Interior art is used only when `designs/<slug>/interior/` holds a `LICENCES.toml`. Without it a book builds as today, even if its pack has tag art, so a book already submitted does not change on a rebuild. A missing hero or tag object falls back to the code drawing, and the build lists what is missing.
- **Choosing the hero.** A new reply kind through `content/llm.py`: the prompt holds the niche, the saved case openings and the rules; the reply is strict JSON with one short object phrase per case. A phrase naming any part of that case's solution is refused. It is stored as a `ContentItem` of kind `illustration`, category `text`, with an `llm` event. No new table. Human-only mode makes no prompt and takes no reply.
- **Disclosure.** A build that uses any interior art records an `images` item with an `llm` event, so the answer is YES whether or not the cover uses model art. KDP counts interior images and artwork, "even if you applied substantial edits afterwards" [1].
- **Export.** `book.json` gains an interior art record (pack id, folder name, hash; never a path) and moves to format 3. The hash covers the art, licence and reference bytes.
- **Rule (CLAUDE.md, ARCHITECTURE §7):** "Fonts and art are cleared for commercial print before use" extends to interior art and names its two folders.

## Alternatives rejected
- **Raster images in the PDF:** brings in KDP's 300 DPI rule [68] and breaks the vector-only gate.
- **An SVG library such as svglib:** a new dependency for the few path commands a tracer writes.
- **The object phrase inside the case reply:** books already written would need their cases written again; the owner chose a separate step.
- **Keywords picked by code from the paragraph:** cannot judge what is drawable or what gives the answer away.
- **Tag art in force for every book on a pack:** would change published books on a rebuild.
- **Replacing the generic desk props:** more objects to check for little story gain.

## Trade-off accepted
- All of ADR 0023's: the gate proves a record exists, not that it is true; output may resemble existing art or marks [61]; a person must look at every object.
- The spoiler check matches names. A picture can still hint at an answer without naming it.
- The tracer works in a ten-colour palette today. It needs a grey mode; until real objects have been traced, whether shapes merge in grey is unknown. Slice A judges this before any book uses them.
- On a grey ground (envelope, table) a mid-grey edge falls to about 1.5:1.
- Flat art has no outlines, so a white part may disappear into the white sheet.
- Thin traced slivers are not measured against KDP's 0.75 point line minimum [68].
- The repository grows by the art files and their reference images.

## Sources and gaps
[1] KDP Content Guidelines. [61] BFL Usage Policy. [68] KDP Paperback Submission Guidelines. [69] WCAG 1.4.11. [70] Gooch et al., Color2Gray. [71] ICC registry, FOGRA47.

Gaps:
- No source gives a grey palette for this kind of art: the step values are our judgement. [69] is written for web pages and [71] describes offset printing, not print-on-demand. A dot-gain paper that was tried returned an empty page and is not cited.
- [68] words the 10% as a recommendation and says nothing about vector art. It was read through a fetch agent, with long sentences paraphrased.
- The existing desk scene allows 8% ink (`core/scene/palette.py`), under that recommendation. This decision does not change it.
- Not tested: model objects in greys, a printed proof, the Print Previewer.
