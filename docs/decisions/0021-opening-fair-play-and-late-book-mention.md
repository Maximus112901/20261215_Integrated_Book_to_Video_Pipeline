# ADR 0021: The opening states promise, proof and plan, `release` checks fair play, the book mention follows the reveal

- **Status:** Accepted (2026-12-08). The owner approved the plan and chose the scene order.
- **Amended by [ADR 0022](0022-silhouette-cold-open.md) (2026-12-10):** a spec with a `cold_open` block opens on the crime scene. Its promise follows the welcome, and it has no story screen. The 40 s plan deadline is replaced, for such a spec only, by "puzzle 1 starts by `first_puzzle_deadline_s`" (50 s).
- **Size:** Decision (see `CLAUDE.md`).

## Context

The owner supplied new rules ([plan](../plans/promise-proof-funnel.md), rules 1, 2, 7 and 8). The `case-004` draft states the promise only. Nothing proves that a viewer can solve a case. The book mention interrupts the puzzles at 10:58.

## Decision

1. **Opening.** The cold open is the promise. Two new optional spec lines, `lines.proof` and `lines.plan`, follow the welcome. A roadmap screen shows an icon strip that the tool builds from the spec, so the strip cannot name a part that the video lacks. The hook becomes a headline that the narrator does not say.
2. **Opening checks.** `release` fails when the three lines do not all end within 40 s. It also fails on a number in the plan line that is not a count of this video, and on a guess rate.
3. **Fair play.** `generate` writes `fair-play.md` from the pack's clue facts. A final `generate` and `release` fail when the facts do not give exactly one culprit, when fewer than 3 clues are needed, when a board lacks a collected clue, or when the solution screen is empty or under 5 s.
4. **Book mention.** It follows the reveal. The mid-video mention is removed. The teaser is said once, at the mention. The description keeps `teaser_close` when the spec has it.
5. **Sign-off.** The detective scene before the reveal moves to the sign-off. The line before the reveal ends the "Who did it?" countdown. A new `lines.verdict` plays over the culprit.
6. **One viewer and useful visuals.** Both are rules in the packaging procedure. Code does not check them.

This does not cover the tracked book link, the feed mock or the swipe columns. It changes no domain rule.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: new spec lines and checks on the plan | Old specs still parse. The owner approves the words. | Old specs fail the new opening check in `release`. |
| The tool writes the proof and plan lines | No writing per video. | Repeated text, and the owner could not approve wording per video [62]. |
| A hand-written fair-play list | No solver. | It can disagree with the pack. |

## What the sources do not establish

- [72] says what the 30 s intro figure measures. It gives no 40 s limit and no promise, proof and plan structure. The owner chose both.
- [73] defines fair play for prose whodunits as the reader's ability to solve the mystery. It does not cover logic puzzles or video. It gives no minimum number of clues.
- No source was read for the book mention position or the removal of decoration. A paper on decorative detail was behind a login and is not cited.

## Consequences

- Each script needs two more lines.
- Puzzle 1 starts later.
- The solver must grow if the factory adds a clue fact kind.
- Revisit the opening when 5 videos have retention numbers.

## References

[62], [72], [73] in `docs/REFERENCES.md`.
