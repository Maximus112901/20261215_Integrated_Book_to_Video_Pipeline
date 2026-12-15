# ADR 0009: One mystery model for the book and the video

- **Status:** Accepted (2026-12-15). The owner approved the plan and these choices: the real-names list is `assets/books/<slug>/real-names.txt`, a second fact shows in the grid clue only, and only `cruise.v4` is built now.
- **Size:** Decision (see `AGENTS.md`). It adds a stored format (a story pack version) and merges two solvers.

## Context

A mystery today is a board of suspects, places and items. Clues use a closed grammar of seven fact kinds ([ADR 0019 of the book](../../book/docs/decisions/0019-story-layer.md)). Two solvers check it: `book/puzzlebook/story/solver.py` and `video/src/kdp_longform/domain/fair_play.py`. They share the rules but not the code, so they may disagree.

The grammar has no motive, no method and no opportunity. A witness statement is only a fact. A red herring is not a named thing. The owner's video feedback (Run E item 5) says an item is "given, not deduced". The culprit appears in too few required deductions.

If nothing changes, every new mystery keeps the same shape. The video and the book cannot share one richer mystery.

## Decision

1. **One solver in `contract/`.** The module `pack_contract/mystery_solver.py` holds the facts, the board and the solver. The book and the video both import it. The two old solvers are removed after a test shows that they agree on every stored mystery.
2. **New fact kinds in the closed grammar:**
   - `motive`: a suspect has a motive from a short list on the board.
   - `method`: the weapon item was used in one named way.
   - `opportunity`: a suspect was free in a named time window.
   - `witness`: a witness states one other fact. A `reliable` flag says whether the statement is true.
3. **Red herrings are marked.** A clue may carry `herring = true`. It must point at a suspect who is not the culprit. The solver checks that removing every herring still leaves one culprit.
4. **Required deductions are listed.** Each mystery lists the steps a reader must take, in order. The solver checks that each step follows from the clues and that no clue names the culprit directly.
5. **Exit rule.** A mystery is accepted only when its facts leave exactly one culprit, place, item, motive and method. This extends the rule of ADR 0019.
6. **New story pack versions.** The new grammar is a new pack version (for example `cruise.v2`). A pack that a book already uses is never edited. Old packs still load and still solve.
7. **Domain rule: no real names, events or identifiable case combinations.** Notes about a real source case stay in a separate notes file. They never enter story text. `check-cases` refuses a text that matches an entry of the book's real-names list. The list is a per-book text file that only the owner writes (owner, 2026-12-15). The owner makes it with an outside chatbot and the [prompt](../../.claude/skills/book-flow/real-names-prompt.md). The path is `assets/books/<slug>/real-names.txt`, one entry a line (`NAME | KIND | STATUS | SOURCE URL`, a `combination` joins its parts with `+`). `check-cases` and `save-cases` read it. A book with no list gets a note, and nothing is checked.
8. **Format 7** (the owner chose it, 2026-12-15). A story case may list `motives`, `windows` and `methods`. The solution then names one of each. A clue may carry one `also` fact. The reader refuses a mystery that leaves more than one answer, and a clue that names the culprit alone. Formats 2 to 6 read none of this: an unknown key is a warning, as before. A witness fact is in the solver but not in the pack yet.
9. **Built (2026-12-15):** the one solver, format 7 (with `herrings` and `steps`, checked again by the reader), pack `cruise.v4` (a `[rich]` section, templates for every kind, a cap of 48 clue letters), the v5 mystery prompt, the writer checks in `cases.py`, the real-names loader and the format 7 export. A herring is a clue number. Its first fact points at an innocent suspect, and without it the other clues still give the culprit alone. A step is `{"deduction": ["is"|"not", slot, name], "clues": [numbers]}` and must follow from its clues alone. The last step names the culprit. A pack with `[rich]` takes no character and no outline yet. The witness fact is in the solver, not in the pack. `eras.v4` and the later pack versions are not built.
10. **Grid fit.** A clue sits in the free cells of a 13 by 13 grid. A trial of 300 grids with 15 words found at least 48 free cells in 99.3% and at least 56 in 86%. A two-fact cruise clue has about 50 letters. The pack caps a clue at 48 letters, and the writer also builds each grid with its real seed, so a clue that does not fit is refused when the reply is checked.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: one solver in `contract/`, richer grammar | One truth for both outputs. Matches ADR 0002. | A migration for the packs and the fixtures. |
| Keep two solvers and add fact kinds to both | No move of code. | The two can disagree. Double the tests. |
| Let a model judge fairness | Handles free text. | Nothing proves one answer. Rejected in ADR 0019. |
| Add a constraint library | Less code for a larger board. | A new dependency. The board is small (5 by 5 by 5). |

## What the sources do not establish

- The mystery grammar is our own. A logic grid puzzle with exactly one solution is the property that ADR 0019 cites. No source tests that motive and method clues keep that property or that readers find them fair.
- No source says how many red herrings a reader enjoys. The owner reads the first mysteries.
- [12] is a 1928 list of writing rules. It supports "the reader has an equal chance" and nothing about our grammar. It is a historical source, not a test of fairness.
- [13] supports only that logic grid puzzles can be built as constraint problems. Its abstract does not describe how clues are removed. We do not cite it for that.

## Spike result (2026-12-15)

Script: a greedy picker over true facts, then a trim of redundant clues, on random worlds, using the new solver. 10 worlds each, board of 5.

| Board | Clues needed (median, min to max) |
|---|---|
| Base: suspect, place, item | 9 (6 to 11) |
| Rich: base plus motive, window, method | 15 (12 to 18) |

A rich board needs more than the 10 puzzles of one mystery, so one fact per puzzle does not fit. **The owner chose (2026-12-15): two facts for some puzzles.** A clue holds a first fact and an optional second fact (`also`). The case board and the mini games read the first fact only. The solver reads both. A second fact adds letters to the grid clue, so the grid must still fit the whole sentence. The book writer checks that.

## Consequences

- Both outputs read one mystery. Run E items 2 to 4 build on it.
- The grammar change needs new templates in each story pack version.
- Revisit the decision if a reader test shows the new clues are unfair.

## References

[12] Van Dine. [13] ZebraLogic abstract. ADR 0019 of the book keeps its own source [44].
