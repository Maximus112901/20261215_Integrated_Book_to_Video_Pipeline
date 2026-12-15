# Plan: per-case visual variety (Decision)

Status: approved 2026-12-07 with changes (see "Owner answers"). Decision record: [ADR 0016](../decisions/0016-per-case-visual-variety.md). Source: the owner's brief `per-case-variety-update.md`.

## Owner answers (2026-12-07)

- Film cases 2 and 3. Cases 4, 5 and 6 are book-only. This replaces the suggestion in the table below.
- Raise the printed grid cap to 30.
- `case-003` is already uploaded. It does not change.
- Channel-only cases are dropped. Slice 7 and criterion 14 are removed. Conflict 3 no longer applies.
- The upload order is `case-003`, case 2, case 3. The rotation WARN is expected until another book is ready.

## Ghost Dog cases

Case 1 is `case-003`. This list contains spoiler-free reasons only.

| # | Proposed case slug | Setting type | Story arc | Suggestion |
|---|---|---|---|---|
| 1 | `ghost-dog-1-quillfeather-theatre` | theatre | The dog appears | Filmed (`case-003`) |
| 2 | `ghost-dog-2-greyfinch-lighthouse` | lighthouse | The owner's name appears | **Film** |
| 3 | `ghost-dog-3-larchmoor-inn` | hotel | The dog's name appears | Book only |
| 4 | `ghost-dog-4-moonwell-glasshouse` | garden | A message to the dog | Book only |
| 5 | `ghost-dog-5-tumblebright-funfair` | funfair | Points to the observatory | **Film** |
| 6 | `ghost-dog-6-hollowstar-observatory` | observatory | The ending of the whole arc | Book only (the strongest) |

Cases 2 and 5 differ in setting from case 1 and from each other. Case 5 ends by pointing to case 6, so it sends viewers to the book.

## Conflicts found in what is built

1. **Printed grid cap.** `case-003` uses 10 printed grids. The cap is 20 per book. Three videos with printed grids need 30.
2. **Words of book-only cases.** The "odd one out" decoys of `case-003` include FERRYMAN and SHINING (case 2) and ROTUNDA (case 6). Your rule forbids word lists of book-only cases. New decoys must come from filmed cases only.
3. **Channel-only cases have no book.** The badge `From: {Book Title} on Amazon`, the book mention and the end screen all assume one.
4. **Historical book.** It has a different era for each mystery, not one era for the book. The theme takes the era from each case.
5. **`thumbnail-polish-update.md` is not in the repository.** I use the six poses listed in `BACKLOG.md`.

## Where your paths go

| In your brief | In this repository |
|---|---|
| `release/release-log.csv` | `output/release-log.csv` |
| `release/VIDEO_SLUG/lookalike-sheet.png` | `output/<slug>/<episode>/release/review/` |
| `cases/CASE_SLUG/` | New top-level `cases/<case_slug>/`, in git except `art/` |

## Defaults I will use unless you change them

- All art is drawn by code. It is flat and simple.
- A case with no `theme.json` renders as today.
- The preview stills use the lighthouse case.
- The case note after each puzzle moves from the side panel into the clue scene. The narration is the same, so the runtime grows very little.
- "Suspect lineup" and "Which room?" use only clues that the viewer has already seen, with the name blanked. A later clue would spoil a puzzle.
- The leftover letter guess stays as it is. It is not part of the mini game pool.
- The grid card keeps its exact colours (cream, very dark indigo letters).
- The detective does not appear during puzzle rounds, because the layout is fixed. We decide this when the six poses exist.
- The teaser is new spec text: one line at the book mention and a different line before the sign-off.
- The hunch becomes an optional spec key, so the tool can place the side-eye and the gasp.
- `case-notes.md` templates are made now for the six Historical cases, and for Cozy Cruise when that book is imported.
- The runtime check keeps its 18 to 28 min FAIL band and adds a WARN above 25 min.

## Slices (each ends at `.\check.ps1`)

1. **Theme.** `config/palettes.json` (10 palettes), `config/book-themes.json`, strict `theme.json` parser, contrast check, `missing-inputs.md`.
2. **Art.** Backdrops from setting and puzzle title, panel frames, suspect portraits, dog silhouette, licence records.
3. **Scenes.** Opening with backdrop, title card and entering detective. Clue scenes. Case board and solution with portraits. Detective pose variants.
4. **Stop for your review.** Four stills: opening, puzzle round, clue scene, case board.
5. **Mini games.** Five new types in drafter, spec, planner and renderer.
6. **Release rules.** Case cap, teaser, log migration and new columns, rotation and variety checks, look-alike sheet, one visual "what's new" bullet.
7. **Full render** of the next case, after you approve the stills.

## Acceptance criteria

| # | Criterion | Check | Judge |
|---|---|---|---|
| 1 | Two cases give different palettes, frames and backdrops. No code names a book or a case | Tests; a search of `src/` for book names | Agent |
| 2 | `theme.json` is written before render. Unknown keys and a repeat of the previous palette are refused | Tests | Agent |
| 3 | Every palette passes 4.5:1 for text and 7:1 for timer and word list. The grid card colours are unchanged | Test over all palettes | Agent |
| 4 | Layout boxes, fonts and letter size are unchanged. A case with no theme gives the same frames as today | Pixel test | Agent |
| 5 | Suspect portraits depend only on role and palette slot, never on the solution | Test that swaps the solution | Agent |
| 6 | The solution screen shows culprit, place and item. The board shows portraits | Stills | Agent |
| 7 | The runtime grows by 60 s at most against the same spec with no theme | `plan` comparison | Agent |
| 8 | Each mini game lasts under 30 s, has its own chapter, uses only case data, and answers after the countdown | Tests and stills | Agent |
| 9 | A repeat of game set and order from the last 3 videos FAILs. A book over its case cap FAILs. Two videos in a row from one book WARN | Tests | Agent |
| 10 | No word, culprit or solution of a book-only case can enter a video of that book | Test | Agent |
| 11 | The teaser is in two spoken places and in the description | Test and script file | Agent |
| 12 | The look-alike sheet is in the review folder and the report states the hash result | `release` run | Agent |
| 13 | The four preview stills look right and cozy, with no hint at the culprit | Stills | **Owner** |

## Risks

- Code-drawn portraits and props may look too plain. The stop at slice 4 tests this before the rest depends on it.
- Visual variety may not satisfy YouTube's repetition policy, which speaks of substance (ADR 0016).
