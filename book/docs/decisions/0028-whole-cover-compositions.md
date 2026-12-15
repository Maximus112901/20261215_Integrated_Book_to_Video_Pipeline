# ADR 0028: Whole-cover compositions from model drafts, on a full-front template

Status: accepted (owner approved the plan and answered four questions on 2026-12-04). Date: 2026-12-04. Amends ADR 0023 (single objects only) and ADR 0020 (licence record). Related: ADR 0008, ADR 0015, ADR 0022. FR-43.

Build state (2026-12-04): built. This covers the composition and likeness records, the `full` template, its render checks, the tools, five starter designs and the skill steps. No book uses a composition yet. Nothing was printed or checked in the Print Previewer. The owner's look at the covers is open.

## Context
ADR 0023 let the local model draw single objects only, and rejected whole model scenes after one trial. A spike on 2026-12-03 made 12 whole-cover drafts from word briefs with FLUX.2 klein 4B. All 12 kept the title zone empty. An auto trace with hand-picked colour anchors worked on a manor draft and a lantern draft, and failed on a keyhole draft. A hand redraw of the keyhole over three drafts worked. The owner likes the keyhole (three surrounds), manor and lantern styles and keeps all of them. The full-front covers came from a scratch script, outside the template, the licence gate and the flat checks. Nothing was printed or checked in the Print Previewer.

## Decision
- **Rule change.** A model draft may also be a whole-cover composition. It enters the cover only as vector art, traced or redrawn by hand over the draft. The draft image is a reference file and never part of the cover. Only books that start after this record can use it. A published book is never opted in.
- **Licence record.** The licence stays `model-traced`, so a composition cannot pass as `claude-drawn`. Each `[[asset.part]]` gains `scope` (`object` or `composition`, default `object`) and `method` (`trace` or `redraw`, default `trace`). Older licence files load unchanged. For a redraw, `tracer` names who drew it. Model, model licence, seed, prompt and reference image stay required.
- **Likeness record.** Art with a composition part needs an `[asset.likeness]` table: `checked_on`, `checked_by` (`owner`), `compared_with` and `result` (`unlike`). It is part of `LICENCES.toml`, so it joins the design hash. Interior art refuses a composition part.
- **Likeness check.** Claude compares the cover at 160 px with the covers on the pages saved for the niche. The owner searches Amazon by hand for the niche words and the device words, reads the first results page, and signs the record. A cover that reads as a seen cover (the same device with the same layout and colours) is dropped or changed. A shared device alone is allowed.
- **A new template, `full`.** The art covers the front from the spine fold to the outer bleed edge, with a protected title zone. It is a new template and not a `pop` layout, because a change to `pop` would change the fingerprint of every `pop` book. The spine is the field colour, with text only where `config.toml` allows it. The back keeps the `pop` back: field colour, blurb and a free barcode area.
- **Checks on `full`.** The flat checks of ADR 0023 run on the art. In a render of the art alone, at least 99.5% of the title-zone pixels must be within CIEDE2000 2 of the field colour. Every colour that covers 2% or more of the area behind the author line, subtitle or badge text must reach 3:1 contrast with that text. Art near the outer edge and a colour step at the spine fold are warnings.
- **Pillow** (MIT-CMU [90]) becomes a direct dependency, to read the rendered pixels. It is already installed through ReportLab. Headless Edge makes the render.
- **Two trace methods.** An auto trace with colour anchors per draft suits organic shapes. A hand redraw over the draft suits geometric frames and any draft where the trace breaks up.
- **Other books' covers.** The owner saves pages by hand (ADR 0022). Claude may read them and write layout traits in words only: no title, brand, ASIN or author. No cover is traced, copied into `designs/`, or given to the image model. An image prompt holds trait and style words only. The owner accepted the terms risk below on 2026-12-04.
- **Disclosure does not change.** `full` is a Claude-written template, so its build records an images item with an `llm` event, and the answer is images = YES [1]. The design hash covers the art, the licence file and the draft images, so a new draft or redraw records a new event. The composition record itself stays in `designs/<slug>/LICENCES.toml`. The build prints it as a `Licence:` line. `provenance.json` holds the hash and not the record.
- **Drafts may be reused.** The liked spike drafts may serve as reference drafts for a new niche when the subject fits (owner, 2026-12-04).

## As built (2026-12-04)
- **Rays (added by the owner during the build).** `full` draws the `pop` background rays behind the art, on by default. `rays = false` turns them off. The text colours must also reach 3:1 on the ray colour. The render check reads the art alone, so it does not see the rays.
- **Layout.** The title and subtitle stand in the title zone (`title_zone`, 0.30 to 0.50 of the front height, default 0.42). The badge has a ring in the field colour. The badge text keeps the `on_accent`/`accent` check, so the render check does not read behind it.
- **Design keys.** `full` needs `style = "flat"`, `art` and `art_palette`. It adds `title_zone`, `badge` and `author_ground`. It refuses `layout`, `title_tilt` and `title_extrude`.
- **Render check.** Edge draws the front art and its bleed at 100 px per inch, and `design/full_check.py` reads it. Errors stop the build before a file is written. A warning prints when more than 0.5% of a 0.25 inch trim edge band, or of the fold line, is not the field colour. The web page does not show these warnings.
- **Tools.** `tools/image_art/` holds `trace_scene.py`, `redraw_keyhole.py`, composition jobs in `make_jobs.py` and five starters in `styles/`. A starter has no likeness record.

## Alternatives rejected
- **A `pop` layout:** it changes every `pop` fingerprint and marks submitted books out of date.
- **The raster draft on the cover:** it breaks the vector-only gate.
- **An automatic likeness metric** such as LPIPS [89]: it needs other books' covers stored and a model dependency.
- **Tracing only, with no redraw:** the keyhole failed.
- **Reference covers given to the model:** barred.
- **A new licence value:** a second path to keep in step.
- **The render check as a skill script:** the build would not enforce it.
- **The owner writes all traits:** offered on 2026-12-04 and not chosen.

## Trade-off accepted
- The gate proves a record exists, not that it is true. A wrong seed, a wrong method or an unsearched likeness record passes.
- The likeness check is by eye and covers only the pages seen.
- Diffusion models can copy training images [86], [87]. A person must look at every cover.
- Cover images on saved pages go to Anthropic when Claude reads them. The data-usage page states 30 days of retention, or 5 years when training use is allowed, and 5 years for `/feedback` transcripts [85].
- **Terms risk.** Amazon's licence is limited to "personal and non-commercial use" [29]. Using what was seen to guide commercial covers may fall outside it. This record does not claim it is permitted.
- Reused drafts may make two books look alike.
- Protection of the art may be weak. The Copyright Office finds that prompts alone do not give enough control, while creative arrangement or modification can count, case by case [64]. This is a US view.
- The 99.5%, 2%, CIEDE2000 2 and 0.25 inch figures are our own guesses. 3:1 is WCAG's large-text figure [65], and no WCAG conformance is claimed.
- Not tested in print or in the Print Previewer.

## Sources and gaps
[1] KDP Content Guidelines, reread 2026-12-03. [83] KDP Create a Paperback Cover. [84] KDP Intellectual Property Rights FAQ. [85] Claude Code data usage. [58] FLUX.2 klein 4B card and [61] BFL Usage Policy, reread 2026-12-03. [64] Copyright Office report, Part 2. [86], [87], [88] image replication in diffusion models. [89] LPIPS. [90] Pillow licence.

Gaps:
- KDP says nothing about tracing, redrawing or likeness between covers.
- KDP's cover page gives no barcode size. `barcode_margin_in` still rests on the cover calculator screenshot.
- The data-usage page does not say in so many words that a file Claude Code reads is sent. We read that from "all user prompts and model outputs".
- [86], [87] and [88] were read as abstracts only. They do not test FLUX.2 klein and give no threshold for "too similar". [88] says replication is common in the text-conditional case, so word-only prompts do not remove the risk.
- [29] was not reopened since 2026-11-21 (owner-supplied text). No source says whether reading covers and writing traits is allowed.
- The Chrome headless page read does not document `--screenshot` or `--window-size`, and does not mention Edge. A trial on 2026-12-04 with Edge 158.0.4370.45 on this PC gave PNGs of the exact size and colours at five sizes, from 120 × 90 to 1300 × 1850. Another Edge version may differ. The build refuses a picture of the wrong size.
- Whether this account allows training use was not recorded.
- No source supports the title-zone or type-over-art thresholds.
