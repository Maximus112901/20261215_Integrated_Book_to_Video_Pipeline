# Plan: narration in the detective's first person (Decision)

Status: approved 2026-12-07 and built in run 12 ([ADR 0014](../decisions/0014-first-person-retelling.md)). Line keys are `retold.opening`, `retold.beat_<n>`, `retold.hint_1`, `retold.hint_2`, `retold.answer` and `retold.reveal`. Whole-spec `approve` replaces a per-line flag. Original text: No code until the owner approves. Written 2026-12-06. Run 12 Slice (b) builds it. If the owner does not approve, run 12 renders with the current narration.

## Size

Decision. It changes a domain rule: "Book title, words, grids, answers and story text come only from the book's `video_pack.json`" ([CLAUDE.md](../../CLAUDE.md#domain-rules-non-negotiable)). It adds no dependency and no stored format.

## Request

The owner wants the script told by Auburn Curls, the detective, in the first person. Today the narrator speaks about "Detective Auburn Curls" in the third person. Example, line L003 of the case-002 draft: "Under the stalls a small pale dog watches Detective Auburn Curls".

## Which lines change

Checked against `output\ghost_dog_murder_mystery_word_search\case-002\draft\script.txt` of 2026-12-06.

| Kind of line | Example in the draft | Source of the text today | Change |
|---|---|---|---|
| Story opening | L003 | The pack's story text, read verbatim | Retold in the first person. This is the rule change |
| Clue reading | L010, L026, L034 | The pack's clue sentence, read verbatim | Retold in the first person ("A tired cleaner told me...") |
| Round and host lines | L001, L002, L004, L005 to L009 | New text, approved with the spec | Reworded in the first person. No rule change |
| Third-person lines about Auburn | L017 | New text | Reworded. No rule change |

Only the first two kinds touch the rule. The agent counts the exact lines when it builds, then lists them in the review file.

## Proposed rule

The rule gains one exception. It does not become looser elsewhere.

1. **On screen:** story text, clue text, words and answers stay exactly as in the pack. The reveal and the clue lighting still use the pack's sentence ("A clue reveal lights exactly the cells that spell the pack's clue").
2. **In narration only:** a retelling in the first person is allowed. It sits in an approved narration script and nowhere else.
3. **Facts stay:** a retelling may change the voice and the order of words. It may not add, remove or change a fact. Names, objects, places, counts and who saw what stay as in the pack.
4. **Check by machine:** a retelling must contain every capitalised name and every clue-bearing noun of its source text. The parser rejects a retelling that misses one. This check catches a dropped fact. It cannot catch an added fact or a changed meaning.
5. **Check by the owner:** the owner reads each retold line next to its source before render. This is the real gate.

## How the owner approves

1. `plan` writes `story-review.md` next to `script.txt`. Each retold line sits beside its pack source text.
2. The owner edits the retelling in the narration script and sets `approved = true` per line, or for the whole file.
3. `approve` refuses a file with an unapproved retold line or a `TODO:` line, as it does today for other narration.
4. The pack's own text is never edited. A retold line is stored under its own key, such as `story_pov` and `clue_pov_p1`. The key says which pack text it replaces.

## Stored format

The narration script already holds named lines with `text`, `speed` and `pause_after_ms`. The plan adds no field. It adds the line names above and one allowed value: a line may carry `source = "pack"` or `source = "retold"`. Unknown keys stay rejected. If the owner wants a field `source`, that is a small parser change inside this Decision. If not, the line names alone mark a retelling, and the review file works the same.

## Tests (at the Slice)

- Thorough: the parser rejects a retelling that drops a name, rejects a retelling with no approval, and accepts a verbatim pack line as before.
- Light: `story-review.md` lists every retold line with its source.
- None: the wording of the lines.

## Not doing

- No automatic rewrite by a model. The agent drafts retellings as text for the owner to review, as it drafts other narration lines.
- No change to on-screen text.
- No point of view for the Quiz Challenge mode.

## Owner decisions (2026-12-07)

1. Scope: **every line** in the first person. This is wider than the recommendation above. The rule change still touches only the story and clue readings. The owner reviews more lines.
2. Marking: line names only, no `source` field.
3. Review: the owner reads the review file for every video.

## Open choices for the owner

1. Should the retelling cover only the opening and clue readings (recommended), or every line in the first person?
2. Does the owner want `source` as a field, or line names only (recommended: line names only)?
3. Does the owner read the review file for every video, or only for the first video of a book?

## Risks

- A first-person retelling can drift from the pack. The machine check catches only dropped names. The owner's read is the control.
- The retelling is new text. It is an AI-drafted text that the owner approves and answers for on YouTube ([49]).
