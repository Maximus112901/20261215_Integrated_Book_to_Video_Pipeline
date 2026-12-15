# Plan: cold open fact sheet per video case

Owner's request, 2026-12-10 (`book-factory-cold-open-facts-prompt.md`). Status: **accepted (owner, 2026-12-10) and built.** Owner answers: the pack file is `case-<nnn>-cold-open.md`, fake-outs are cases 2, 5, 8 and so on, and VICTIM holds the role only. ADR draft: [0043](../decisions/0043-cold-open-fact-sheet.md).

This plan replaces P3 of [Run 9](silhouette-prologue.md) (the shared scene file). The book prologue pages (P1, P2) stay unbuilt and unchanged by this plan.

## What the video project gets

One fact sheet per case marked `video`, beside that case's pack: `out/<slug>/video_pack/case-<nnn>-cold-open.md`. It holds case facts only. It holds no shot list, art prompt, camera note, music, narration or script. The video project makes all of those.

## Files

| File | Change |
|---|---|
| `puzzlebook/cold_open.py` (new) | Parser, checks, fake-out pick, prefill |
| `puzzlebook/design/design_folder.py` | Add `COLD_OPEN_FOLDER = "cold_open"` and keep it out of the cover design files |
| `puzzlebook/video_pack.py` | Check each video case's sheet, then copy it into the pack. Accept and remove `case-<nnn>-cold-open.md` with the case's other files |
| `puzzlebook/video_status.py` | A case pack is out of date when its sheet differs from the source sheet |
| `puzzlebook/cli.py` | New command `cold-open`: write the missing sheets for video cases, then check every sheet |
| `tests/test_cold_open.py` (new), `tests/test_video_pack*.py` | Tests below |
| `docs/` | ADR 0043, ARCHITECTURE §8 and §9, FR-82 in REQUIREMENTS, Run 9 P3 in ROADMAP and in `silhouette-prologue.md` |

The source sheet is `designs/<slug>/cold_open/case-<n>.md`. Claude drafts it and the owner approves it, as with the case notes. `cold-open` never overwrites a sheet. `video-pack` copies the sheet byte for byte. The pack JSON does not change, so `format_version` stays 5.

## Template

`cold-open` prefills the lines that come from the saved case (marked `<from case>`) and leaves the rest blank.

```
TYPE: culprit                          <from case: the fake-out pick>
VICTIM:
LOCATION: <from case: solution place>
TIME:
WEAPON_OR_OBJECT: <from case: solution item>
CULPRIT: <from case: solution culprit>
POV_FIGURE: <from case for a culprit case: the culprit>
FRAME_TARGET:
MOTIVE_MOMENT:
REACTION_SHOCK:
REACTION_CURSE:
REACTION_PLAN:
SUSPECT_SILHOUETTES:
- <from case: each suspect name>: 
SHARED_TRAITS:
PLANTED_CLUE:
```

Rules for the format:

- One field a line as `FIELD: value`, in the owner's order. A value that the case does not hold ends with ` (added)`.
- A silhouette line has exactly six parts, separated by commas, in this order: height, build, hair outline, hat, clothing shape, carried prop. Use `no hat` and `no prop` when there is none. The same trait uses the same words on every line, so the check can compare them.
- `SHARED_TRAITS` lists traits separated by commas. Each one is the exact words of a part on the POV_FIGURE line.
- An optional `WARNING:` line may follow `SHARED_TRAITS`. Blank lines are allowed. No other line is allowed.

## Checks (in `cold-open` and in `video-pack`)

A sheet fails, and the case gets no pack, when any of these is true:

1. A field is missing, misnamed, repeated, out of order or empty, or a line is outside the format.
2. The file has 40 lines or more.
3. `TYPE` is not the fake-out pick for that case.
4. `CULPRIT`, `LOCATION` or `WEAPON_OR_OBJECT` differs from the solution's culprit, place or item.
5. For `culprit`, `POV_FIGURE` is not the culprit. For `fake_out`, `POV_FIGURE` is the culprit.
6. `POV_FIGURE` or `FRAME_TARGET` is not a suspect. `FRAME_TARGET` is the culprit or the POV_FIGURE.
7. A clue says that `POV_FIGURE` or `FRAME_TARGET` was not at `LOCATION`, or was at another place.
8. The silhouette lines do not name each suspect exactly once, or a line does not have six parts.
9. A `SHARED_TRAITS` entry is not a part of POV_FIGURE's line that another suspect has in the same place.
10. Fewer than 3 shared traits are listed and there is no `WARNING:` line.
11. `MOTIVE_MOMENT` or a `REACTION_*` line names a suspect other than FRAME_TARGET, names the POV_FIGURE's role, or holds a trait that only the POV_FIGURE has.
12. A `fake_out` `REACTION_PLAN` names the solution item.
13. Any line holds a gendered pronoun (he, him, his, himself, she, her, hers, herself).
14. Any line holds a production word (camera, close-up, closeup, zoom, music, soundtrack, narration, narrator, voice-over, voiceover). "pan" and "shot" are left out, because a galley pan or a shot glass can be a case fact.
15. `VICTIM` does not appear in the case's opening or reveal and is not marked `(added)`. The owner chose the role only, so VICTIM names no one.

The checks cannot judge if an `(added)` fact changes a clue, or if `PLANTED_CLUE` really is a clue. The owner judges those on review.

## Fake-out pick

A case is a fake-out when its number is 2, 5, 8 and so on (`number % 3 == 2`). So case 1 is never a fake-out, no two are next to each other, and a book of N cases has (N + 1) // 3 of them. The rule counts all printed cases, `book_only` ones included, so it does not change when a mark changes. Ghost dog: cases 2 and 5. Only case 2 is a video case.

## Sample: ghost dog case 1 (for review)

Case 1 of `ghost_dog_murder_mystery_word_search`, in `designs/ghost_dog_murder_mystery_word_search/cold_open/case-1.md`. `cold-open` reports that it passes its checks. The silhouettes come from the kit figures in each suspect's case notes. On the kit sheet the four bodies are drawn at the same height.

```
TYPE: culprit
VICTIM: prop master
LOCATION: Green Room
TIME: around 11:40 PM (added)
WEAPON_OR_OBJECT: Gong Mallet
CULPRIT: Stage Manager
POV_FIGURE: Stage Manager
FRAME_TARGET: Leading Lady (added)
MOTIVE_MOMENT: The prop master walked in on them forging a signature in the theatre's account book. (added)
REACTION_SHOCK: They stand frozen in the dark Green Room, staring at the still prop master. (added)
REACTION_CURSE: The rehearsal ran late, so the building is still full of people with keys and reasons to wander. (added)
REACTION_PLAN: Point everyone at the Leading Lady, who was seen leaving the Green Room earlier that night. (added)
SUSPECT_SILHOUETTES:
- Stage Manager: average height, medium build, short straight hair, no hat, hip-length top over straight trousers, no prop
- Leading Lady: average height, slim build, chin-length bob, no hat, knee-length flared dress, no prop
- Understudy: average height, medium build, short curly hair, no hat, hip-length top over straight trousers, no prop
- Playwright: average height, medium build, hair in a high bun, no hat, hip-length top over straight trousers, no prop
- Lighting Rigger: average height, medium build, chin-length bob, no hat, hip-length top over straight trousers, no prop
SHARED_TRAITS: average height, medium build, no hat, hip-length top over straight trousers, no prop
PLANTED_CLUE: a cold cup on the Green Room table (puzzle 9's clue places the Stage Manager there)
```

Why these facts:

- The opening says "the prop master", so VICTIM is not added. The time and the secret act are added. The puzzle 1 title is "Stage Door at Midnight", and the rehearsal ran late, so 11:40 PM fits.
- The FRAME_TARGET can only be the Leading Lady or the Playwright. A clue puts the Understudy out of the Green Room, and another puts the Lighting Rigger in the Sewing Nook. A phone call later clears the Leading Lady, so the frame fails, and the book stays as it is.
- The Stage Manager shares 5 traits with 3 other suspects. Only the hair is theirs alone, and no motive or reaction line names it. The kit-a head also has a moustache, which a side outline could show. The sheet has no field for it.
- The cold cup is puzzle 9's beat ("A cold cup places the Stage Manager in the Green Room").
