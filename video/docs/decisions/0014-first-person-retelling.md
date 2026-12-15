# ADR 0014: The narrator may retell pack text in the detective's first person

- **Status:** Accepted for the build (2026-12-07). The owner approved [plans/detective-pov-script.md](../plans/detective-pov-script.md) with these choices: every line in the first person, line names only (no `source` field), the owner reads the review file for every video.
- **Size:** Decision. It changes a domain rule: "story text comes only from the book's `video_pack.json`".

## Context

The owner wants Auburn Curls to tell the case in the first person. The narrator used to read the pack's story text word for word, in the third person. A first-person telling needs new words for that text.

## Decision

1. A case file episode spec may hold a `retold` object. Its keys are `opening`, `beat_<n>` (the story beat of puzzle n), `hint_1`, `hint_2`, `answer` and `reveal`. Each key names the pack text that it replaces. Unknown keys are rejected.
2. A retelling is narration only. The screen keeps the pack's text. Reveals, clue lights, words and answers are unchanged.
3. The parser checks that a retelling says every suspect, place and item name that its pack text says. It cannot catch an added fact or a changed meaning.
4. `generate` writes `story-review.md` next to the video. It puts each retelling beside its pack text. The owner reads it before `approve`. `approve` records the digest of the whole spec, so a changed retelling needs a new approval.
5. A retelling is limited to 600 characters. A host line stays at 200.
6. Quiz Challenge has no retelling.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: `retold` keys, name check, owner read | Small change. The pack text stays untouched on screen | The machine check is weak. The owner's read is the control |
| A per-line `approved` flag | Finer record | One more field. The whole-spec approval already covers it |
| Retell only the opening and beats | Smaller review | The owner chose every line |
| A model rewrites the text | Less work | An unchecked model output. The agent drafts text for the owner to read instead |

## What the sources do not establish

The name check is a proxy. It does not prove that a retelling keeps the meaning.

## Consequences

The owner answers YouTube's AI-use question for the retold text as for other narration. A retold line is new text that the owner approves. The domain rule in CLAUDE.md now names this exception.
