# ADR 0021: Narrative layer for story books (beats, arc, prop tags, page wording)

Status: accepted (the owner approved it as proposed, caps and back-of-book reveals included, 2026-11-24). Date: 2026-11-24. Roadmap: [Story layer](../../../docs/BACKLOG.md#story-layer-case-files), steps 9a to 9f. Amends [ADR 0019](0019-story-layer.md) (its "no written story" stance). Requirements touched: FR-12, FR-30 to FR-34, FR-60 to FR-62, NFR-2, NFR-3.

## Context
A mystery today is a board, 10 clue puzzles and a verdict, with no written story, and the desk-scene props are placed from a seed, not from what happens in the mystery. On 2026-11-22 the owner asked for a book that feels alive; on 2026-11-24 the owner chose the scope: short story beats, props that follow the clues, page wording in the pack, and one running arc (a recurring detective and a thread across the six ports that the final puzzle pays off). Interactive pages are not chosen (BACKLOG).

This is a **Decision** because it adds model-written content kinds and a new reply contract, changes the story pack format, and reverses ADR 0019's "the mystery lives in the puzzles" position. It needs no schema migration and no new dependency.

## Decision
1. **Pack.** `StoryPack` (`story/pack.py`) gets two optional sections, `[narrative]` (closed list of prop tags, length caps) and `[pages]` (headings, how-to, intros, hint labels, confession heading). Both default to none, so `cruise.v1` and `cruise.v2` still validate and stay frozen. The new pack is `cruise.v3`. With no `[pages]`, the constants in `core/story_pages.py` apply.
2. **Prompts.** `cases-finale.v2` adds the detective's name, a prologue and an epilogue the final phrase pays off. `cases-mystery.v2` adds an opening, one beat per puzzle and a reveal. Proposed caps: prologue 600, epilogue 500, opening 400, beat 140, reveal 500 characters. `CASE_TEMPLATES` (`content/llm.py`) picks v2 only for a pack with `[narrative]`; v1 prompts are unchanged.
3. **Reply contract.** The new fields are optional on `MysteryReply` and `FinaleReply` (`content/cases.py`). A pack with `[narrative]` requires them; any other pack refuses them. A v1 reply sent to a v3 pack fails with a message; nothing is repaired. Every new string goes through the existing `_prose_problems` (length, one line, profanity screen).
4. **Prop tags.** Each place and item gets one tag from the pack's closed list (for example `rope`, `pool`, `galley`), checked in `cases.py` and stored in the case JSON. The tags, not the prose, drive the props.
5. **Storage.** In the existing `ContentItem` JSON of kind `case`: no schema change, no new table. Books on `cruise.v1` and `cruise.v2` rebuild byte-identically; a hash test pins this, like `tests/test_plain_book_golden.py`.
6. **Spoiler rule, checked by code.** Beat *k* may name only board names that clue *k* names (folded match, as `_fold`). The opening names no part of the solution. Reveals print at the back, after the hint ladder (proposed; the owner may prefer after each verdict). The check limits contradictions; it does not prove the prose is consistent.
7. **Disclosure and provenance unchanged.** All of it enters through `content/llm.py`, is saved as `llm` with its event in the same transaction, and counts as AI text: the answer stays YES. `disclosure.py` does not change. `type-case` takes the same fields as `human` for a human-only book (note 2026-11-28: `type-case` is not built), and `guard_commands.py` still denies it to an agent. Human-only books get no prompt (FR-33).
8. **`core/` boundary.** Beats, tags, reveals and wording reach `core/` as plain data on `StoryShape` (`core/story_shape.py`); `core/` imports no pack and no plugin. `story_page_count` gains the prologue and reveal pages; the listing count still comes from the built book.
9. **Props.** `finish_page` (`core/scene/page.py`) places the props for the tags in the puzzle's clue first, then the port prop, then today's seeded fill. New props are drawn in code in `core/scene/`, grey, like the existing ones.
10. **Prompts hold no personal data**, as before: the theme, the pack, saved lists and cases only.

## Alternatives rejected
- **Chapters of prose between puzzles:** many more pages and more text to screen, and it is the rival's format ("Murder Among the Stacks", ROADMAP rival table); short beats keep the puzzle first.
- **Free-text beats with no spoiler check:** nothing would stop a beat naming the culprit on puzzle 1.
- **A new table or schema v6:** the JSON in `ContentItem` already carries provenance; the cost is no queryable fields, which nothing needs.
- **Editing `cruise.v2`:** a used pack is frozen so its stored id and hash stay true.
- **Interactive pages (evidence log, tear-out slip):** not chosen; kept in BACKLOG.

## Trade-off accepted
- More AI-written text means more chances for a trademark, a real name or profanity. The screen runs on prose, but it matches whole words from a list and cannot judge meaning.
- Code cannot judge whether a beat is good, fair or consistent with the clues. The owner reads every beat, opening and reveal.
- Page count rises by about 6 to 8 (prologue, openings, reveals). For the 98-page cruise book that gives about 104 to 106 pages. KDP's table puts black-ink 6×9 paperbacks of 24 to 110 pages at a fixed 2.30 USD with no per-page cost [53], so the print cost would not change at that size; at 110 pages or more the rate is 1.00 USD plus 0.012 USD per page, so the saving would end. The page count is checked at build time, not assumed.
- Packs and prompt templates multiply: `cruise.v3`, `cases-finale.v2`, `cases-mystery.v2`.

## Sources and gaps
[39] Amazon KDP, "Content Guidelines," reread 2026-11-24 (see REFERENCES): the page defines AI-generated content as "text, images, or translations created by an AI-based tool," states that it stays AI-generated "even if you applied substantial edits afterwards," and says the author is responsible for checking that it meets all content guidelines, including intellectual property rights. [53] Amazon KDP, "Paperback Printing Cost," read 2026-11-24 (see REFERENCES).

Gaps: only these two primary sources were opened; the three-source aim was not met. No source opened says that readers want story beats in a puzzle book, that beats raise sales, or how long they should be; the caps are our own guess. A search found a 2026 study of narrative in puzzle video games (University of Hawaii at Manoa repository), but its page returned a bot check and could not be opened, so it is not cited; it is about video games, not print. A search also found a 2011 paper on spoilers (Leavitt and Christenfeld, Psychological Science), but its PDF link returned 404 and it was not opened, so it is not cited. Neither would settle the question: they concern enjoyment, not whether a deduction puzzle stays solvable, which our spoiler rule protects. The 6 to 8 page estimate is ours, not measured; the rates in [53] show no revision date. Copyright [42][43] cover ideas and methods, not prose: the beats must be original and copy no rival's text, a rule the owner's reading enforces and code does not.
