# ADR 0027: A second case video structure, "acts", with its own script rules

- **Status:** Built (2026-12-16) behind the spec key `structure`. The owner approved the plan. The owner has not accepted the structure as the default.
- **Size:** Slice. The new spec keys are optional, so no stored file needs a migration.

## Context

The average view duration was 1:21 on videos of about 24 minutes (owner's figure). A case video repeated one block 10 times, and the case stayed off screen for about 20 minutes. The owner gave a new structure and line rules, designed with claude.ai.

## Decision

A spec with `"structure": "acts"` plays this order: hook, empty case, suspects and places, puzzles with an evidence beat each, act breaks, the viewer's turn, hints, vote, reveal, solution, close. A spec without the key plays as before (ADR 0012, ADR 0021).

| Part | Where |
|---|---|
| Spec keys: `structure`, `shape`, `acts`, per round `evidence` and `timer_s` | `application/acts_block.py` |
| Opening and ending. The puzzle rounds stay in `case_planner` | `application/acts_planner.py` |
| Reveal order from the clue facts. A format 7 pack's own `steps` win | `domain/deduction.py` |
| Script rules, shape card | `application/script_lint.py`, `application/shape_card.py`, `config/script_lint.toml` |
| `script <spec>`, `plan --structure acts` | `main.py` |

- `script` writes `shape-card.md`, `script.txt` and `lint.md` to `output/<slug>/<episode>/script/`. It renders nothing and calls no voice.
- A FAIL blocks `approve` and a final `generate` of an acts spec.
- An acts spec uses only the printed grid.
- Every screen is an existing screen. All item cards are open from the first board.
- `release` skips the ADR 0021 opening check for an acts spec. The lint covers the hook.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: a second structure behind a key | Old specs and approvals stay valid | Two orders to keep |
| Replace the old structure | One planner | Voids every approved spec before the new one is tried |
| Reveal lines only, no derived order | Less code | The board could show a step that its clues do not give |
| Wait for a format 7 pack | The pack states the order | The case 2 book is published, its mystery has no motive or window, and the case is marked `made` |

## What the sources do not establish

No paper or standard supports this order, the timings or the word counts. They are the owner's design and are untested on viewers.

## Consequences

- The lint checks names, counts, order and timing. It cannot find an invented detail in free text. The owner still reads the script.
- "Stake" is a word list, so it is a WARN.
- A voice line's real length differs from the estimate that `script` uses.
- Two video screens of the design do not exist: the book page, and portraits with the suspect text. A later screen plan covers them.

## Amendment 1 (2026-12-17): pacing, hunch and openers

claude.ai reviewed the built structure before any render. Its advice is judgment and arithmetic. No study, platform guidance or viewer data supports it.

| Change | Value or rule |
|---|---|
| Shorter steps after a timer (`[episode]` of `case_file.toml`) | reveal 3 s, 0.25 s per word, missing word 2 s, clue 3 s |
| Other words of a puzzle | light one by one in video puzzles 1, 5 and 10, all at once in the rest, with one tick |
| Planned time from the last timer to the start of the evidence line | 8.6 to 14.6 s (about 30.5 s before) |
| New lint check "Hunch survives" | FAIL if an innocent hunch suspect is cleared by the act break. WARN if another stays open longer, or if the hunch dies by puzzle 6 |
| Openers | 2 lines in a row with the same first word now FAIL (3 before) |

**Not adopted:** the advice to speak the evidence line over the light-up. The clue sentence shows only after the light-up and the missing word, so the narrator would say a clue before the screen shows it. The steps are shorter instead, and the order stays.

**Not heard or seen:** the faster light-up. It needs a test render.

## Amendment 2 (2026-12-17): shorter pauses

A second review of the script asked for these. It is judgment, and nothing was rendered.

| Change | Value | Planned effect |
|---|---|---|
| The case note screen ends with its evidence line | with narration only | about 8 s of silence after each evidence line becomes 4.3 s |
| `acts_update_s`, the board after each puzzle | 2.5 s (was 5 s) | a new cross-out shows finished for about 0.5 s |
| `acts_solution_min_s` | 15 s (was 35 s) | the solution screen ends with its narration |
| `acts_vote_s` | 15 s (was 10 s) | 10 s from the vote question to the next line |

The case 2 script also retells the whole book solution on the solution screen, so the viewer hears the deduction twice.

## Amendment 3 (2026-12-17): review fixes before the merge

- A board that goes back to clues (an act break, a reveal step) is a recap. The fair play check counts only the boards after a puzzle.
- A reveal step keeps every clue on the board and highlights the ones that it uses.
- `release` checks an acts video against the acts length band, not the band of `release.toml`.
