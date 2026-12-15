# Plan: Black oblong head for the hidden figure in Beat 1 of the POV cold open

**Size:** Tweak (user-visible bug fix on the existing cold-open stack; no new dependency, format, or domain rule).

## Problem (confirmed in code)

Beat 1's foreground shoulder layer deliberately excludes the head:

- `src/kdp_longform/infrastructure/cold_open_page.py:44-45` — `# The rig parts of each foreground layer. No head: hair or a hat would show.` / `SHOULDER_PARTS = ("torso", "arm_left", "arm_right")`
- `_layers()` (`cold_open_page.py:145`) places that headless torso+arms layer at `(-430, 640)`, height `1500`, in both looks (`shoulder.svg` dark, `shoulder-colour.svg` colour).

Result: the hidden figure reads headless in the first scene of every POV cold open, masked and in the unmasked replay.

Other beats are **not** headless and are out of scope: Beat 2/4 show POV hands only, Beat 3 shows no figure, Beats 5–7 show the shaded head with lit mouth.

## Owner decisions (2026-12-12)

1. **Beat 1 only.** Do not add heads to Beats 2/4 or change the void puppet (Beats 5–7).
2. **Black oblong in both looks** (masked dark and unmasked colour). Not the rig's real head in the replay.
3. **Generic torso-relative geometry**, not the rig head's own bounding box: no head-size, hair, or hat trait may leak (ADR 0023 masking rule).
4. **Proportions tunable in config**, not code constants.
5. **Verification = re-render just the cold open.** The owner splices manually. No full-video regenerate, no splice automation in this change.

## Design

Bake one generic ellipse into the shoulder SVGs (both looks), generated in Python with the other layers. No template/JS changes: the existing `<img id="shoulder">` / `#shoulderC` placement, `blur(5px)` filter, and breath tween (`cold-open.js:94-98`, whole-layer `y` move) then apply to the head automatically, so it breathes with the torso and cannot desync.

- Fill: `DARK_FILL` (`#0B0D11`, `cold_open_layers.py:26`) in both looks.
- Centre x: posed head centre in the `stand` pose (from `figure_parts` for the `head` part), i.e. alignment only — never its width/height.
- Width: `head_width_frac × torso bbox width` (torso part alone, posed `stand`).
- Height: `width × head_aspect` (vertical oblong, aspect > 1).
- Bottom: overlaps the torso bbox top by `head_overlap_frac × height`, so there is no neck gap on any rig.

Mask safety: ellipse width derives from torso width — torso **build** is already the one trait Beat 1 may show (`MASKED_SHOWS[1] = ("build",)`, `domain/cold_open_mask.py:17`, guarded by `check_mask` against `SHARED_TRAITS`). Hair outline, hat, height and carried prop still never show; the figure is a cropped foreground (feet off-screen), so stature is unreadable. **`check_mask`, `MASKED_SHOWS`, silhouette facts: unchanged.**

## Implementation steps

1. **Config** — `config/video.toml`, `[pov_cold_open]`: add `head_width_frac`, `head_aspect`, `head_overlap_frac` with a comment why (generic Beat 1 head; size is a share of torso width so no head trait shows). Pick sane starting values; final values are tuned from the render in step 7.
2. **Settings** — `src/kdp_longform/domain/settings.py` (`PovColdOpenSettings`, ~line 230): add the three float fields with why-comments, following neighbouring fields.
3. **Validation** — `src/kdp_longform/infrastructure/config.py` (`_check_pov_cold_open`, ~line 171): reject non-positive values, `head_width_frac > 1`, `head_overlap_frac >= 1`, with `ConfigError` naming `[pov_cold_open]` (existing message style).
4. **Layers** — `src/kdp_longform/infrastructure/cold_open_layers.py`:
   - Add a helper (e.g. `head_oblong(rig, settings) -> tuple[float, float, float, float]`) returning `(cx, cy, rx, ry)` in rig units for the `stand` pose, using the same `figure_parts` + `moved` + `_numbers` machinery as `posed_layer`. Descriptive names only (repo rule: no single-letter variables outside `i`/`j`/`_`). Docstring must state *why* generic: no head size/hair/hat trait.
   - Extend `posed_layer` with an optional oblong parameter (default off, so target/hands/grip callers are untouched): append `<ellipse … fill="{DARK_FILL}"/>` and include the ellipse extremes in the bbox `xs`/`ys` so the layer crop grows to include it. Use `<ellipse>`, not `<path>`, so existing path-count tests are unaffected.
5. **Page** — `src/kdp_longform/infrastructure/cold_open_page.py`:
   - `_layers(assets, art)` gains the `PovColdOpenSettings` parameter (already available at the sole call site, line 104); pass it to the shoulder layers only, for **both** `dark` and `colour` looks.
   - **Placement compensation (required):** adding the head grows the layer bbox upward, and `_layers` anchors by bbox top-left with fixed stage height — without compensation the torso would shrink/shift on screen. Preserve the torso pixel-for-pixel: compute the reference bbox without the oblong (B0) and with it (B1); keep the old rig→stage scale (`1500 / B0.height`); new stage `x/y = old_x/y + (B1.left − B0.left) × scale` (same for top), new `w/h = B1.w/h × scale`. Torso/arms land exactly as today; the head extends above the old top.
   - Update the line-44 comment: headless-by-design is replaced by "generic black oblong; hair/hat/head-size never show".
   - Import the new helper; keep imports sorted (Ruff/isort style of the file).
6. **Explicitly unchanged:** `templates/cold_open/index.html` and `cold-open.js`; `part_svg`/puppet part files and indices (the oblong is not a rig part — `puppet_frames`, `hidden_indices`, `case.js` puppet data untouched); timeline, mask, facts, planner, audio.
7. **Tune from a render:** run the cold-open render (step “Verification”) and inspect the Beat 1 contact-sheet/qA frame. Adjust only the three config fractions until: ellipse joins the neck with no gap, no hair/hat edge, head top inside the stage, no collision with the Beat 1 thought text box (`text_box` y=790; shoulder top is at stage y=640, so this should hold). Re-render cold open only per tune iteration.

## Tests (`tests/test_cold_open_page.py`, using the existing fixture rig, head pivot x=512, torso path x 472–552)

- Both `assets/shoulder.svg` and `assets/shoulder-colour.svg` contain exactly one `<ellipse` with `fill` = `DARK_FILL`; no other generated layer (`hands2`, `hand_left4`, `hand_right4`, target) contains one.
- Ellipse geometry is generic, not rig-head-derived: `cx` equals the posed head centre x; `rx` equals `head_width_frac × torso_width / 2` for the shipped config values; ellipse bottom is below the torso top by `head_overlap_frac × height` (overlap, no gap); changing the fixture head part's size (not position) does not change the ellipse size — this pins the no-trait-leak property.
- Placement compensation: `case_data()["layers"]["shoulder"]` maps the torso bbox to the same stage rect as the pre-change layer (assert against the computed reference, not hard-coded px from a real rig).
- Config validation: a `video.toml` copy with a bad fraction (≤0 or >1 where applicable) raises `ConfigError` naming `[pov_cold_open]` — follow existing config-test patterns; search first for existing `_check_pov_cold_open` tests and extend rather than duplicating setup.
- Existing determinism test (`test_the_same_inputs_write_the_same_files`) covers the new SVG bytes; no test may be weakened.

## Verification

1. `.\check.ps1 -Quick` while working; full gate `.\check.ps1` (Ruff check + format check + all pytest) before reporting done. Never report a check as passed unless run in-session.
2. Re-render just the cold open for case-005 (the filmed case with a POV cold open):
   `uv run python -m kdp_longform cold-open ghost_dog_murder_mystery_word_search case-005`
   Confirm exact CLI argument order from `main.py` before running. This writes masked + unmasked renders, contact sheet, and `cold-open-qa.md` under `output/ghost_dog_murder_mystery_word_search/case-005/cold-open/`.
3. Inspect the Beat 1 frame (contact sheet and/or a still extracted at ≈4.75 s = mid-Beat 1: beat 0 is 2.0 s, beat 1 is 5.5 s) in **both** masked and unmasked renders: complete figure (black oblong head + torso + arms), head joined at neck, torso position unchanged vs the pre-fix frame, breath motion still present, no new stillness flagged in `cold-open-qa.md` (motion check samples every 0.5 s; hallway camera + breath already move).
4. Owner visual pass on that frame is the acceptance check for the config fractions (step 7 tuning). Durations/timings must be unchanged — no `beat_s` or timing config touched, so `pov_length_s` and segment frame counts are identical; the owner splices the two re-rendered cold-opens (masked opening + unmasked replay) into the finished video manually.

## Documentation

- `docs/decisions/0023-killer-pov-cold-open.md`: short “As built” amendment note (2026-12-12, owner request): Beat 1 foreground now carries a generic black oblong head in both looks, sized from torso width via `[pov_cold_open]` config; masked traits unchanged (`build` only). Do not edit the accepted decision text.
- `docs/ROADMAP.md`: one status bullet under `## Status and resume point` recording the fix and that the cold open was re-rendered for case-005 awaiting manual splice.
- No `docs/ARCHITECTURE.md` change expected (no new module/boundary); only touch it if implementation moves a responsibility across layers.

## Out of scope

- Splicing the re-rendered cold open into the finished `case-005` video (owner, manual).
- Full `generate` re-render or `release` re-run (owner splices; release already passed with the same timings/audio).
- Beats 2, 3, 4 figures; Beats 5–7 void puppet head/shade; beat-7 still/flash/board cards (unchanged — they use the Beat 7 frame).
- Using the rig's real head shape in either look; any hair/hat/face feature on the oblong.
- Cache invalidation work: cold-open projects are rewritten deterministically by `write_cold_open_project` on each render, so the fix reaches new renders with no schema or cache-key change. (If a stale cached project is ever reused for a segment, that is a pre-existing pipeline question, not this change.)
