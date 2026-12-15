# ADR 0033: Case scenes take one grey per region

Status: accepted (the owner approved the plan, 2026-12-05). Date: 2026-12-05. Amends [ADR 0029](0029-series-character-and-case-scenes.md) (how a scene is traced). Requirements touched: FR-43.

## Context
Some case scenes of `ghost_dog_murder_mystery_word_search` showed blobs: two greys in a flat sky, dark patches in her hair, specks on the dog and the floor. The tracer already snapped every pixel to the nearest of the six greys, by lightness or by a character's anchor. That is the cause. Where a soft area of the draft sits on the midpoint of two steps, neighbouring pixels fall on both sides. In the scene-6 draft the sky measures L* 95.4 to 95.8 and the tint/paper midpoint is about 95.5.

This is a **Decision** because the scene tracer command gains packages (scikit-image, numpy). The app, `pyproject.toml`, stored formats and the build gate do not change.

## Decision
- `trace_case_scene.py` cuts the upscaled draft, shrunk by half, into regions with scikit-image's `felzenszwalb` (scale 100, minimum 60 pixels) [105], [106].
- Each region takes the grey most of its pixels snap to. The per-pixel rule is unchanged: black below L* 7, then the companion's and the character's anchors, then lightness.
- A region joins the grey of a larger touching region when their mean lightness differs by at most 2.0 L* and their greys are one step apart (`tools/image_art/regions.py`). A joined region is then compared as its host, so a gradient cannot pass one grey along.
- In a band of 7 pixels at each region edge, each pixel places the edge at full size, limited to the greys on the two sides.
- The tracer drops a path with no data, which vtracer can write and the build refuses.
- scikit-image 0.26.0 is pinned on the `uv run --no-project` command line. It is BSD-3-Clause, with some files under BSD-2-Clause and MIT [107]. It runs on this PC, calls nothing, and ships nothing in a book.
- The character and object tracers do not change.

## Alternatives rejected
Each was tried on the scene drafts and judged by eye.
- **A median blur before the snap:** about half the small patches went. The large blobs stayed.
- **Merging every small patch:** specks went, and so did glasses, eyes and mouths.
- **Merging small patches one grey step from their surroundings:** built and then removed. It also removed rain, most of the snow and the curtain folds.
- **Segmenting at the full traced size:** about 100 s a scene on this PC, and fine detail was lost.
- **Moving the tint/paper midpoint to L* 94:** the scene-6 sky cleared, and the scene-1 wall began to splotch instead. Any midpoint has some flat area on it.
- **Editing fills by hand:** possible, and repeated for each new scene.

## Trade-off accepted
- A region takes one grey whole. A faint shape inside a flat area can disappear: the pale comet of scene 6 does. The scene review has to look for it.
- Outlines are less smooth than with the per-pixel trace, and the traced files are larger.
- The settings were tuned by eye on one book's six scenes.
- Retracing a scene changes its bytes, so its likeness record is lost and the scene is checked and signed again (ADR 0030).

## Sources and gaps
[105] Felzenszwalb and Huttenlocher, the segmentation method. [106] scikit-image, `felzenszwalb`. [107] scikit-image licence.

Gaps:
- [105] was read as its abstract. It says the method keeps detail in low-variability regions and ignores it in high-variability ones. It does not address palette reduction, flat illustration or print.
- No source read supports the region vote, the joining rule, the edge band or the setting values. They are this project's judgement.
- No printed proof or KDP Print Previewer check was run.
