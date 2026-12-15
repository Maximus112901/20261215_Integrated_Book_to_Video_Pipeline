# ADR 0012: Make spotlight cases the main format and drop the free-solve case round

- **Status:** Accepted (2026-12-06). The owner approved the plan in [plans/spotlight-case-format.md](../plans/spotlight-case-format.md) and said to drop the old format. The owner chose to replace the old round in place and keep old specs valid. Slice 1 is built. Slices 2 to 7 are not.
- **Size:** Decision (see `CLAUDE.md`). It supersedes part of ADR 0009 and changes a domain rule.

## Context

[ADR 0009](0009-case-file-mode.md) built a `case_file` video as ten free-solve puzzles: show a grid, wait 60 or 90 s, reveal all words, build the clue. The owner finds this a plain copy of the book. The owner wants a video with short single-word rounds, break games, comment prompts and a chatty detective. The detective is Auburn Curls, the one character the pack provides.

The sample plan checked the idea against the pack. It needs no invented book fact. Words, grids, clues and answers all come from `video_pack.json`.

## Decision

1. The **spotlight case** is the main format of the project. It is a `case_file` video with spotlight rounds, break games, a coordinate round and a "Who did it?" countdown. The mode name `case_file` stays, so existing specs and code paths keep working.
2. The free-solve round is dropped as a goal. New specs use spotlight rounds. We delete the old round code in a later cleanup, after the new format has rendered one draft. Old `case-001.json` specs stay valid until then.
3. Quiz Challenge (ADR 0005) stays built and gets no new work, as ADR 0009 already says.
4. Each video shows one mystery. The domain rule "never the finale" stays: `story.finale` is never used. The Solution chapter (culprit, place, item) is the end of the video, so no rule changes there.
5. Auburn Curls is the only character. Suspects are text and icon cards.
6. Mixed grid sizes inside a chapter replace the rising list (Slice 1, built).
7. The tool never reads comments and never pins one. The owner types shoutouts into the spec and pins answers after upload. A comment prompt needs audience `general`.
8. Per-line `speed` and `pause_after_ms` are optional in the spec. A plain string stays valid.

CLAUDE.md changes with this ADR: the Project paragraph names spotlight cases as the main format, and the rule "One mystery per case file video" cites this ADR as well.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: replace the round in place, keep `case_file` | Reuses the loader, board, hints, art, scenes and tests. Old specs keep loading | Two round designs live together until the cleanup |
| New mode `whodunit` with its own spec | Clean split | Copies the parser, planner and renderer. Breaks the "reuse" rule. The pasted plan also asked for facts the pack does not have |
| Delete the old round now | Smaller code | Two existing specs would fail and need a migration. The ghost dog draft would not re-render |
| Keep free-solve only | No work | The owner finds it a plain copy of the book |

## What the sources do not establish

The policy pages were read on 2026-12-06 through a subagent fetch: [54] and [55]. Other earlier entries still apply: [3] and [31] for chapters, [49] for the AI-use question.

- [55] allows asking viewers to comment. A comment prompt in a video that has real puzzle content is within it. It does not say how many prompts are too many.
- [54] bans "templated storylines" and AI content "giving the impression of mass production." It allows the same intro and outro if "the substance of each video should be materially varied." All six cases of a book share one structure. The policy does not say how much variation is enough, so this format may still be judged templated. This argues against the design. The only mitigation is new narration and a different case for each video (RISKS.md lines 7 and 23 stay open).
- [54] has no rule on AI-voiced narration as such. We do not know how YouTube treats it.
- Fewer than three sources, and no paper or standard: none exists for YouTube's own policy. Both are vendor web pages with no stable revision date, so they may have changed.
- The claim that this format is more engaging is the owner's judgment, with no measured data.

## Consequences

- Easier: one main format, built on existing code. The plan and roadmap have one direction.
- Harder: the old and new round designs live side by side until the cleanup. Two spec shapes need tests.
- Maintain: narration written fresh for each of the 6 cases per book, then reviewed before render.
- Revisit if: a draft of the new format does not read well on a phone (12 to 17 cell grids are smaller than the 8x8 the owner asked for), or YouTube limits the channel as repetitive.

## References

[3], [31], [49], [54], [55] in `docs/REFERENCES.md`.
