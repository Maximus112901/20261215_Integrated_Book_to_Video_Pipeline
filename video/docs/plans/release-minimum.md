# Plan: release minimum (Slice, run 14, REL-1)

Status: built 2026-12-07. Owner answers that shaped it: build a draft thumbnail composer, and make a review folder with keyframes instead of a zip.

## Size

Slice. It adds no dependency and no model. It adds a config file (`config/release.toml`), one input file for each episode (`<episode>.packaging.json`) and two channel logs. It changes no domain rule.

## Does

`release <slug> <episode>` checks the finished video and writes `output/<slug>/<episode>/release/`. The owner uploads by hand. The tool never uploads.

## What it writes

| File | Content |
|---|---|
| `<episode>.mp4`, `chapters.txt`, `description.md`, `tags.txt` | Copies of the render output |
| `<episode>.en.srt` | Captions with the planned timings of each spoken line. `generate` writes `captions.en.srt` |
| `qa-report.md` | Hard checks, then a checklist for the owner. A FAIL stops the command before any other file |
| `packaging.md` | 3 titles with counts and hook types, 3 thumbnail specs, the default pair |
| `thumbnail-default.png`, `-test-background.png`, `-test-badge.png`, `-default-phone.png` | Draft thumbnails and the 168 x 94 phone check |
| `upload.md` | Paste blocks, settings, steps, end screen plan, after-upload rules |
| `review/` | A flat folder to give to a reviewer. No video. Files in reading order, and `keyframes/` with up to 12 JPEG frames |

Two logs sit in `output/`: `packaging-log.csv` and `release-log.csv`. A second run replaces the row of the same episode and keeps the columns that the owner fills in. Added 2026-12-07: `release-log.csv` also has `hunch_suspect`, `hunch_correct` and `opinion_topic` (`config/detective-bible.md`). A log with the older header is rejected.

## Hard checks

Runtime 18 to 28 min. Loudness within 1 LU of −14 LUFS. True peak at most −1 dBTP. No silence over 4 s outside a countdown. Valid chapters. Each reveal follows its countdown. Suspect names in the captions match the pack. Titles, thumbnail plan and variety against the log. The values are in `config/release.toml`.

## Titles and thumbnails (owner's "title format update", 2026-12-07)

- Option A: `Can You Solve [THIS MURDER | THE <CASE> CASE | WHO DID IT]? | tail`. The tail rotates through four fixed tails. The question ends inside 40 characters and holds a mystery noun. 60 characters at most.
- Options B and C: an approved challenge variant, or another hook type. A variant never repeats the one of the last video. A number in a title must be a fact of the video: the "in N Minutes" variant must match the real runtime.
- "Can You Solve" opens at most 2 of 3 videos. The check reads the opener of the default title in `packaging-log.csv`.
- Kept from the first prompt: at most one emoji at the end, at most one ALL-CAPS word, no hashtag, no title that names the culprit or the weapon.
- Thumbnail: a 6 x 6 crop of a real video grid, with one spotlight word half circled. The detective is the pack's full drawing. A case object overlaps the grid edge. The object is never the murder weapon. One flat colour. At most 3 words that do not repeat the title. Test variant 1 changes only the colour. Test variant 2 has no text and a ? badge.
- The log has the new columns `opener` and `grid_size`.

## Not done

- The detective has one pose and one face. The expressions in the owner's prompt (suspicious, gasp, smug) need new art from the factory.
- After 10 filled `test_winner` rows the report of CTR by opener and by colour. Nothing reads the log yet.
- Everything in [BACKLOG](../BACKLOG.md#release-pipeline-later-owner-prompts-2026-12-07) that run 14 left out.
- Claude Projects cannot take a video. The review folder has frames instead. The size limit per file there is not verified.
