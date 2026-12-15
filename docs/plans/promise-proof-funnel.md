# Promise, proof, plan, fair play and book funnel

Status on 2026-12-08: run A is built ([ADR 0021](../decisions/0021-opening-fair-play-and-late-book-mention.md)). Run B is not built. The title rules were built before (commit `e13fb26`). The audit below describes the state before run A. Size: **Decision** (new stored file `config/links.json`, new log and swipe columns, new QA gates). The two source texts are at the end.

## Audit: title rules

- Commit `e13fb26` built rules 1 to 6, the FAIL and WARN checks and the two log columns.
- The title, variety and elite checks pass on `case-004.packaging.json`.
- One gap: the CTR report by difficulty word and elite tag. No log has a CTR column.

## Audit: `case-004` against the add-on

| # | Rule | Now | Change |
|---|---|---|---|
| 1 | Promise, proof, plan in the first 40 s | Promise only (cold open). No proof, no plan, no chapter strip | New lines and an icon strip. The proof idea goes in the detective bible |
| 2 | Fair play | The 10 pack clues give one answer. The solution screen is at least 35 s | `fair-play.md` and checks in `release`. No script change |
| 3 | Every visual helps | Code cannot check it | The owner judges the 8 s detective scenes. Variety art stays, because the variety rules win |
| 4 | Feed mock | Not built. `metadata/feed-competitors/` does not exist | The owner saves 8 thumbnails and titles |
| 5 | Swipe columns | Not built | 3 columns. The owner fills them |
| 6 | Tracked link, funnel log, Day 7 review | Not built. The draft uses the plain pack link | `config/links.json`, WARN and placeholder, 2 log columns, review command |
| 7 | Book mention after the reveal | The mention is at 10:58 (30 s), and a teaser repeats before the sign-off | Move it after the reveal, with a new line |
| 8 | One viewer | `borrowed_from` row 16 is an emoji quiz | Drop row 16 from the packaging file and the case `brief.md` |

## Points to settle in run A

1. Do not say "about 1 in 3 players guess this one right". No data supports it. Use "every clue is on screen" or "from a real book".
2. The hunch gives the answer away. At 4:49 the detective names the culprit, and the opening asks "Can you name them before I do?".
   - Recommended: hunch a suspect that a later clue clears (Ferry Pilot, puzzle 6). The outro line then changes too.
   - The detective bible wants the hunch right in 2 of 3 videos, and `case-003` was wrong. The owner decides.
3. The opening gets longer. Puzzle 1 moves from 49 s to about 60 s (estimate).
   - Recommended: show the hook but do not speak it, because it repeats the cold open and the story.
4. The `case-004` draft is older than the neck and culprit commits, so it needs a new `generate`.

## Scope

- **Run A:** rules 1, 2, 7 (with the printable decision) and 8, then the `case-004` revision.
- **Run B:** rules 4 and 5 and the CTR report. Both runs happen before `case-004` is uploaded. The CTR report is tested with fixtures until real numbers exist.
- **Deferred by the owner (2026-12-08):** all of rule 6: `config/links.json`, the two funnel columns and the Day 7 funnel review. Videos keep the plain book link. This replaces the "never the plain Amazon link" rule until the owner takes it up again.

Path mapping: where a source text says `release/VIDEO_SLUG/`, use `output/<slug>/<episode>/release/`. Where it says `release/release-log.csv`, use `output/release-log.csv`.

## Run A build plan

Decision record: [ADR 0021](../decisions/0021-opening-fair-play-and-late-book-mention.md).

| # | Acceptance criterion | Check |
|---|---|---|
| 1 | A spec reads `lines.proof` and `lines.plan`. An older spec still reads | Tests |
| 2 | The opening runs: cold open, welcome, roadmap screen with the icon strip, story | Tests, and frames of the draft |
| 3 | `release` fails when promise, proof and plan do not end within 40 s, on a wrong count, and on a guess rate | Tests |
| 4 | `fair-play.md` lists the needed clues with their times | Tests, and the `case-004` file |
| 5 | Fair play fails on an unsolvable case, under 3 clues, a board that lacks a clue, or a solution screen that is empty or under 5 s | Tests |
| 6 | The book mention follows the reveal. No mid-video mention. The teaser is said once | Tests, and `chapters.txt` of the draft |
| 7 | The detective bible holds the proof line. The packaging procedure holds rules 3 and 8 | Read the files |
| 8 | `case-004` has the new lines, the chosen hunch and no swipe row 16 | `plan` and the packaging checks |
| 9 | A new `case-004` draft renders, and the gate passes | `generate --draft`, `check.ps1` |
| 10 | The new opening, mention and wording are good | Owner |

Not in this run: link tracking, the feed mock, the swipe columns and the CTR report.

## Source texts from the owner

### title-rules-flop-update

```text
Update the titles step again. This extends title-format-update.md and title-thumbnail-prompt.md. Keep every rule there unless a rule below replaces it.

WHY (flop-rate check, Dec 2026, YouTube Data API)
- 3,095 long-form uploads (over 3 min, 3 weeks to 2 years old) from 88 puzzle and mystery channels. Each video scored against its own channel's median. Flop = under 0.5x. Baseline: 27% flops, 30% hits.
- Difficulty word (hard, tricky, impossible): 24% flops, and 1.35x the views of the same channel's other videos. The one clear win.
- "Can You Solve..." with a tag after the "?": 26% flops. "Can You Solve..." ending on the "?": 37% flops.
- Elite tags ("Only 1%", "Only a Genius", "99% Fail"): 31% flops, the highest of any format. A quarter of all uploads use them.
- Numbers in the title: no lift (0.91x within a channel).
- No upload in the sample had "word search" in the title. It tells viewers what they're playing, but it isn't what they search for.

TITLE RULES (these replace the matching rules in the earlier prompts)
1. Every title has exactly one difficulty word: Hard, Tricky, Impossible, Tough, or Extreme. Rotate them, and don't use the same one twice in a row (check packaging-log.csv).
2. Never end a title on "?". After a question, always add a " | " tag, and the tag holds the difficulty word.
   Option A formula is now: Can You Solve [THE <CASE NAME> MURDER | THIS MURDER]? | [Difficulty] + tail
   Tail rotates: "Word Search Mystery", "Murder Mystery Puzzle", "Detective Puzzle", "Mystery Play Along".
   Example: "Can You Solve the Lighthouse Murder? | Hard Word Search Mystery" (59 chars).
3. "Word search" only goes in the tail, never at the front.
4. Elite tags ("Only 1%", "Only a Genius", "Only Real Detectives") are allowed in at most 1 of the 3 title options per video, and on at most 1 of every 3 uploaded videos. Prefer "Only Real Detectives" (fits the detective identity) over "Only 1%".
5. Numbers are optional. Use one only when it means something about the case ("10 Clues, 1 Killer"), never as a decoration count.
6. Still 60 characters max, with the case's question inside the first 40.

QA (add to the packaging step's checks)
- FAIL a title option if it ends on "?" or has no difficulty word.
- WARN if the elite-tag limit in rule 4 is broken.

LOGGING
- Add columns `difficulty_word` and `elite_tag` (yes/no) to packaging-log.csv.
- After 10 filled `test_winner` rows, report CTR by difficulty word and by elite tag yes/no alongside the existing opener report.

```

### promise-proof-funnel-update

```text
ADD-ON: PROMISE/PROOF/PLAN OPENING, FAIR-PLAY CHECK, BOOK FUNNEL TRACKING

Keep every rule from the prompts you already have. Where this conflicts with the variety rules, the variety rules win.

1. OPENING = PROMISE, PROOF, PLAN (first 30-40 s, after the cold open)
- Promise: restate exactly what the title and thumbnail promised, in the detective's voice (e.g. "Can you name the killer before I do?").
- Proof: one line on why this case is worth their time and can be trusted. Pick from: "every clue you need is on screen", "these puzzles come from a real book", "about 1 in 3 players guess this one right". Keep one fixed "proof line" in the detective bible and reuse its idea in every video, worded freshly.
- Plan: a 5-8 second roadmap of the whole video ("ten rounds, two mini games, the case board, then you vote before the reveal"), with a quick on-screen strip of the chapter icons.
- QA: FAIL if the first 40 s don't contain all three, or if the opening promises something the video doesn't deliver.

2. FAIR-PLAY CHECK (the promise is "solve the case", so the viewer must be able to)
- Before render, write `release/VIDEO_SLUG/fair-play.md`: list the clues that point to the culprit and the timestamp where each appears on screen.
- FAIL if the culprit can't be worked out from on-screen clues alone, if fewer than 3 clues point to them, or if the case board doesn't show every clue collected so far.
- FAIL if the solution screen is blank or shows for less than 5 s.

3. EVERY VISUAL MUST HELP
- A scene, animation or effect is kept only if it helps the viewer follow the case, see a clue, or play the round. If it only moves, cut it. Note any cut decoration in the QA report.

4. THUMBNAIL IN THE REAL FEED
- For each of the 3 thumbnail specs, make `feed-mock.png`: our thumbnail and title placed in a 3x3 grid with 8 current competitor thumbnails and titles I drop into `metadata/feed-competitors/` (I'll save them from the search page for the title's main phrase). Phone size and desktop size.
- In `packaging.md`, say which spec stands out most in the mock and why.

5. NEGATIVE EVIDENCE IN THE SWIPE FILE
- Add columns to `metadata/outlier-swipe.csv`: `structure` (how the outlier video is built: length, number of rounds, pacing, reveal style), `format_hits`, `format_flops`.
- When you borrow a title shape, also borrow the structure notes that went with it. If a shape has more flops than hits in the file, don't use it.

6. BOOK FUNNEL (views -> book clicks -> sales)
- Each video gets its own tracked book link. I'll make an Amazon Attribution link per video in the Amazon Ads console (free for KDP authors) and paste it into `config/links.json` under the video slug. Use that link, never the plain Amazon link, in the description and pinned comment. If it's missing, WARN and leave a placeholder.
- Add `book_clicks_7d`, `book_sales_7d` to `release/release-log.csv` (I'll paste the numbers).
- In the Day 7 review, name the funnel bottleneck: not enough views, views but few clicks (weak or badly timed book mention), or clicks but no sales (Amazon page, cover, price, reviews). Write the fix into `next-brief.md`.

7. BOOK MENTION AS A GIFT, NOT A PITCH
- Move the main book mention to right after the reveal, framed as the next useful step: "Case solved. If you want to play the next case on paper, it's waiting in the book" plus the "N more cases only in the book" teaser.
- Optional free printable: one round from this video as a 1-page PDF in `release/VIDEO_SLUG/printable.pdf` with the book's cover and link at the bottom. I'll host it; just mention "the printable is in the description" once, at the same spot.

8. STAY ON ONE VIEWER
- When suggesting next case blanks or cross-niche ideas, drop any idea that would pull in viewers who'd never buy a murder mystery puzzle book (generic emoji quizzes, kids' content, shock true crime). One channel, one viewer.

```

