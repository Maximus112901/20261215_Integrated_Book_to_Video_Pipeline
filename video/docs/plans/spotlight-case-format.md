# Plan: spotlight case format ("Can You Solve the Case?")

> **Status:** approved by the owner on 2026-12-06. Slices 1 to 7 are built (runs 8 and 9, 2026-12-06). Built values differ from the sample in places: 4 spotlights per puzzle (5 plans to 26.2 min), odd one out after puzzles 2, 6 and 10, leftover guess in puzzles 4 and 8, coordinate rounds after puzzles 6 and 10. The owner has not yet reviewed a render. It is the first priority in the [roadmap](../../../docs/ROADMAP.md). The sample below uses mystery 1 of the ghost dog book.

Size: **Slice series**. No domain rule changes, no new dependency, no pack change, no new mode. It extends Case File (ADR 0009). Slice 1 is built. The rest waits for each slice plan.

## Context
The first plan invented a case, a host and 4 suspects, and replaced Case File. That broke the "no invented book facts" rule and ignored what exists. This version uses mystery 1 of the Ghost Dog book (`video_pack.json`) and one character, **Detective Auburn Curls**. It adds the new round ideas on top of the built pipeline.

## Part A. Where the pasted plan deviated from what was built
| # | Pasted plan | Built today | Revised plan |
|---|---|---|---|
| 1 | New mode with a finale, replaces Case File | Case File: one mystery, never `story.finale` (ADR 0009) | Stay in `case_file`. The existing Solution chapter is the finale. `story.finale` stays unused. |
| 2 | New case, story and words per video | Words, story and answers come only from the pack. The pack has 6 cases | One video per pack case (6 videos for this book). New text only in the spec: title, hook, host lines. |
| 3 | Invented host and 4 suspects | Pack names Auburn Curls and 5 suspects per case | Auburn Curls is the only character. 5 suspects come from the pack. No second rig exists, so suspects are text and icon cards, not faces. |
| 4 | 8x8 rounds, 10x10 finale grid | Video grids are 12, 13, 15 and 17 (`video_sizes`) | Use the pack's real grids. Show one target word at a time in a 12 to 17 grid. No hidden-name grid (the pack has none). |
| 5 | 60 single-word rounds, 2+10+4 s | 10 puzzle rounds. Free solve 60 or 90 s, then reveal all words | New step inside each puzzle: "spotlight" rounds, 16 s each, then a quick sweep of the remaining words. |
| 6 | 5 chapters of rounds | Chapters: Opening, Puzzles 1–10, Case board, Hint 1, Hint 2, Solution | 5 chapter groups of 2 puzzles. Chapters in the description list each group. |
| 7 | Leftover letters spell any phrase | Unused cells spell the pack's clue sentence | Keep that. Add a 10 s guess window before the build. |
| 8 | Odd one out with invented words | Nothing | 3 words from this puzzle's list, plus 1 decoy from another puzzle's list in the same book. All pack words. |
| 9 | Clue reveal per chapter | One clue per puzzle, then the case board | Keep. A chapter shows its 2 clues. The board updates. |
| 10 | Mixed difficulty, no ramp | `grid_by_puzzle = [12,12,12,13,13,15,15,15,17,17]`, and a test requires a rising list | Change the config to a mixed list. This also changes that test's rule on purpose (see Risks). |
| 11 | Finale with hidden culprit name, 15 s timer | Hints 1 and 2 have countdown timers. Solution says culprit, place, item | Add a 15 s "Who did it?" countdown before the Solution. Reuse the hint timer. |
| 12 | Comment prompts, coordinates, pinned answers | `made_for_kids` bans a comment prompt. Nothing on coordinates | Audience stays `general`. Coordinate answer comes from the pack placement. The owner pins the answer. The tool never pins. |
| 13 | Shoutouts to viewer comments | No network calls | Owner types shoutouts into spec lines. |
| 14 | Per-line speed and pause markers | None. One global `speed`. Lines are plain strings (max 200 chars) | Allow a line as a string or `{text, speed, pause_after_ms}`. Old specs stay valid. |
| 15 | Outro: "100 more cases" | Outro 12 s. Book mention and end screen only with a cleared cover | Say the real count from the pack (6 cases, 60 puzzles). Keep the existing end screen with two empty video slots. |
| 16 | Output: script, round list, timestamps | `chapters.txt` exists. No script or round list file | Add two files beside `chapters.txt`. |
| 17 | 20–25 min | Length band 540–1800 s, last draft 25.4 min | Keep the band. Plan stays under 25 min. |
| 18 | Intro 40 s | Opening about 30 s | Allow 40 s: Auburn scene, pack opening text, suspect cards, rules once. |
| 19 | Original graphics only | Licence gate refuses unlicensed art | Unchanged. |

Alignment summary: items 1–4, 7, 9, 13, 15, 17 and 19 now match the built design. Items 5, 8, 10–12, 14, 16 and 18 are the real new work.

## Part B. The sample video
Book: Ghost Dog Murder Mystery Word Search. Mystery 1, "The Quillfeather Theatre". All names, words and clues below are from the pack.
- Victim: the prop master. Setting: a late rehearsal at the Quillfeather Theatre.
- Host: Detective Auburn Curls. A small pale dog watches. It is in the story text only and is not drawn.
- Suspects (5): Stage Manager, Leading Lady, Understudy, Playwright, Lighting Rigger.
- Places: Prompt Corner, Paint Loft, Green Room, Foyer, Sewing Nook.
- Items: Prop Dagger, Gilded Candlestick, Pulley Rope, Sandbag, Gong Mallet.
- Hidden from titles and the first chapters: the solution (Stage Manager, Green Room, Gong Mallet).
- Title idea: "Ghost Dog Murder Mystery Word Search: Can You Solve Case One?"

### Chapters, puzzles and clues
| Chapter | Puzzles (pack titles) | Missing word | Clue lit from unused cells | Break game |
|---|---|---|---|---|
| 1 | 1 Stage Door at Midnight, 2 Velvet Curtain Call | PLAYWRIGHT, PROMPT CORNER | The Stage Manager carried the Gong Mallet. The Playwright is innocent. | Odd one out |
| 2 | 3 Ghost Light on Stage, 4 The Dusty Dressing Room | PAINT LOFT, FOYER | The Understudy did not carry the Gilded Candlestick. The Understudy is innocent. | Leftover letters guess (puzzle 4) |
| 3 | 5 Whispers in the Orchestra Pit, 6 Costume Rack Shadows | UNDERSTUDY, SEWING NOOK | Nothing happened in the Sewing Nook. The Lighting Rigger was in the Sewing Nook. | Odd one out. One coordinate round |
| 4 | 7 The Empty Balcony Seats, 8 Props Left Behind | GONG MALLET, PULLEY ROPE | The Stage Manager was not in the Foyer. The Understudy was not in the Green Room. | Leftover letters guess (puzzle 8) |
| 5 | 9 Creaking Fly Loft, 10 Opening Night Omens | LEADING LADY, PROP DAGGER | The Stage Manager was in the Green Room. The Leading Lady is innocent. | Odd one out. One coordinate round |

Chapter titles use the puzzle titles. No title names the culprit, place or item.
Word lists are the pack's 16 words per puzzle (15 placed, plus the missing word that the unused cells hide).

### Round design
Each puzzle: establish 4 s, then **5 spotlight rounds** (2 s prompt "Find ALLEYWAY", 10 s countdown, 4 s reveal and a short Auburn comment), a quick sweep that lights the other placed words, the missing word, the clue build, the case note. Spotlight words are chosen from the puzzle's placements: mix of lengths and directions. Each chapter has 10 spotlight rounds.
- Coordinate round (chapters 3 and 5): "Comment the row and direction of KEYHOLE." Pause, then reveal, then "I'll pin the answer." The answer is the pack placement (row, col, dr, dc).
- Odd one out: A to D. 3 words are in this puzzle's grid, 1 decoy is from another puzzle of the book. 6 s to answer, 4 s reveal. "Comment the letter."
- Leftover letters: all words lit, the unused cells light up in reading order, 10 s guess, then the clue appears.
- Highlights cover exactly the placement cells (existing rule).

Real round example (puzzle 1, grid `p1-v12-easy`, 12x12, from the pack):
```json
{"chapter":1,"puzzle":1,"round":1,"type":"spotlight","grid_id":"p1-v12-easy",
 "target":"ALLEYWAY","placement":{"row":9,"col":2,"dr":0,"dc":1},
 "timing_s":{"prompt":2,"countdown":10,"reveal":4},"line_ref":"p1s1"}
```
Row 9 of that grid is `GOALLEYWAYLN`. Columns 2 to 9 spell ALLEYWAY.

### Timeline (arithmetic only, not rendered)
| Part | Length | Starts |
|---|---|---|
| Opening (Auburn scene, pack opening, 5 suspect cards, rules) | 40 s | 0:00 |
| Chapter 1 | 255 s | 0:40 |
| Chapter 2 | 255 s | 4:55 |
| Chapter 3 (with coordinate round, +12 s) | 267 s | 9:10 |
| Chapter 4 | 255 s | 13:37 |
| Chapter 5 (with coordinate round, +12 s) | 267 s | 17:52 |
| Case board | 20 s | 22:19 |
| Hint 1, Hint 2 | 25 s each | 22:39, 23:04 |
| Who did it? countdown | 15 s | 23:29 |
| Solution (Auburn says culprit, place, item) | 35 s | 23:44 |
| Outro and end screen | 12 s + 20 s | 24:19 |
Total about 24:51, close to the 25 min limit. If `plan` reports more, drop to 4 spotlight rounds per puzzle (config value). Chapter lengths each pass the 10 s rule.

### Sample Auburn lines (one character, in character, new text per episode)
Format: string, or object with `speed` and `pause_after_ms`.
```
opening:  {"text": "Good evening. Someone's dead at the Quillfeather, and five people are very sure it wasn't them.", "speed": 0.95, "pause_after_ms": 500}
p1s1:     "Find... alleyway. Where did the killer slip out? Somebody always uses the back door."
p1s1_rev: {"text": "Alleyway. Cold, dark and perfect for a quiet exit.", "pause_after_ms": 250}
clue_p1:  "The Stage Manager carried the Gong Mallet. Hold on to that. I've a feeling it's heavy."
coord:    {"text": "Comment the row of KEYHOLE and which way it runs. I'll pin the answer.", "speed": 0.95, "pause_after_ms": 600}
who:      "Fifteen seconds. Comment who did it before I say."
```
Narration lines must be written by you or reviewed and approved before render (existing rule). `TODO:` lines are rejected.

### Outputs per episode
1. `chapters.txt` (exists).
2. Script file: every line with id, text, speed and pause.
3. Round list: grid id, target, placement, timings.

## Part C. Slices to build (each runs `.\check.ps1`)
1. Config: mixed `grid_by_puzzle`. Relax the "rising list" check on purpose, with a replacement test that the list is valid sizes.
2. Spotlight rounds in the planner, renderer and spec (optional `spotlights` per round, with new line keys).
3. Break games: odd one out, leftover guess window.
4. Coordinate round.
5. "Who did it?" countdown, suspect cards in the Opening, real counts in the outro.
6. Per-line `speed` and `pause_after_ms`.
7. Script file and round list output.
Critical files: `application/case_spec.py`, `application/case_planner.py`, `application/chapters.py`, `domain/case_episode.py`, `config/profiles/case_file.toml`, the Kokoro adapter `infrastructure/kokoro_synth.py`, `tests/test_case_episode.py`. Reuse `find_mystery`, `check_repeated_lines`, `check_chapters` and the hint timer.

## Risks and open points
- Slice 1 edits a test that today enforces a ramp. You decide this is a deliberate rule change, not a weakened test.
- A 12x12 grid is the smallest, so letters are smaller than the 8x8 you asked for. I will check a still on a phone-size crop.
- YouTube repetition risk (RISKS.md lines 7 and 23): all 6 cases share this structure. Narration must differ per case, and no upload before narration is approved.
- The 4 spotlight vs 5 spotlight choice depends on the final `plan` length.
- Odd-one-out decoys need another puzzle in the same book with a word not in this grid. The planner checks this.

## Verification
Unit tests for the parser, timing and timestamp math, odd-one-out decoy rule, exact reveals, line markers. Then `.\check.ps1`. Then `still` and `clip` for a spotlight round, a break game and the countdown. No full render in default tests.
