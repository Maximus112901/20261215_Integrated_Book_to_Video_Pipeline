---
name: interior-art
description: Make, review and switch on a story book's interior art, tag objects, case pictures (ADR 0024) and case scenes with the series character (ADR 0029) - see which pages use each object, generate and trace candidates, judge them at print size on real book pages, install them with licence records, preview with and without art, get the owner's approval, opt the book in and export. Use when asked to add, redraw, check or switch on interior art, tag objects, story-page pictures or case scenes. Not for covers (use cover-designer).
---

# Interior art

Tag objects are drawn by a local image model, traced to grey vectors, and shared by a story pack in `assets/interior_art/<pack id>/` (ADR 0024). A book shows them only after it opts in. A mystery book may also have its own case pictures (see "Case pictures"). `interior-palette` owns the greys; `tools/image_art/README.md` owns the model.

**Why this order:** objects that passed a side-by-side sheet have failed on real pages and had to be redrawn. A sheet only narrows the choice. The pick is judged on the book's own pages at print size.

## Hard limits

- **Never opt in a published or submitted book**, and do not replace an object in a pack that a published, opted-in book uses: either would change what that book builds. Check `status` for every book on the pack; if one is published and opted in, stop and ask.
- **Replacing pack art changes every opted-in book on the pack.** An unpublished one reads out of date until exported again. Say which books.
- **Preview only until the owner approves.** `preview` works on a database copy, in `previews/<slug>/<time>/` (ADR 0025) or a folder outside the repository. Nothing there is uploaded, and the owner empties it. The scripts refuse the real database and `out/`; do not work around them.
- **The prompt holds the object and style words only:** no personal data, brand, trademark, living artist or real person.
- **Every installed file has a `model-traced` entry** with its parts and reference PNG. Never label traced art `claude-drawn`. Note any hand edit in the entry's `source`.
- **Images disclosure is YES.** Do not relabel.
- Fixes to a gate failure change the art, never the gate.

## Procedure

Scripts are in `.claude/skills/interior-art/scripts/`; run them from the repository root. Those that render need `uv run --with pymupdf --with pillow python <script>`; the others `uv run python <script>`. `--help` gives the arguments.

```powershell
uv run python -m puzzlebook.cli preview --book <slug> --chatbot "<cover writer>"
```

It prints the preview folder: `preview.db`, `out-noart\`, and `out-art\` when the pack has art for the book. The listing comes from the last export; for a book never exported, add `--keyword` and two `--related`. It needs Edge, as `export` does. Below, `<before>` and `<after>` are such folders.

1. **Where the art goes.** Run `preview`, then `tag_pages.py --db <before>\preview.db --book <slug> --root <before>\root-art --to <before>`. It lists each tag's pages and printed widths, and the tags with no art. Those widths are the sizes to judge at. A tag that is never placed need not be drawn first. A pack with no art yet gives no widths until the first picks are previewed.
2. **Generate** several seeds per object: write the jobs file with `tools/image_art/make_jobs.py --style grey` (it adds the `interior-palette` tone words; describe each object with no colour names), then run `tools/image_art/generate.py`. Trace with `trace.py --grey` into `tools/comfy/` or the scratch folder, not the pack folder.
3. **Look at every object**, not a sample: model flaws (two handles, extra rope, broken shapes), likeness to a known mark or character, a silhouette of mid grey or darker, at most four greys, black under about a tenth (`black_share.py`), no touching shapes that merge.
4. **Narrow the choice** with `object_sheet.py --sizes <widths from step 1> --to <png> <candidates>`. Read the PNG: white paper and grey ground, at the smallest printed width above all.
5. **Stage** the picks, leaving the installed pack alone: make `<candidates>\<pack id>\` (for example under `previews\<slug>\candidates\`) as a full copy of the pack folder, if there is one, because `--pack-art` replaces the installed art. Then run `stage_art.py --kind tag --jobs <jobs.json> --traced <traced folder> --to <candidates>\<pack id> <tag>=<job name> ...`. It writes each `<tag>.svg`, its reference PNG and its `LICENCES.toml` entry (LF), and refuses a job whose seed, prompt or model differ from the image's saved workflow. Do not copy these by hand. To change fills, run `remap_fills.py <in> <new file> --map "#000000=#595959"`, copy the result over the staged file, and add the line it prints to the entry's `source`. Staging a tag again replaces its entry, so add that line again.
6. **Preview on real pages.** Run step 1's two commands again, both with `--pack-art <candidates>`, giving an `<after>` folder, then:
   - `page_sheets.py --art <after>\out-art\interior.pdf --plain <after>\out-noart\interior.pdf --tags <after>\tag_pages.json --to <after>\sheets`. Read all three sheets: `sheet-smallest.png` (weak objects at 200 dpi), `sheet-closeups.png` (code against traced, enlarged; an empty code side means the build without art put that prop elsewhere or left it out), `sheet-tag-pages.png` (weight and crowding). Open full pages for anything doubtful.
   - `check_pdf.py` on both interiors: fonts embedded, **image refs 0**, page counts equal.
   - `diff_pages.py` between the two: pages differ only where art is placed; text does not differ. After a redraw, compare the `before` and `after` art interiors too.
7. **Fix and repeat** steps 2 to 6 for any object that is faint, heavy, unrecognisable or crowds the page.
8. **Stop for the owner.** Show the sheets and several full pages by absolute path, list the tags without art and what you saw that is weak. Wait for approval. If rejected, the installed pack is unchanged.
9. **Install and opt in** (only after approval): copy the approved files from `<candidates>\<pack id>\` into the pack folder (see "Hard limits" for replaced files). For an unpublished book not yet opted in, create the empty file `assets/books/<slug>/interior/LICENCES.toml`; besides it, that folder may hold only case pictures, case scenes and `reference/`.
10. **Export** with the `content` skill's Step 4, then read the printed `Licence:` and `Drawn in code` lines, check `disclosure` (images YES) and run `status`.

## Case pictures

One object under each mystery's opening text, up to 3 in on its longest side, for a pack with `[narrative]`; none for the finale. They belong to one book:

```text
assets/books/<slug>/interior/
  LICENCES.toml      one [[asset]] per picture (file = "case-<n>.svg", model-traced, commercial_use = true) with its [[asset.part]]
  case-<n>.svg       n is the mystery number, no leading zero
  scene-<n>.svg      instead of case-<n>.svg: a whole scene (see "Case scenes")
  reference/         the PNG each picture was traced from
```

Anything else in the folder stops the build. All the hard limits above apply.

1. **Phrases first** (`content` skill, Step 3b2). The saved phrase is what to draw.
2. **Generate, look and narrow** as in steps 2 to 4, in a staging folder, judging at 3 in. Also read that mystery's solution: the picture must not show or suggest its culprit, place or item.
3. **Preview before installing.** Make a candidates folder laid out as above (for example `previews\<slug>\case-candidates\`) with `stage_art.py --kind case ... --to <candidates> <n>=<job name>`, and run `preview --book <slug> --chatbot "<cover writer>" --case-art <candidates>`. It replaces the book's `interior/` folder for that preview and is not merged with it, so copy in every installed picture you want to keep, with its entry and reference. A gate error names the copy inside the preview folder; fix the file in the candidates folder.
4. **Check the pages:** `check_pdf.py` on both interiors, `diff_pages.py` between them, and `scripts\render-pages.ps1` on every opening page. Read each one: legible, not crowded by the desk scene, no hint.
5. **Stop for the owner** with those pages. **Install only after approval:** copy the approved pictures, entries and references into `assets/books/<slug>/interior/`, which opts the book in and marks an exported one out of date. Never for a published book. Then export (step 10) and check the build lists no mystery without a picture.

## Case scenes (ADR 0029)

A whole 4:3 scene with the series character under a mystery's opening text, 3.5 to 5.0 in wide. It replaces that mystery's case picture: a mystery with both files stops the build. Only a book on a pack with a character (`eras.v2`, `eras.v3`, `haunted.v1`, `wintermere.v2`) takes scenes. A saved book moves only to a pack that adds a character and changes nothing else, and only before submission (`set-story` checks this, ADR 0029 amendment 2). **Never opt in a published or submitted book.**

The folder is the case picture folder, with `scene-<n>.svg` files beside `case-<n>.svg`. A scene entry needs a part with `scope = "scene"` and `character`, and an `[asset.likeness]` record. Claude signs that record with `sign_scene.py` after the check in step 9 (ADR 0030). The owner may sign it by hand. **Never write `checked_by = "owner"`, never edit a record by hand, and never sign a character master or a cover.**

1. **Check the character:** `uv run puzzlebook check-character --id <id>` passes. For a pack with `[companion]` (ADR 0032), `assets/books/<slug>/companion/` must also load: `scene-prompt` runs that gate, and the owner signs the companion master's likeness record. **Never write or edit that record.** Every picture then shows the character and the companion; follow "With a book companion" in `tools/image_art/README.md`, and add `--companion <id>` in step 8.
2. **Description reply** (`content` skill, Step 3b3). Descriptions are saved through the reply door. A later reply corrects them.
3. **Write the criteria first:** how many seeds, how many prompt rounds, and what fails a scene. Do not lower them after you see results. If a scene still fails after the last round, stop and report. The fallback (a traced pose, traced objects and a drawn background, ADR 0029) needs the owner's choice.
4. **Image.** Start the server offline (`tools/image_art/README.md`, "Run"). Then run the commands in "A case scene" there: `scene-jobs`, `character_reference.py`, `generate.py`. Use a new `--first-seed` for each round. Stop the server when done.
5. **Trace and look.** `trace_case_scene.py`, then `svg_render.py --grey` and `black_share.py` (aim: at most a tenth). Read every draft and every trace. Look for each known fault of the README: white merge, faint glasses in profile, colour leak, broken hands, sleeves or props, the crouch pose, lines that imitate writing. Also look for a face, paper or hair that disappears into its ground.
6. **Hand fixes** go in a copy of the traced file (`remap_fills.py` or a hand edit of paths). Note each one in the entry's `source`.
7. **Spoiler read.** Read the mystery's solution. The picture must not show or suggest its culprit, place or item. The app's name check cannot see this. The owner reads each scene against its solution too.
8. **Stage:** `stage_art.py --kind scene --character <id> --jobs <jobs.json> --traced <folder> --to <candidates> <n>=<job>`. It writes the likeness form as comments. Copy in every installed picture you want to keep, with its entry and reference.
9. **Likeness check and record,** one scene at a time, after any hand fix:
   1. Read the draft PNG, and the trace at its printed width.
   2. Compare the scene with the character master, and in a posed scene each suspect with its kit figure. Only our character and our own kit figures may appear as people. With a companion, compare it with its master too: one companion, no other animal, and it does not point at, hold or look at the culprit, place or item.
   3. Look for logos, text, known characters, real landmarks, famous artworks and trade dress.
   4. Run one web search on the scene's description. The query holds no owner data.

   Change or drop a scene that reads like something else, or that you are unsure of. Sign each scene that passes: `uv run python .claude/skills/interior-art/scripts/sign_scene.py --folder <candidates> --compared-with "<what each step looked at and found>" <n>`. A restaged scene loses its record: check it again.
10. **Preview:** `preview --book <slug> --chatbot "<cover writer>" --case-art <candidates>`. Then `check_pdf.py` on both interiors (**image refs 0**, page counts equal), `diff_pages.py` (only the opening pages differ) and `scripts\render-pages.ps1` on every opening page. Read each page: the face and glasses stand off the wall, nothing crowds the text, no hint.
11. **Stop for the owner** with the pages and sheets. Say which records you signed, and that no person searched for look-alikes. **Install only after approval:** copy the approved scenes, entries (with their records) and references into `assets/books/<slug>/interior/`. Then export and check the build lists no mystery without a picture.

## Character rig (ADR 0036)

A rig is the series character cut into parts, in `assets/rigs/<id>/`. The video project animates it. A posed case scene may also use it, for a book that is not published or submitted (ADR 0040). The pack of a book that names the character carries it in `assets.characters`.

1. **A-pose.** One neutral front pose from the character's master as the reference, with the limits written first (seeds, prompt rounds, what fails a picture). Trace it with `trace_character.py ... colour`.
2. **Split.** Write `cuts.toml` and run `tools/image_art/split_rig.py` (`uv run --no-project --with shapely`). It writes the parts and `character_full.svg` from the rest parts. Draw the infill, the closed eyes and the mouths in the same file. Use anchor colours and paths only.
3. **Sheet.** Rest pose, head at ±15°, arms at ±30°, forearms at 45°, every swap state. **Stop for the owner** before installing any file.
4. **Records.** `LICENCES.toml` has one entry per file, `video_use` and `video_use_basis`, and `likeness_of = "character_full.svg"` on every part. `character_full.svg` gets an `[asset.likeness]` form that **only the owner signs**.
5. **Check.** `load_rig` must pass, then `status`, then `video-pack`. Never change a published book's pack or art for a rig.

## Suspect kit and posed scenes (ADR 0040)

The kit in `assets/rigs/kit/` is a few posable figures whose heads and bodies swap. The commands are in `tools/image_art/README.md`, "Posed rigs and the suspect kit".

1. Write the limits before the first picture. Build every file in a candidates folder.
2. **Stop for the owner** with the pose sheets and the kit sheet. Install only after approval.
3. The owner signs `[sheet.likeness]` of the kit and the record on a changed full figure. **Never write or edit either.**
4. A posed scene comes from `pose_scene.py`. All suspects take one pose and one expression. A period book uses its own kit: `pose_scene.py ... --kit assets/rigs/kit-1893`. Then follow "Case scenes" from step 7 (spoiler read) on, with the likeness check and `sign_scene.py`. A book with a companion takes no posed scene.

## Companion rig and case backgrounds (ADR 0042)

For the video pack only. The commands are in `tools/image_art/README.md`, "A companion dog rig and case backgrounds".

1. Write the limits before the first picture. Build every file in a candidates folder.
2. **Stop for the owner** with the pose sheet and the backgrounds. Install only after approval.
3. The owner signs the record on the dog's full figure and on each background. **Never write or edit either.**
4. Write a `[[approval]]` in `assets/books/<slug>/video/LICENCES.toml` only to record a video approval that the owner stated.
5. Never add a file to `interior/` or `companion/` for this: their bytes are in the export hash.

## Not checked by any of this

A printed proof and the KDP Print Previewer. Say so. The build checks licences, the SVG and the six greys; it does not judge the outline grey, the black share, legibility or likeness.

## Report

Short: pack and book, objects drawn, replaced and left in code, the pages and widths looked at, what is still weak, the owner's decision, and what was not run.
