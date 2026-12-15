# Roadmap: Puzzle Book Factory

The root [ROADMAP](../../docs/ROADMAP.md) sets the order of work. This file keeps the detail of its items.

Order of work. Requirement IDs refer to [REQUIREMENTS.md](REQUIREMENTS.md); design details are in [ARCHITECTURE.md](ARCHITECTURE.md). Risks: [RISKS.md](RISKS.md). Unordered ideas and later phases: [BACKLOG.md](BACKLOG.md). Build history is in git and the ADRs (`docs/decisions/`).

---

## Status

Updated once at the end of each session, 15 lines or fewer.

- **Scene retrace (2026-12-05):** one grey per region ([ADR 0033](decisions/0033-region-greys-for-case-scenes.md)). The owner approved the six retraced scenes; installed and exported (only the six opening pages changed). Traced shapes get seam lines, interior and cover; the owner accepted the new cover dog. Not run: `/simplify`, a print or Previewer check.
- **Video pack format 3 (2026-12-07):** built, with the three contract fixes ([ADR 0038](decisions/0038-video-pack-format-3.md), FR-81). One pack and 16:9 picture per case marked `video`; `case-notes` writes the owner's notes files; `status` reports stale packs. `/simplify` (inline) and a medium `/code-review` ran; gate passed (1142 tests). Checked on copies of the ghost dog book only. Open: the video project's loader has not read a format 3 pack; the `amazon.com/dp/` link form is unconfirmed; `/security-review` not run. `status` shows an export as "none yet" while lists are still missing; `video-pack` uses `export_state` instead.
- **B2 upload checklist (2026-12-06):** built, and checked in a browser 2026-12-07 on scratch data (order matches `listing.md`). Existing exports need a new export to get it.
- **Run 2 idea engine (2026-12-07):** built ([ADR 0039](decisions/0039-research-in-claude-ai.md), FR-35, FR-36). `research prompt brief|snapshot|themes` for claude.ai, `research themes`, `research pairs` into `research/pairs.md`. Gate passed (1176 tests), hook tests 215; `/simplify` (inline) and a medium `/code-review` ran. Not run: `/security-review` (no `origin/HEAD`), a real claude.ai reply.
- **B1 listing copy (2026-12-06):** built. Subtitle adds an audience and "Solutions Included"; keyword suggestions drop title words; the description is HTML (KDP's tags, read 2026-12-06); headline and hook go through a new reply door (`listing-prompt`, `check-listing-copy`, `save-listing-copy`, text disclosure YES). Series left out (owner). Not saved on the ghost dog book; its export is unchanged. The new subtitle sets the pop cover subtitle at 11 pt, not 12 pt. On 2026-12-07 a main keyword that holds "word search" stopped repeating it in the subtitle or description headline (no exported listing had it); the word screen keeps refusing "murder" (owner).
- **B4 large print (2026-12-06):** built ([ADR 0035](decisions/0035-large-print-trim-per-book.md), FR-10). `new-book --large-print` (or `--trim 8.5x11`) makes a book at 8.5 x 11 in with a 16 pt floor of our own, one solution a page, word search and story pages. `FloorCanvas` refuses smaller text. Gate passed (1110 tests); `/simplify` and a medium `/code-review` ran. Open: the owner's look at a large print page, no real theme yet, no print or Previewer check, the `research` run, beats are checked at save time with the small scale (a long beat is refused at build), changing `[layout.large_print]` after creation is not detected, and the web form makes no large print book.
- **Case revisions (2026-12-06):** built ([ADR 0037](decisions/0037-case-revisions.md)). `save-cases --revise` saves a part again as a new item. The ghost dog finale and six mysteries now say "Detective Auburn Curls" (was "Hazel Quince"). Re-exported to `out/`, `video_pack.json` rewritten, gate passed (1112 tests). The old name stays in the provenance log. The re-export also changed the cover subtitle and `listing.md` through B1 (the old files are kept in the session scratchpad). If the old PDF went to KDP, a new upload is the owner's call. `/security-review` and `/simplify` not run.
- **Run 7 (2026-12-08):** [ADR 0040](decisions/0040-sprite-sheets-suspect-kit-posed-scenes.md) is built. Joints are now rounded and kit heads and bodies swap only within `male` or `female` ([ADR 0041](decisions/0041-kit-groups-and-rounded-joints.md)). Gate passed (1208 tests). The detective and kit art is installed in `puzzlebook/assets/rigs/` and signed by the owner (2026-12-08: detective, kit-a to kit-d, kit sheet). Gate passed and both rigs load (checked 2026-12-08). `video-pack` ran with suspects on 2026-12-08: ghost dog cases 1 and 2 (format 4, detective and kit sheets; cases 3 to 6 `book_only`; Claude drafted the notes, the owner approved). Not run: a look at the packs or rigs in the video project.
- **Dog and case backgrounds (2026-12-08):** built ([plan](briefs/dog-video-art.md), [ADR 0042](decisions/0042-companion-rig-and-video-art.md), pack format 5). Video approvals for ghost dog scenes 1 and 2 are recorded. The owner approved the dog rig and two backgrounds; they are installed and the owner signed their likeness records. `video-pack` wrote cases 1 and 2 (format 5) with the dog and backgrounds on 2026-12-08. Gate passed (1232 tests); `/simplify` and a medium `/code-review` ran. On 2026-12-10 case 3 went to `video`: the owner approved scene 3, the drafted notes and background 3 (seed 6300, 32 colours; the snowflakes are lost in the trace) and signed its likeness record. `video-pack` wrote case 3 (48 grids, two 12x12 grids skipped); packs 1 and 2 changed only in `book_only_remaining` (4 to 3), and the export files are unchanged. No pack holds list words or story text from mysteries 4 to 6. Open: the video project's loader; nobody has looked at the case 3 PNGs.
- **Cold open fact sheets and `made` mark (2026-12-10):** `cold-open` built ([ADR 0043](decisions/0043-cold-open-fact-sheet.md), FR-82). Case 2 is a fake-out whose clues keep every innocent suspect away from the Boat Shed, so no case 2 sheet can pass. Owner chose a `made` mark ([ADR 0044](decisions/0044-made-case-mark.md), [plan](briefs/made-case-mark.md)): a case whose video exists keeps its pack untouched and needs no sheet. Ghost dog cases 1 and 2 are `made` (owner). The owner approved Claude's case 3 sheet; `video-pack` added `case-003-cold-open.md`, and the case 1 to 3 files are otherwise byte-identical. `status`: current. Gate passed (1274 tests). Inline review only; `/code-review` and `/security-review` not run.
- **Resume:** `master`, not pushed, uncommitted. **Next step:** give the case 3 pack and its cold open sheet to the video project; then the Run 1 and Run 2 steps, then Run 3.
- **Books:** ghost dog: recorded as submitted 2026-12-06 (paperback, ASIN B0HTYM64JT; the owner's upload is not checked by the tool). Detective Word Kit (submitted 2026-11-19, M1). Cruise story book (submitted 2026-11-22; its export is out of date). Era book `historical_murder_mystery_word_search`: published (owner, 2026-12-03; recorded as submitted 2026-12-02, no ASIN), so no new art goes into it; its page 70 wagon wheel picture is lopsided; `status` calls its export out of date (design folder changed since). The old village book stays (no delete command).
- **Owner to do:** for Run 2: check the claude.ai training setting, run `research prompt themes` there with chart screenshots, then `research themes` and `research pairs`; pick a large print theme. for Run 1: delete the old ghost dog `video_pack.json`; open the packs' `amazon_url`; look at the PNGs. Add the era book's ASIN with `mark-published`. In KDP, fix Detective Word Kit: fiction-shelf categories, subtitle casing against the cover, broad keywords "mystery" and "clues", text disclosure YES. For ADR 0028: paste Amazon's current "License and Access" text, and check whether this account allows training use. Confirm the era book's `out/` `cover.pdf` is the uploaded file. Give the video project both fixtures and the new packs, and ask what it still lacks.

---

## Next: be found

Order set by the owner, 2026-12-07, and changed the same day to put the video pack first. Market basis: research of 2026-12-05, secondary sources with estimated figures ([111] to [114] in [REFERENCES](REFERENCES.md)). Its shared finding: buyers search plain phrases ("large print word search"), so the title, subtitle, keywords and cover must say what the book is. The runs go in the order of the sections below. Each feature is built completely (owner, 2026-12-04).

**Built:** B1 listing copy (series left out), B2 upload checklist in KDP's Details order (`listing/upload_steps.py`), B4 large print edition ([ADR 0035](decisions/0035-large-print-trim-per-book.md); no real book yet).

Work runs as `/nonstop Run N`. Items in a run share code or sources, so they share one start stop. Finish and check each item before the next one starts.

### Run 1: video pack (V1, V2)

Built 2026-12-07 ([plan](briefs/video-pack-format-3.md), [ADR 0038](decisions/0038-video-pack-format-3.md)). It ends when the owner gives the new packs to the video project's loader (see **Owner to do**).

### Run 2: idea engine (R1, R2)

Built 2026-12-07 ([plan](briefs/idea-engine.md), [ADR 0039](decisions/0039-research-in-claude-ai.md)). It ends when the owner has stored real chart themes and picked a large print theme (see **Owner to do**).

### Run 7: character sprite sheets and posed scenes (C1 to C3)

Added by the owner, 2026-12-07, to run before Run 3. It keeps the number 7 so the other run names stay the same. **Built, waiting for the owner gates.** The plan and the 11 criteria are in [briefs/sprite-sheets.md](briefs/sprite-sheets.md).

- **C1. Detailed sprite sheet for the detective:** many poses, with finer modular parts (hands, upper and lower legs, feet). Each pose matches the rig's part names and pivots.
- **C1b. Common facial expressions:** for example happy, sad, angry, surprised, scared, thinking and suspicious, built from swappable eyes, brows and mouths. Today the rig has only 2 eye states and 3 mouth states, and no brows. Each character in C1 and C2 gets the same set of expressions.
- **C2. Suspect rigs:** a rig and sprite sheet per suspect, from the owner's `case_notes` (age, clothing, feature). Owner choice, 2026-12-07: a shared kit of a few base bodies with swappable heads, hair and clothes, reusable across books (a book has about 30 suspects). The owner signs each rig's full figure (ADR 0036). Open: which figures of the kit need a record.
- **C3. Posed scenes and the pack:** pose the rigs to compose more dynamic case scenes, and share sheets and poses in the video pack. Owner choice, 2026-12-07: posed scenes serve the video pack and new books, next to the image-model scenes, not in place of them. Book use changes the rule that rigs are art for the video pack only, so the plan must amend it in CLAUDE.md and ADR 0036 and add print checks. Open: the pack format version.

**Where it stands:**

- **Checks (2026-12-08):** the gate passed (1202 tests), hook tests 215. A medium `/code-review` found 10 issues, all fixed. A `--trial` scene cannot be signed with `sign_scene.py`, but the build does not read the trial mark in a record written by hand.
- **Seen on screen:** pose and face sheets of the detective and the four kit figures, the sheet of every allowed head and body, six sample suspects, three sprite sheets from the app's renderer. One posed scene on a scratch book page: no raster images, 42 pages with and without it, one page differs.
- **Not run:** `/security-review` (no `origin/HEAD`), `video-pack` with suspects (it needs the owner's records), a print or Previewer check. The scratch book page was not rebuilt on 2026-12-08.
- **Candidates:** rebuilt 2026-12-08 with `tools/comfy/run7/scripts/`. The detective pictures did not change. The kit brow gaps (see-through corners) are filled with skin.
- **Weak art:** on kit figures the 'think' finger reaches the neck, not the chin, and in grey the detective's finger blends with the hair. Kit-b and kit-d show a thin ankle above the shoes. The fringe suspect's brows sit close to the hair, and some kit heads have a small square step in the hairline.
- **Defaults chosen (change if wrong):** 'stand' lowers the arms from the A-pose. A case takes figures for all suspects or none. All suspects in a scene share one pose and expression. A companion book takes no posed scene. `pose_scene.py --trial` reads unsigned rigs, for a look only.
- **Owner gates:** sign the detective's new full figure, the four kit figures and the kit sheet. Choose a body, head and colour for each suspect in `case_notes`. Give the new fixtures to the video project.

### Run 8: rounded ends on every moving part (C4)

Added by the owner, 2026-12-08. Not built. Its place in the order is not set.

- **C4. Round every connecting end:** each part that moves against another (head and neck, arms, hands, legs, feet and any other) gets a rounded end at its joint. This prevents clipping and cut edges in animation. It covers the detective, the four kit figures and the ghost dog.
- **Today** ([ADR 0041](decisions/0041-kit-groups-and-rounded-joints.md)): `tools/image_art/split_rig.py` rounds the arms, hands and legs of the detective and the kit. The `cuts.toml` files give no rounding to a head, torso or foot, or to any ghost dog part. Some rounded parts keep a drawn end (`flat`, `keep`), so check those too.
- **Check:** compose every pose on a loud background. No joint shows a gap, notch or stray shape.
- **After the art changes:** the owner may need to sign the likeness records again. Write the video packs again.

### Run 9: silhouette prologue per case (P1 to P3)

Added by the owner, 2026-12-09. Not built. Its place in the order is not set. Spec: [briefs/silhouette-prologue.md](briefs/silhouette-prologue.md). It covers the Cozy Cruise and Historical reworks and every new book, including L1. The ghost dog book does not change, but its videos still get a cold open.

- **P1. Prologue pages:** a scene page before each case's suspect list, then a "What did you notice?" page. A book uses prose (large print) or 4 to 6 panels (standard print).
- **P2. Fair play and endings:** one silhouette detail that fits 2 or 3 suspects, and a later clue that narrows it to the culprit. About 1 case in 3 has a fake-out, never case 1. The choice page and endings point back to the prologue. The spec's QA fails become checks.
- **P3. Shared scene file:** replaced on 2026-12-10 by the video's cold open fact sheet ([ADR 0043](decisions/0043-cold-open-fact-sheet.md), built). Its fake-out (an innocent POV figure) differs from this spec's fake-out types; settle that when Run 9 is planned.
- **Page count:** 2 more pages a case. Report the new count and any print cost change (ADR 0021 notes the cost step at 110 pages).
- **Open before the build (likely a Decision):** new prompts and pack fields through the reply door; where `cold-open.md` lives (per-book files go only to `out/<slug>/`); the video pack format; silhouette art under the licence and likeness rules; the story pages have no wrong-suspect endings today, which the spec assumes; the Cruise book is submitted and the Historical book is published, so what a "rework" is stays the owner's call.
- **Owner gate:** approve the first reworked case's two pages before the other cases are written.

### Run 3: print checks (B5 and the beats Tweak)

Before the start: the owner has KDP's Manuscript Guide PDF at hand.

- **B5. Slice: pre-flight panel** from KDP's Manuscript Guide checklist (accessed 2026-11-19, the owner's PDF; open the KDP page before any config value): even page count; blank-page runs; fonts embedded; 7 pt minimum; 0.75 pt line width; 10% grayscale fill; spine text rule; title and author the same on cover, title page and listing; subtitle not cut; bundle and claims wording (FR-52). Add an owner tick for "Previewer approved". Rule values go in `config.toml` with source and date.
- **Tweak:** check beats against the large print scale at save time.

### Run 4: first large print book (L1)

Before the start: Run 2, its owner step and Run 3 are done. Ends at two owner gates: the look at the pages, then the KDP draft and Previewer.

- **L1. Real run:** theme from R2 and the `research` skill, then content, preview and export.

### Run 5: cover (B3, A5)

Ends at the owner gates: the thumbnail look and the likeness records.

- **B3. Slice: cover badges and a thumbnail check:** separate badges for the count, the format and "Solutions Included", taken from the built book, and a thumbnail-size check step in `cover-designer`. Includes the open ribbon and badge variants from A1.
- **A5. Slice: the detective on the cover:** the series character from her traced colour art, in `pop` or `full`, with the likeness records the owner signs. A scratch cover is read at 500 px and 160 px. Criteria in [ADR 0029](decisions/0029-series-character-and-case-scenes.md). The ghost dog cover gets her and the series line first. Its interior must not change, because it has to match the videos: compare the `interior.pdf` sha256 before and after. The book is submitted, so a new upload is the owner's call. A new cover changes the `cover_pdf` hash, so write the video packs again.

### Run 6: price and hardcover (K1, K2)

Both need the same KDP cost pages. K1 comes first, because its figures inform K2.

- **K1. Price and royalty check** (FR-53, open question 6): open KDP's royalty and printing cost pages first. Large trim has its own cost table.
- **K2. Decision: hardcover edition** of proven themes. The weekly limit counts per format.

**Owner, outside the tool** (research advice, outcomes not shown): Sponsored Products ads; first honest reviews from real readers; a price of $9.99 or more (the royalty reason was not checked on KDP's page); retitle a live book with the search phrase first. The title must match the cover, and `set-book` is refused once a book is submitted.

**Cover and story art, built:** A1 palettes and cover design, A1b cover compositions ([ADR 0028](decisions/0028-whole-cover-compositions.md)), A2 + A3 character and scenes ([ADR 0029](decisions/0029-series-character-and-case-scenes.md), [ADR 0030](decisions/0030-claude-signs-case-scene-likeness.md)), the detective redesign (`auburn-curls`, [brief](briefs/detective-character-redesign.md)), A4 case scenes. Also built: flat `pop` covers with traced objects (ADR 0023), object pictures on mystery openings (ADR 0024) and the story outline ([ADR 0031](decisions/0031-story-outline.md)). **Owner looks still open:** the 5 scratch `full` covers at thumbnail size (A1b), the scene pictures (A2 + A3), the scratch pages (A4). A1 has not been used on a real book. No book uses a composition yet, and none has been printed or checked in the Previewer.

**Limits that hold unless an ADR changes them:** the app calls no model; art is vector with a licence record; image prompts carry no personal data, brand, living artist or real person; interiors are black ink; images disclosure stays YES; a published book is never opted into new art.

---

## Milestones and phases

| Milestone | Meaning | State |
|---|---|---|
| **M1: First printable book** | An 80–100-page evergreen-theme word search passes the KDP Print Previewer as a draft | Reached 2026-11-19, by publication; Previewer approved (owner, 2026-12-07) |
| **M2: Usable app** | Claude Code takes a niche to a book ready to upload through the CLI, with provenance, disclosure and export; the web page reviews it and shows the upload checklist | Every piece built; not yet shown by one full real run from niche to "ready to upload" |
| **M3: Publishing engine** | Research, scoring and the weekly-quota queue decide what to build next | Phase 5 |

| Phase | Goal | Requirements | Exit check | State |
|---|---|---|---|---|
| 1. Core and word search (CLI) | A hard-coded word list becomes a correct interior PDF | FR-10..13, 20..22, NFR-1..3, 6, 8 | pypdf: planned page count at 6.125 × 9.25" with fonts embedded; same seed gives byte-identical PDFs | Done; FR-10 and FR-13 partly |
| 2. Content and provenance | Themed lists through a copy-paste round trip, with records from the first reply | FR-30..33, 60, 61, NFR-4, 5 | Compliance tests; no prompt or reply handled outside `content/llm.py`; reply fixtures parse or fail as expected | Done |
| 3. Cover and listing → **M1** | A complete, uploadable package | FR-40..43, 50, 51, 80 | Cover size matches KDP's calculator; Previewer pass | Done (by publication) |
| 4. Review UI and Claude Code path → **M2** | The web page for review and the fallback paste; the CLI path (ADR 0013) | FR-5, 14, 32, 90, 91 | The web page shows a book made through the CLI; a fixture test walks niche to "ready to upload" | Partly built: FR-5 partly, FR-14 not built; open steps in [BACKLOG](BACKLOG.md#phase-4-leftovers-not-ordered) |
| 5. Research and publish queue → **M3** | The app suggests what to build and when | FR-1, 3, 4, 52, 62, 63, 70, 71 | Book Bolt CSV gives ranked niches; queue shows 4 weeks of slots; a near-duplicate triggers the similarity warning | Partly built: niche research (ADRs 0014, 0022), slot counter (0017), similarity warning (0018). Queue not started |
| 6. Growth | Pick by results | FR-11, 23, 72 | n/a | Candidates in [BACKLOG.md](BACKLOG.md) |

---

## Open work, not ordered

- **Web page:** frozen as review plus the fallback paste. Removing it would reverse ADR 0010 and FR-90, so it would be a Decision.
- **Settle on KDP's own pages first** (not values until then): per-keyword limit; whether keywords may repeat title words; whether a draft or a submission uses the weekly slot. Others: REQUIREMENTS §8.

### Story layer (case files)

Built (ADRs 0019, 0021): 6 mysteries of 10 puzzles whose culprit the solver deduces. We copy none of the rivals' wording or branding. The research's "sell a case, not just themed words" angle [111] is this layer.

- **9f. Real run (owner chooses):** a book on a narrative pack, uploaded as a draft and passed through the Previewer. A saved case cannot be edited (no `edit-case`; restore a backup).
- **Limits:** hints per mystery are generic; "Murder" trips the profanity screen in listing keywords.
- **Risks:** more text means more chance of a trademark, real name or profanity; page count and print cost rise; a beat could contradict the facts; no source says readers want beats.

### New formats and niches, after the order above

Order from the research ([113]; estimates, untested). Run the `research` skill on each before any build.

1. **Cryptograms** (true crime or cold case theme): a new plugin ([ARCHITECTURE §4](ARCHITECTURE.md)). Fictional cases only, no real victims.
2. **Kid detective easy word search**, ages 7 to 10. Needs a reading age and its own categories.
3. **Crosswords** (owner, 2026-12-05): a new plugin with word and clue content and a grid-fitting algorithm, or templates. The source estimates 15 to 30 hours per quality book.
4. **Anagrams:** bonus pages in a story book, not a standalone book (the owner's earlier "empty niche" idea may also mean low demand).
5. **Extreme difficulty and narrower readers:** extreme needs a harder directions or grid setting. See "Niche down by audience" and "Niche ideas" in [BACKLOG](BACKLOG.md).

### Known gaps

- **Interior art:** rope is faint at 0.2 in, blade reads mostly by shape, case picture 3's parts are joined by a thin cord; some objects exceed the one-tenth black guide; the build does not check that an outer edge is dark enough; the web export page shows no art report; no finale picture.
- **Covers and research:** the flat cover is not seen in print; "100" overlaps in the back blurb; `space murder mystery word search` scored lowest of 4 (0.30), and the historical score (0.69) may read high (3 ranked books). Next idea source: BACKLOG "Niche ideas to brainstorm".
- **Open, not fixed:** the web export page does not show cover warnings; `status` does not see a scene description saved after an export; a very long author name can be set under the KDP minimum font size on `pop` and `full`; `full` spine text was not seen; a reworded chatbot name loses its link (ADR 0012), so answer the text disclosure YES by hand; web names prompt re-rendered on save; older-database `append_only_triggers` message; N+1 provenance queries; two word-list splitters and duplicated `errors`; the spoiler check is whole-word, so the owner reads every beat; clue props are small; the cover fingerprint depends on line endings, which `.gitattributes` pins only for interior art; a design outside `designs/` reads "cover unusable"; case beats and openings accept hidden characters; no command lists saved picture phrases; the research gate does not cover the illustration commands.
- **Not built:** `theme_ideas`, niche screens, stored discovery scans, listing thumbnails, single-puzzle regenerate, cover design contents in `book.json`, hand editing of niches (FR-5), per-book paper and sections (FR-10), FR-52, FR-53, `book.json` re-import, 24-page check, `resize` command.
- **Workflow risks:** the hooks match text and can be bypassed (ADR 0013); nothing proves Claude used the search results, so the owner reads the brief; the niche term leaves the PC to a search engine; no source shows research improves the lists.
- **Tools:** `scripts/*.ps1` are outside Ruff and pytest (scratch data only); the cover tools in `tools/image_art/` have no tests of their own and no test runs a tracer. `set-book` is refused once submitted; a hook denies `save-cases` and `save-illustrations` on the real database without a recent backup.
- **Not verified:** a real model reply on `eras.v3`, or whether an outline makes cases read better; scenes or the ghost dog cover in print or the Previewer; a person's look-alike search for the ghost dog scenes; a search for the invented names in that book; a character made from new candidates with the moved tools (the detective's art was retraced and matched byte for byte); a full real `content` or `research` run by a fresh session; combinations and `opening` on real keywords; a real narrative case reply and a v3 book; story pages, interior art or any new cover in print or the Previewer; the web page sentences, export form and interior-art build note (with case pictures) in a browser; a human-only book; 20 lists uncut; subagent search `session_id`; `preview` on a non-story book's real data; the era book's case art and phrases by the owner; other books' covers by eye after the new pop keys (default behaviour is tested).
- **Not run:** `/security-review` on ADR 0032 (`/simplify` and a medium `/code-review` ran), on the story outline (`/simplify` and a medium `/code-review` ran) or on A4 (`/simplify` and a medium `/code-review` ran); `/simplify` and `/code-review` (both ran on A1b, not on the ADR 0028 records), narrative, cover, `pop` layout, flat style and `research search` work; `/security-review` on `research search`; `/simplify` on the interior art review fixes, `previews/` and `--case-art`; `/code-review` on `art-workflow` or `cover-refine`. `/security-review` does not run here (no `origin/HEAD`). On the character gate: own cleanup pass and a low-effort `/code-review` (no findings).
