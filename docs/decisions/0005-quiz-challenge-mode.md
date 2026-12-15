# ADR 0005: Add a quiz challenge mode and build it first

- **Status:** Accepted (2026-11-29). Superseded in part by [ADR 0009](0009-case-file-mode.md) (2026-12-03): the five other round types, mini-rounds and the `marathon` profile are not built. The `standard_word_search` quiz mode is built and gets no new work.
- **Size:** Decision (see `CLAUDE.md`). It changes [PLAN.md](../PLAN.md) and three domain rules.

## Context

[PLAN.md](../PLAN.md) designs two relaxed formats: Ambient Puzzle Sessions and Cozy Mystery Storytime. The owner wants a third format with acts of rising difficulty, countdown timers, a points display, mini-rounds and comment prompts. The owner named quiz and puzzle YouTube channels as models for it. No pipeline code exists, so this changes the design before the first build.

Constraints:

- A printed book has one grid size. The three current books use 13 or 15 cells and the `medium` level, with no backward words. Size and direction cannot rise within the printed grids.
- A long episode with many prompts can reveal a large share of a book.
- YouTube's monetization policy excludes mass-produced and templated content [1].

## Decision

We add the mode `quiz_challenge` and build it before the two planned modes. The owner made these four choices on 2026-11-29:

1. The quiz mode is a third mode. Ambient and Storytime stay planned, after it.
2. The KDP project exports extra grids (other sizes and levels) with its own generator (ADR 0002).
3. A model drafts clues and other text, and the owner approves them. Every answer is a book word.
4. All videos of one book together show at most 20 of its printed grids. The number is a config value. Extra video grids do not count.

The mode covers:

- **Two profiles** in `config/profiles/`:
  - `scanning_standard`: 9 to 12 min, 7 grid rounds and 3 mini-rounds, a mini-round after at most 3 grid rounds.
  - `marathon`: 18 to 22 min, about 60 short prompts, at most 4 rounds of one type in a row, at most 3 prompts per grid.
- **Four acts:** `normal`, `a_bit_tricky`, `hard`, `bonus_boss`. Each act has a bumper and is one chapter. Video grids rise from 12 cells (easy) through 13 (medium) and 15 (hard) to 17 (hard). Standard grid rounds ask for 4, 5, 6 and 8 targets.
- **Six round types:** `standard_word_search`, `clue_word_find`, `anagram_scramble`, `odd_word_out`, `mirror_word_find`, `speed_blitz` (ADR 0006).
- **Timers:** `solve_s = clamp(base + targets * per_target_s[level] * cells / 169, min, max)`. The starting `per_target_s` values are 6, 7, 8 and 8. `base`, `min` and `max` belong to the profile. Narration can only lengthen a segment.
- **Points display:** `Score: add your finds · X / N`, where X is the points offered so far. The tool does not know the viewer's score and never states one.
- **Prompts at act breaks:** ask for the viewer's score, or ask for a vote on the next theme.
- **Variation:** style packs (`config/styles/`), phrase banks (`config/phrases/`), a rejected repeated line inside an episode, and a warning when an episode repeats an earlier one.
- **Shorts later:** a round returns segments that do not depend on a layout. A portrait layout can then render one round at 1080x1920 for 30 to 60 s.

Domain rule changes (in `CLAUDE.md`):

- Clues, hooks, titles and narration may be new text, only in a validated and approved episode spec.
- A book cap on printed grids.
- Every episode spec states its audience. A `made_for_kids` episode has no comment prompt.

The mode does not cover spot-the-difference, memory or maze games, mascots, or brand and pop-culture themes.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: third mode, built first | Keeps the approved formats; the shared core serves all three | Delays the cozy formats; more design to maintain |
| Replace both planned modes | Least work | Loses the formats that fit the books' story content |
| Third mode, built last | No change to the milestone order | The format the owner wants now arrives last |
| Generate extra grids in this project | No KDP change | Two generators that can drift; grids are not the book project's own output |
| Printed grids only | Smallest contract | Size and backward words cannot rise between acts |

## What the sources do not establish

- **The model channels were not opened.** Their view counts, round counts and episode lengths are the owner's input, not checked facts.
- No source read here shows that mini-rounds, a points display or comment prompts raise watch time.
- Reaction time rises about linearly with the number of items in laboratory searches that are limited by capacity [17]. The same review says little is known about searches that last minutes [17]. The timer formula and its numbers are untested starting values.
- YouTube allows mid-roll ads on monetized videos of 8 minutes or longer [18]. Both length bands exceed 8 minutes. The source says nothing about which length performs better.
- YouTube allows a creator to ask viewers to comment. It forbids content that exists only to draw engagement [21].
- YouTube turns off comments on content that is made for kids [19]. The page that explains how to decide this was not read.
- Square or vertical videos up to 3 minutes count as Shorts [20]. Shorts safe zones were not checked.
- Variation does not by itself satisfy the templated-content policy [1]. Original, reviewed narration stays the main defence.

## Consequences

- Easier: the round types share one grid core, and one round can later become a Short.
- Harder: the KDP export grows. Clue quality and the `odd_word_out` answer need the owner's review.
- Maintain: the profiles, style packs and phrase banks.
- Revisit if the owner's viewing shows unfair timers, or if the first episodes look alike.

## References

[1], [17], [18], [19], [20], [21] in `docs/REFERENCES.md`.
