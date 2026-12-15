# ADR 0012: Shared scenes and the timeline puzzle

- **Status:** Accepted (2026-12-15). The owner gave no plan for this item and told the run to write this ADR and build it. The owner reviews it at the end. It is the last item before items 2 and 5b, so it can be reverted alone.
- **Size:** Decision. It adds a puzzle type with a new generated solution, and a stored scene record.
- **Replaces:** nothing. It is Run E item 4 (Phase 8).

## Context

Run E item 4 has three parts:

1. Give each word search one scene record that the book page and the video both use.
2. Animate it with the existing HyperFrames engine.
3. Add a timeline puzzle through the book's plugin registry. Exit: one solution, in both outputs.

What exists today:

- The book draws its desk scene at page time. `core/scene/arrange.py` places props from a seed (`decor_seed`) and rejects any spot that overlaps text. Nothing stores the result. The props are ReportLab drawing calls, not pictures.
- The video pack gives each puzzle a `type` of `wordsearch` or `casefile`. A new puzzle type in the pack is a new `type` value and a format change.
- The video's HyperFrames scenes draw rig art and plates. They have no reader for book props.

## Decision

1. **Build part 3 now, in the book and in the contract.** A `timeline` puzzle type registers in the book's plugin registry. Its solver lives in `contract/pack_contract/timeline.py`, so the book and the video use one rule for "one solution".
2. **The puzzle.** The reader gets 4 to 7 events (single words from the book's word list) and a list of clues about their order. The reader writes the events in order. A clue is one of:
   - `before`: event A came before event B, with any gap.
   - `right_after`: event B came right after event A.
   - `first` or `last`: event A came first or last.
3. **One solution is a generator rule and a reader rule.** The generator draws a hidden order from the seed. It adds true clues, in seeded order, until exactly one order fits, then removes any clue that the rest make unnecessary. The solver counts orders by brute force (7 events give 5040 orders). A puzzle whose clues fit zero or two orders is refused when it is saved and when it is read.
4. **Pages.** The puzzle page shows the numbered clues and one empty slot per position. The solution page shows the events in order. The type uses the `words` content kind, so no new content door and no new prompt.
5. **Stored format.** The puzzle is stored as the plugin's `Puzzle` record in the existing JSON column. It needs no migration. The video pack does not carry it yet.
6. **Not built in this run, and why:**
   - **The scene record** (parts 1 and 2). Props are drawn, not stored, and placement depends on the page's text. A record needs a recorder in `place_props`, a new key in the video pack, a pack format number, a picture for each prop and a HyperFrames composer. That is a format decision of its own and a composer build. Doing it in one run beside the timeline would hide a stored-format change.
   - **The timeline in the video pack and in a video break game.** The pack parser knows two puzzle types. A third needs a pack format bump (the video reads formats 2 to 7).
   The exit "one solution, in both outputs" is therefore met for the book PDF and for the shared solver only. The video output waits for the pack format decision.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: timeline plugin and shared solver now, scene record and pack carriage later | Real, tested, reversible. The solver is ready for the pack. | Parts 1 and 2 and the video output stay open. |
| Build the scene record in this run | Closer to the roadmap text. | A pack format bump plus prop pictures plus a composer. Too much hidden in one Decision. |
| Generate the timeline from the mystery's clues | Ties it to the story. | A mystery's clues are not a total order. It would need new story fields. |

## Acceptance criteria

1. The solver counts the orders that fit a clue set, and it stops at two.
2. The generator gives exactly one order for every seed tried in a test, and the same bytes for the same seed.
3. A clue set with two fitting orders, or none, is refused.
4. The plugin registers as `timeline`. Its puzzle and solution pages draw without error inside a box, at or above the minimum font.
5. The gate passes.
6. **Owner to judge:** the look of a timeline page, and whether to do the scene record and the pack format next.

## Not covered

- The scene record, the HyperFrames animation of it, the timeline in `video_pack.json` and a video game for it.
- A timeline with a gap in time ("two hours after"). Orders only.
