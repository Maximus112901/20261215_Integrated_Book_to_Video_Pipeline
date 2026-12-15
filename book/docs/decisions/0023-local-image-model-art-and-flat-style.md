# ADR 0023: Traced local-model objects in cover art, and a flat cover style

Status: accepted (owner approved the plan on 2026-11-28). Date: 2026-11-28. Amends ADR 0015 and ADR 0020.

## Context
Some objects are hard to draw as hand-written SVG. A spike on 2026-11-28 ran FLUX.2 klein 4B (fp8) in ComfyUI on the owner's 6 GB card (25 to 35 s per image, peak about 5.7 GB) and traced its images with vtracer into SVGs that pass `check_svg`. Single objects came out well, with flaws (a magnifier with two handles, odd rope on a life ring); whole scenes did not beat the hand-drawn art. The owner chose: the model for single objects only, auto-traced, with Claude composing the scene; a flat, outline-free look for the whole cover; the style written as a rule and a colour palette skill; for colour, art that stands apart from the background, with best-seller covers as inspiration; the look as a switch on `pop`; and no card behind flat art. ADR 0015 rejected AI image generation and ADR 0020's licence list had no value for such art, so this is a Decision. FR-43.

## Decision
- **An outside tool.** `tools/image_art/` holds the generate and trace scripts, run by hand through Claude Code against a ComfyUI server on 127.0.0.1. The app never imports or calls a model, and nothing is added to `pyproject.toml`, so ADR 0008 holds. The ComfyUI install and weights stay out of git; the README pins each weight file to a repository and SHA-256.
- **Single objects, traced.** The model draws one object; the tracer turns it into vector paths; Claude composes the scene. No raster enters the cover. Image prompts follow the prompt rule: the object and style only, with no personal data, brand, trademark, living artist or real person.
- **Licence `model-traced`** (art only). It needs at least one `[[asset.part]]` per traced object: name, model, model licence, seed, prompt, reference image (a file in `designs/<slug>/reference/`) and tracer. Allowed model licences: `Apache-2.0`. Parts under any other asset licence are refused, so traced art cannot pass as `claude-drawn`. The reference images join the design hash. The `Licence:` line names each part.
- **Disclosure stays images = YES.** KDP says "AI-generated images include cover and interior images and artwork", and the label holds "even if you applied substantial edits afterwards" [1]. Tracing is not treated as removing it.
- **`style = "flat"`** in `design.toml` (default `outlined`, which renders the same page as before): one flat field, no outlines, shadows or gradient, no art card; the same layouts and boxes. Template `pop` is version 2.
- **Build checks for flat only:** text on the field, `on_accent` on the accent and the accent title line on the field at 3:1 or more [65]; the art's main colour (first of `art_palette`) at CIEDE2000 [66] 20 or more from the field; `art_clue` in the palette and 20 or more from field, accent and text; art fills only from `art_palette`; no stroke, gradient, filter, mask, pattern, `<style>`, `style=`, `class=` or see-through fill. A flat design with art must give `art_palette`. The last two points are stricter than the approved plan.
- **Skill:** `colour-palette` (palette roles, starters, patterns seen on the owner's saved result pages, and `snap.py`, which maps traced fills to the palette). `cover-designer` is updated.

## Alternatives rejected
- **A hosted image API:** a new external call and a cost; ADR 0008.
- **Raster art:** breaks the vector-only gate and brings in KDP's DPI rule.
- **FLUX.2 klein 9B:** its card says non-commercial [58].
- **A separate `flat` template:** two near-identical templates to keep in step.
- **Whole scenes from the model:** the spike's scene was no better than the hand-drawn cover.
- **Hand-redrawing each reference:** only one was tried; much more writing per picture.

## Trade-off accepted
- The gate proves a record exists, not that it is true: a wrong seed or a drawn-over reference passes.
- Model output may resemble existing art or marks. BFL says an output "may not be unique" and puts the IP check on the user [61]. A person must look at every object.
- Protection of the art may be weak: the Copyright Office finds prompts alone unlikely to be enough, while human selection and arrangement can count [64]. This is a US view.
- Both thresholds are weak guides. 3:1 is WCAG's large-text figure, applied to all cover words including the badge's small word; no WCAG conformance is claimed. The 20 colour step has no source: blue on blue measured about 10 and navy on that blue about 36.
- The checks do not judge the look, other art colours against the field, or how the cover prints.
- A rebuilt `pop` cover is recorded as a new images event because the template changed; the answer was already YES.
- The tools depend on a large install that is not backed up and can be rebuilt only while the pinned files stay published.

## Amendment 2026-11-28
[ADR 0024](0024-model-traced-interior-art.md) extends the art licence gate and model-traced art to interior pages (tag objects: code built).

[ADR 0028](0028-whole-cover-compositions.md) allows a whole-cover composition traced or redrawn over a model draft, with a likeness record. It replaces "single objects only" for covers.

## Sources and gaps
[1] KDP Content Guidelines, reread 2026-11-28. [58], [59] FLUX.2 klein 4B and its fp8 repository, Apache-2.0. [60] VAE and text encoder repositories. [61] BFL Usage Policy. [62] vtracer, MIT. [63] ComfyUI, GPL-3.0. [64] Copyright Office report, Part 2. [65] WCAG 2.2. [66] Sharma et al. [67] Cohen-Or et al., background for the skill's hue contrast.

Gaps:
- No page read says who owns an output; BFL's terms of service were not opened.
- The VAE and text encoder were matched by SHA-256 to repositories tagged Apache-2.0; neither page states a licence for that file alone. ComfyUI's tutorial links a different VAE from a repository tagged non-commercial [60].
- KDP says nothing about tracing.
- [67] was read as an abstract only; it does not support any number here. A paper on two-colour harmony (Ou and Luo, 2006) refused the fetch and is not cited.
- Not tested: a printed proof, the Previewer, interior pages, other themes.
