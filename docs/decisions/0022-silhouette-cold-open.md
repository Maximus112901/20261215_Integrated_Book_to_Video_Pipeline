# ADR 0022: A case video may open with the crime as it happens, with the culprit's head as a black outline

- **Status:** Superseded by [ADR 0023](0023-killer-pov-cold-open.md) (Run B, 2026-12-12). The scene code is removed; a spec with a `cold_open` block is refused with a message naming the change. Kept below as the record of the decision that built it.
- **Size:** Decision (see `CLAUDE.md`). It changes the domain rule "No invented book facts" and amends ADR 0020 and ADR 0021.

## Context

The owner's brief ([plan](../plans/silhouette-cold-open.md)) asks for a 15 to 20 s scene of the crime at the start of each case video. The culprit shows as a black silhouette with one detail that fits 2 or 3 suspects. The scene replaces the question screen over the suspect cards and the narrated story opening.

Three rules stand in the way:

- **"No invented book facts".** It allows new text only in an approved spec. It does not say whether a scene may show the victim at work, a figure entering or a detail planted in the room.
- **ADR 0020.** It says "the motion code never receives the solution". A culprit outline needs the culprit.
- **ADR 0021.** Promise, proof and plan must end within 40 s. A 20 s scene in front of them makes that hard.

The data has limits too:

- The packs give each suspect a head kit and a body kit. They give no height, walk, hand or prop.
- A format 4 or 5 book draws its suspects from its own rigs, and these hold no props. So a prop in `theme.json` never shows on a suspect's card, and a viewer cannot compare it.
- No pack has a victim figure.

If nothing is decided, the brief cannot be built inside the domain rules.

## Decision

1. **What the scene may show.** The pack's case backdrop, the channel's own prop art, and the culprit's head outline. The outline is the rig's `head` and `hair_back` parts filled black. The body stays in darkness. A body that is not the culprit's would be a false frame, and the brief says the frames are always true.
2. **No victim figure.** One prop at work stands for the victim, with one caption. No person falls, and no body or weapon in use shows. The moment is lights out, a thud and the victim's prop falling. YouTube gives no ad earnings for a non-educational "implied moment of death" [77]. So the scene shows an object, never a person, at that moment.
3. **New text.** It lives only in a new optional `cold_open` block of the episode spec: `victim_caption`, `victim_prop`, `two_meaning_line`, `detective_line`, `planted_detail` and `silhouette_detail`. The parser:
   - rejects unknown keys
   - rejects a suspect name, a role word, or a gender or age word in the block
   - rejects violence words in the block
   - rejects a `planted_detail` that no clue of the mystery names, or that is the solution's item
   - rejects `retold.opening` in the same spec, because the scene replaces the told story
4. **The detail.** `silhouette_detail` is `head` (the suspects' head kits from the pack's notes) or `prop` (the suspects' props in `theme.json`, drawn beside each suspect on every card of the video). A pure function lists the suspects that the detail fits. It must hold the culprit and 2 or 3 suspects, never all. The planner and `release` both check it.
5. **The solution in the planner (amends ADR 0020).** The planner gives the culprit's name to the cold open, the flash, the board clue card and the finale replay, as it already does for the closing screen. The acting and card motion code still never receives it.
6. **The opening (amends ADR 0021).** With a `cold_open` block, `lines.cold_open` is the promise. It is said after the scene, at the title card and detective entrance. The 40 s check is replaced, for such a spec only, by "puzzle 1 starts by `first_puzzle_deadline_s`" (starting value 50 s). A spec without the block keeps the 40 s check.
7. **Return visits.** The final case board shows the cold-open still as a clue card. A 3 s "Remember this?" flash plays after the board at the middle puzzle. After the "Who did it?" countdown, a replay fills the outline with the culprit and rings the detail.
8. **Records.** `generate` writes `cases/<case_slug>/cold-open.md` and a cold open section in `fair-play.md`. `output/release-log.csv` gains `cold_open_type`, `silhouette_detail` and the owner's `retention_30s`.

This does not cover fake-outs, the silhouette thumbnail, or the 5-video retention review. All are in BACKLOG.

**Domain rule wording, proposed.** Add to "No invented book facts" in `CLAUDE.md`:

> A cold open ([ADR 0022](docs/decisions/0022-silhouette-cold-open.md)) shows only the pack's backdrop and figures, the channel's prop art and the culprit's head outline. Its words live in the spec's `cold_open` block. It adds no event, time or possession of a named person beyond the pack's story text, and it never shows a person harmed.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: head outline, body in darkness, prop as a fallback | Every frame is true. The head kit is pack data that viewers see on every card | The head kit may fit only the culprit. The prop fallback needs props drawn on every card |
| A generic black body with the culprit's detail | The owner's first answer. Hides the build | The body is not the culprit's, so the frame is false. Viewers compare outlines |
| The culprit's whole rig in black, partly hidden | Simple | In mystery 2, head and body kits of the culprit are unique: the outline names her |
| Ask the factory for height, build and props per suspect | Richer details | A pack format change. It blocks the run |
| A victim figure from a rig kit | Closer to the brief | Every kit is also a suspect's. A viewer could take it for a suspect |

## What the sources do not establish

- Loewenstein [74] ties curiosity to a perceived gap in knowledge. He does not measure video, retention or how big a gap works best. "Show the crime, hide the face" is our reading of him, not his finding.
- Brewer [75] says that the order in which a story tells its events produces suspense, surprise or curiosity. The claim that the outcome told first produces curiosity is in a 1982 paper by Brewer and Lichtenstein, which was not read.
- YouTube [76] does not remove fictional dramatized violence that is shown as fiction. [77] lists a fleeting scene of physical harm inside a larger story as able to earn ads. Neither page covers a flat cartoon outline or harm off screen. The rule "an object falls, never a person" is a cautious choice, not a YouTube rule. [77] was read only in part.
- ADR 0012 cites YouTube's warning about templated content [62]. A fixed opening in every video adds to that risk. No source says how much.
- No source supports the 50 s deadline for puzzle 1. It comes from the owner's brief.

## As built (2026-12-10)

- **Scene:** 18 s from `[cold_open]` in `config/video.toml`. The head stands in a pool of lamplight, and soft darkness covers everything below it. The room dims to 0.42 of its brightness, drops to 0.12 at the moment, then lights up again on the opening backdrop. The title card and the detective entrance follow on that same backdrop. A lamp flicker moves every frame. A `clip` of the scratch scene had no two identical frames in a row.
- **The way into the puzzles:** the promise is said over the roadmap, after the welcome. There is no story screen. The first empty board already carries the frozen frame, so the case continues from the scene.
- **Board card:** every board carries the frozen frame, right of the place names, or under the clues when the names leave no room. A board with no room at all fails the render. This is more than "the final board" above, so the card never jumps between boards.
- **Flash:** 3 s, after the board of the middle puzzle. **Replay:** 6 s, after the "Who did it?" countdown, with the culprit's portrait fading in over the outline.
- **Prop detail:** the figure's prop shows in black beside the head, where a portrait draws it. Each board face holds its own prop in colour.
- **Where each check runs:** the spec parser refuses violence words, a suspect's name, a bad planted detail and `retold.opening`. Gender, age and role words live in config, so the planner refuses them in the spoken lines. The composer refuses an unknown `victim_prop` when `generate` checks the segments, before any frame is drawn.
- **Records:** `generate` writes `cases/<case_slug>/cold-open.md` and the cold open section of `fair-play.md`. `release` writes the section again from `rounds.json`, with counts only, because the round list never names the figure.
- **Comment prompt:** `cold_open_comment_prompt` and `cold_open_pinned_comment` in `config/upload.toml`. A `made_for_kids` video still gets none.

## Consequences

- Each script gains six fields and loses the told story opening.
- The pack's opening text no longer shows in a video with a cold open. The scene and the clues carry the case.
- A case whose culprit has a unique head kit and no prop to share cannot have a cold open until `theme.json` gives a prop to the culprit and to 1 or 2 others.
- New QA FAILs can stop `release`.
- `make-sounds` must write a thud.
- Revisit after 5 videos with a cold open, using `retention_30s` against `case-003`.

## References

[62], [74], [75], [76], [77] in `docs/REFERENCES.md`.
