# Silhouette cold open

Status: recorded 2026-12-09, refined 2026-12-10, approved and built 2026-12-10 ([ADR 0022](../decisions/0022-silhouette-cold-open.md)). The `case-005` cold open waits for the mystery 3 pack. Size: Decision. Source: the owner's brief `cold-open-update.md`, copied unchanged below. The build prompt is [silhouette-cold-open-prompt.md](silhouette-cold-open-prompt.md).

Path mapping: `release/release-log.csv` in the brief is `output/release-log.csv`. `per-case-variety-update.md` is [per-case-variety.md](per-case-variety.md). Its "Step 3 Opening (first 10 s)" is not in this repository. The nearest text is Slice 3 of that plan.

## Refined design (owner, 2026-12-10)

The owner answered four questions on 2026-12-10. The rest of this table is the agent's proposal. The build run turns it into ADR 0022, and the owner approves it at the run's one stop. Where this table differs from the source brief, this table wins.

| Open point | Settled as |
|---|---|
| Target case (owner) | Ghost Dog mystery 3, as episode `case-005`. It uses the book's third and last filmed slot (`max_video_cases` 3). The rotation WARN for a third Ghost Dog video in a row is accepted. **Prerequisite:** the factory exports a format 5 `video_pack/case-003.json` for mystery 3. Then `config/book-themes.json` sets `video_mysteries` to `[1, 2, 3]`. |
| Scope (owner) | Everything in the brief except fake-outs. Later, in BACKLOG: fake-outs (brief section 3) and their WARNs, the silhouette thumbnail test (section 6), the day-7 retention review and `next-brief.md`. |
| Silhouette (owner) | A neutral black body (one fixed rig body, flattened with `silhouette()` in `infrastructure/thumbnail_paint.py`) plus one real detail of the culprit: `hairline` (the head kit's hair shape) or `prop` (the prop type in the case's `theme.json` `suspect_props`). A pure domain function lists the suspects that the detail fits. The list must hold the culprit and 2 or 3 suspects, never all of them. If no detail fits mystery 3, the run may change mystery 3's `suspect_props`, because props are channel art, not book facts. The render code gets the figure's shape only, never the culprit's name. This keeps the aim of ADR 0020 ("the motion code never receives the solution"). |
| Victim (owner) | No figure. Objects at work show the victim (for example a lamp being trimmed), with one caption or Kokoro line. The packs have no victim art, and every rig kit is also a suspect's, so a figure could be mistaken for a suspect. |
| Invented facts | Proposed domain rule text for ADR 0022: the cold open shows only the pack's backdrop, the channel's own prop art and the silhouette. Its new text lives only in the `cold_open` block of a validated, approved spec. It adds no event, time or possession of a named person beyond the pack's story text. The planted detail is a place or item that a later pack clue names. The scene never shows the weapon in use. |
| Opening rules | The cold open replaces the `lines.cold_open` question screen ("Who is the killer?"). For a spec with a `cold_open` block it also replaces the narrated `retold.opening`. The pack's opening text stays on screen without narration, as ADR 0014 keeps pack text on screen. The ADR 0021 deadline moves to a config value: promise, proof and plan end by about 0:45, and puzzle 1 starts by 0:50. The freeze frame keeps motion (magnifier ring, stamp, a small drift), as ADR 0008 requires. The detective bible's `lines.cold_open` entry changes. Signature line 1 stays the first line after the cold open. |
| Spec | An optional `cold_open` object with these keys: `victim_line`, `detective_line`, `two_meaning_line`, `planted_detail`, `silhouette_detail` and `moment`. Unknown keys are rejected. Specs without the block parse as before. |
| Stored data and checks | `output/release-log.csv` gains `cold_open_type`, `silhouette_detail` and `retention_30s` (the owner fills in the last one). They go in through the `LOG_GENERATIONS` pattern in `application/packaging.py`, so older logs still read. `fair-play.md` gains the silhouette lines. A generated `cases/<case_slug>/cold-open.md` holds the beats, the detail, the suspects it fits, the planted detail and the two-meaning line. |
| Narration | The cold open lines never give the figure's gender, age or role. A word check enforces it. A violence word check covers the cold open text. The human checklist in `qa-report.md` covers violence on screen. |
| Sound | A synthesized `thud` in `sound_maker.FOLEY`, through the existing path for made sounds. No outside file. |
| Templating risk | ADR 0012 policy [54] warns that a fixed opening in every video adds templating risk. ADR 0022 records the risk. The retention review after 5 videos decides whether the cold open stays. |

## Build plan (2026-12-10, approved and built)

Decision record: [ADR 0022](../decisions/0022-silhouette-cold-open.md). The build changes the refined design above in two places, both from facts found while preparing:

- **The body stays in darkness** instead of a generic body. A body that is not the culprit's would be a false frame.
- **A `prop` detail needs props drawn on the suspect cards.** Ghost Dog is a format 5 book, so its suspect cards are the pack's rigs, and they hold no props today.

### Order of work

1. **Domain (pure).**
   - `domain/cold_open.py`: the beat timeline from config, the silhouette fit, and the word checks (figure words, violence words).
   - `domain/fair_play.py`: the clues that narrow the fitting suspects to the culprit.
2. **Spec.** The optional `cold_open` block in `domain/case_episode.py` and `application/case_spec.py`.
3. **Config.**
   - `[cold_open]` in `config/video.toml`: beat ends, maximum length, first motion, minimum time the detail shows, flash length and place, replay length, ring and stamp motion.
   - `first_puzzle_deadline_s` and the violence words in `config/release.toml`.
   - The figure words (gender and age) in `config/video.toml`.
   - The comment prompt for a cold open in `config/upload.toml`.
4. **Art.**
   - `case_files.py` draws a black head outline for every suspect (cached, like the body pictures). `CaseLook` gains `head_shapes`.
   - Prop fallback: the suspect cards draw the case's `suspect_props` beside each figure when the spec's detail is `prop`.
5. **Planner.** When the spec has a `cold_open` block (in `application/case_planner.py`):
   - The cold open segment replaces the question screen. The story opening screen is dropped.
   - `lines.cold_open` moves to the detective entrance.
   - The flash goes after the board at the middle puzzle, the clue card onto the final board, and the replay after the countdown.
6. **Rendering.**
   - `infrastructure/cold_open_composer.py` (Pillow) draws the cold open, the flash and the replay, and is dispatched in `segment_renderer.py`.
   - The final board pastes the still.
   - A synthesized `thud` goes in `sound_maker.FOLEY`, `domain/narration.py` and `config/audio.toml`.
7. **Outputs.** `generate` writes `cases/<case_slug>/cold-open.md` and the cold open section of `fair-play.md`.
8. **Release.**
   - Add the log columns through the generations pattern.
   - Add QA FAILs for: length, first motion, detail fit, figure is a suspect, violence words, a missing clue card or replay.
   - Replace the opening deadline check for a cold open spec.
   - Use the cold open comment prompt.
9. **Proof on mystery 2.** Make a scratch spec in `work/`, not in `input/episodes/`. Render the cold open, the flash, the board and the replay as stills and clips, and look at them.
10. **Mystery 3.** Only if its pack is imported and `video_mysteries` holds 3. Write `case-005.json`, render the cold open alone, and stop for the owner.

### Acceptance criteria

| # | Criterion | Check |
|---|---|---|
| 1 | The fit function lists exactly the suspects whose head kit (or prop) matches the culprit's, and the plan fails when the list is only the culprit, everyone, or more than 3 | Unit tests on all bounds |
| 2 | The beat timeline puts first motion at or before 2 s, shows the detail for at least 2 s, and ends at or before 20 s. Lines that do not fit their beat fail with a message that names the line | Unit tests on the timing math |
| 3 | The parser accepts a valid `cold_open` block and rejects: an unknown key, a suspect name, role, gender or age word, a violence word, a `planted_detail` no clue names or that is the solution's item, `retold.opening` beside the block, and an unknown `victim_prop` | Parser tests |
| 4 | Specs `case-002`, `case-003` and `case-004` parse and plan exactly as before | Existing tests pass; a plan of `case-004` has the same segments and length as before |
| 5 | With a cold open block, the plan starts with the cold open, then the detective entrance with the promise, then proof and plan. No question screen and no story screen | Planner test |
| 6 | The flash (about 3 s) follows the board of the middle puzzle. The final board carries the clue card. The replay sits between the countdown and the solution | Planner test; stills |
| 7 | Every frame of the cold open moves (longest identical run 3 frames or fewer), and all text stays in the safe zone | `clip` on the mystery 2 scratch spec; the safe-zone check |
| 8 | The cold open shows no person falling, no body, no blood and no weapon in use | Stills at 0:01, 0:08, 0:12, 0:15 and 0:17, opened and looked at. **Owner judges too** |
| 9 | `cold-open.md` lists the beats with times, the detail, the suspects it fits, the planted detail with its clue and puzzle, and the two-meaning line. `fair-play.md` names the clue(s) that narrow the fitting suspects to the culprit | Test on the writer; the file from the scratch run |
| 10 | `release` FAILs on each listed cold open fault, and an old `release-log.csv` still reads | QA and log tests |
| 11 | A cold open spec gets the comment prompt "Who was the figure, and what gave them away?". A `made_for_kids` spec still gets none | Test |
| 12 | `make-sounds` writes a thud with its licence entry, and the mix plays it at the moment | Run `make-sounds` in a temp folder; plan test for the sound event |
| 13 | The gate passes | `.\check.ps1` |
| 14 | The cold open of `case-005` is rendered alone and approved | **Owner judges.** Blocked until the mystery 3 pack is imported |
| 15 | The two-meaning line works and the detective line is fresh | **Owner judges** |

## Source brief

ADD-ON: SILHOUETTE COLD OPEN (live crime scene, culprit hidden)

Keep every rule from the prompts you already have. This replaces the narrated backstory at the start of each video (in case-003 that was script lines L002-L003, 0:08-0:43) and the "Opening (first 10 s)" beat in per-case-variety-update.md Step 3. The promise/proof/plan opening stays, right after the cold open. Where this conflicts with the variety rules, the variety rules win.

1. WHAT THE COLD OPEN IS
- A 15-20 s scene of the crime as it happens, built from the case's own data: the setting backdrop, the victim, and the culprit drawn only as a flat black silhouette.
- Beats and timing:
  - 0:00-0:02 mid-scene: case backdrop, victim already doing something ordinary. No logo, no title, no music sting.
  - 0:02-0:06 the victim: one short line (caption card or Kokoro line) or an action that makes them a person.
  - 0:06-0:11 the figure enters. The silhouette detail (rule 2) is clearly visible for at least 2 s.
  - 0:11-0:13 the moment: lights out, a thud, something falls. Never show violence, blood, a weapon in use or a body.
  - 0:13-0:18 freeze frame, magnifier ring on the silhouette, "?" stamp. Detective line, worded fresh each time, e.g. "You just watched it happen. You didn't see who."
  - 0:18-0:20 case title card and detective entrance, then promise/proof/plan.
- Trim promise/proof/plan to about 25 s so puzzle one starts by 0:50. Promise points at the figure ("somewhere in these ten puzzles is the name of that figure"). Proof may use the opening ("everything you need was in those first seconds and in the clues ahead").
- One planted detail in frame (a clock, an object, a sound) that a later clue uses.
- One narration line with two meanings: true now, means more after the reveal.

2. FAIR-PLAY RULES FOR THE SILHOUETTE
- The figure is always one of the named suspects.
- Pick ONE silhouette detail from the case data: height (against a door, lamp or shelf), build, a carried prop's outline, a hat or hairline, which hand they use, or their walk. It must fit 2 or 3 suspects, never only the culprit and never everyone. Write which suspects it fits in fair-play.md.
- At least one later clue narrows those 2-3 down to the culprit. The case must stay solvable without the cold open.
- If the detail is a prop, at least one innocent suspect's portrait carries the same prop type.
- Narration never gives away the figure's gender, age or role. Say "the figure" or "someone".
- Add the cold-open still to the case board as a clue card.
- At the 50% mark, flash the cold-open still for about 3 s with "Remember this?"
- Finale: after the vote prompt, replay the cold open with the silhouette filled in as the culprit's portrait, and point to the detail that fit only them.
- Comment prompt: "Who was the figure, and what gave them away?"

3. FAKE-OUTS (about 1 video in 3)
- Types: wrong silhouette (a witness, not the culprit), misleading shadow (stretched by a low lamp), costume shape (coat on a rack, mannequin), wrong clock (stopped or moved), staged scene (set up after the fact), two figures (the one who stayed did it).
- The frames are always true. A fake-out is framing, never false footage; a rewatch must show the truth was there. Narration states only what was seen, never a conclusion.
- Each fake-out needs one later clue that explains it, with its timestamp in fair-play.md.
- No fake-out type repeats within 5 videos. No fake-out in a book's first filmed case or a channel-first video.

4. LOGGING AND QA
- Add to release/release-log.csv: cold_open_type (silhouette or the fake-out type), silhouette_detail, retention_30s (I'll paste it from YouTube Studio).
- QA FAIL if: the cold open runs over 20 s; the first moving frame comes after 0:02; the silhouette detail fits only the culprit or everyone; the figure isn't a named suspect; any violence is shown; a fake-out has no explaining clue; the case board or finale replay is missing the cold-open still.
- WARN if the fake-out rate over the last 6 videos is above 1 in 2, or if the cold-open type matches the previous video's fake-out type.
- Day-7 review: compare retention_30s with case-003 (no cold open). After 5 videos with a cold open, write in next-brief.md whether to keep it.

5. ORIGINALITY
- Showing the crime first is a general mystery device. Never use names, plots, art, music, sound effects or courtroom moments from any existing game or show, and never name another franchise or its terms in titles, tags or descriptions.
- Silhouettes come from our own suspect portraits, in the channel's flat style.

6. OPTIONAL THUMBNAIL TEST
- The silhouette with a magnifier ring can be one of the 3 thumbnail specs. Don't make it the default; test it against the puzzle-plus-detective style.

OUTPUT
- cases/CASE_SLUG/cold-open.md: beats with timestamps, the silhouette detail and which suspects it fits, the planted detail, the two-meaning line, fake-out type (if any) and its explaining clue.
- For the next case only, render the cold open alone first and stop so I can approve it. After that, run normally.
