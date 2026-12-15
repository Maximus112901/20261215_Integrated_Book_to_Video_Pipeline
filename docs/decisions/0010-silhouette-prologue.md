# ADR 0010: Silhouette prologue in the case reply

- **Status:** Proposed (2026-12-15). It becomes **Accepted** when the owner approves this plan. A `/nonstop` run for it may then build without a stop.
- **Size:** Decision. It adds fields to a stored reply and a new story pack version.
- **Replaces:** P1 to P3 of Run 9, [silhouette-prologue](../../book/docs/briefs/silhouette-prologue.md), and the fake-out types in that brief.

## Context

The owner wants each case to open with a short scene before the suspect list. A silhouette figure steps out of the dark. The reader notices one detail that fits two or three suspects. A later clue narrows them to the culprit. The video already has a cold open with its own fact sheet ([ADR 0043 of the book](../../book/docs/decisions/0043-cold-open-fact-sheet.md)).

Owner answers, 2026-12-15:

- **Books:** new books only. The Cruise book (submitted) and the Historical book (published) stay as they are. Ghost Dog stays as it is.
- **Fake-out:** ADR 0043 rules. A fake-out means the figure is an innocent suspect. The spec's own fake-out types are dropped.
- **Store:** the prologue lives in the case reply. It is not a separate file.

## Decision

1. **A new pack version, `cruise.v5`.** It copies `cruise.v4` and adds a `[prologue]` section. The section sets the mode (`prose` or `panels`) and the length caps. A used pack is never edited. A pack with `[prologue]` needs `[rich]`.
2. **A new mystery prompt, `cases-mystery.v6`.** It asks for a `prologue` object. The prompt holds no personal data.
3. **The `prologue` object has these keys:**
   - `victim`: the victim's role, as the story gives it.
   - `time` and `place`: the place is one of the board's places.
   - `figure`: a suspect on the board.
   - `traits`: for each suspect, a list of trait tags from the pack's closed list (for example `tall`, `hat`, `left_hand`, `cane`).
   - `detail`: one trait tag that the reader sees on the figure.
   - `planted`: one plain sentence about an object, a sound or a clock.
   - `two_meaning`: one sentence that is true now and means more after the reveal.
   - `kind`: `culprit` or `fake_out`.
   - `explained_by`: for a fake-out, the number of the clue that rules the figure out.
   - `text` (prose mode) or `panels` (panels mode): the printed words.
4. **Fair-play checks, run by the reply door:**
   - The figure is a suspect.
   - The detail fits 2 or 3 suspects. It never fits one suspect alone and never all.
   - If the detail is a prop, at least one innocent suspect also has that prop.
   - For `culprit`: the figure is the culprit.
   - For `fake_out`: the figure is innocent, and the clue named in `explained_by` rules the figure out on its own (the shared solver checks this).
   - Fake-outs fall on cases 2, 5, 8 and so on. Case 1 is never one. This is the rule of ADR 0043.
   - The text names the figure only as "the figure" or "someone". It holds no gender, age or role. It describes no harm.
   - The text holds no answer name and no real-names match. The length caps hold.
5. **Pages.** A scene page comes before the suspect list. A "What did you notice?" page follows. The choice page says "Look back at the prologue before you choose." The correct ending names the figure and the detail. Each wrong ending says which detail rules that suspect out. Each case grows by 2 pages. The build reports the new page count. A change of print cost is the owner's to judge.
6. **Silhouette art is code-drawn** from the trait tags. It is flat black on the setting backdrop. It needs no image model, no licence entry and no likeness record. A hat, a cane or a build is a shape. A trait with no shape is not in the closed list.
7. **The video sheet follows the reply.** The `cold-open` command prefills VICTIM, TIME and LOCATION of its sheet from the saved prologue. A check refuses a sheet whose fields disagree with the prologue. The video pack format stays 7. `video-pack` does not copy the prologue into the pack.
8. **Disclosure.** The prologue text is model-written, so the text answer stays "yes". The code-drawn silhouette is not an image model output.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: prologue in the reply, sheet prefilled from it | One source. The reply door records provenance. | The `cold-open` command changes. |
| A separate `cold-open.md` for both sides | Matches the old brief. | A new per-book file path, and two sources of truth. |
| Keep the spec's fake-out types | More variety. | Two meanings of "fake-out". The book and the video can disagree. |
| Silhouette art from an image model | More detail. | Licence and likeness records for each figure. |

## Acceptance criteria

1. A reply with a valid prologue saves. Each defect in item 4 is refused once, by a test.
2. A pack with `[prologue]` and no `[rich]` fails to load. Packs v1 to v4 save and build as before.
3. A built book has the two extra pages per case, in the right order, with the endings text. A page count test covers it.
4. The silhouette is drawn from the traits and is the same bytes for the same reply.
5. `cold-open` prefills from the prologue. A disagreeing sheet is refused.
6. Human-only mode makes no prompt. The gate passes.
7. **Owner to judge:** the look of the first sample scene and notice pages, and the fairness of the first real case. The run prepares a sample sheet from fixtures and stops there for that look. It does not block the next item.

## Not covered

- A prologue for books already printed.
- Panels art beyond flat code-drawn shapes.
- No source tests that this device reads as fair. The owner reads the first real case.
