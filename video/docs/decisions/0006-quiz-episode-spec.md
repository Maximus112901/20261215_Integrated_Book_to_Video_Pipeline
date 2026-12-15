# ADR 0006: A quiz episode is described by a strict, versioned spec that the owner approves

- **Status:** Accepted (2026-11-29). The owner approved the plan on that date. Not built yet.
- **Size:** Decision (see `CLAUDE.md`). It adds a stored format.

## Context

A quiz episode (ADR 0005) needs a list of acts, rounds, targets and new text such as clues. A model drafts the text. Without a stored format, the owner cannot review an episode before the render, and a render cannot be repeated.

## Decision

The input file is `input/episodes/<slug>/<episode>.json`. It is untrusted. It is not the output record `output/<slug>/<episode>/episode.json`.

```json
{
  "format_version": 1,
  "mode": "quiz_challenge",
  "book_slug": "historical_murder_mystery_word_search",
  "episode_id": "quiz-001",
  "profile": "scanning_standard",
  "audience": "general",
  "style_id": "parchment_gold",
  "seed": 8812,
  "title": "Only Sharp Eyes Clear The Castle",
  "hook": "Can you clear the final round?",
  "acts": [
    {
      "level": "normal",
      "bumper_line": "Warm up your eyes.",
      "rounds": [
        {"id": "r01", "type": "standard_word_search",
         "grid": {"puzzle": 1, "grid_id": "v12e"},
         "targets": ["PORTCULLIS", "SENTRY"],
         "lines": {"intro": "...", "encourage": "...", "reveal": "..."}},
        {"id": "r02", "type": "clue_word_find",
         "grid": {"puzzle": 2, "grid_id": "v12e"},
         "target": "LANTERN", "clue": "I glow so the watchman can see.",
         "lines": {}}
      ],
      "engagement": {"kind": "comment_score", "line": "Comment your score so far."}
    }
  ]
}
```

- `audience`: `general` or `made_for_kids`. It has no default.
- `level`: `normal`, `a_bit_tricky`, `hard`, `bonus_boss`, in this order.
- `engagement` is optional. Its `kind` is `comment_score` or `vote_next_theme` (a choice between A and B). The parser rejects it when `audience` is `made_for_kids`.
- `grid` names a grid in `video_pack.json` (ADR 0002). Every round type except `odd_word_out` has it.
- Timers, reveal times, points and chapters are derived from config. The spec does not store them.

| Round type | Own fields | Rule | Points |
|---|---|---|---|
| `standard_word_search` | `targets[]` | Each target has a placement in that grid | 1 per target |
| `clue_word_find` | `target`, `clue` | The clue does not contain the answer | 1 |
| `anagram_scramble` | `target` | The tool scrambles the word from the seed. The result differs from the word. The reveal is in the grid. | 1 |
| `odd_word_out` | `group_puzzle`, `group_words[3]`, `odd_puzzle`, `odd_word` | The odd word is absent from the group's word list. The owner checks that only one answer fits. | 1 |
| `mirror_word_find` | `target` | The tool mirrors the drawn grid. The reveal uses the mirrored cells. | 1 |
| `speed_blitz` | `target` | Short timer | 1 |

A single-target grid round rejects a word that also reads a second time in its grid.

Workflow: `plan` writes a draft spec, a model fills the text, `approve` stores the file's hash, and `generate` refuses a changed or unapproved spec. The parser uses pydantic in strict mode with unknown keys rejected [11], [12]. It rejects a repeated line inside one episode. It never repairs a file.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: one JSON spec with structure and text | One file to review and approve; repeatable render | The spec grows long for a marathon |
| Separate round list and narration script | Matches the PLAN narration file | Two files that must agree; two approvals |
| No spec: the director decides at render time | No new format | The owner cannot review clues before the render |

## What the sources do not establish

No external source applies to the field design. This is an internal format. The pydantic pages [11], [12] support only the validation method.

## Consequences

- Easier: review, tests and repeatable renders.
- Harder: a field change needs a `format_version` bump.
- The quiz spec carries its own narration lines. The narration file in PLAN §4 stays the plan for the Ambient and Storytime modes.

## References

[11], [12] in `docs/REFERENCES.md`.
