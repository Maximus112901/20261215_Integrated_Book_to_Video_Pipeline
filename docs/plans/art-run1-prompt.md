# Art run 1: nonstop prompt

Paste everything below the line into a new session at the repository root. The prompt is for the agent. It follows the approved plan and [ADR 0010](../decisions/0010-book-art-in-videos.md).

---

You run ART run 1 for this repository. Size: Decision, already approved. The owner approved the plan and the `pymupdf` dependency on 2026-12-06. Work without stops. Ask the owner only in the cases listed under "Stop conditions".

## Read first

1. `docs/ROADMAP.md`: status, "Art run order", phase rows ART-A and ART-B.
2. `docs/decisions/0010-book-art-in-videos.md`, `0001-rendering-stack.md`, `0002-video-pack-contract.md`, `0007-video-engine.md`, `0008-no-dead-frames.md`.
3. `docs/RISKS.md` line about book art, and `CLAUDE.md` domain rules.

## Goal

Draw the book art in the case file videos and animate it. Cover phases A and B of the approved plan. Do not start phase C or D.

## Fixed owner decisions

- Art is on by default.
- The licence gate stays on. It refuses a missing entry, `commercial_use` not true, a sha256 mismatch, a likeness result other than `unlike`, and `cover_pdf.licence = null`.
- A book with no valid cover licence gets the text badge only. The render must not fail for that reason.
- The owner approved adding `pymupdf` with `uv add pymupdf`. Add nothing else.
- No network call by the app. The art has no network use.
- Do not edit the KDP project. Do not edit `.claude/`.
- Commit only if the owner asks.

## Steps

### A. Foundation

1. Run `uv add pymupdf`. Then write a throwaway script in `work/` that rasterises one scene SVG and one cover PDF from each real book in `input/books/`. Open the PNGs with the Read tool. Record the time and the file size.
2. Judge fidelity. Compare the PNG with the SVG's intended look: shapes, colours, no missing paths, no black boxes. If it fails, use the fallback named in ADR 0001, and record the reason in ADR 0010. Do not ask.
3. Add the `ArtRasteriser` port in `application/`, the PyMuPDF adapter in `infrastructure/`, and the cache at `cache/raster/<sha256>_<w>x<h>.png`. The cache key uses the file hash and the size.
4. Add `ArtLicences` in `infrastructure/`. It reads the factory's `[[asset]]` format. Write tests for every refusal case, using synthetic fixtures under `tests/fixtures/`. Do not use real data in tests.
5. Add the `[art]` table to `config/video.toml`. Put every tunable there: raster scale, push-in end zoom, vignette size, badge height, badge opacity, bob amplitude, fade times, book mention length. No constants in code.
6. Wire the pack's `AssetRef` list into the render path through the composition root (`main.py`).

### B. Motion on screens

1. Add `clamp_rect` to `domain/camera.py` for a 4:3 scene in a 16:9 frame. Add `domain/art_motion.py`: a keyframe track with eased interpolation, a pure function of time.
2. Case hook screen: the scene art fills the stage with a slow push-in under the title text.
3. Round screens: a cropped art vignette in a rounded frame on the side panel. Never in the board area.
4. Act bumpers: an art strip slides in, with a small drift.
5. Cover badge: the front panel of the cover, about the configured height, beside the text `From: {Book Title} on Amazon`. Keep it inside `bottom_right_box`. Add a gentle bob.
6. Book mention segment (about 30 s, mid-video) and end screen: the cover large, a slow tilt, the Amazon line, two video slots on the end screen. Use only text from the pack for book facts.
7. Every new layer stays inside the safe zone. Extend the safe-zone check to cover them.
8. Every segment stays a pure function of time, so two renders match.

## Tests and gate

- Add thorough tests for: `ArtLicences`, the raster cache key, `clamp_rect`, the keyframe track, the safe-zone check, and frame determinism. Never weaken a test.
- Run `.\check.ps1 -Quick` while working. Run `.\check.ps1` at the end of A and at the end of B. Fix failures. Do not skip hooks.
- No full MP4 render in the default test run.

## Verification by sight

1. Render `still` images of the hook, a round, the book mention and the end screen for both books. Open each with the Read tool. Check the safe zone, the badge, and the text.
2. Render a 10 s `clip` of each new screen. Check the longest identical run is 3 frames or fewer.
3. Run `plan` and `generate` for ghost dog mystery 1 with art on. Write the result to `output/ghost_dog_murder_mystery_word_search/case-001/draft/`. Report the duration, the loudness (it must not change), and the render time against 1459 s.
4. Run the historical book. Its cover has no licence. Confirm the text badge appears and the render completes.
5. Run negative checks: change one hash, set `commercial_use` false, remove one entry. Each must refuse with a clear error. Use temporary copies, never the real files.

## Documents to update

- `CLAUDE.md` Stack line (PyMuPDF is now used, not planned).
- `docs/PLAN.md` §2, `docs/ARCHITECTURE.md` (describe only what is built), `docs/decisions/0010-book-art-in-videos.md` (status Accepted, add the fidelity result), `docs/RISKS.md` (note that art is on by default, the records are not verified for video use).
- `docs/ROADMAP.md`: mark ART-A and ART-B, and rewrite the status section in 15 lines or fewer.
- The render report prints the art files used and one line: the art is AI-generated and flat, the AI-use disclosure may not apply to non-realistic content, and the owner decides at upload.

## Stop conditions

Stop and ask the owner only if:

- PyMuPDF and the ADR 0001 fallback both fail the fidelity check.
- A step needs a new dependency other than `pymupdf`.
- A step needs a change to a domain rule, a stored format, or the layer rules.
- The gate fails and you cannot fix it without weakening a test.

For any other doubt, pick the smaller choice, record it in the final report, and continue.

## Final report

Short. Use these headings: **Implemented**, **Verification** (what you saw, with file paths), **Documentation**, **Outstanding**. Say what you did not verify. Never say a check passed unless it ran in this session.
