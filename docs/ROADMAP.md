# 20261215_Integrated_Book_to_Video_Pipeline: Roadmap

**This is the main roadmap.** It is the only one. It sets the order of work, holds the status and holds the detail of open work. The book and video roadmaps are merged into it. What was built before is in [HISTORY.md](HISTORY.md).

Risks are in [RISKS.md](RISKS.md). Unordered ideas, later phases and things not planned are in [BACKLOG.md](BACKLOG.md).

## Status and resume point

Rewritten once at the end of each session, 15 lines or fewer, one bullet per fact. A new session reads this first.

- **Marigold logic puzzles (2026-12-22, branch `mobile`):** stages 1 to 3 are built and render one clip per scene ([README](../video/scripts/spikes/toon2d/marigold/README.md)); the owner found the case disconnected. The owner's [notes](../video/scripts/spikes/toon2d/marigold/NOTES.md) are being collected, and a replacement script is proposed, not approved ([review](../video/scripts/spikes/toon2d/marigold/REVIEW.md), faults in its section 7). **Next (owner):** finish the notes, then say go; change nothing in the video before that. The video gate fails in the cloud on one audio test (a git-ignored WAV is absent).
- **Date:** 2026-12-22. **Snowdrift video (branch `mobile`):** Tidewater toon2d style with the figgen cast (owner). **Uploaded** (marked at the owner's request, 2026-12-22): an 11 min 5 s 1080p video (cold open joined, ten acted puzzles on 12x12 grids, hidden clue, solving scene, no casebook mention), SRT, thumbnail draft and upload notes (`snowdrift/release.py`; the files are not in git). Setup, decisions and open points: [snowdrift README](../video/scripts/spikes/toon2d/snowdrift/README.md). Mini-games and hints are not built. No approval of the narration, cold-open sheet or cast likeness is recorded, and there is no real-names list. **Next (owner):** note the title used and the video link, then decide on a second Snowdrift video. `factory approve` has a new `concept` kind.
- **Cloud path (spikes):** Kokoro, HyperFrames Chrome and toon2d run on Linux ([ADR 0029](../video/docs/decisions/0029-toon2d-landscape-engine-spike.md), proposed). `make-sounds` rewrites `accessed` dates in three tracked `LICENCES.toml` files.
- **Wintermere videos 1 to 3 (2026-12-19):** drafts and scripts are in `video/output/wintermere-christmas-mystery/case-00N/` (git-ignored, unapproved). The 11 plates are in, and HyperFrames draws story screens and moments ([ADR 0028](../video/docs/decisions/0028-hyperframes-main-engine.md)). **Next (owner):** watch the drafts, commit `video/config/art-approvals.toml`, then approve the specs.
- **Git:** `master` is ahead of `origin/master` with the Wintermere work. The push waits for the upload. Everything older is pushed.
- **Run I, book one, exported:** Wintermere is in `book/out/wintermere-christmas-mystery/` (170 pages, $13.99, prologues kept, pre-flight with no FAIL). Not submitted. **Next (owner):** the Print Previewer check, the upload, then `mark-published`. Read `book/research/inbox/run-i-wintermere/HANDOFF.md`.
- **Case scenes added (2026-12-19):** the book is on `wintermere.v2`. The six case pages show `auburn-curls-1893` with `kit-1893` suspects, approved by the owner ([ADR 0029](../book/docs/decisions/0029-series-character-and-case-scenes.md) amendment 2, [ADR 0030](../book/docs/decisions/0030-claude-signs-case-scene-likeness.md) amendment 1). The gate passed. `/simplify` and `/code-review` did not run on this change.
- **Acts structure built (merged and pushed, [ADR 0027](../video/docs/decisions/0027-acts-structure-for-case-videos.md)):** a second case video order behind `"structure": "acts"`, the script lint, the shape card, `script` and `plan --structure acts`. The old order stays the default. The gate passed. `/simplify` ran. `/code-review` found 9 defects, all fixed. The security review was done by hand (no finding), because the skill needs `origin/HEAD`, which this clone does not set.
- **First acts script:** `case-004-acts.json` in the git-ignored `video/input/` (Ghost Dog case 2, already uploaded in the old order). Every script check passes, about 17.1 min estimated. No video or voice is rendered. The owner has not read or approved it. The pack cover has no licence record, so there is no book mention or end screen. **claude.ai advice applied ([ADR 0027](../video/docs/decisions/0027-acts-structure-for-case-videos.md), amendment 1):** shorter steps after each timer, the hunch rule and check, a new opening, two equal openers now fail. The owner approved [voice-style.md](voice-style.md) with contractions, and a hunch that is right in 1 video of 4. Amendment 2 cut the silence after each evidence line to 4.3 s and set the vote pause to 10 s.
- **Not built:** the book page screen and suspect portraits (a later screen plan), rig actors other than the detective in a moment, story-key placeholders, the collage thumbnail in `release`, and the item 4 scene record and its video timeline.
- **Run C:** item 3 is Runs H and I. Price and hardcover need the owner's cost estimate, after Run I. After Run C: the [review pass](#after-run-c-review-pass). The Cruise, Ghost Dog and Historical interiors draw 0.5 pt lines, under KDP's 0.75 pt. The owner decides.
- **Narrator:** `audiobook-seed11-f1` ([ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md), amendment 5). Round 2 of `video/scripts/voice_ab.py` is ready and was not run. Owner gates: listen to the pauses in a render, check a real stem (O3) and answer YouTube's AI-use question. The compressor test is open.
- **Owner gates, Run E:** the prologue sample pages (`book/scripts/prologue_sample.py`) and the print cost of +2 pages per case. Known gaps in the Wintermere drafts: the opening card says "Auburn kneels" while the narrator says "I", the case note has no cover thumbnail, and the case 2 prologue calls the Banker both "broad" and "slim".
- **Run D, open:** licence-flag and spec re-approval kinds in `factory approve` (design in the Run D section). The likeness kind is built and in use (the 1893 character and kit records, 2026-12-19). C4 installed into `assets/rigs` (it voids signed records). A5 in `assets/books/<slug>/` (needs the owner's record). The thumbnail sample sheet (exit check). The two approval kinds stopped: a shell command that wrote all of their edits was denied with no reason, and nothing was written. The owner decides how to go on. The owner checked the C4 sheets, the cover badges and the three thumbnail layouts: ok. Decided: no new Ghost Dog cover upload. Gemini terms: the owner accepted them on 2026-12-15 (re-check at the 2027-01-05 policy update). Gemini prompts are reference-based and background only ([§8](../video/docs/thumbnail-gemini-prompts.md)).
- **Owner steps:** approve specs again before the next `generate` or `release` (Ghost Dog cases 2 to 5, Historical quiz-001). Add case marks and sheets for Historical and Cozy Cruise.
- **Not verified:** a full final (approved) render, a real `release` run, a real chatbot reply on the v6 prompt or with the style block, the Wintermere Print Previewer check, a look-alike or reverse image search of its scenes, a real stem, a real claude.ai concept reply and the book web page in a real browser. A test video or a `release` of the acts structure. A Kokoro-narrated render and a HyperFrames render on Linux. The reviews that did not run are in the [review pass](#after-run-c-review-pass).

## Milestones

- **One factory:** after Run B, one command takes a book change to the video side (met, `factory sync`).
- **Better mysteries:** after Run E, one mystery drives both the book and the video.

## Runs

Each run is one `/nonstop Run <letter>` session, in order. A new run starts only where the run needs something from the owner. A large run can take more than one session: the status section records where to resume. Each part keeps its own gate. If one part stops, the run goes on with the parts that do not depend on it.

Runs A and B are the integration. Runs D, E, F and C hold the open work of both old roadmaps. Run G is new (owner, 2026-12-16). The letters did not change, because other documents refer to them. "Book Run 8" and "video Run 13" are the old run names.

**Order from 2026-12-17 (owner):** publish a new book first.

1. **Run H, press ready:** [details](#runs-h-and-i-publish-the-next-book). No owner input to start.
2. **Run I, book one:** [details](#runs-h-and-i-publish-the-next-book). It needs the owner's claude.ai concept reply.
3. **Run J, first video:** the video pack of the new book, the acts test video, the narrator stem check, the AI-use answer and the push of `master`.
4. **Run K, art and story leftovers:** the open parts of Runs D and E.
5. **Run L, review pass:** the [review pass](#after-run-c-review-pass) for Runs C to G.

The price check and the hardcover (Run C item 4) come after Run I. The new book no longer waits for the stills, shared scenes, rigs or art of Runs D and E. The table below keeps the contents and state of the earlier runs.

| Run | Contents | Owner supplies before the start | Owner gate at the end | Exit check | State |
|---|---|---|---|---|---|
| A. Move | Phase 1 | Approval for commits, guard edits, `pyproject.toml` and `uv.lock` | Confirm the data folders | Test counts equal the old ones | Done 2026-12-15 |
| B. One factory | Phases 2 and 3 | Nothing | None | A new field is defined once. One bad case does not block the others | Built 2026-12-15 |
| D. Art and approval | Book Runs 8 and 5. Phases 4 and 11 | Nothing | Likeness records, thumbnail and cover look | No receipt, no record. New layouts pass the owner's brand check | In progress (built in part 2026-12-15) |
| E. Story | Book Run 9. Phases 6, 7, 8 and 10. Video template feedback | Choice on the Cruise and Historical reworks | First reworked case's two pages, then a draft episode | A draft episode passes the fair-play check | Built in part 2026-12-16: items 1, 2, 3, 5a, 6a. Item 4 and 5b in part. Owner gates open |
| F. Video formats and voice | Video Run 13. Phases 9 and 12. Items 4 to 7: voice fixes and humanizing | The owner's voice choice by ear | Voice choice, listening checks, watch the videos | A designed voice renders a line on the 6 GB GPU (met 2026-12-16) | Built 2026-12-16 (items 2 to 7, ADR 0025). Item 1 dropped. Voice quality and other owner gates open |
| G. Modular video production | Scene cache, scene review files, scene sheet, scene edit loop | Nothing | Watch the scene files and name the scenes to edit | A one-line change renders only that scene's clips | Done 2026-12-16 |
| C. Print and publish | Book Runs 3, 4 and 6. Phase 5 | Stills and design assets from Runs D and E (dynamic scenes, shared scenes, rigs, art). Chart themes and a large print theme. The Manuscript Guide PDF is supplied. The cost pages wait for the owner's estimate (K1, K2 only) | Page look, KDP draft and Previewer | A large print book from an approved concept is ready to upload | Items 1 and 2 built 2026-12-16 (without `research feedback`). Item 3 exported 2026-12-19 (Run I), upload open |
| Review pass | `/simplify`, `/code-review`, `/security-review` | Run C finished | Decide on findings that change behaviour | The gate passes and each finding is fixed or recorded | Not started |

**Owner work that needs no run:** watch the `case-005` render. If it passes, deleting `ClueSceneComposer` and `work/hf_char` is a Tweak. The video roadmap also leaves these to the owner: the `ROTUNDA` leak in the uploaded video, the failing `release` of `case-002` and `case-003`, and the phone letter size.

## Runs H and I: publish the next book

Owner choices (2026-12-17): a new theme from a claude.ai brief, large print 8.5 x 11, paperback only, video work paused until the upload.

### Run H: press ready

A Tweak for the line width, plus fixes that the rehearsal finds.

- [x] Raise interior lines under 0.75 pt: `book/puzzlebook/core/detective_style.py:97`, `book/puzzlebook/core/scene/background.py:73` and `:101`, `book/puzzlebook/puzzles/casefile.py:198`. Find scaled widths with the pre-flight panel. No old book is exported again. Built: the interior canvas also floors every line at `kdp.preflight.min_line_pt`.
- [x] Build a scratch large print mystery book from fixtures with `cruise.v5`, including prologues. Use a scratch `--db`.
- [x] Run the pre-flight panel. Render and look at the case, prologue, puzzle, hint and reveal pages and the 8.5 x 11 cover. Fix what fails.
- [x] Run `.\check.ps1`, `/simplify` and `/code-review`. The layout faults found on the puzzle, notice and prologue scene pages are fixed.

Exit: the scratch book exports with no pre-flight FAIL and no thin line warning (met, `752b660`). **Owner gate:** look at the sample pages, then keep or drop the prologues (2 more pages a case). The owner kept them for book one.

### Run I: book one

**State (2026-12-19):** Wintermere is exported and ready to upload. Steps 1 to 8 are done. The cover is signed and the price is $13.99. Step 7 changed: the cover and case art are model-traced, not code-drawn, and the case pages now show the series character in posed scenes. Open: the owner's step 10. A fairness read of the cases (step 9) is not recorded.

Before the start, the owner runs this from `book\` and uses the prompt in claude.ai. The reply check is strict, so a free-form brief fails.

```powershell
uv run python -m puzzlebook.cli research prompt concept --niche "<your theme> murder mystery word search"
```

1. Save the concept: `research concept --file <reply> --chatbot claude.ai`.
2. **Owner stop:** approve it in an own terminal: `research concept --id <id> --status approved`.
3. Write the story pack `book/puzzlebook/stories/<theme>.v1.toml` from `cruise.v5.toml`. Add no new series character or companion.
4. Create the book: `new-book ... --large-print --concept <id>`.
5. **Owner stop:** run `research prompt brief --book <slug>` in claude.ai, and make the real names list from the filled prompt.
6. Back up the database. Save names, words and cases through the reply door.
7. Make the cover and interior art with code-drawn art and a licence entry for each file. No detective on the cover.
8. Export, run the pre-flight panel and write the upload checklist.
9. **Owner stop:** read the cases for fairness, pick the title and cover look, and do the batch review.
10. **Owner stop:** upload, check the Print Previewer, set the price and publish. Then record it with `mark-published`.

## Books and owner steps

State of the books and the owner's open steps, moved from the book roadmap (2026-12-15).

- **Books:** ghost dog: recorded as submitted 2026-12-06 (paperback, ASIN B0HTYM64JT; the owner's upload is not checked by the tool). Detective Word Kit (submitted 2026-11-19, M1). Cruise story book (submitted 2026-11-22; its export is out of date). Wintermere large print story book (exported 2026-12-19, not submitted). Era book `historical_murder_mystery_word_search`: published (owner, 2026-12-03; recorded as submitted 2026-12-02, no ASIN), so no new art goes into it; its page 70 wagon wheel picture is lopsided; `status` calls its export out of date (design folder changed since). The old village book stays (no delete command).
- **Owner to do:** for the idea engine: check the claude.ai training setting, run `research prompt themes` there with chart screenshots, then `research themes` and `research pairs`; pick a large print theme. For the video packs: delete the old ghost dog `video_pack.json`; open the packs' `amazon_url`; look at the PNGs. Add the era book's ASIN with `mark-published`. In KDP, fix Detective Word Kit: fiction-shelf categories, subtitle casing against the cover, broad keywords "mystery" and "clues", text disclosure YES. For ADR 0028: paste Amazon's current "License and Access" text, and check whether this account allows training use. Confirm the era book's `out/` `cover.pdf` is the uploaded file.
- **Owner, outside the tool** (research advice, outcomes not shown): Sponsored Products ads. First honest reviews from real readers. A price of $9.99 or more (the royalty reason was not checked on KDP's page). Retitle a live book with the search phrase first. The title must match the cover, and `set-book` is refused once a book is submitted.
- **Owner looks still open:** the 5 scratch `full` covers at thumbnail size (A1b), the scene pictures (A2 + A3), the scratch pages (A4). A1 has not been used on a real book. No book uses a composition yet, and none has been printed or checked in the Previewer.

## Video state to know

Moved from the video roadmap (state of 2026-12-12). Live items only. The rest is in [HISTORY.md](HISTORY.md#video-status-log).

- **Filmed cases:** Ghost Dog 1 (`case-003`, uploaded), 2 (`case-004`, uploaded) and 3 (`case-005`, rendered and released 2026-12-12, watch pending). Cases 4 to 6 are book-only. `release` warns on two videos from one book until another book is ready. **The uploaded video shows `ROTUNDA`**, a word of book-only case 6, in an odd-one-out game. This breaks the book cap rule. The owner decides.
- **Historical book:** six blank `cases/historical-*/case-notes.md` files wait for the owner. The cover has no licence, so there is no mention or end screen. Its spec `case-001` still has `TODO:` lines.
- **Phone check:** on a 844 px wide screen a 12-cell grid gives 11.6 px letters (passes the 10 px minimum), a 15-cell grid 8.6 to 9.1 px (fails), a 17-cell grid about 8 px (estimated). Printed grids are 15 cells, so `case-003` fails this check. The owner accepts that for now (2026-12-07). The camera-zoom fallback is not built. The owner decides: lower `min_letter_px`, zoom the camera, or ask the factory for smaller grids (a Decision).
- **Not verified:** the −14 LUFS loudness target (no primary source for YouTube's level), the owner's watch of the `case-005` full render, `generate` for the old `case-002` and `case-003` specs, a 17-cell round at its full 90 s, the made_for_kids check (it catches only the word "comment"). For Run E item 1: a real chatbot reply on the current mystery prompt, and the owner's fairness read of the first v4 mysteries.
- **Owner, before the first real `release` of a book:** set the book's link in `[amazon_links]` of `config/upload.toml`. Confirm that `output/<slug>/<episode>/release/` and the two logs `output/packaging-log.csv` and `output/release-log.csv` are the right places.

## Runs D, E, F, G and C

The parts of each run are in order. Each part keeps the detail of its old item, with the old run name in brackets. Parts 1 and 2 of Run C need no art. The owner may ask for them earlier as a Slice, but the run as a whole starts last.

### Run D: art and approval

1. **Approval by question and answer** (Phase 4, [ADR 0003](decisions/0003-approval-by-question-and-answer.md)). It comes first, so the later records of this run use it.
   - [x] Test what a hook receives after a question is answered. The hook receipt works (ADR 0003).
   - [x] Add proposals, receipts, `factory approve apply` and the two guards (commit `aa74e8c`). Exit: a changed file needs a new answer, and a rejected item stays unapproved.
   - [x] Likeness kind built (ADR 0003, amendment 2): `factory approve` writes `[asset.likeness]` only after the owner's answer, and `guard_owner_records.py` denies a hand edit. Licence-flag and spec re-approval kinds are open.
   - [ ] **Design for the two open kinds (2026-12-16, not built).** `licence-flag` sets one flag on an existing entry and never flips an explicit `false`. `spec-approval` covers only a spec approved before, and writes through `kdp_longform approve`. A receipt also binds the entry text or the used content. `propose` must delete an older receipt of the same ID, or an old answer covers new fields (this hole exists today). Guards: deny a hand edit that adds a `true` flag, a write to `*.approval.json` or a proposal file, and an agent run of `kdp_longform approve`.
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
2. **Silhouette prologue per case** (book Run 9: P1 to P3). Plan: [ADR 0010](decisions/0010-silhouette-prologue.md). Owner answers (2026-12-15): new books only (Cruise, Historical and Ghost Dog stay as printed), ADR 0043's fake-out only, and the prologue lives in the case reply. Built by Run 5 as `cruise.v5`, prompt `cases-mystery.v6`, two pages a case, code-drawn silhouettes, checks in the reply door, and a `cold-open` prefill from the saved prologue.
   - [x] **P1. Pages and art:** the scene page, the notice page, the endings text and the silhouette drawing.
   - [x] **P2. Fair play:** the reply checks and the fake-out schedule (cases 2, 5, 8 and so on).
   - [x] **P3. Sheet link:** `cold-open` prefills from the prologue and refuses a disagreeing sheet.
   - **Page count:** 2 more pages a case. The build reports the new count. Sample pages: `uv run python scripts/prologue_sample.py` in `book/`. A full book build with prologues ran on 2026-12-19 (Wintermere). Not verified: a real chatbot reply on the v6 prompt. A print cost change is the owner's to judge.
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
   - **6b. One new research-backed book and video, start to end.** This is Run C item 3 (the first large print book), now [Run I](#runs-h-and-i-publish-the-next-book). The book is exported (2026-12-19). The video is Run J. It ends at the owner gates.

### Run F: video formats and voice

Items 2 to 7 are built (2026-12-16, [ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md)). Item 1 (other mysteries) is dropped (owner, 2026-12-16): cases 4 to 6 stay book-only. Cloning a person's voice is in the [BACKLOG](BACKLOG.md). The listening checks are in the status section.

- [x] **Item 7, style guide:** the owner approved [voice-style.md](voice-style.md) on 2026-12-17. The lint and the book prompts use it.

### Run G: modular video production

Done 2026-12-16 ([ADR 0026](../video/docs/decisions/0026-scene-clip-cache-key.md)). The owner accepted the result for now.

### Run C: print and publish

1. **Print checks** (book Run 3). The owner supplied KDP's Manuscript Guide PDF on 2026-12-15 ([PDF](../book/research/inbox/20261215/KDP_Print_Publishing_Guidelines_01_24_2018._CB1516837113_.pdf)).
   - [x] **B5 pre-flight panel** (Slice). Built 2026-12-16 (FR-54). Values from KDP's live pages, access date in `book/docs/REQUIREMENTS.md` section 6.
   - [x] **Tweak:** check beats against the large print scale at save time. Built 2026-12-16.
2. **Concept handoff** (Phase 5):
   - [x] Add `research prompt concept` and `research concept --file`, the same pattern as research briefs (built 2026-12-16, FR-37).
   - [x] Store one strict JSON file for each concept in `research/concepts/`, with these keys plus differentiation and feasibility. Each finding is labelled observed, interpretation or hypothesis.
   - [x] Track status: proposed, approved, in production, published, dropped. Refuse a duplicate ID or title. Gap: an agent's edit tool could still change a concept file, so a guard rule belongs with the open approval kinds.
   - [ ] Add `research feedback`: production lessons and video results to paste into claude.ai.
   - The only CSV today is `metadata/outlier-swipe.csv`. It stays, and no new master CSV is added.
   - Exit met for the real database: only an approved concept starts a book. A scratch `--db` needs none.
3. **First large print book** (book Run 4, L1). Now [Run H and Run I](#runs-h-and-i-publish-the-next-book) (owner, 2026-12-17). The owner's approved concept replaces the stored chart theme and large print theme. The book does not wait for the Run D and E art. Exported 2026-12-19; the upload is open.
4. **Price and hardcover** (book Run 6). Waits for the owner's own cost estimate (2026-12-15, discussed in claude.ai). Parts 1 to 3 do not need it. Both steps need the same KDP cost pages. K1 comes first, because its figures inform K2.
   - [ ] **K1. Price and royalty check** (FR-53, open question 6): open KDP's royalty and printing cost pages first. Large trim has its own cost table.
   - [ ] **K2. Decision: hardcover edition** of proven themes. The weekly limit counts per format.

### After Run C: review pass

Run this once, when Run C is finished. It covers the code of Runs D, E, F, G and C. The acts structure was reviewed before its merge (2026-12-17). If a command does not run, record that. `/security-review` needs `origin/HEAD` (`git remote set-head origin master`).

- [ ] **`/simplify`.** Start with the findings for Run C items 1 and 2 that are not applied:
  - `cli.py` and `web/app.py` repeat the concept gate.
  - `preflight.py` repeats the check construction and reads `listing.md` twice.
  - The web book page reads the PDFs again on each load.
  - `concepts.py` holds unused constants, and `save_concept_reply` has an unused parameter.
- [ ] **`/code-review`.** It has not run for Runs D to G or C.
- [ ] **`/security-review`.** It has not run for Runs D to G or C. It did not run here for Run F.
- [ ] Run `.\check.ps1` after the fixes.

## Done

What was built before the merge of the roadmaps is in [HISTORY.md](HISTORY.md).

- Run H (`752b660`): press-ready large print pages.
- Run I, in part (2026-12-19): book one (Wintermere) exported, with posed case scenes, the 1893 character and suspect kit. The upload is open.
- Acts structure for case videos (2026-12-16 and 17, outside the runs, merged into `master`): a second video order with its script rules ([ADR 0027](../video/docs/decisions/0027-acts-structure-for-case-videos.md)). Design advice applied and review findings fixed (amendments 1 to 3). Not yet used in a render.
- Run C items 1 and 2 (2026-12-16): pre-flight panel, large print beat check and concept handoff.
- Run B (2026-12-15): one parser in `contract/`, pack format 6, held cases, `factory sync --book <slug>` ([ADR 0005](decisions/0005-run-b-shared-contract-held-cases-and-sync.md)).
- Run G (2026-12-16): clip cache, scene review files, scene sheet and scene edit loop ([ADR 0026](../video/docs/decisions/0026-scene-clip-cache-key.md)).
- Run F items 2 to 7 (2026-12-16): voice stems, a designed Qwen3-TTS narrator, delivery markers and the voice style guide ([ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md)). The owner picked the narrator. The other listening checks are open.
- Run E, in part (2026-12-16): items 1, 2, 3, 5a, 6a, the timeline plugin and the dynamic scene engine. The open parts and owner gates are in the status section.
- Run D, in part (2026-12-15): approval by question and answer, C4 scratch cuts, cover badges, the Gemini polish record, thumbnail layouts and banners. The open parts are in the Run D section.
- Run A (2026-12-15): both projects moved in ([ADR 0001](decisions/0001-one-repository-for-book-and-video.md)). A commit made in an old repository comes over with `git subtree pull --squash`.

## Open decisions

- Review [ADR 0012](decisions/0012-shared-scenes-and-timeline-puzzle.md). Item 4 built only the timeline plugin. The scene record needs a new Decision with a pack format bump.
- Decide what to do about the 0.5 pt lines that the pre-flight panel found in three interiors.
- Decide whether the acts structure becomes the default for case videos, after a test video.
- Decide whether later books keep the silhouette prologue, at 2 extra pages a case. Book one keeps it.
