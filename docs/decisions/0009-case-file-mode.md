# ADR 0009: Build a case file mode, one mystery per video, in place of the other quiz round types

- **Status:** Accepted (2026-12-03). The free-solve round (item 2) is superseded by [ADR 0012](0012-spotlight-cases-main-format.md) (2026-12-06). The rest stands. The owner chose "one mystery per video with the full solution", accepted the stated consequences and asked for 90 s timers on the harder puzzles. Built so far (2026-12-05): on this side, the format 2 loader (items 4 to 6), the puzzle round with its clue reveal, the case spec (item 7) and the case board (item 8).
- **Size:** Decision (see `CLAUDE.md`). It adds a mode and an episode spec format, changes the pack format and adds domain rules.

## Context

The owner's book `historical_murder_mystery_word_search` has 60 puzzles in 6 mysteries of 10 puzzles each, and a finale. In each puzzle, the viewer finds the listed words. One listed word is not in the grid. The unused cells spell a clue sentence. The clues lead to a culprit, a place and an item. The factory code and `book.json` show this (read 2026-12-03).

[ADR 0005](0005-quiz-challenge-mode.md) planned five more quiz round types (scramble, mirror, odd word out and others). The book has none of them. On 2026-12-03 the owner questioned them.

The video pack (ADR 0002) does not name the missing word, the clue sentence or the mystery of a puzzle. The loader keeps `story` unchecked.

## Decision

1. We add the mode `case_file`. We build it next.
2. One video covers exactly one mystery: its opening, all its puzzles, its hints and its full solution. The video never shows the finale phrase, the finale confession or another mystery.
3. We do not build the five other quiz round types. The built `standard_word_search` quiz mode stays and gets no new work.
4. `video_pack.json` moves to `format_version` 2. Each `casefile` puzzle gains `mystery`, `missing_word` and `clue`. The KDP project writes them.
5. The tool checks the new fields against each grid. The first N unused cells, in reading order, spell the N letters of `clue`. `missing_word` is in `words`, has no placement and reads nowhere in the grid.
6. The loader parses `story` strictly. It rejects a mystery whose data does not match its puzzles.
7. A new episode spec (`mode: case_file`) names the mystery and one grid per puzzle. All story text comes from the pack, unchanged. The spec holds only new text: title, hook and host lines. The owner approves it as in ADR 0006.
8. The case board shows only what a clue states. `not_culprit`, `not_weapon` and `not_scene` cross out one name. Other facts appear as notes. The tool deduces nothing.

New domain rules (added to `CLAUDE.md` on 2026-12-03):

- A `case_file` video shows one mystery and never the finale.
- A clue reveal lights exactly the cells that spell the pack's clue.

This mode takes the place of Cozy Mystery Storytime ([PLAN.md](../PLAN.md) §2 and §7). Rewriting the story text stays out of scope. It needs its own Decision.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: case file mode, pack v2 | Matches the book; every shown answer is checked | Needs work in the KDP repo first |
| Build the other quiz round types (ADR 0005) | No pack change | Adds games the book does not have |
| Derive the clue and the missing word in this tool | No pack change | The end of the clue cannot be told apart from filler letters. A guess breaks "no invented book facts" |
| Type the clue and the missing word into the episode spec | No pack change | Hand-copied book facts; a second source of truth |
| Stop each video before the solution | Protects the book | The owner chose the full solution |

## What the sources do not establish

- **Timers.** In laboratory visual search, "target absent" answers take longer than "target present" answers, with a slope ratio often above 2:1 [32]. Those searches use simple shapes and small displays. The part read does not study word searches or searches that last minutes. The timer values in the plan are untested.
- **Text time.** Adults read English fiction silently at about 260 words per minute, and read aloud at about 183 [33]. Rates are lower for children, old adults and readers with English as a second language [33]. The paper does not study text in video. Our value of 180 is a cautious starting choice.
- **Monetization.** YouTube does not allow monetization of "templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value" [1]. It also lists videos that put characters in the same situation with the same outcome [1]. Six mystery videos share one structure. A silent video with story cards is exposed to this. Narration and per-episode commentary lower the risk. No source says they remove it.
- **Spoilers and sales.** No source read here shows whether a solved mystery on video raises or lowers book sales.
- **Reused content.** The same page lists content that only reads material the creator did not originally create [1]. The owner's books are the source. How YouTube judges that was not checked.

## Consequences

- Easier: one video is one story with an ending. Chapters can mark the hints and the solution.
- Harder: both repos change. The real book needs a new export before a real video exists.
- A video gives away one of six mysteries. Its clue sentences are the same as in the printed book.
- The printed-grid cap does not limit this, because the videos use `video` grids.
- Revisit if the owner finds the video too long, if the board is unreadable, or if YouTube rejects the format.

## References

[1], [31], [32], [33] in `docs/REFERENCES.md`.
