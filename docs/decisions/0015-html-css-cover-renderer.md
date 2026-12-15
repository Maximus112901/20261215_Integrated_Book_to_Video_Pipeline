# ADR 0015: HTML/CSS cover templates printed to PDF by Edge

Status: accepted (owner chose the options on 2026-11-21: Edge command line with no new dependency, RGB now, cover PDF first, builds not byte-identical, cover designs by Claude count as AI images). Date: 2026-11-21.

## Context
Book 1's cover is type-only, drawn with ReportLab (`core/cover_pdf.py`: 3 templates, 5 palettes). The owner saw that many covers on Amazon look AI-generated and wants designed, type-led covers that stand apart, built from HTML and CSS blocks. HyperFrames (HeyGen) is the idea they pointed to: it renders HTML, CSS and animation to video through headless Chrome [34]. It makes video, so only the idea is borrowed. Claude can write and tweak HTML and CSS well, and the owner can preview it in a browser. FR-40..43 and the cover geometry in `core/cover.py` already exist.

This adds a way to produce `cover.pdf` and touches the images disclosure, so it is a Decision. No new Python package is added.

## Decision
- **Renderer: Microsoft Edge's command line.** `msedge --headless=new --no-pdf-header-footer --print-to-pdf=<file> <file URL>`, started by Python's `subprocess` with a timeout and a fresh `--user-data-dir` in a temp folder, so a running Edge window cannot swallow the call. The Edge path is found in the usual install folders or set in `config.toml` (`[design] browser_path`), and a missing Edge stops with a clear message. Edge 157 is installed on the owner's PC.
- **Templates:** Jinja2 (already a dependency) fills HTML and CSS files under `puzzlebook/design/templates/`. Geometry comes only from `cover_geometry` in `core/cover.py` and is passed in as CSS variables in inches (full wrap with bleed, panels, spine, safe areas, the barcode box from config). KDP's math stays in one place. Text rules (`fit_title`, `subtitle_lines`, `back_blurb`) are reused from `core/cover_pdf.py`. The ReportLab cover stays as the fallback and the reference.
- **Exact size.** A spike on 2026-11-21 asked for 12.600 × 9.250 in and Edge wrote 12.597 × 9.250 in: the width snapped to 907 pt (12.6 in is 907.2 pt). So the renderer asks for the next whole point up, draws the background past the trim edge, and then crops `MediaBox` and `TrimBox` to the exact calculated size with pypdf (already a dependency). Cropping only removes overscan. A test requires the final size to equal the KDP formula to within 0.01 pt.
- **Local only.** Fonts are the OFL files in `assets/fonts/` loaded by `@font-face` from a file URL. A test refuses any `http://`, `https://` or `//` URL in a template. Edge is also started with its host resolver mapping every name to "not found", so a template cannot make a network request; this is to be verified in slice C1. The app still makes no network call (ADR 0008).
- **Colour: RGB for now** (owner choice). KDP says images "should be in CMYK" and states no whole-file colour mode [30]. Book 1's RGB cover was accepted. A CMYK step (Ghostscript or an ICC conversion) becomes its own Decision only if KDP's Previewer or a printed proof shows a colour problem. The CSS sets `print-color-adjust: exact` so Edge does not alter colours for print.
- **KDP checks built in** (each tested with pypdf on a built cover): one PDF page with back, spine and front [30]; bleed of 0.125" on the outer edges [30], [31]; every font embedded [31]; the barcode zone left empty, because covers with text or images there are rejected [32]; spine text only above the page minimum in `config.toml`. Image resolution (300 DPI) [31] applies only to raster art, and the first templates use none.
- **Images disclosure (owner choice, conservative).** Each template has a metadata file: `id`, `version`, `origin` (`claude` or `owner`) and a licence note. A cover built from a template whose origin is `claude`, or that uses any art Claude made, counts as **images = YES** under the draft-one rule. A new function in `content/llm.py` records it (an image item with a first event `source="llm"`, model `Claude Code (<model id>)`) in the same transaction as the book's cover choice, so that file stays the one door. If `ContentItem` cannot hold an image item without a migration, that migration is a separate step needing the owner's approval (ADR 0011 pattern). Re-labelling it human is not possible. KDP's page says "AI-generated images include cover and interior images and artwork" [1]; whether type and shapes written as code by a model count is our reading, so we answer "yes" (ADR-4: when unsure, yes).
- **Not byte-identical** (owner choice). Edge writes timestamps and its output depends on its version, so two builds of one cover differ in bytes, unlike the interior. `book.json` and `provenance.json` record the template id and version, the inputs and the Edge version. Tests compare page size, fonts, text and the barcode zone, not bytes.
- **Scope.** Cover PDF first (slices C1: one template that matches the `band` design; C2: a library of 3 to 5 type-led designs and a `cover-designer` skill). PNG images for listings and marketing come later as C3, from the same templates. Cover choices stay export flags and `book.json`; storing them in the database is separate roadmap work.

## Alternatives rejected
- **Playwright for Python** (planned first). It offers a font-ready wait, `prefer_css_page_size` and `print_background` [33], and can drive an installed Edge with `channel="msedge"`. It is a new dependency, and the docs did not say whether a separate browser download is still needed. The owner chose the command line. Taking Playwright later would not change the templates.
- **WeasyPrint:** needs system libraries that are hard to install on Windows.
- **Ghostscript or an ICC step now:** needed for CMYK, a new program to install; deferred (see Colour).
- **Pillow raster pipeline for CMYK:** turns text into pixels and loses the font-embedding check; no.
- **AI image generation for cover art:** out of scope; it is the look the owner wants to avoid.
- **Treat Claude-written templates as tool code (images = NO):** carries account risk if KDP disagrees; the owner chose the conservative answer.

## Trade-off accepted
- Edge's command line gives less control than Playwright: no explicit wait for fonts, and errors come as an exit code and a missing file. Tests and the whole-point crop cover the known gaps.
- Covers are tied to Edge. If Microsoft changes headless printing, a build can change; the recorded Edge version shows when.
- RGB only; colours may print differently from the screen.
- Every Claude-made template makes the images answer "yes", and a buyer may read that disclosure as AI art, though the cover is type and shapes.
- Two builds of one cover are not byte-identical.

## Sources and gaps
[30] KDP "Create a Paperback Cover", [31] "Paperback Submission Guidelines", [32] "Barcodes" (opened 2026-11-21 through a fetch agent). [1] KDP Content Guidelines for the images wording. [33] Playwright docs, partly read through a summary. [34] HyperFrames, from a search summary only. A spike run on 2026-11-21 (Edge 157, one page, a local font) printed one page with the font embedded as a subset and extractable text.

Gaps:
- **No official page opened documents the Edge flags** (`--print-to-pdf`, `--no-pdf-header-footer`, `@page` size). The Microsoft Learn and Chrome headless pages read do not mention them [35]. The behaviour here rests on one spike, not a documented contract; the DevTools Protocol reference was not opened. Slice C1 must test again before relying on it.
- C1 (2026-11-21, Edge 157.0.4341.60) settled the host-resolver block: with `--host-resolver-rules="MAP * ~NOTFOUND"` a local probe server got 0 requests, and 1 without it (a test keeps this control). It also showed Edge snaps the page width down (908 pt asked, 907.92 pt written), so the 2 pt oversize and the crop are needed, and that a body taller than the page prints a second page (the template clips with `overflow: hidden`). Still unchecked: that `print-color-adjust: exact` keeps the colours in a print.
- KDP's pages disagree on spine text: "at least 79" and "more than 79" pages, and 80 in Cover Creator [30], [31]. `config.toml` has 79; the contradiction is open and was not settled here.
- No KDP page gives a size tolerance for the cover, so the exact crop is a precaution, not a stated requirement. The KDP calculator showed a "system error" when fetched unsigned, so the owner still checks the final size in the calculator and the Previewer.
- No source says whether KDP treats code-written cover design as AI-generated; the page gives no examples [1].

## Addendum 2026-11-22
Claude-drawn vector illustration (an SVG written by Claude Code, no raster, no outside file) is in scope; "AI image generation for cover art" stays rejected. Such art makes the images answer "yes". The per-book design folder and licence gate are in [ADR 0020](0020-per-book-cover-design-and-licence-gate.md).

## Amendment 2026-11-28
"AI image generation for cover art" is now allowed in one narrow form: single objects from a local model, traced to vector, composed by Claude Code ([ADR 0023](0023-local-image-model-art-and-flat-style.md)). Raster art and hosted image APIs stay rejected.
