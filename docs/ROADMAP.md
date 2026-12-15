# 20261215_Integrated_Book_to_Video_Pipeline: Roadmap

Risks are in [RISKS.md](RISKS.md). Unordered ideas, later phases and things not planned are in [BACKLOG.md](BACKLOG.md).

## Status and resume point

Rewritten once at the end of each session, 15 lines or fewer, one bullet per fact. A new session reads this first.

- **Date:** 2026-12-15
- **Done:** Phase 0: ADR 0001 to 0003, references, this roadmap, the `/nonstop` skill. Nothing is committed.
- **Next:** Phase 1: move both projects in.
- **Open questions:** none.
- **Gate:** tests pass (317, 1 skipped). `check.ps1` fails at ruff on long imports in the template `src/` and `tests/`.
- **Not verified:** `/nonstop` started by the owner. Both old test suites today. A full video render.

## Milestones

- **One factory:** after Phase 3, one command takes a book change to the video side.
- **Better mysteries:** after Phase 8, one mystery drives both the book and the video.

## Phases

Phases 0 to 3 are the smallest worthwhile upgrade. Size is S, M or L.

| Phase | Goal | Size | Depends on | Exit check | State |
|---|---|---|---|---|---|
| 0 | Decisions and `/nonstop` | S | none | `/nonstop` names the next step | Built, owner check open |
| 1 | Both projects in one repository | M | 0 | Test counts equal the old ones | Not started |
| 2 | One rulebook for the video pack | L | 1 | A new field is defined once | Not started |
| 3 | Fix the pack conflicts | M | 2 | One bad case does not block the others | Not started |
| 4 | Approval by question and answer | M | 1 | No receipt, no record | Not started |
| 5 | Concept handoff from claude.ai | M | 1 | Only an approved concept starts a book | Not started |
| 6 | Mystery model | L | 2, 5 | Exactly one culprit follows from the evidence | Not started |
| 7 | Story, pacing and reveal | L | 6 | A draft episode passes the fair-play check | Not started |
| 8 | Shared scenes and a new puzzle | L | 4, 6 | One illustration appears in book and video | Not started |
| 9 | Human voice stems | S | 1 | One recorded line renders with generated lines | Not started |
| 10 | Repetition guard and rollout | M | 7, 8 | A copied line is reported before a render | Not started |
| 11 | Thumbnail variety with Gemini | M | 1 | New layouts pass the owner's brand check | Not started |
| 12 | Qwen3-TTS voices | L | 1 | A designed voice and a cloned voice each render a line on the 6 GB GPU | Not started |

## Open steps

Only steps not yet finished, in full.

### Phase 1: move both projects in ([ADR 0001](decisions/0001-one-repository-for-book-and-video.md))

The sources are `..\20261117_Amazon_KDP` (book) and `..\20261128_Word_Search_Faceless_YouTube_Channel` (video).

- [ ] Run the gate in each old repository and record the test counts.
- [ ] `git subtree add --prefix=book` and `--prefix=video`, without `--squash`.
- [ ] Copy untracked data and compare SHA-256: `puzzlebook.db`, `out/`, `designs/`, `input/`, `output/`, models. Do not copy virtual environments or `node_modules`. Rebuild `work/voice_env` and `work/hf_cold`.
- [ ] Move the book guards to the root: research gate, backup gate, `type-list` denial, database and `session_log` deny rules, research marker hook. Test that each still denies.
- [ ] Merge both sets of domain rules into the root `AGENTS.md`.
- [ ] Remove the copies of the `slice`, `commit` and `nonstop` skills under `book/` and `video/`.
- [ ] Make `check.ps1` run the tests of each member from its own folder.
- [ ] Exit: test counts match. `status`, `still` and `cold-open` run on an existing book. A re-export to a scratch folder gives the same `book.json`. The owner confirms the data folders.

After the move, a commit made in an old repository comes over with `git subtree pull`.

### Phase 2: one rulebook ([ADR 0002](decisions/0002-one-pack-contract-and-format-6.md))

- [ ] Move the pack parser and its data classes into `contract/`: `pack_parser.py`, `case_pack.py`, `character_parser.py`, `pack_fields.py`, `strict_json.py`, `book_files.py`.
- [ ] Run that parser in the writer. Run the old and new rules on all real books before you remove a rule.
- [ ] Keep one set of fixtures and add a write-then-read test.
- [ ] Add format 6: a null `amazon_url` and held cases. Keep reading formats 2 to 5.

### Phase 3: pack conflicts ([ADR 0002](decisions/0002-one-pack-contract-and-format-6.md))

- [ ] Judge each case alone. Write the good ones, report the held ones, exit with an error status. Exit: three cases with one bad sheet give two packs and a working import.
- [ ] Add `factory sync --book <slug>`: write and import only what changed. Exit: a second run changes nothing.
- [ ] Ask for a new approval when a spec uses changed words or grids.
- [ ] Freeze the packs of finished videos. A newer export does not block the import.
- [ ] Write a pack with no ASIN. Exit: the video renders, and `release` refuses it without a link.

### Phase 4: approval ([ADR 0003](decisions/0003-approval-by-question-and-answer.md))

- [ ] Test what a hook receives after a question is answered. This decides between the hook receipt and the terminal command.
- [ ] Add proposals, receipts, `factory approve apply` and the two guards. Exit: a changed file needs a new answer, and a rejected item stays unapproved.
- [ ] Change the domain rules about owner records.

### Phase 5: concept handoff

- [ ] Add `research prompt concept` and `research concept --file`, the same pattern as research briefs.
- [ ] Store one strict JSON file for each concept in `research/concepts/`: ID, title, niche, findings with URLs and access dates, audience, selling point, mystery direction, patterns, puzzle formats, visual direction, book and video format, risks, open questions.
- [ ] Track status: proposed, approved, in production, published, dropped. Refuse a duplicate ID or title.
- [ ] Add `research feedback`: production lessons and video results to paste into claude.ai.

The only CSV today is `metadata/outlier-swipe.csv`. It stays, and no new master CSV is added.

### Phase 6: mystery model

- [ ] Write its ADR.
- [ ] Add motive, method, opportunity, witness statements, red herrings and required deductions. Keep the closed fact grammar.
- [ ] Merge the two solvers (`story/solver.py` and `domain/fair_play.py`).
- [ ] Add the domain rule: no real names, events or identifiable case combinations. Keep source-case notes apart from story text.
- [ ] Add new story pack versions. Never edit a used one.

### Phase 7: story, pacing and reveal

- [ ] Open on the crime scene, with the detective's accidental discovery as the hook for the first puzzle.
- [ ] Use shorter investigation phases and hints during timers.
- [ ] Reveal step by step: explain the found words, eliminate suspects, rebuild the crime.
- [ ] Extend `case_planner.py` and the episode spec. Keep the composers and mini games.

### Phase 8: shared scenes and puzzles

- [ ] Give each word search one scene record that the book page and the video both use.
- [ ] Animate it with the existing HyperFrames engine.
- [ ] Add a timeline puzzle through the book's plugin registry. Exit: one solution, in both outputs.

### Phase 9: human voice stems

- [ ] Add a speech source that reads the owner's WAV or MP3 file for each line ID. Keep measured-duration timing.

### Phase 10: repetition guard and rollout

- [ ] Compare narration, clue wording, puzzle order and still time with recent episodes. Warn only.
- [ ] Make one new research-backed book and video from start to end.

### Phase 11: thumbnail variety

- [ ] Write the brand rules that each thumbnail keeps: fonts, colours, detective identity, grid card with one circled word, text limit.
- [ ] Plan new layouts, camera angles and detective poses. Today there are 2 layouts and 1 pose.
- [ ] Write reusable Gemini design prompts: a fixed brand block, plus one block each for layout, angle, pose and mood.
- [ ] The owner runs the prompts in Gemini. The app makes no call to Gemini.
- [ ] Record the source and licence of each Gemini image that ships. The owner adds the likeness record.
- [ ] Add the chosen layouts to the composer and to the variety check.
- [ ] Exit: the owner approves a sheet of samples, shown also at 168 x 94.

### Phase 12: Qwen3-TTS voices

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

- Nothing yet. Finished steps collapse into this one line; the history is in git.

## Open decisions

- The mystery model (Phase 6) needs an ADR.
