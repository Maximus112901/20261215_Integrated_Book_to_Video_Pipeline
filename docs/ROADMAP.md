# 20261215_Integrated_Book_to_Video_Pipeline: Roadmap

**This is the main roadmap.** It is the only one. It sets the order of work, holds the status and holds the detail of open work. The book and video roadmaps are merged into it. What was built before is in [HISTORY.md](HISTORY.md).

Risks are in [RISKS.md](RISKS.md). Unordered ideas, later phases and things not planned are in [BACKLOG.md](BACKLOG.md).

## Status and resume point

Rewritten once at the end of each session, 15 lines or fewer, one bullet per fact. A new session reads this first.

- **Date:** 2026-12-16
- **Run E built (committed and pushed 2026-12-16, 6fe80d0 to 604ee3e):** items 3, 5a, 6a, 4 (timeline plugin only), 2 (silhouette prologue, P1 to P3) and 5b (D1, D2 prepared, D3 draft on placeholder plates). Item 1 is [ADR 0009](decisions/0009-mystery-model.md). Run table below.
- **Run F items 2 to 7 built (2026-12-16, [ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md)):** voice stems by line ID, a designed Qwen3-TTS voice (engine `qwen`, narration in `float32`), delivery markers, [voice-style.md](voice-style.md) (draft) and `style-lint`. One voice, the detective, reads every line. Cloning is in [BACKLOG](BACKLOG.md).
- **Narrator:** `audiobook-seed11-f1`, picked by the owner on 2026-12-16 (ADR 0025, amendment 5), with no speed or pitch processing. Look at it again after a couple of uploads: round 2 of `video/scripts/voice_ab.py` is ready and was not run. The profile is in the git-ignored `video/input/`.
- **Run G done (2026-12-16, not pushed):** clip cache ([ADR 0026](../video/docs/decisions/0026-scene-clip-cache-key.md)), one review file per scene, `scenes.md` and the scene edit loop. Case 5 draft: 57 min clean, 8 min with no change. The owner: the modular mode is ok for now.
- **Next:** a new script and style for the videos (owner, 2026-12-16). Much of the video will change, and the plan is not written yet. Then Run C, which needs the owner's chart and large print themes, the [KDP Manuscript Guide](../book/research/inbox/20261215/KDP_Print_Publishing_Guidelines_01_24_2018._CB1516837113_.pdf) and, for price and hardcover only, the owner's cost estimate.
- **Owner gates, Run F:** listen to the pauses in a rendered episode, check a real stem beside generated lines (O3), approve or replace the style guide, and answer YouTube's AI-use question. The compressor test is open.
- **Owner gates, Run E:** the prologue sample pages (`book/scripts/prologue_sample.py`) and the print cost of +2 pages per case. The draft moment clip (`video/scripts/moment_draft.py`). The Gemini plate prompts ([video/docs/plate-gemini-prompts.md](../video/docs/plate-gemini-prompts.md)), their licence entries and the batch `plates-001`. Nothing is signed or approved.
- **Run E, not built:** the item 4 scene record, its animation and the timeline in the video pack. The planner hook that puts a moment into an episode, and rig actors in a moment. Drafter placeholders for the item 3 keys. A real-names list (skipped until the first real book).
- **Not verified:** a full final (approved) render, a real `release` run, a real chatbot reply on the v6 prompt, a full book build with prologues and a real stem. `/code-review` for Runs D to G, a real chatbot reply with the style block, `/security-review` for Runs D to G (the skill does not run here for F, G was not tried), and `/simplify` for Run E items 5a to 5b beyond a self-review.
- **Done:** Runs A and B. Run D in part: approval by question and answer ([ADR 0003](decisions/0003-approval-by-question-and-answer.md), kinds `art-approval` and `video-approval`), `round` in `split_rig.py` (C4, scratch only), cover badges and a polish record ([ADR 0006](decisions/0006-owner-polish-in-gemini-for-covers-and-thumbnails.md)), the Gemini prompts ([video/docs/thumbnail-gemini-prompts.md](../video/docs/thumbnail-gemini-prompts.md)), and thumbnail layouts `grid-low`, `grid-close` and `evidence-close` with banner styles.
- **Run D, owner gates:** the owner checked the C4 sheets, the cover badges and the three thumbnail layouts: ok. Decided: no new Ghost Dog cover upload. Gemini terms: the owner accepted them on 2026-12-15 (re-check at the 2027-01-05 policy update). Gemini prompts are reference-based and background only ([§8](../video/docs/thumbnail-gemini-prompts.md)). Likeness signing waits for Run C.
- **Run D, not built:** licence-flag and spec re-approval kinds in `factory approve`. The likeness kind is built, but no record has been signed through it yet (older owner records exist). C4 installed into `assets/rigs` (it voids signed records). A5 in `assets/books/<slug>/` (needs the owner's record). The thumbnail sample sheet (exit check).
- **Assets, left:** shared themes (merge `design.toml` with video themes and palettes, a later Slice). The owner deletes the unused `video/input/fonts/`. A held case with a changed file now only warns, because no copy is kept.
- **Owner steps:** approve specs again before the next `generate` or `release` (Ghost Dog cases 2 to 5, Historical quiz-001). Add case marks and sheets for Historical and Cozy Cruise.

## Milestones

- **One factory:** after Run B, one command takes a book change to the video side.
- **Better mysteries:** after Run E, one mystery drives both the book and the video.

## Runs

Each run is one `/nonstop Run <letter>` session, in order. A new run starts only where the run needs something from the owner. A large run can take more than one session: the status section records where to resume. Each part keeps its own gate. If one part stops, the run goes on with the parts that do not depend on it.

Runs A and B are the integration. Runs D, E, F and C hold the open work of both old roadmaps. Run G is new (owner, 2026-12-16). The order is D, E, F, G, C. Run C is last because the book uses stills and design assets that Runs D and E create. The letters did not change, because other documents refer to them. "Book Run 8" and "video Run 13" are the old run names.

| Run | Contents | Owner supplies before the start | Owner gate at the end | Exit check | State |
|---|---|---|---|---|---|
| A. Move | Phase 1 | Approval for commits, guard edits, `pyproject.toml` and `uv.lock` | Confirm the data folders | Test counts equal the old ones | Done 2026-12-15 |
| B. One factory | Phases 2 and 3 | Nothing | None | A new field is defined once. One bad case does not block the others | Built 2026-12-15 |
| D. Art and approval | Book Runs 8 and 5. Phases 4 and 11 | Nothing | Likeness records, thumbnail and cover look | No receipt, no record. New layouts pass the owner's brand check | In progress (built in part 2026-12-15) |
| E. Story | Book Run 9. Phases 6, 7, 8 and 10. Video template feedback | Choice on the Cruise and Historical reworks | First reworked case's two pages, then a draft episode | A draft episode passes the fair-play check | Built in part 2026-12-16: items 1, 2, 3, 5a, 6a. Item 4 and 5b in part. Owner gates open |
| F. Video formats and voice | Video Run 13. Phases 9 and 12. Items 4 to 7: voice fixes and humanizing | The owner's voice choice by ear | Voice choice, listening checks, watch the videos | A designed voice renders a line on the 6 GB GPU (met 2026-12-16) | Built 2026-12-16 (items 2 to 7, ADR 0025). Item 1 dropped. Voice quality and other owner gates open |
| G. Modular video production | Scene cache, scene review files, scene sheet, scene edit loop | Nothing | Watch the scene files and name the scenes to edit | A one-line change renders only that scene's clips | Done 2026-12-16 |
| C. Print and publish | Book Runs 3, 4 and 6. Phase 5 | Stills and design assets from Runs D and E (dynamic scenes, shared scenes, rigs, art). Chart themes and a large print theme. The Manuscript Guide PDF is supplied. The cost pages wait for the owner's estimate (K1, K2 only) | Page look, KDP draft and Previewer | A large print book from an approved concept is ready to upload | Not started |

**Owner work that needs no run:** watch the `case-005` render. If it passes, deleting `ClueSceneComposer` and `work/hf_char` is a Tweak. The video roadmap also leaves these to the owner: the `ROTUNDA` leak in the uploaded video, the failing `release` of `case-002` and `case-003`, and the phone letter size.

## Books and owner steps

State of the books and the owner's open steps, moved from the book roadmap (2026-12-15).

- **Books:** ghost dog: recorded as submitted 2026-12-06 (paperback, ASIN B0HTYM64JT; the owner's upload is not checked by the tool). Detective Word Kit (submitted 2026-11-19, M1). Cruise story book (submitted 2026-11-22; its export is out of date). Era book `historical_murder_mystery_word_search`: published (owner, 2026-12-03; recorded as submitted 2026-12-02, no ASIN), so no new art goes into it; its page 70 wagon wheel picture is lopsided; `status` calls its export out of date (design folder changed since). The old village book stays (no delete command).
- **Owner to do:** for Run 2: check the claude.ai training setting, run `research prompt themes` there with chart screenshots, then `research themes` and `research pairs`; pick a large print theme. for Run 1: delete the old ghost dog `video_pack.json`; open the packs' `amazon_url`; look at the PNGs. Add the era book's ASIN with `mark-published`. In KDP, fix Detective Word Kit: fiction-shelf categories, subtitle casing against the cover, broad keywords "mystery" and "clues", text disclosure YES. For ADR 0028: paste Amazon's current "License and Access" text, and check whether this account allows training use. Confirm the era book's `out/` `cover.pdf` is the uploaded file. Give the video project both fixtures and the new packs, and ask what it still lacks.
- **Owner, outside the tool** (research advice, outcomes not shown): Sponsored Products ads. First honest reviews from real readers. A price of $9.99 or more (the royalty reason was not checked on KDP's page). Retitle a live book with the search phrase first. The title must match the cover, and `set-book` is refused once a book is submitted.
- **Owner looks still open:** the 5 scratch `full` covers at thumbnail size (A1b), the scene pictures (A2 + A3), the scratch pages (A4). A1 has not been used on a real book. No book uses a composition yet, and none has been printed or checked in the Previewer.

## Video state to know

Moved from the video roadmap (state of 2026-12-12). Live items only. The rest is in [HISTORY.md](HISTORY.md#video-status-log).

- **Filmed cases:** Ghost Dog 1 (`case-003`, uploaded), 2 (`case-004`, uploaded) and 3 (`case-005`, rendered and released 2026-12-12, watch pending). Cases 4 to 6 are book-only. `release` warns on two videos from one book until another book is ready. **The uploaded video shows `ROTUNDA`**, a word of book-only case 6, in an odd-one-out game. This breaks the book cap rule. The owner decides.
- **Historical book:** six blank `cases/historical-*/case-notes.md` files wait for the owner. The cover has no licence, so there is no mention or end screen. Its spec `case-001` still has `TODO:` lines.
- **Phone check:** on a 844 px wide screen a 12-cell grid gives 11.6 px letters (passes the 10 px minimum), a 15-cell grid 8.6 to 9.1 px (fails), a 17-cell grid about 8 px (estimated). Printed grids are 15 cells, so `case-003` fails this check. The owner accepts that for now (2026-12-07). The camera-zoom fallback is not built. The owner decides: lower `min_letter_px`, zoom the camera, or ask the factory for smaller grids (a Decision).
- **Not verified:** the −14 LUFS loudness target (no primary source for YouTube's level), the owner's watch of the `case-005` full render, `generate` for the old `case-002` and `case-003` specs, a 17-cell round at its full 90 s, the made_for_kids check (it catches only the word "comment"). For Run E item 1: `/code-review`, `/security-review`, a real chatbot reply on the current mystery prompt, and the owner's fairness read of the first v4 mysteries.
- **Owner, before the first real `release` of a book:** set `amazon_link` in `config/upload.toml`. Confirm that `output/<slug>/<episode>/release/` and the two logs `output/packaging-log.csv` and `output/release-log.csv` are the right places.

## Run B: one factory

Format 6 carries no room geometry (owner, 2026-12-15, [ADR 0005](decisions/0005-run-b-shared-contract-held-cases-and-sync.md)). The video project's factory requests became the dynamic scenes item of Run E.

### One rulebook (built 2026-12-15, Phase 2, [ADR 0002](decisions/0002-one-pack-contract-and-format-6.md))

- [x] Move the pack parser and its data classes into `contract/`: `pack_parser.py`, `case_pack.py`, `character_parser.py`, `pack_fields.py`, `strict_json.py`, `book_files.py`.
- [x] Run that parser in the writer. Run the old and new rules on all real books before you remove a rule.
- [x] Keep one set of fixtures and add a write-then-read test.
- [x] Add format 6: a null `amazon_url` and held cases. Keep reading formats 2 to 5.

### Pack conflicts (built 2026-12-15, Phase 3, [ADR 0002](decisions/0002-one-pack-contract-and-format-6.md))

- [x] Judge each case alone. Write the good ones, report the held ones, exit with an error status. Exit: three cases with one bad sheet give two packs and a working import.
- [x] Add `factory sync --book <slug>`: write and import only what changed. Exit: a second run changes nothing.
- [x] Ask for a new approval when a spec uses changed words or grids.
- [x] Freeze the packs of finished videos. A newer export does not block the import.
- [x] Write a pack with no ASIN. Exit: the video renders, and `release` refuses it without a link.

## Runs D, E, F, G and C

The parts of each run are in order. Each part keeps the detail of its old item, with the old run name in brackets. Parts 1 and 2 of Run C need no art. The owner may ask for them earlier as a Slice, but the run as a whole starts last.

### Run D: art and approval

1. **Approval by question and answer** (Phase 4, [ADR 0003](decisions/0003-approval-by-question-and-answer.md)). It comes first, so the later records of this run use it.
   - [x] Test what a hook receives after a question is answered. The hook receipt works (ADR 0003).
   - [x] Add proposals, receipts, `factory approve apply` and the two guards (commit `aa74e8c`). Exit: a changed file needs a new answer, and a rejected item stays unapproved.
   - [x] Likeness kind built (ADR 0003, amendment 2): `factory approve` writes `[asset.likeness]` only after the owner's answer, and `guard_owner_records.py` denies a hand edit. Licence-flag and spec re-approval kinds are open.
2. **Rounded ends on every moving part** (book Run 8, C4, owner 2026-12-08). Scratch cuts done (commit `3264ca9`).
   - [ ] Install into `assets/rigs`. It voids signed likeness records.
   - **C4. Round every connecting end:** each part that moves against another (head and neck, arms, hands, legs, feet and any other) gets a rounded end at its joint. This prevents clipping and cut edges in animation. It covers the detective, the four kit figures and the ghost dog.
   - **Today** ([ADR 0041](../book/docs/decisions/0041-kit-groups-and-rounded-joints.md)): `tools/image_art/split_rig.py` rounds the arms, hands, legs, torso and feet of the detective and the kit (the `round` option, commit `3264ca9`, scratch only). The `cuts.toml` files give no rounding to a head or to any ghost dog part. Some rounded parts keep a drawn end (`flat`, `keep`), so check those too.
   - **Check:** compose every pose on a loud background. No joint shows a gap, notch or stray shape.
   - **After the art changes:** the owner may need to sign the likeness records again. Write the video packs again.
3. **Cover badges and the detective on the cover** (book Run 5: B3, A5). Ends at the owner gates: the thumbnail look and the likeness records.
   - [x] **B3. Slice: cover badges and a thumbnail check:** separate badges for the count, the format and "Solutions Included", taken from the built book, and a thumbnail-size check step in `cover-designer`. Includes the open ribbon and badge variants from A1. Built (commits `d0f4f1f`, `c0fdd6d`).
   - [ ] **A5. Slice: the detective on the cover:** the series character from her traced colour art, in `pop` or `full`, with the likeness records the owner signs. A scratch cover is read at 500 px and 160 px. Criteria in [ADR 0029](../book/docs/decisions/0029-series-character-and-case-scenes.md). The ghost dog cover gets her and the series line first. Its interior must not change, because it has to match the videos: compare the `interior.pdf` sha256 before and after. The book is submitted, so a new upload is the owner's call. A new cover changes the `cover_pdf` hash, so write the video packs again.
4. **Thumbnail variety with Gemini** (Phase 11):
   - [x] Write the brand rules that each thumbnail keeps: fonts, colours, detective identity, grid card with one circled word, text limit.
   - [x] Plan new layouts, camera angles and detective poses. The owner chose layouts `grid-low`, `grid-close` and evidence close-up, plus the poses `point` and `lean-in` (2026-12-15).
   - [x] Turn the owner's sample pictures into families and prompt blocks ([thumbnail-gemini-prompts.md §7](../video/docs/thumbnail-gemini-prompts.md)).
   - [x] Add the banner options and four bright hues to the composer (text only, no new art). The release log has no banner column yet, so the variety check does not compare banners.
   - [x] Write reusable Gemini design prompts: a fixed brand block, plus one block each for layout, angle, pose and mood ([§3](../video/docs/thumbnail-gemini-prompts.md)).
   - [ ] The owner runs the prompts, including the §7 scene prompts, in Gemini and decides on likeness records for Gemini suspects. The app makes no call to Gemini.
   - [ ] Record the source and licence of each Gemini image that ships. The owner adds the likeness record.
   - [x] Add the chosen layouts to the composer and to the variety check (code-drawn, `evidence-close` is the evidence close-up). A layout may not repeat the last video's.
   - [ ] Exit: the owner approves a sheet of samples, shown also at 168 x 94.

### Run E: story

1. **Mystery model** (Phase 6):
   - [x] Write its ADR ([ADR 0009](decisions/0009-mystery-model.md), accepted 2026-12-15).
   - [x] Add motive, method, opportunity, red herrings and required deductions. Keep the closed fact grammar. Built in the solver, the format 7 reader and the writer. The witness fact is in the solver only.
   - [x] Merge the two solvers into `contract/pack_contract/mystery_solver.py`.
   - [x] Add the domain rule: no real names, events or identifiable case combinations. The owner's list is `assets/books/<slug>/real-names.txt` ([prompt](../.claude/skills/book-flow/real-names-prompt.md)). `check-cases` and `save-cases` read it. Notes of a source case stay apart from story text.
   - [x] Add story pack `cruise.v4` (the new kinds, a cap of 48 clue letters), the v5 mystery prompt and the book writer for format 7. Measured: 48 letters fit a 13 by 13 grid with 15 words in 99.3% of trials. Not built: `eras.v4`, a pack with `[rich]` and a character or an outline.
   - [x] Case board and mini games read the first fact of a clue only. Decided (owner, 2026-12-15): the second fact shows in the grid clue only.
   - Exit: exactly one culprit follows from the evidence.
**Run queue for `/nonstop` (items 2 to 6).** All eight runs have run. The table records what each built and what still waits for the owner.

| Run | Item | Size | Stops only for |
|---|---|---|---|
| 1 | Item 3: story, pacing and reveal (built) | Slice | nothing |
| 2 | Item 5a: video template feedback (built) | Slice | nothing |
| 3 | Item 6a: repetition guard (built) | Slice | nothing |
| 4 | Item 4: shared scenes and the timeline puzzle (timeline built, scene record not) | Decision | the owner's review at the end |
| 5 | Item 2: silhouette prologue, P1 to P3 ([ADR 0010](decisions/0010-silhouette-prologue.md)) | Built 2026-12-16 (P1 to P3) | the owner's look at the sample pages: run `uv run python scripts/prologue_sample.py` in `book/`, open `book/previews/prologue-sample/`. Print cost of +2 pages per case is the owner's call |
| 6 | Item 5b, D1: moments in the spec and the engine ([ADR 0011](decisions/0011-dynamic-scenes.md)) | Built 2026-12-16 (spec block, camera, effects, loop check, plate gate, guard). Not built: the planner hook that puts a moment into an episode, and rig actors in the draft | nothing |
| 7 | Item 5b, D2: plate prompts and approval batch | Prepared 2026-12-16: [video/docs/plate-gemini-prompts.md](../video/docs/plate-gemini-prompts.md) | the owner makes the plates and answers the batch question |
| 8 | Item 5b, D3: first real episode with moments | Draft on placeholder plates: `uv run python scripts/moment_draft.py` in `video/`, output `video/output/draft-moments/`. A real episode waits for plates | the owner's look at the draft |

[ADR 0010](decisions/0010-silhouette-prologue.md), [ADR 0011](decisions/0011-dynamic-scenes.md) and [ADR 0012](decisions/0012-shared-scenes-and-timeline-puzzle.md) are Accepted. The owner reviews ADR 0012 and the Run E checklist in the status section.

2. **Silhouette prologue per case** (book Run 9: P1 to P3). Plan: [ADR 0010](decisions/0010-silhouette-prologue.md). Owner answers (2026-12-15): new books only (Cruise, Historical and Ghost Dog stay as printed), ADR 0043's fake-out only, and the prologue lives in the case reply. Built by Run 5 as `cruise.v5`, prompt `cases-mystery.v6`, two pages a case, code-drawn silhouettes, checks in the reply door, and a `cold-open` prefill from the saved prologue.
   - [x] **P1. Pages and art:** the scene page, the notice page, the endings text and the silhouette drawing.
   - [x] **P2. Fair play:** the reply checks and the fake-out schedule (cases 2, 5, 8 and so on).
   - [x] **P3. Sheet link:** `cold-open` prefills from the prologue and refuses a disagreeing sheet.
   - **Page count:** 2 more pages a case. The build reports the new count. Sample pages: `uv run python scripts/prologue_sample.py` in `book/`. Not verified: a full book build with prologues, a real chatbot reply on the v6 prompt. A print cost change is the owner's to judge.
   - **Owner gate:** the owner looks at the sample pages that the run makes from fixtures. The first real case is read for fairness when a real book starts (Run C, L1).
3. **Story, pacing and reveal** (Phase 7). Run 1. Built (2026-12-15).
   - [x] Open on the crime scene, with the detective's accidental discovery as the hook: spec line `lines.discovery`.
   - [x] Shorter investigation phases (board, update, case board and hint times cut in `case_file.toml`) and a `hint` line said during a timer.
   - [x] Reveal step by step: spec block `reveal` (found words, one board per herring, one per step, the rebuild line).
   - [x] Extend `case_planner.py` and the episode spec. Composers and mini games unchanged.
   - Exit met: the reveal order and counts come from the pack's `herrings` and `steps`. Not built: a drafter that writes the new keys as placeholders, so the owner or the video-flow adds them by hand.

4. **Shared scenes and puzzles** (Phase 8). Run 4. Plan and decision: [ADR 0012](decisions/0012-shared-scenes-and-timeline-puzzle.md) (written and accepted by the run, owner reviews at the end). Built in part (2026-12-15).
   - [ ] Give each word search one scene record that the book page and the video both use. **Not built:** it needs a recorder in `place_props`, a new key and format number in the video pack, a picture for each prop and a composer. Owner decision: do it as its own Decision.
   - [ ] Animate it with the existing HyperFrames engine. **Not built**, same reason.
   - [x] Add a timeline puzzle through the book's plugin registry (`timeline`, solver in `contract/pack_contract/timeline.py`). One solution is checked for the book. **Not built:** the timeline in `video_pack.json` and a video game for it (the pack knows two puzzle types, a third needs a format bump).
   - Exit is met for the book PDF and the shared solver only.

5. **Video template feedback** (owner, 2026-12-09, and the dynamic scenes of 2026-12-15).
   - **5a. Run 2 (Slice, no stop):**
     - [x] **Clue 8 leap.** Built as the `release` WARN "Clue leap". Board text must match what was said, or the spoken clue must place the person.
     - [x] **Backdrop hidden.** Built: `story_dim` and a text-height panel on the opening. Story beats show the backdrop scene and not a dark panel over 90% of the frame.
     - [x] **Upload sheet template.** Built. The AI-use draft turns to "Yes: check" for the custom voice engine (engine `qwen` is added by Run F item 4) or `realistic_art` in `config/upload.toml`. YouTube's page (read 2026-12-15) lists cloning one's own voice as no-disclosure, so "Yes: check" is a cautious flag and the owner decides. Fix the "first video" end-screen text and drop the link-card suggestion until YPP. Show the AI-use answer as a draft: "AI use: No (draft)" with YouTube's four items as a checklist (a real person made to say or do something they did not, altered footage of a real event or place, a realistic scene that did not occur, AI music as the main focus). The sheet flips to "Yes: check" when an episode uses a cloned voice or art flagged realistic. The owner still gives the final answer in YouTube. This changes a domain rule, so it is a Slice. Open YouTube's help page before the run ([source](https://support.google.com/youtube/answer/14328491)); the agent has read only a search summary of it.
     - [x] **Book rotation (QA WARN).** `release` already warns. Nothing to build.
     - [x] **Setting demand.** Added to the `research` skill. Lean toward train, Victorian, manor and cruise settings when a book is planned. A note in the `research` skill, not code.
   - **Done by Run E item 1:** "item is given, not deduced". The v5 prompt now asks for clues that clear items, no clue that names the culprit alone, and herrings.
   - **Not planned:** a video-only case with no pack. It breaks the "No invented book facts" rule.
   - **5b. Dynamic scenes.** Plan: [ADR 0011](decisions/0011-dynamic-scenes.md). The owner means animated, loopable moments like visual novel cutscenes. Runs 6 to 8 build it:
     - [x] **D1.** The moments and the engine. Not built: the planner hook that puts a moment into an episode, and rig actors.
     - [ ] **D2.** The plates (owner gate). Prompts and batch are prepared. The owner makes the plates.
     - [ ] **D3.** The first real episode (owner look). A draft on placeholder plates exists. A real episode waits for plates and the planner hook.
6. **Repetition guard and rollout** (Phase 10).
   - **6a. Run 3 (Slice, no stop):**
     - [x] Compare narration, clue wording, puzzle order and still time with recent episodes. Warn only. Built in `generate` (`config/repetition.toml`). Clue wording is compared as part of the told lines.
     - Exit: a copied line is reported before a render.
   - **6b. One new research-backed book and video, start to end.** This is Run C item 3 (the first large print book). It waits for the owner's chart and large print themes. It ends at the owner gates.

### Run F: video formats and voice

1. **Other mysteries** (video Run 13): dropped (owner, 2026-12-16). Cases 1 to 3 are filmed and cases 4 to 6 are book-only.
2. **Human voice stems** (Phase 9): [x] built 2026-12-16 ([ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md)). A line ID is 12 hex characters of the text's SHA-256. The exit was met with a stand-in MP3, not a real recording.
3. **Qwen3-TTS voices** (Phase 12): [x] built 2026-12-16 (ADR 0025). Design with `1.7B-VoiceDesign` (float16), narrate with `0.6B-Base` (float32), one profile format in `input/voices/profiles/`. The owner picked the voice (`dramatic-storyteller-f1`).
   - Cloning a person's voice moved to the [BACKLOG](BACKLOG.md), with the old text and a signed consent file first.
4. **AI-use check for the qwen engine** (Tweak). Before this item, `upload.md` flagged "Yes: check" only for engine `custom`. A realistic synthetic voice from engine `qwen` flags it too.
   - [x] Set the flag for `custom` and `qwen`. Add a release test.
   - Exit: a draft with engine `qwen` shows "AI use: Yes: check".
5. **Female narrator profile** (Tweak, owner gate).
   - [x] Add "adult woman" to the `[design]` prompt in `config/voice_qwen.toml`, use a new `profile_id` (`warm-storyteller-f1`), run `voice-design`, then `voice-narrate`. The old profile stays.
   - Exit met: the owner listened and picked. The pick later changed to `dramatic-storyteller-f1` (ADR 0025, amendment 4).
6. **Humanized delivery** (Slice, amends ADR 0025). Post-process, offline. Qwen Base has no style control. Amendment 2 replaced the chunking: the voice speaks each line whole, and `*word*` changes nothing.
   - [x] Parse inline markers per line: `*word*` emphasis, `{pause 300}`, `{slow}` and `{fast}`. Reject unknown markers. A plain line stays unchanged.
   - [x] Add seeded variation per line (speed, pitch, pauses inside a line) from `gap_factor`, so a plan never changes between runs. Bounds in `config/audio.toml` `[delivery]`. Default off keeps every old cache key.
   - [x] Stretch, shift pitch and lengthen marked pauses in the whole line's audio. Keep measured-duration timing. `Line.speed` works for every engine.
   - [x] Add `pace`, and a speed by line ending (amendment 3).
   - Exit: the owner's listening check of a pause is the gate.
7. **Human-like script, shared by book and video** (Slice).
   - [ ] (written, not approved) One style guide at `docs/voice-style.md`: contractions, mixed sentence length, light fillers, no repeated openers, no list cadence, where to use the markers. The owner approves it.
   - [x] Video: a lint that warns and never blocks, next to `repetition_guard.py`. Link the guide from `config/detective-bible.md`.
   - [x] Book: add the guide's rules to the story prompts. The reply door stays as it is. Markers never reach the printed text.
   - Exit: a lint report on `case-001` and a book prompt that holds the rules.

### Run G: modular video production

Owner request (2026-12-16): render scenes separately, join them quickly, review them and edit only the chosen scenes. A scene is a chapter of the video. Each part was a Slice. All four are built, and the owner accepted the result for now.

1. [x] **Scene cache** (built 2026-12-16, [ADR 0026](../video/docs/decisions/0026-scene-clip-cache-key.md)). `video/cache/segments/` keeps each rendered clip. Its key covers the segment plan, settings, theme, look, art and font bytes, the renderer code and the tools. So a code change renders every clip again. `generate --fresh` does the same on request.
2. [x] **Scene review files** (built 2026-12-16). `output/<slug>/<episode>/scenes/NN-<title>.mp4`, cut from the final video at the chapter times, so each has its sound.
3. [x] **Scene sheet** (built 2026-12-16). `scenes.md` beside them: scene number, time, spoken lines with line IDs, and the spec keys that change that scene.
4. [x] **Scene edit loop** (built 2026-12-16) in the `video-flow` skill. The owner names a scene and the change. The agent edits the spec and runs `generate --draft`. The report lists the scenes that changed. A final render still needs a new spec approval.
- Exit met on the case 5 draft (2026-12-16): no change rendered 0 of 119 clips. A longer hint line rendered 0 clips, because only its sound changed. With pauses that stretched its screen it rendered 2 clips, both in that scene. The cached video matched a clean render in every frame and in the audio.

### Run C: print and publish

1. **Print checks** (book Run 3). The owner supplied KDP's Manuscript Guide PDF on 2026-12-15 ([PDF](../book/research/inbox/20261215/KDP_Print_Publishing_Guidelines_01_24_2018._CB1516837113_.pdf)).
   - [ ] **B5 pre-flight panel** (Slice), from KDP's Manuscript Guide checklist (accessed 2026-11-19, the owner's PDF; open the KDP page before any config value): even page count; blank-page runs; fonts embedded; 7 pt minimum; 0.75 pt line width; 10% grayscale fill; spine text rule; title and author the same on cover, title page and listing; subtitle not cut; bundle and claims wording (FR-52). Add an owner tick for "Previewer approved". Rule values go in `config.toml` with source and date.
   - [ ] **Tweak:** check beats against the large print scale at save time.
2. **Concept handoff** (Phase 5):
   - [ ] Add `research prompt concept` and `research concept --file`, the same pattern as research briefs.
   - [ ] Store one strict JSON file for each concept in `research/concepts/`: ID, title, niche, findings with URLs and access dates, audience, selling point, mystery direction, patterns, puzzle formats, visual direction, book and video format, risks, open questions.
   - [ ] Track status: proposed, approved, in production, published, dropped. Refuse a duplicate ID or title.
   - [ ] Add `research feedback`: production lessons and video results to paste into claude.ai.
   - The only CSV today is `metadata/outlier-swipe.csv`. It stays, and no new master CSV is added.
   - Exit: only an approved concept starts a book.
3. **First large print book** (book Run 4, L1). Start only when the owner has a stored chart theme and a large print theme (the owner step of the idea engine), the print checks are done, and the stills and design assets exist: the dynamic scene stills (Run E item 5), the shared scenes (Run E item 4) and the Run D art. Real run: theme from the `research` skill, then content, preview and export. Ends at two owner gates: the look at the pages, then the KDP draft and Previewer.
4. **Price and hardcover** (book Run 6). Waits for the owner's own cost estimate (2026-12-15, discussed in claude.ai). Parts 1 to 3 do not need it. Both steps need the same KDP cost pages. K1 comes first, because its figures inform K2.
   - [ ] **K1. Price and royalty check** (FR-53, open question 6): open KDP's royalty and printing cost pages first. Large trim has its own cost table.
   - [ ] **K2. Decision: hardcover edition** of proven themes. The weekly limit counts per format.

## Done

What was built before the merge of the roadmaps is in [HISTORY.md](HISTORY.md).

- Run B (2026-12-15): one parser in `contract/`, pack format 6, held cases, `factory sync --book <slug>` ([ADR 0005](decisions/0005-run-b-shared-contract-held-cases-and-sync.md)).
- Run G (2026-12-16): clip cache, scene review files, scene sheet and scene edit loop ([ADR 0026](../video/docs/decisions/0026-scene-clip-cache-key.md)).
- Run F items 2 to 7 (2026-12-16): voice stems, a designed Qwen3-TTS narrator, delivery markers and the voice style guide ([ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md)). The owner picked the narrator. The other listening checks are open.
- Run E, in part (2026-12-16): items 1, 2, 3, 5a, 6a, the timeline plugin and the dynamic scene engine. The open parts and owner gates are in the status section.
- Run D, in part (2026-12-15): approval by question and answer, C4 scratch cuts, cover badges, the Gemini polish record, thumbnail layouts and banners. The open parts are in the Run D section.
- Run A (2026-12-15): both projects moved in ([ADR 0001](decisions/0001-one-repository-for-book-and-video.md)). A commit made in an old repository comes over with `git subtree pull --squash`.

## Open decisions

- Review [ADR 0012](decisions/0012-shared-scenes-and-timeline-puzzle.md). Item 4 built only the timeline plugin. The scene record needs a new Decision with a pack format bump.
- Decide whether the 2 extra pages a case of the silhouette prologue are worth the print cost.
