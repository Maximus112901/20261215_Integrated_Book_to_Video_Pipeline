# Silhouette cold open: nonstop prompt

Start it in a new session at the repository root with this line:

`/nonstop silhouette cold open: follow docs/plans/silhouette-cold-open-prompt.md`

The prompt is for the agent. It builds the [refined design](silhouette-cold-open.md#refined-design-owner-2026-12-10) of the silhouette cold open.

---

You build the silhouette cold open for this repository. Size: **Decision**. It changes the domain rule "No invented book facts" and amends ADR 0020 and ADR 0021. The /nonstop skill gives you one stop at the start. Use it for approval of the plan and the ADR 0022 draft. After that stop, work without stops, except for the cases under "Stop conditions" and the owner stop in step 10.

## Read first

1. `docs/plans/silhouette-cold-open.md`: the refined design and the owner's source brief. Where they differ, the refined design wins.
2. `docs/ROADMAP.md`: the status section and the "Silhouette cold open" section.
3. ADRs in `docs/decisions/`: 0008 (no dead frames), 0012 (spotlight cases, policy [54] on templating), 0014 (first-person retelling), 0016 (per-case variety), 0020 (living scenes), 0021 (opening and fair play).
4. `config/detective-bible.md`, `docs/packaging-procedure.md`, `.claude/rules/research.md`.
5. Code: `application/case_planner.py` (`plan_case_episode`, the opening at about lines 431-488), `application/opening_check.py`, `application/case_spec.py`, `domain/case_episode.py`, `application/fair_play_report.py`, `application/packaging.py` (`RELEASE_LOG_COLUMNS`, `LOG_GENERATIONS`), `application/release_qa.py`, `infrastructure/release_runner.py`, `infrastructure/thumbnail_paint.py` (`silhouette`), `infrastructure/figure_composer.py`, `infrastructure/prop_shapes.py`, `infrastructure/portraits.py`, `infrastructure/screen_composer.py` (culprit outro), `infrastructure/sound_maker.py`, `domain/narration.py`.

## Goal

Every case spec that has a `cold_open` block opens with a 15 to 20 s crime scene. It shows the case backdrop, the victim's work through objects, and the culprit as a black silhouette with one detail that fits 2 or 3 suspects. The promise, proof and plan opening follows. The silhouette returns on the case board, at the 50% mark and in the finale. The first use is Ghost Dog mystery 3, episode `case-005`.

## Fixed owner decisions (2026-12-10)

- **Target:** Ghost Dog mystery 3, episode `case-005`. The rotation WARN for a third Ghost Dog video in a row is accepted. The owner gets the pack from the factory.
- **Silhouette:** a neutral black body plus one real detail of the culprit: `hairline` (head kit) or `prop` (`theme.json` `suspect_props`). The detail fits the culprit and 1 or 2 other suspects, never all of them. The render code never receives the culprit's name.
- **Victim:** no figure. Objects at work show the victim, with one caption or Kokoro line.
- **Scope:** the whole brief except fake-outs. Fake-outs, the silhouette thumbnail test and the day-7 review go to `docs/BACKLOG.md`.
- No new dependency. Do not edit the KDP project or `.claude/`. Commit only if the owner asks.

## Prerequisite check

Look for `input/books/ghost_dog_murder_mystery_word_search/video_pack/case-003.json`, and check that `config/book-themes.json` lists mystery 3 in `video_mysteries`. If either is missing, do not stop. Build and test steps 1 to 8 with mystery 2 data and synthetic fixtures. Then stop at step 9 and tell the owner what is missing. Never write a pack yourself, and never set `video_mysteries` yourself. Both are the owner's. The owner's request to the factory is `docs/plans/factory-mystery-3-prompt.md`.

## Steps

1. **Prepare (the one /nonstop stop).** Research as `.claude/rules/research.md` says. Write the ADR 0022 draft from `docs/decisions/0000-template.md`. Include the domain rule table: the new "No invented book facts" wording, the ADR 0020 amendment (the planner, not the motion code, turns the solution into a figure shape), and the ADR 0021 amendment (the new deadline). Write the acceptance criteria. Post them with the plan and ask with AskUserQuestion.
2. **Domain (pure, thorough tests).**
   - Silhouette fit: given the suspects, the culprit and a detail kind, return the suspects that fit. Test every bound: only the culprit, all suspects, 2, 3, a culprit not in the list.
   - Cold open timeline: beat start and end times from config. Test the 20 s maximum, the first motion by 2 s, the detail visible for 2 s or more, and the flash at 50%.
   - Word checks: no gender, age or role words about the figure, and no violence words in the cold open text.
3. **Spec.** Add the optional `cold_open` object to `domain/case_episode.py` and `application/case_spec.py`, with the keys `victim_line`, `detective_line`, `two_meaning_line`, `planted_detail`, `silhouette_detail` and `moment`. Unknown keys are rejected. `planted_detail` must name a place or item of the pack that a later clue names. Old specs parse unchanged. Write strict parser tests.
4. **Config.** Add a `[cold_open]` table to `config/video.toml` for every tunable: beat times, the 20 s maximum, the 2 s first-motion limit, the 2 s detail minimum, the flash position and length, ring and stamp motion. Put the new opening deadline in `config/release.toml`. No constants in code.
5. **Rendering.**
   - The cold open segment, drawn with Pillow. Beats follow the brief: mid-scene, victim's work, the figure enters, lights out with a thud and a falling object, the freeze frame with ring and "?" stamp, then the title card and detective entrance. No violence, blood, weapon in use or body.
   - A synthesized `thud` in `sound_maker.FOLEY`, with its entry in `domain/narration.py` and `config/audio.toml`.
   - The cold-open still as a clue card on the case board.
   - The "Remember this?" flash for about 3 s at the 50% mark.
   - The finale replay after the vote prompt: the silhouette fills in with the culprit's portrait, and a pointer marks the detail. Reuse the culprit outro path.
   - Every new layer stays in the safe zone. The longest identical run is 3 frames or fewer.
6. **Text.** A spec with a cold open gets the comment prompt "Who was the figure, and what gave them away?". A `made_for_kids` spec still gets no comment prompt.
7. **Outputs.** Write `cases/<case_slug>/cold-open.md`: beats with timestamps, the detail, the suspects it fits, the planted detail and its later clue, the two-meaning line, and `fake-out: none`. Add the silhouette lines to `fair-play.md`. Check that the case stays solvable without the cold open, and that at least one clue narrows the fitting suspects to the culprit.
8. **Release.**
   - Add `cold_open_type`, `silhouette_detail` and `retention_30s` (owner column) to `output/release-log.csv` through `LOG_GENERATIONS`. Test that an old log still reads.
   - Add QA FAILs: the cold open runs over 20 s; the first moving frame comes after 0:02; the detail fits only the culprit or everyone; the figure is not a named suspect; a violence word is in the cold open text; the case board or the finale replay lacks the cold-open still.
   - Add one line to the human checklist in `qa-report.md`: no violence on screen in the cold open.
9. **Spec text.** Write `input/episodes/ghost_dog_murder_mystery_word_search/case-005.json` for mystery 3, with a `cold_open` block. Follow the detective bible (four signature lines, one hunch, one opinion) and the packaging procedure. The detective line is worded fresh. The narration says "the figure" or "someone". Run the `theme` command first if the case folder does not exist.
10. **Owner stop.** Render the cold open alone with `clip`. Open frames at 0:01, 0:08, 0:15 and 0:19 with the Read tool. Report what you saw, then stop for the owner's approval of the cold open. The brief asks for this for the first case.
11. **After approval.** `approve`, `generate` and `release --review-anyway` for `case-005`. Open the flash and replay stills.

## Tests and gate

- Thorough tests for: silhouette fit, the cold open timeline, the word checks, the spec parser, the release-log generations and the new QA checks. Use synthetic fixtures under `tests/fixtures/`, never real data.
- Run `.\check.ps1 -Quick` while working, and `.\check.ps1` at the end. No full MP4 render in the default test run. Never weaken or remove a test.

## Documents to update

- `CLAUDE.md`: the approved domain rule wording.
- `docs/decisions/0022-*.md` (status Accepted after approval). Short amendment notes in ADR 0020 and ADR 0021.
- `config/detective-bible.md`: the `lines.cold_open` entry.
- `docs/ARCHITECTURE.md` (only what is built), `docs/REQUIREMENTS.md`, `docs/RISKS.md` (templating risk), `docs/BACKLOG.md` (the deferred items).
- `docs/ROADMAP.md`: rewrite the status section in 15 lines or fewer.

## Stop conditions

Stop and ask the owner only if:

- the mystery 3 pack or its `video_mysteries` entry is missing at step 9;
- no detail fits 2 or 3 suspects of mystery 3, even after a change to `suspect_props`;
- a step needs a domain rule change beyond the approved ADR 0022;
- a step needs a new dependency or an edit to `.claude/`;
- the gate fails and you cannot fix it without weakening a test.

For any other doubt, pick the smaller choice, record it in the final report and continue.

## Final report

Short. Use the headings **Implemented**, **Verification** (what you saw, with file paths), **Documentation** and **Outstanding**. Add the table of acceptance criteria (met, not met or owner to judge, with the evidence) and the defaults you chose. Say what you did not verify. Never say a check passed unless it ran in this session.
