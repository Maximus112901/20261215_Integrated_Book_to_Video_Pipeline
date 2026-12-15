# 20261215_Integrated_Book_to_Video_Pipeline: Roadmap

Risks are in [RISKS.md](RISKS.md). Unordered ideas, later phases and things not planned are in [BACKLOG.md](BACKLOG.md).

## Status and resume point

Rewritten once at the end of each session, 15 lines or fewer, one bullet per fact. A new session reads this first.

- **Date:** 2026-12-15
- **Done:** Runs A and B. Run D built in part: approval by question and answer ([ADR 0003](decisions/0003-approval-by-question-and-answer.md), kinds `art-approval` and `video-approval`), `round` in `split_rig.py` (C4, scratch only), cover badges and a polish record ([ADR 0006](decisions/0006-owner-polish-in-gemini-for-covers-and-thumbnails.md)), and the Gemini prompts ([video/docs/thumbnail-gemini-prompts.md](../video/docs/thumbnail-gemini-prompts.md)).
- **Next:** Run D owner gates, then Runs C, E and F. Run C needs the KDP Manuscript Guide PDF, the KDP cost pages and the chart and large print themes from the owner.
- **Run D, owner to do:** look at `book/previews/c4-scratch/` (rounded sheets, `cover-badges-*.png`, `cover-det-*.png`). Look at the three new thumbnail layouts. Open Gemini's terms page. Sign likeness records. Decide on a new Ghost Dog cover upload.
- **Run D, not built:** likeness, licence-flag and spec re-approval kinds in `factory approve`. C4 installed into `puzzlebook/assets/rigs` (it voids signed records). A5 in `designs/` (needs the owner's record). Gemini pictures for angle, pose and mood (the owner runs them).
- **Gate:** `.\check.ps1` passed after the Run D changes (root 487 tests, video 1239).
- **Owner steps:** approve specs again before the next `generate` or `release` (Ghost Dog cases 2 to 5, Historical quiz-001). Add case marks and sheets for Historical and Cozy Cruise.
- **Dynamic scenes:** planned inside Run E. Format 6 carries no room geometry.
- **Not verified:** `/simplify`, `/code-review`, `/security-review` for Run D, a Ghost Dog `interior.pdf` hash before and after, a full `release` run, a full video render, the Kiro, Kilo and Antigravity guards, the question hook outside Claude Code.
- **Not built:** the ComfyUI Python environment. Run D needed no new generation, so it was not built.

## Milestones

- **One factory:** after Run B, one command takes a book change to the video side.
- **Better mysteries:** after Run E, one mystery drives both the book and the video.

## Runs

Each run is one `/nonstop Run <letter>` session, in order. A new run starts only where the run needs something from the owner. A large run can take more than one session: the status section records where to resume. Each part keeps its own gate. If one part stops, the run goes on with the parts that do not depend on it.

Runs A and B are the integration. Runs C to F hold the open work of both old roadmaps. "Book Run 8" and "video Run 13" are the old run names.

| Run | Contents | Owner supplies before the start | Owner gate at the end | Exit check | State |
|---|---|---|---|---|---|
| A. Move | Phase 1 | Approval for commits, guard edits, `pyproject.toml` and `uv.lock` | Confirm the data folders | Test counts equal the old ones | Done 2026-12-15 |
| B. One factory | Phases 2 and 3 | Nothing | None | A new field is defined once. One bad case does not block the others | Built 2026-12-15 |
| C. Print and publish | Book Runs 3, 4 and 6. Phase 5 | KDP Manuscript Guide PDF, KDP cost pages, chart themes and a large print theme | Page look, KDP draft and Previewer | A large print book from an approved concept is ready to upload | Not started |
| D. Art and approval | Book Runs 8 and 5. Phases 4 and 11 | Nothing | Likeness records, thumbnail and cover look | No receipt, no record. New layouts pass the owner's brand check | Not started |
| E. Story | Book Run 9. Phases 6, 7, 8 and 10. Video template feedback | Choice on the Cruise and Historical reworks | First reworked case's two pages, then a draft episode | A draft episode passes the fair-play check | Not started |
| F. Video formats and voice | Video Run 13, Q6, M2 to M4. Phases 9 and 12 | Voice samples, written consent for another person's voice | Voice choice, watch the videos | A designed voice and a cloned voice each render a line on the 6 GB GPU | Not started |

**Owner work that needs no run:** watch the `case-005` render. If it passes, deleting `ClueSceneComposer` and `work/hf_char` is a Tweak. The video roadmap also leaves these to the owner: the `ROTUNDA` leak in the uploaded video, the failing `release` of `case-002` and `case-003`, and the phone letter size.

## Run B: one factory

Format 6 carries no room geometry (owner, 2026-12-15, [ADR 0005](decisions/0005-run-b-shared-contract-held-cases-and-sync.md)). The video project's factory requests became the dynamic scenes item of Run E.

### One rulebook (Phase 2, [ADR 0002](decisions/0002-one-pack-contract-and-format-6.md))

- [ ] Move the pack parser and its data classes into `contract/`: `pack_parser.py`, `case_pack.py`, `character_parser.py`, `pack_fields.py`, `strict_json.py`, `book_files.py`.
- [ ] Run that parser in the writer. Run the old and new rules on all real books before you remove a rule.
- [ ] Keep one set of fixtures and add a write-then-read test.
- [ ] Add format 6: a null `amazon_url` and held cases. Keep reading formats 2 to 5.

### Pack conflicts (Phase 3, [ADR 0002](decisions/0002-one-pack-contract-and-format-6.md))

- [ ] Judge each case alone. Write the good ones, report the held ones, exit with an error status. Exit: three cases with one bad sheet give two packs and a working import.
- [ ] Add `factory sync --book <slug>`: write and import only what changed. Exit: a second run changes nothing.
- [ ] Ask for a new approval when a spec uses changed words or grids.
- [ ] Freeze the packs of finished videos. A newer export does not block the import.
- [ ] Write a pack with no ASIN. Exit: the video renders, and `release` refuses it without a link.

## Runs C to F

The parts of each run are in order. The detail of an old item stays in its old roadmap (`book/docs/ROADMAP.md` or `video/docs/ROADMAP.md`). The detail of a former phase is here.

### Run C: print and publish

1. **Print checks** (book Run 3): the B5 pre-flight panel and the large print beats Tweak.
2. **Concept handoff** (Phase 5):
   - [ ] Add `research prompt concept` and `research concept --file`, the same pattern as research briefs.
   - [ ] Store one strict JSON file for each concept in `research/concepts/`: ID, title, niche, findings with URLs and access dates, audience, selling point, mystery direction, patterns, puzzle formats, visual direction, book and video format, risks, open questions.
   - [ ] Track status: proposed, approved, in production, published, dropped. Refuse a duplicate ID or title.
   - [ ] Add `research feedback`: production lessons and video results to paste into claude.ai.
   - The only CSV today is `metadata/outlier-swipe.csv`. It stays, and no new master CSV is added.
   - Exit: only an approved concept starts a book.
3. **First large print book** (book Run 4, L1).
4. **Price and hardcover** (book Run 6): K1, then K2. K2 is a Decision.

### Run D: art and approval

1. **Approval by question and answer** (Phase 4, [ADR 0003](decisions/0003-approval-by-question-and-answer.md)). It comes first, so the later records of this run use it.
   - [ ] Test what a hook receives after a question is answered. This decides between the hook receipt and the terminal command.
   - [ ] Add proposals, receipts, `factory approve apply` and the two guards. Exit: a changed file needs a new answer, and a rejected item stays unapproved.
   - [ ] Change the domain rules about owner records.
2. **Rounded ends on every moving part** (book Run 8, C4).
3. **Cover badges and the detective on the cover** (book Run 5: B3, A5).
4. **Thumbnail variety with Gemini** (Phase 11):
   - [ ] Write the brand rules that each thumbnail keeps: fonts, colours, detective identity, grid card with one circled word, text limit.
   - [x] Plan new layouts, camera angles and detective poses. The owner chose layouts `grid-low`, `grid-close` and evidence close-up, plus the poses `point` and `lean-in` (2026-12-15).
   - [x] Turn the owner's sample pictures into families and prompt blocks ([thumbnail-gemini-prompts.md §7](../video/docs/thumbnail-gemini-prompts.md)).
   - [x] Add the banner options and four bright hues to the composer (text only, no new art). The release log has no banner column yet, so the variety check does not compare banners.
   - [ ] The owner runs the §7 scene prompts in Gemini and decides on likeness records for Gemini suspects.
   - [ ] Write reusable Gemini design prompts: a fixed brand block, plus one block each for layout, angle, pose and mood.
   - [ ] The owner runs the prompts in Gemini. The app makes no call to Gemini.
   - [ ] Record the source and licence of each Gemini image that ships. The owner adds the likeness record.
   - [x] Add the chosen layouts to the composer and to the variety check (code-drawn, `evidence-close` is the evidence close-up). A layout may not repeat the last video's.
   - [ ] Exit: the owner approves a sheet of samples, shown also at 168 x 94.

### Run E: story

1. **Mystery model** (Phase 6):
   - [ ] Write its ADR.
   - [ ] Add motive, method, opportunity, witness statements, red herrings and required deductions. Keep the closed fact grammar.
   - [ ] Merge the two solvers (`story/solver.py` and `domain/fair_play.py`).
   - [ ] Add the domain rule: no real names, events or identifiable case combinations. Keep source-case notes apart from story text.
   - [ ] Add new story pack versions. Never edit a used one.
   - Exit: exactly one culprit follows from the evidence.
2. **Silhouette prologue per case** (book Run 9: P1 to P3).
3. **Story, pacing and reveal** (Phase 7):
   - [ ] Open on the crime scene, with the detective's accidental discovery as the hook for the first puzzle.
   - [ ] Use shorter investigation phases and hints during timers.
   - [ ] Reveal step by step: explain the found words, eliminate suspects, rebuild the crime.
   - [ ] Extend `case_planner.py` and the episode spec. Keep the composers and mini games.
4. **Shared scenes and puzzles** (Phase 8):
   - [ ] Give each word search one scene record that the book page and the video both use.
   - [ ] Animate it with the existing HyperFrames engine.
   - [ ] Add a timeline puzzle through the book's plugin registry. Exit: one solution, in both outputs.
5. **Video template feedback** (owner, 2026-12-09): the items in `video/docs/ROADMAP.md`.
   - [ ] **Dynamic scenes** (owner, 2026-12-15): several viewpoints, angles and scales in HyperFrames, in place of templated rooms. YouTube's policy on repetitive content is the reason. It needs its own Decision. The rooms are flat single-view drawings today, so plan the art first.
6. **Repetition guard and rollout** (Phase 10):
   - [ ] Compare narration, clue wording, puzzle order and still time with recent episodes. Warn only.
   - [ ] Make one new research-backed book and video from start to end.
   - Exit: a copied line is reported before a render.

### Run F: video formats and voice

1. **Other mysteries** (video Run 13). Cases 4 to 6 are now book-only, so ask the owner at the start stop what is still wanted.
2. **Human voice stems** (Phase 9):
   - [ ] Add a speech source that reads the owner's WAV or MP3 file for each line ID. Keep measured-duration timing.
   - Exit: one recorded line renders with generated lines.
3. **Qwen3-TTS voices** (Phase 12):
   - The owner decided on 2026-12-15 that the narrator voice comes from Qwen3-TTS from now on. Do not extend the Chatterbox voice.
   - [ ] Write its ADR. Check `qwen-tts` for package conflicts. Start from the Chatterbox pattern (isolated environment, child process), not the main dependency file.
   - [ ] Limits for the GTX 1660 Ti (6 GB): `float16`, `sdpa` or `eager` attention, no `flash-attn`, batch size 1, one model loaded at a time, CUDA cache cleared between models.
   - [ ] Add a smoke test: CUDA, `float16` and one short WAV.
   - [ ] Clone a voice (`0.6B-Base` or `1.7B-Base`) from a 3 to 15 second WAV and its transcript. Make it 24 kHz mono, trim silence and normalize the peak. Reuse the existing audio helpers.
   - [ ] Design a voice (`1.7B-VoiceDesign`) from a style prompt and a sample line, then unload the model.
   - [ ] Save both as one profile format in `input/voices/`: `reference.wav`, `transcript.txt`, metadata.
   - [ ] Narrate with `0.6B-Base` behind `SpeechSynth`: numbered WAVs, a merged track and `timestamps.json`.
   - [ ] Require a signed consent file before you clone another person's voice.
   - [ ] Keep voice profiles, audio output and model caches out of git.

## Done

- Run A (2026-12-15): both projects moved in ([ADR 0001](decisions/0001-one-repository-for-book-and-video.md)). A commit made in an old repository comes over with `git subtree pull --squash`.

## Open decisions

- The mystery model (Run E) needs an ADR.
