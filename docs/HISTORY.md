# Build history

What was built, checked and decided in the past. It is a log, not a plan. The order of work and the status are in the [main roadmap](ROADMAP.md).

This file holds what the book and video roadmaps kept before they were merged into the main one (2026-12-15). The text is moved, not rewritten, so it may be stale. Facts from 2026-11-19 to 2026-12-12 stay as the owner and the agents wrote them. Open work moved to the [main roadmap](ROADMAP.md) or to the [BACKLOG](BACKLOG.md). The video "Handover: run 14 session" (2026-12-07) is dropped. It described `case-002` before its upload, and git holds it.

Contents: [Book status log](#book-status-log) · [Book runs 1, 2 and 7](#book-runs-1-2-and-7) · [Book phases](#book-phases) · [Video status log](#video-status-log) · [Video runs 10 to 14](#video-runs-10-to-14) · [Video silhouette cold open](#video-silhouette-cold-open) · [Video built runs and checkpoints](#video-built-runs-and-checkpoints) · [Video product direction](#video-product-direction) · [Video phases](#video-phases) · [Video open steps](#video-open-steps) · [Video open decisions](#video-open-decisions)

## Book status log

Status bullets of the book roadmap, 2026-12-05 to 2026-12-10. "Resume" and "Next step" were the book's own and are old. Book facts that are still live are in [Books and owner steps](ROADMAP.md#books-and-owner-steps).

- **Scene retrace (2026-12-05):** one grey per region ([ADR 0033](../book/docs/decisions/0033-region-greys-for-case-scenes.md)). The owner approved the six retraced scenes; installed and exported (only the six opening pages changed). Traced shapes get seam lines, interior and cover; the owner accepted the new cover dog. Not run: `/simplify`, a print or Previewer check.
- **Video pack format 3 (2026-12-07):** built, with the three contract fixes ([ADR 0038](../book/docs/decisions/0038-video-pack-format-3.md), FR-81). One pack and 16:9 picture per case marked `video`; `case-notes` writes the owner's notes files; `status` reports stale packs. `/simplify` (inline) and a medium `/code-review` ran; gate passed (1142 tests). Checked on copies of the ghost dog book only. Open: the video project's loader has not read a format 3 pack; the `amazon.com/dp/` link form is unconfirmed; `/security-review` not run. `status` shows an export as "none yet" while lists are still missing; `video-pack` uses `export_state` instead.
- **B2 upload checklist (2026-12-06):** built, and checked in a browser 2026-12-07 on scratch data (order matches `listing.md`). Existing exports need a new export to get it.
- **Run 2 idea engine (2026-12-07):** built ([ADR 0039](../book/docs/decisions/0039-research-in-claude-ai.md), FR-35, FR-36). `research prompt brief|snapshot|themes` for claude.ai, `research themes`, `research pairs` into `research/pairs.md`. Gate passed (1176 tests), hook tests 215; `/simplify` (inline) and a medium `/code-review` ran. Not run: `/security-review` (no `origin/HEAD`), a real claude.ai reply.
- **B1 listing copy (2026-12-06):** built. Subtitle adds an audience and "Solutions Included"; keyword suggestions drop title words; the description is HTML (KDP's tags, read 2026-12-06); headline and hook go through a new reply door (`listing-prompt`, `check-listing-copy`, `save-listing-copy`, text disclosure YES). Series left out (owner). Not saved on the ghost dog book; its export is unchanged. The new subtitle sets the pop cover subtitle at 11 pt, not 12 pt. On 2026-12-07 a main keyword that holds "word search" stopped repeating it in the subtitle or description headline (no exported listing had it); the word screen keeps refusing "murder" (owner).
- **B4 large print (2026-12-06):** built ([ADR 0035](../book/docs/decisions/0035-large-print-trim-per-book.md), FR-10). `new-book --large-print` (or `--trim 8.5x11`) makes a book at 8.5 x 11 in with a 16 pt floor of our own, one solution a page, word search and story pages. `FloorCanvas` refuses smaller text. Gate passed (1110 tests); `/simplify` and a medium `/code-review` ran. Open: the owner's look at a large print page, no real theme yet, no print or Previewer check, the `research` run, beats are checked at save time with the small scale (a long beat is refused at build), changing `[layout.large_print]` after creation is not detected, and the web form makes no large print book.
- **Case revisions (2026-12-06):** built ([ADR 0037](../book/docs/decisions/0037-case-revisions.md)). `save-cases --revise` saves a part again as a new item. The ghost dog finale and six mysteries now say "Detective Auburn Curls" (was "Hazel Quince"). Re-exported to `out/`, `video_pack.json` rewritten, gate passed (1112 tests). The old name stays in the provenance log. The re-export also changed the cover subtitle and `listing.md` through B1 (the old files are kept in the session scratchpad). If the old PDF went to KDP, a new upload is the owner's call. `/security-review` and `/simplify` not run.
- **Run 7 (2026-12-08):** [ADR 0040](../book/docs/decisions/0040-sprite-sheets-suspect-kit-posed-scenes.md) is built. Joints are now rounded and kit heads and bodies swap only within `male` or `female` ([ADR 0041](../book/docs/decisions/0041-kit-groups-and-rounded-joints.md)). Gate passed (1208 tests). The detective and kit art is installed in `puzzlebook/assets/rigs/` and signed by the owner (2026-12-08: detective, kit-a to kit-d, kit sheet). Gate passed and both rigs load (checked 2026-12-08). `video-pack` ran with suspects on 2026-12-08: ghost dog cases 1 and 2 (format 4, detective and kit sheets; cases 3 to 6 `book_only`; Claude drafted the notes, the owner approved). Not run: a look at the packs or rigs in the video project.
- **Dog and case backgrounds (2026-12-08):** built ([plan](../book/docs/briefs/dog-video-art.md), [ADR 0042](../book/docs/decisions/0042-companion-rig-and-video-art.md), pack format 5). Video approvals for ghost dog scenes 1 and 2 are recorded. The owner approved the dog rig and two backgrounds; they are installed and the owner signed their likeness records. `video-pack` wrote cases 1 and 2 (format 5) with the dog and backgrounds on 2026-12-08. Gate passed (1232 tests); `/simplify` and a medium `/code-review` ran. On 2026-12-10 case 3 went to `video`: the owner approved scene 3, the drafted notes and background 3 (seed 6300, 32 colours; the snowflakes are lost in the trace) and signed its likeness record. `video-pack` wrote case 3 (48 grids, two 12x12 grids skipped); packs 1 and 2 changed only in `book_only_remaining` (4 to 3), and the export files are unchanged. No pack holds list words or story text from mysteries 4 to 6. Open: the video project's loader; nobody has looked at the case 3 PNGs.
- **Cold open fact sheets and `made` mark (2026-12-10):** `cold-open` built ([ADR 0043](../book/docs/decisions/0043-cold-open-fact-sheet.md), FR-82). Case 2 is a fake-out whose clues keep every innocent suspect away from the Boat Shed, so no case 2 sheet can pass. Owner chose a `made` mark ([ADR 0044](../book/docs/decisions/0044-made-case-mark.md), [plan](../book/docs/briefs/made-case-mark.md)): a case whose video exists keeps its pack untouched and needs no sheet. Ghost dog cases 1 and 2 are `made` (owner). The owner approved Claude's case 3 sheet; `video-pack` added `case-003-cold-open.md`, and the case 1 to 3 files are otherwise byte-identical. `status`: current. Gate passed (1274 tests). Inline review only; `/code-review` and `/security-review` not run.
- **Resume:** `master`, not pushed, uncommitted. **Next step:** give the case 3 pack and its cold open sheet to the video project; then the Run 1 and Run 2 steps, then Run 3.

## Book runs 1, 2 and 7

Built runs of the book roadmap. Run numbers are the old ones.

Order set by the owner, 2026-12-07, and changed the same day to put the video pack first. Market basis: research of 2026-12-05, secondary sources with estimated figures ([111] to [114] in [REFERENCES](../book/docs/REFERENCES.md)). Its shared finding: buyers search plain phrases ("large print word search"), so the title, subtitle, keywords and cover must say what the book is. The runs go in the order of the sections below. Each feature is built completely (owner, 2026-12-04).

**Built:** B1 listing copy (series left out), B2 upload checklist in KDP's Details order (`listing/upload_steps.py`), B4 large print edition ([ADR 0035](../book/docs/decisions/0035-large-print-trim-per-book.md); no real book yet).

Work runs as `/nonstop Run N`. Items in a run share code or sources, so they share one start stop. Finish and check each item before the next one starts.

##### Run 1: video pack (V1, V2)

Built 2026-12-07 ([plan](../book/docs/briefs/video-pack-format-3.md), [ADR 0038](../book/docs/decisions/0038-video-pack-format-3.md)). It ends when the owner gives the new packs to the video project's loader (see **Owner to do**).

##### Run 2: idea engine (R1, R2)

Built 2026-12-07 ([plan](../book/docs/briefs/idea-engine.md), [ADR 0039](../book/docs/decisions/0039-research-in-claude-ai.md)). It ends when the owner has stored real chart themes and picked a large print theme (see **Owner to do**).

##### Run 7: character sprite sheets and posed scenes (C1 to C3)

Added by the owner, 2026-12-07, to run before Run 3. It keeps the number 7 so the other run names stay the same. **Built, waiting for the owner gates.** The plan and the 11 criteria are in [briefs/sprite-sheets.md](../book/docs/briefs/sprite-sheets.md).

- **C1. Detailed sprite sheet for the detective:** many poses, with finer modular parts (hands, upper and lower legs, feet). Each pose matches the rig's part names and pivots.
- **C1b. Common facial expressions:** for example happy, sad, angry, surprised, scared, thinking and suspicious, built from swappable eyes, brows and mouths. Today the rig has only 2 eye states and 3 mouth states, and no brows. Each character in C1 and C2 gets the same set of expressions.
- **C2. Suspect rigs:** a rig and sprite sheet per suspect, from the owner's `case_notes` (age, clothing, feature). Owner choice, 2026-12-07: a shared kit of a few base bodies with swappable heads, hair and clothes, reusable across books (a book has about 30 suspects). The owner signs each rig's full figure (ADR 0036). Open: which figures of the kit need a record.
- **C3. Posed scenes and the pack:** pose the rigs to compose more dynamic case scenes, and share sheets and poses in the video pack. Owner choice, 2026-12-07: posed scenes serve the video pack and new books, next to the image-model scenes, not in place of them. Book use changes the rule that rigs are art for the video pack only, so the plan must amend it in CLAUDE.md and ADR 0036 and add print checks. Open: the pack format version.

**Where it stands:**

- **Checks (2026-12-08):** the gate passed (1202 tests), hook tests 215. A medium `/code-review` found 10 issues, all fixed. A `--trial` scene cannot be signed with `sign_scene.py`, but the build does not read the trial mark in a record written by hand.
- **Seen on screen:** pose and face sheets of the detective and the four kit figures, the sheet of every allowed head and body, six sample suspects, three sprite sheets from the app's renderer. One posed scene on a scratch book page: no raster images, 42 pages with and without it, one page differs.
- **Not run:** `/security-review` (no `origin/HEAD`), `video-pack` with suspects (it needs the owner's records), a print or Previewer check. The scratch book page was not rebuilt on 2026-12-08.
- **Candidates:** rebuilt 2026-12-08 with `tools/comfy/run7/scripts/`. The detective pictures did not change. The kit brow gaps (see-through corners) are filled with skin.
- **Weak art:** on kit figures the 'think' finger reaches the neck, not the chin, and in grey the detective's finger blends with the hair. Kit-b and kit-d show a thin ankle above the shoes. The fringe suspect's brows sit close to the hair, and some kit heads have a small square step in the hairline.
- **Defaults chosen (change if wrong):** 'stand' lowers the arms from the A-pose. A case takes figures for all suspects or none. All suspects in a scene share one pose and expression. A companion book takes no posed scene. `pose_scene.py --trial` reads unsigned rigs, for a look only.
- **Owner gates:** sign the detective's new full figure, the four kit figures and the kit sheet. Choose a body, head and colour for each suspect in `case_notes`. Give the new fixtures to the video project.

### Cover and story art, built

**Cover and story art, built:** A1 palettes and cover design, A1b cover compositions ([ADR 0028](../book/docs/decisions/0028-whole-cover-compositions.md)), A2 + A3 character and scenes ([ADR 0029](../book/docs/decisions/0029-series-character-and-case-scenes.md), [ADR 0030](../book/docs/decisions/0030-claude-signs-case-scene-likeness.md)), the detective redesign (`auburn-curls`, [brief](../book/docs/briefs/detective-character-redesign.md)), A4 case scenes. Also built: flat `pop` covers with traced objects (ADR 0023), object pictures on mystery openings (ADR 0024) and the story outline ([ADR 0031](../book/docs/decisions/0031-story-outline.md)). **Owner looks still open:** the 5 scratch `full` covers at thumbnail size (A1b), the scene pictures (A2 + A3), the scratch pages (A4). A1 has not been used on a real book. No book uses a composition yet, and none has been printed or checked in the Previewer.

**Limits that hold unless an ADR changes them:** the app calls no model; art is vector with a licence record; image prompts carry no personal data, brand, living artist or real person; interiors are black ink; images disclosure stays YES; a published book is never opted into new art.

## Book phases

The book's milestones and phases (M1 to M3, phases 1 to 6). The main roadmap has its own milestones.

| Milestone | Meaning | State |
|---|---|---|
| **M1: First printable book** | An 80–100-page evergreen-theme word search passes the KDP Print Previewer as a draft | Reached 2026-11-19, by publication; Previewer approved (owner, 2026-12-07) |
| **M2: Usable app** | Claude Code takes a niche to a book ready to upload through the CLI, with provenance, disclosure and export; the web page reviews it and shows the upload checklist | Every piece built; not yet shown by one full real run from niche to "ready to upload" |
| **M3: Publishing engine** | Research, scoring and the weekly-quota queue decide what to build next | Phase 5 |

| Phase | Goal | Requirements | Exit check | State |
|---|---|---|---|---|
| 1. Core and word search (CLI) | A hard-coded word list becomes a correct interior PDF | FR-10..13, 20..22, NFR-1..3, 6, 8 | pypdf: planned page count at 6.125 × 9.25" with fonts embedded; same seed gives byte-identical PDFs | Done; FR-10 and FR-13 partly |
| 2. Content and provenance | Themed lists through a copy-paste round trip, with records from the first reply | FR-30..33, 60, 61, NFR-4, 5 | Compliance tests; no prompt or reply handled outside `content/llm.py`; reply fixtures parse or fail as expected | Done |
| 3. Cover and listing → **M1** | A complete, uploadable package | FR-40..43, 50, 51, 80 | Cover size matches KDP's calculator; Previewer pass | Done (by publication) |
| 4. Review UI and Claude Code path → **M2** | The web page for review and the fallback paste; the CLI path (ADR 0013) | FR-5, 14, 32, 90, 91 | The web page shows a book made through the CLI; a fixture test walks niche to "ready to upload" | Partly built: FR-5 partly, FR-14 not built; open steps in [BACKLOG](../book/docs/BACKLOG.md#phase-4-leftovers-not-ordered) |
| 5. Research and publish queue → **M3** | The app suggests what to build and when | FR-1, 3, 4, 52, 62, 63, 70, 71 | Book Bolt CSV gives ranked niches; queue shows 4 weeks of slots; a near-duplicate triggers the similarity warning | Partly built: niche research (ADRs 0014, 0022), slot counter (0017), similarity warning (0018). Queue not started |
| 6. Growth | Pick by results | FR-11, 23, 72 | n/a | Candidates in [BACKLOG.md](../book/docs/BACKLOG.md) |

## Video status log

Status bullets of the video roadmap, as of 2026-12-12. The live ones are in [Video state to know](ROADMAP.md#video-state-to-know).

- **Date:** 2026-12-12. Built, not committed: the [GSAP scenes](../video/docs/plans/gsap-scenes.md) ([ADR 0024](../video/docs/decisions/0024-gsap-engine-for-detective-and-story-screens.md)) — criteria 1–12 pass, the `case-004` draft waits for the owner's judgment (criterion 13). Built and committed earlier: the [silhouette cold open](../video/docs/plans/silhouette-cold-open.md) ([ADR 0022](../video/docs/decisions/0022-silhouette-cold-open.md)). `case-005` (mystery 3) is approved, fully rendered and released (PASS, owner watch pending, 2026-12-12).
- **Beat 1 head fix (2026-12-12):** The POV cold open's Beat 1 foreground (shoulder layer) now carries a generic oblong head (near-black masked, plain skin fill unmasked), sized from the torso union width via `[pov_cold_open]` config fractions tuned to the owner's hand-placed 150x190 ellipse at (512, 360), so a `cold-open` re-run keeps it (the work `update_svgs.py` is no longer needed). No head/hair/hat trait leaks; masked traits unchanged (`build` only). Owner to re-run `cold-open ghost_dog_murder_mystery_word_search case-005`, check the Beat 1 frame, and splice manually. No full-video regenerate; timings and audio unchanged.
- **Killer's POV cold open (2026-12-10):** [ADR 0023](../video/docs/decisions/0023-killer-pov-cold-open.md) is Accepted. Run A of the [plan](../video/docs/plans/killer-pov-cold-open.md) is built and not committed: `cold-open <book> <episode>` renders `case-005` (mystery 3) masked and unmasked, with a contact sheet and `cold-open-qa.md` in `output/.../case-005/cold-open/`. HyperFrames 0.10.30 and GSAP 3.14.2 sit in `work/hf_cold` (ARCHITECTURE 2.6). The beat 4 revision (rim-lit arms, candle, figure shadow, "What have I done?") is committed. **The owner approved the Run A look on 2026-12-10** (criteria 11, 12, 13 and 15). **Run B built 2026-12-12, not committed:** the POV cold open runs inside full videos (masked open, beat-7 board still and flash, unmasked replay, fake-out caption, its own audio track, release checks), and the ADR 0022 silhouette scene is removed. A full `case-005` render is verified (2026-12-12): 121 segments, 1504.9 s, −14.1 LUFS. Its `release` PASSES with two WARNs (runtime 25.1 min over 25; same-book rotation), no FAIL: the cold open checks pass (masked frames fit 4 of 5 suspects, puzzle 1 at 79 s against the 80 s deadline). One spec line needed a wording fix for the caption suspect-name check ("Right" reads too close to "Night"); re-approved and re-rendered once. The owner's watch of the full render is still pending.
- **Detective on the cold open engine (2026-12-12):** [ADR 0024](../video/docs/decisions/0024-gsap-engine-for-detective-and-story-screens.md) is Accepted and the [plan](../video/docs/plans/gsap-scenes.md) is built, not committed. Character scenes and clue scenes run on HyperFrames 0.10.30 with GSAP in `work/hf_cold` (`[character] hyperframes_home`); every other screen and the puzzle rounds stay on Pillow. `templates/stage/` holds the shared `base.css`/`shared.js`; the cold open's masked render is frame-identical to before. `still`/`clip --screen scene|clue` go through HyperFrames. `ClueSceneComposer` and the `work/hf_char` folder stay until the owner passes the draft (`output/ghost_dog_murder_mystery_word_search/case-004/draft/video.mp4`).
- **Dynamic scenes (owner, 2026-12-15):** replaces the four factory requests (room positions, floor line and scale, approval pointer, mixed likeness records). The owner wants scenes with several viewpoints, angles and scales in HyperFrames, not templated rooms. It is planned inside Run E of the [root roadmap](ROADMAP.md).
- **Audio:** fixed. ffmpeg's default AAC coder added a click. `aac_coder = "fast"` in `config/audio.toml` gives a true peak of -4.6 dBFS at -13.9 LUFS on the `case-004` draft.
- **Open from earlier:** the factory still has the hint "Add them to the cleared" in the book text. A second `release` run removes the swap test from `qa-report.md`. Link tracking (rule 6) is deferred by the owner. The printable PDF is skipped. Run 13 comes next. See [Video runs 10 to 14](#video-runs-10-to-14). [Template feedback](ROADMAP.md#run-e-story) of 2026-12-09 waits. The [silhouette cold open](#video-silhouette-cold-open) is built and superseded by ADR 0023 (removed in Run B). Its first real use, Ghost Dog mystery 3 (`case-005`), has its pack and fact sheet; Run B is built, awaiting a full render for the owner's review.
- **Detective voice:** [config/detective-bible.md](../video/config/detective-bible.md) holds four signature lines, one hunch and one opinion per script. Older owner notes still open: the timer bar goes up and down for each word, and the book sticks on the coat in the opening scene.
- **Built:** `check-pack`, `import-book`, `theme`, `still`, `clip`, `plan`, `approve`, `generate`, `make-sounds`, `import-audio`, `voice-audition`, `release`. `engine = "kokoro"` stays until the owner picks at voice stop B. See [ARCHITECTURE](../video/docs/ARCHITECTURE.md) and [Video built runs and checkpoints](#video-built-runs-and-checkpoints).
- **Owner to confirm:** a cover is cleared by the licence entry of its art (ADR 0010). `pymupdf` 2.2 pulled in 6 packages. `pymupdf<2` resolves to 1.28.2 alone but was not tested.
- **Owner, later:** the offline render check (ADR 0011), the reference videos, and the [niche worksheet](../video/docs/research/youtube-niche-worksheet.md).

## Video runs 10 to 14

The plan of the first ghost dog video. Runs 10, 11 and 14 are built. Run 12 was overtaken by the case videos. Run 13 is in [Run F](ROADMAP.md#run-f-video-formats-and-voice).

Each run is one `/nonstop <run>` session. The agent asks only for the stop in the last column. Every run ends at the gate: `.\check.ps1` passes and the report lists what the agent saw. The agent commits only when the owner asks.

Goal: the first finished video of ghost dog mystery 1 with its final voice and sound, then upload it (owner, 2026-12-07). Sound and voice come before the video (owner, 2026-12-06). Run 7 (review notes and final render) is split into runs 12 and 13. Run 14 is the release minimum and goes before run 13.

| Run | Who | Contents | Stops only if |
|---|---|---|---|
| 10. Fixes and plans (built 2026-12-06) | Agent, nonstop | (a) **Timer bar, Tweak.** In spotlight rounds the bar goes up and down for each word. Make it consistent with the default in the rules below. (b) **Book on the coat.** The cream book (`#D9C7A3`) is drawn in the factory's `torso.svg`, not in `forearm_left.svg`. In the full drawing the hand holds it. In the rig the arm moves away and the book stays on the coat. The agent never edits the pack art. It writes `docs/plans/factory-book-prompt.md`: move the book into `forearm_left.svg`, or remove it from `torso.svg`. (c) **Written plans, no code:** `docs/plans/detective-pov-script.md` (Decision: narration in Auburn Curls's first person), `docs/plans/voice-cloning.md` (Decision: contents in the rules below) and `docs/plans/audio-library-import.md` (Slice). (d) The owner's shopping list is written: [plans/audio-library-shopping-list.md](../video/docs/plans/audio-library-shopping-list.md). No draft render: the sound will change it | The timer change breaks a timer test that is not about the bar. The agent reports it and does not weaken the test |
| Owner stop A | Owner | Download the tracks in the shopping list. Record the voice samples, the breaths and 3 to 5 lines in your own voice. Get your friend's written consent. Approve or change the three plans. Run the factory request in a KDP session. Optional: the offline render check (ADR 0011: network off, `pwsh -File scripts\spikes\hyperframes\character_render.ps1 render`) | — |
| 11. Sound and voice (three Slices, built 2026-12-07) | Agent, nonstop | (a) **Audio import.** Licence entries with the access date. Attribution into `description.md`. New named slots in config. Effects unmuted. (b) **Voice.** Clone the owner's voice and the friend's with a local model, blend them, add the recipe to the speech cache key, write an audition script that renders the same lines in `af_heart` and in the new voice. (c) **Human delivery.** Gap jitter, breaths, room tone and the owner's own lines. One gate per Slice | (b) stops if a model licence forbids commercial use, the friend has not agreed in writing, or the recordings do not fit the model. (a) and (c) go on. The owner's ear decides the voice at stop B |
| Owner stop B | Owner | Listen to the audition lines and one mixed sample. Pick the voice and the sound levels. If no voice passes, `af_heart` stays | — |
| 12. First final video | Agent, nonstop | (a) `import-book --force` of the fixed pack. View a scene still at 0.7 s and 2.1 s: the book moves with the hand or is gone. (b) Build the approved point-of-view script. (c) `/security-review` on the art, character and voice code. (d) `approve`, then the final render of ghost dog mystery 1 with the chosen voice and sound | The pack still has the book in `torso.svg`: the agent stops (a) and (d). The point-of-view plan is not approved: the agent skips (b), renders with the current narration and moves (b) to run 13 |
| 14. Release minimum (Slice, REL-1, built 2026-12-07, [plan](../video/docs/plans/release-minimum.md)) | Agent, nonstop | Everything the first upload needs and nothing more. Output goes to `output/<slug>/<episode>/release/` (domain rule: finished files only under `output/`). (a) **Release command.** It takes a slug and copies the final MP4, `chapters.txt`, `description.md` and `tags.txt`. It writes `qa-report.md` with hard checks only: runtime 18 to 28 min, loudness near −14 LUFS, true peak at or below −1 dBTP, no silence over 4 s outside timer pauses, valid chapters (starts 0:00, 3 or more, each 10 s or more), reveal after countdown. A FAIL stops the command. The report ends with the human watch-through checklist (whole file, headphones, last minute). (b) **Captions.** `<episode>.en.srt` from the `script.txt` line markers, with real timings. A test checks that suspect names match the pack. (c) **`upload.md` and checklist.** Title, description, tags, category, pinned comment draft, end screen plan, settings (Made for kids = No, the owner answers the AI-use question, playlist), upload steps (unlisted first, wait for HD, then public, pin the comment) and the after-upload rules, in plain English. (d) **Packaging as a document, not code.** The agent writes `packaging.md`: 3 title options (character count, hook type, 60 characters at most, hook in the first 40, one searchable and one curiosity option) and 3 thumbnail specs. The owner builds the thumbnail by hand from a `still` and the character art. (e) `packaging-log.csv` and `release-log.csv`: header and the first row. No code reads them yet | A QA check FAILs: the agent reports what to fix. The final MP4 is missing |
| 13. Other mysteries (after the first upload) | Agent, nonstop | Draft the other 11 mysteries of the ghost dog book. Write `description.md` lines for the art (M4 part) | The loader rejects the pack, or a note needs a design change |

Rules for these runs:
- Run 11 needs run 10 and owner stop A. Run 12 needs run 11 and owner stop B. Run 14 needs run 12. Run 13 needs run 12 and may follow the first upload.
- **Run 14 text is draft text.** Titles, description and pinned comment are new text. The owner approves them before upload, like a narration script. They come from the approved case script and the pack, and they invent no book facts. The tool never uploads, schedules or publishes.
- **Run 14 checks stay small on purpose.** Voice lock, variety checks, TV legibility as code, proof of work and the day 3 to 7 review wait until there is a second video. They are in [BACKLOG](../video/docs/BACKLOG.md#release-pipeline-later-owner-prompts-2026-12-07).
- **Unverified claims in the owner's prompts:** category "Gaming or Entertainment", the 8,000 watch hour rule from 2027-02-01, and YouTube's 2 to 10% CTR range. The agent has not checked them. Read YouTube Help before relying on them.
- **Timer bar default (run 10):** one bar per spotlight round. It drains once from the first prompt to the last reveal and never refills inside the round. The clock text still counts each word's 10 s. If the owner prefers a refill per word, they say so before run 10. Then each word refills with the same short animation, and no reveal leaves the bar empty.
- **Point of view is a Decision.** New narrator lines in an approved narration script are allowed now. A retelling of the pack's story text in the first person changes the domain rule "story text comes only from `video_pack.json`" ([Conflicts](#video-product-direction)). The plan must say which lines change and how the owner approves them before render.
- **Voice cloning is a Decision.** The plan lists, per model: licence, weights licence, commercial use, access date, new packages in `uv.lock`, and the effect on [ADR 0003](../video/docs/decisions/0003-local-tts-kokoro.md). It states the sample length and script, whether a GPU is needed, and the time to train and render. Everything stays local: no cloud service, no network call by the app. The friend's consent is in writing and covers a channel that may earn money. The owner answers YouTube's AI-use question. Kokoro `af_heart` is the fallback.
- **Why human variation:** the owner's research note says YouTube's risk is template-made videos with no human input, not an AI voice alone. The agent has not verified the note. Slice (c) and the owner's own lines answer that risk.
- **Phone fallback:** if letters are too small, first zoom the camera onto the target word's area for the spotlight (the camera rules allow it, ADR 0008). If that is not enough, ask the factory for 8x8 video grids. A pack change is a Decision. The agent does not change a grid itself. It does not block run 12 unless the owner chooses to hold the final render.
- A Slice inside a run has its own gate. If one stops, the run goes on with the Slices that do not depend on it.
- Not on the path to the first video: onomatopoeia effects and Q6.
- **Run 14 as built differs from the row above:** the owner added the title and thumbnail rules of 2026-12-07 ("Can You Solve ...? | tail", the puzzle-on-screen thumbnail). The tool draws a draft thumbnail with Pillow, so the owner no longer has to build it by hand. The titles and the pinned comment are the owner's file `<episode>.packaging.json`, which the code only checks. `--review-anyway` writes the review folder when a check FAILs, marked NOT READY, with no logs.

## Video silhouette cold open

Superseded by the killer's POV cold open ([ADR 0023](../video/docs/decisions/0023-killer-pov-cold-open.md)). Kept for the record.

A 15 to 20 s scene of the crime opens each video, with the culprit as a black silhouette. It replaces the narrated backstory. Brief: [plans/silhouette-cold-open.md](../video/docs/plans/silhouette-cold-open.md). Size: Decision. Refined 2026-12-10, not approved, not built.

- **Settled:** the [refined design](../video/docs/plans/silhouette-cold-open.md#refined-design-owner-2026-12-10) answers the six open points: invented facts, silhouette detail, victim art, opening rules, stored data and checks, and sound.
- **Owner answers (2026-12-10):**
  - target: Ghost Dog mystery 3 as `case-005` (rotation WARN accepted)
  - silhouette: a generic black body plus one detail that fits 2 or 3 suspects
  - victim: objects plus one line, no figure
  - scope: everything except fake-outs
- **Build prompt:** [plans/silhouette-cold-open-prompt.md](../video/docs/plans/silhouette-cold-open-prompt.md). Start it with `/nonstop`.
- **Built and committed 2026-12-10.** The owner approved ADR 0022, chose darkness below the head, and dropped the story screen. The `prop` fallback is built, because both filmed culprits have a head kit no one else has.
- **Prerequisite (owner):** the factory exports a format 5 pack for mystery 3 ([factory prompt](../video/docs/plans/factory-mystery-3-prompt.md)), then `video_mysteries` becomes `[1, 2, 3]` in `config/book-themes.json`. Without the pack, the run builds and tests everything, then stops before the spec and render steps.

## Video built runs and checkpoints

Closed work, kept for the record. Details are in the ADRs and in [ARCHITECTURE](../video/docs/ARCHITECTURE.md).

| Run | Built | Result |
|---|---|---|
| 0 to 2 (ART-A, ART-B) | Raster port, cache, art licence gate, rectangular ROI, keyframe track, hook, vignette, bumper, cover badge, book mention, end screen ([ADR 0010](../video/docs/decisions/0010-book-art-in-videos.md)) | PyMuPDF 2.2 passes the fidelity check. Art is on by default, `--no-art` turns it off and gives pixel-identical frames |
| 3 (ART-C) | The round's art window pulses at each found word. The closing screen pulls out. The board shows an icon card per item | `still` and `clip` take `--screen board\|outro` and `--nth N` |
| 4 (ART-D) | An 8 s character scene of the detective opens the Opening and Solution chapters ([ADR 0011](../video/docs/decisions/0011-character-scenes.md)). HyperFrames 0.10.15, no GSAP. Install: [ARCHITECTURE §2.5](../video/docs/ARCHITECTURE.md#25-hyperframes-setup-character-scenes) | Spike: 20 s render for 8 s, 2.8 GB peak, frames identical across two renders. No scene cache: `work/` is wiped on each render |
| 5 | Factory request for the armpit fix | Done. The factory fixed `torso`, `arm_left` and `arm_right`. `arm_deg` is back at 5.0. Stills at 0.7 s and 2.1 s show one clean wedge per armpit |
| 8 and 9 | Spotlight rounds, odd one out, leftover guess, coordinate round, "Who did it?" countdown, suspect cards, pack counts in the outro, per-line `speed` and `pause_after_ms`, `script.txt` and `rounds.json` ([plan](../video/docs/plans/spotlight-case-format.md)) | Ghost dog mystery 1 plans to 25.5 min with 4 spotlights per puzzle (5 gave 26.2). The draft renders at 24.4 min. 923 tests passed |
| 6 | `still --screen scene --at S`. `plan` counts the book mention, end screen and scenes when the art allows (`plan --no-art` counts without) | Ghost dog mystery 1: 25.4 min, 24.4 min with `--no-art`. 812 tests passed then |

| Checkpoint | Evidence | State |
|---|---|---|
| CP0 ADR 0004 accepted, Pillow added | `import PIL` works | Done |
| CP1 `still` | 1920x1080 PNG viewed. Highlights on the right cells. Tests for 8 directions, clamp, easing, safe zone, font gate | Done |
| CP2 spec parser and `approve` | 23 invalid-spec cases rejected. `generate` refused the unapproved spec | Done |
| CP3 first MP4 | `ffprobe`: h264, yuv420p, 1920x1080, 30 fps, 6,597 frames, 219.9 s. Frames viewed. Chapters 00:00, 00:51, 01:59 | Done |
| CP3 parallel | Scheduler tests with fake renderers. Identical frames at 4 and 12 slots | Done |
| Chapter rules | YouTube Help "Video Chapters" read 2026-12-02: first stamp 00:00, at least 3, each at least 10 s. The page gives no timestamp format | Done |
| Owner review | 2026-12-03: video and spec ok, `quiz-001` approved, ADR 0004 stays bicubic | Done |
| Render speed (one run each, Ryzen 9 4900HS, 6,597 frames) | 1 slot, 6 segments: 319.0 s. 12 slots, 6 segments: 157.7 s, capped by the longest round. 12 slots, rounds cut into 15 s parts (19 segments): 91.6 s. 4 slots: 120.6 s. Decoded frames identical at 4 and 12 slots (`framemd5`) | Measured |

## Video product direction

The owner's plans of 2026-12-02. Part of them is built. The narrator voice now comes from Qwen3-TTS (Run F), so the voice cloning notes below are old.

These are the owner's plans. None is designed or built. Each needs its own Slice or Decision.

- **Latest book:** a murder mystery word search. The video is a spotlight case: the viewer finds one word at a time, plays break games and follows clues to a culprit. The unused cells spell each puzzle's clue sentence. Built in the pack (format 2) and the loader.
- **Narrator:** Auburn Curls, a chatty detective who is sassy or quirky but friendly. The narrator teases suspects, comments on clues, speaks to the viewer and challenges them. New lines per case, approved before render (runs 8 and 9).
- **Hint levels:** Hint 1, Hint 2 and the Solution are chapters with a countdown before each. Links to them in the description are not decided.
- **Story animation:** animated scenes of the main character solving the mystery play between the word searches. This is the ADR 0007 story segment (HyperFrames).
- **Story edit:** the story is reorganized or rephrased so it is cohesive and entertaining on video. It stays based on the owner's books.
- **Audio source (owner, 2026-12-06):** all music and sound effects will come from YouTube's own audio library. The owner says it is free to use and made for creators. This replaces the generated foley and bed of the Q5 plan (owner answer 4). Scheduled: run 11 slice (a). The download list is [plans/audio-library-shopping-list.md](../video/docs/plans/audio-library-shopping-list.md) (written 2026-12-06). Before any file enters `input/audio/`:
  - The owner downloads the files and records each track's name and source page.
  - The agent opens the audio library's terms and records the access date in the folder's `LICENCES.toml` (licence gate).
  - The agent checks the terms for each track. Some tracks may need attribution, and the terms may limit use. Then it writes any attribution into `description.md` (M4).
  - The generated files stay until the new files replace them. Effects are muted in `config/audio.toml` now (owner, 2026-12-06). Run 11 unmutes the new ones.
- **Onomatopoeia sound effects (idea, owner, 2026-12-05):** maybe replace the generated sound effects, which were off, with onomatopoeia such as "whoosh", "boom" or "pow". The narrator's voice says the words, and the video uses them as its sound effects. This could be the funny or unique gag of the videos. Not designed. The words are new narration text, so they need an approved place such as the episode spec.
- **Custom narrator voice (idea, owner, 2026-12-06):** use the owner's own voice as the base, then convert it to a female voice. The result is a custom narrator that no other channel has. Update (owner, 2026-12-06): the voice combines the owner's voice and a friend's voice, and it comes before the first final video (run 11 slice b, after the plan in run 10 is approved). It is a Decision (new model, new data, and it may change [ADR 0003](../video/docs/decisions/0003-local-tts-kokoro.md)). Open questions:
  - **Method:** clone the owner's voice with a local model, or train a voice for Kokoro-82M. Then shift it toward a female voice, or record the owner and convert it with a local voice-conversion model. The agent has not tested any option.
  - **Local only:** the owner's recordings must stay on this machine. The tool makes no network calls, so a cloud voice service is out unless a Decision allows it.
  - **Licence:** the agent must open the licence of each model and its weights before use, and record the access date (licence gate). Some voice models limit commercial use.
  - **Samples:** the owner records the clean speech samples. The agent states how much audio and what script the chosen method needs.
  - **Disclosure:** the owner answers YouTube's AI-use question when the voice is synthetic.
  - **Fallback:** Kokoro stays the default voice until the owner approves a custom voice.
  - **Checked 2026-12-06:** a numpy blend of stock voices works in kokoro-onnx. The research note's script does not run in our stack. Steps and results are in [BACKLOG](../video/docs/BACKLOG.md#custom-narrator-voice-idea-owner-2026-12-06). Next: an audition script for blends, then ffmpeg post-processing. Cloning stays a Decision.

Conflicts to settle before any code:

- The domain rule "story text comes only from `video_pack.json`" does not allow rephrasing. Changing it is a Decision. A possible path: the owner approves a rewritten story script, like an episode spec, before render.
- Narrator persona text is new text. It needs a validated and approved narration script (ADR 0003, Q5).
- Storywriting workflow (owner, 2026-12-02): design a workflow that makes the KDP book content more cohesive and entertaining as a story. It must cover who writes the story edit (owner, AI, or both), how the owner approves it, and how it ties to the word search rounds and the narrator. Not designed. It is a Decision, because it changes the story-text domain rule above.
- The hidden clue sentences and the missing word need pack format 2 ([ADR 0009](../video/docs/decisions/0009-case-file-mode.md)). Not built. A case file video does not show the finale phrase.
- Hint-level links need a decision on what YouTube allows in descriptions and chapters. The tool never uploads.

## Video phases

Q6 (vertical Shorts), M2 (ambient sessions), M3 (narrated commentary) and M4 stay "Not started". The owner removed them from the main roadmap on 2026-12-15.

Order: Q1 to Q3 and C0 to C3 are built. ART-A to ART-D are built. SPOT-1 to 7 are built. Next are runs 10 to 12 and run 14 (REL-1) ([Video runs 10 to 14](#video-runs-10-to-14)), then Q6, then M2 to M4. Q1 covers M1. Requirements for each phase are written at its Slice.

| Phase | Goal | Exit check | State |
|---|---|---|---|
| 0 | Niche research (owner, by hand) | Worksheet filled in; config values chosen | Not started |
| M0 | Docs and contracts | `.\check.ps1` passes; `python -m kdp_longform --help` runs | Done; KDP export open |
| Q0 | Quiz mode documents | ADR 0005 and 0006 accepted | Done |
| Q1a | Pack loader, `check-pack`, `import-book` | `check-pack` and `import-book` pass on the fixture; `.\check.ps1` passes | Built 2026-12-02; `import-book` ran on the factory sample; owner review pending |
| Q1b (M1) | `still` | `kdp_longform still --book <slug> --puzzle 1 --at 48 --theme cozy_mystery` writes a PNG with grid, word bank, timer, badge and correct reveals | Built 2026-12-02 (text badge, no cover thumbnail); owner review pending |
| Q2 | Episode spec, planner, timers, points | `plan` output inside the length band | Spec parser, `approve`, timers and points built. `plan` built (2026-12-02): `scanning_standard` only, grid rounds only, text left as `TODO:` lines |
| Q3 | Quiz renderer and sound effects | Short MP4 + `chapters.txt` | Silent renderer built and run (draft, 219.9 s). Sound effects not started |
| Q4 | All six round types, style packs, `approve` | Full MP4 in both profiles | Replaced by C0 to C3 (ADR 0009) |
| C0 | KDP repo: pack v2 with `mystery`, `missing_word`, `clue` | A v2 pack of the real book, 6 mysteries | Done in the KDP repo; both real format 2 packs imported 2026-12-06 |
| C1 | Pack v2 and `story` loader, clue and missing-word checks | `check-pack` passes on a v2 fixture and rejects a wrong clue | Built 2026-12-05; run on synthetic fixtures and on scratch packs of the three real story books |
| C2 | Puzzle round with missing word and clue reveal | The right cells spell the clue in `still` and a short render | Built 2026-12-05; owner reviewed. The free-solve round is superseded by SPOT-2 (ADR 0012). The clue reveal stays |
| C3 | Case spec, `plan --mystery N`, opening, board, hints, solution | A full draft MP4 of one mystery | Built 2026-12-05. The spec, board, hints and solution stay. Owner review pending |
| Q5 | Narration with ducking (case file mode first, [plan](../video/docs/plans/q5-narration.md)) | Narrated MP4; loudness report | Built 2026-12-05 for case file videos; run on the synthetic fixture; owner review pending. Quiz narration not built |
| ART-A | Raster port, cache, `ArtLicences`, `[art]` config ([ADR 0010](../video/docs/decisions/0010-book-art-in-videos.md)) | Licence refusals tested; scene raster cached; fidelity measured | Built 2026-12-06 |
| ART-B | Animated art on hook, rounds, bumpers, cover badge, book mention, end screen | `still` and `clip` of both books; longest identical run 3 frames or fewer | Built 2026-12-06 (run 2 frames) |
| ART-C | Art pulses on found words; closing pull-out; item cards on the case board ([ADR 0010](../video/docs/decisions/0010-book-art-in-videos.md) item 4) | Pulse cells match found words in a clip; a card crosses out only on `not_weapon`; a missing-word card sharpens in its round | Built 2026-12-06 (longest identical run 2 frames in a round clip). Owner review pending |
| ART-D | HyperFrames rigged character ([ADR 0011](../video/docs/decisions/0011-character-scenes.md)) | One `character_scene` clip inside its render budget | Built 2026-12-06 (8 s in about 25 s). Offline render and owner review pending |
| SPOT-1 | Mixed grid sizes ([ADR 0012](../video/docs/decisions/0012-spotlight-cases-main-format.md)) | A mixed `grid_by_puzzle` loads; bad sizes are refused | Built 2026-12-06 |
| SPOT-2 to 4 | Spotlight rounds, break games, coordinate round (run 8) | A still and a clip of each round type; phone check passes | Built 2026-12-06. The phone check fails on 15 and 17 cell grids (Status) |
| SPOT-5 to 7 | "Who did it?" countdown, suspect cards, line markers, script and round list files (run 9) | A draft of ghost dog mystery 1 under 25 min, plus `chapters.txt`, script and round list | Built 2026-12-06 (24.4 min draft). Owner notes go to run 10 |
| REL-1 | Release minimum (run 14): QA report, SRT, `upload.md`, checklist, packaging document, draft thumbnails, review folder | `qa-report.md` has no FAIL; SRT, `upload.md` and checklist written; owner uploads by hand | Built 2026-12-07. The first run FAILs on loudness and one silence. The owner has not seen the review folder |
| Q6 | Vertical Shorts | 30–60 s 9:16 MP4 | Not started |
| M2 | Ambient Puzzle Sessions | ~6 min MP4 + `chapters.txt`; rerun re-encodes nothing | Not started |
| M3 | Narrated commentary | Narrated MP4; loudness within ±1 LU of target | Not started |
| M4 | Cold open, `description.md`, `upload_notes.md` (Cozy Storytime replaced by ADR 0009) | Upload-ready video and chapter list | Not started |

## Video open steps

The list as it stood on 2026-12-12. Boxes were not rechecked, so many open ones are stale. Live ones are in [Video state to know](ROADMAP.md#video-state-to-know).

- [x] Write the prompt for the KDP project session (C0): [plans/c0-kdp-prompt.md](../video/docs/plans/c0-kdp-prompt.md). The agent here does not edit that repo.
- [x] Owner: run the C0 prompt in a KDP session, then paste its report here.
- [ ] Research similar channels, then revisit the spotlight timers (2 s prompt, 10 s countdown, 4 s reveal) and the sweep time (owner, 2026-12-05).
- [ ] Owner, run 8: look at one scaled phone-size still and set the minimum letter height in config.
- [ ] Owner, before run 10: keep the timer bar default (one drain per round) or ask for a refill per word.
- [ ] Owner, stop A (after run 10): run `docs/plans/factory-book-prompt.md` in a KDP session. Approve or change the three plans: [point of view](../video/docs/plans/detective-pov-script.md), [voice cloning](../video/docs/plans/voice-cloning.md) and [audio import](../video/docs/plans/audio-library-import.md).
- [ ] Owner, stop A: download the audio tracks. Dropped for now (2026-12-07): voice samples, breaths, 3 to 5 own lines and the friend's written consent.
- [ ] Owner, stop B (after run 11): listen to the audition (`workoice_auditionf_heart.wav`, `blend_000.wav` to `blend_100.wav`) and a draft. Pick the voice (set `engine` and `friend_weight`) and the levels in `config/audio.toml`. Give the text of your own recorded lines, so the agent can place them.
- [ ] Owner: set `amazon_link` in `config/upload.toml`. Confirm that `output/<slug>/<episode>/release/` and the two logs `output/packaging-log.csv` and `output/release-log.csv` are the right places.
- [ ] Owner: read and approve the titles, the pinned comment and the thumbnail plan in `case-002.packaging.json`. Decide the loudness (remix or widen the tolerance). The silence at 15:40 needs a fix to the bed loop (an agent task, not yet done).
- [ ] Owner, after `release` passes: watch the final file start to finish with headphones. Check the draft thumbnail and make it final. Set YouTube Studio > Settings > Upload defaults > Visibility = Unlisted. Upload by hand and follow the checklist in `upload.md`.
- [x] Owner: say if the [cold open](#video-silhouette-cold-open) goes into `case-004` or into the case after it. Settled 2026-12-10: `case-004` is already uploaded, so the cold open goes into the next case video. The cold open of that case renders alone first, and the agent stops for approval.
- [ ] Owner: ask the factory for a format 5 pack of Ghost Dog mystery 3 (`video_pack/case-003.json`) with [plans/factory-mystery-3-prompt.md](../video/docs/plans/factory-mystery-3-prompt.md). Then set `video_mysteries` to `[1, 2, 3]` in `config/book-themes.json`.
- [ ] Owner: start the cold open run with `/nonstop silhouette cold open: follow docs/plans/silhouette-cold-open-prompt.md`. It stops once to approve the plan and the ADR 0022 draft, and again to approve the cold open render.
- [x] Owner approved `pymupdf` (2026-12-06). Run 1 prompt: [plans/art-run1-prompt.md](../video/docs/plans/art-run1-prompt.md).
- [ ] Owner, run 0: confirm licence records cover video use, request layered parts from the factory. Neither blocks run 1. Factory request for layered parts: [plans/factory-layered-parts-prompt.md](../video/docs/plans/factory-layered-parts-prompt.md).
- [x] Story-segment Slice: ART-D, built 2026-12-06. It followed the ADR 0007 rules (pinned versions, offline render, colour match, GSAP licence). Also update ADR 0001, PLAN §2 and §11, and the `CLAUDE.md` Stack line then.
- [ ] Before Q5: find a primary source for YouTube's playback loudness. It closes the −14 LUFS gap.
- [ ] Before Q6: find a primary source for Shorts safe zones.

## Video open decisions

- **ADR 0007 video engine (accepted):** reopen if the reference videos need effects that are costly in Pillow, or if the first character segment fails its rules.
- **ADR 0003 local TTS engine:** accepted 2026-12-05 (Kokoro-82M via kokoro-onnx). Revisit if the owner rejects the voice.
