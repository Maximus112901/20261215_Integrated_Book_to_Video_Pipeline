# ADR 0035: A book chooses its trim, and a large print book has a type floor

Status: accepted and built (owner approved 2026-12-06; theme of the first real book left open). Date: 2026-12-06. Requirement: FR-10 (trim size per book), NFR-1, NFR-3. Roadmap: B4. See "As built" at the end.

## Context
`config.toml` holds one `[layout]` trim, 6 x 9 in. Every build reads it through `config.layout`. FR-10 asks for a per-book trim (6 x 9 default, 8.5 x 11 large print). Market research [111] to [113] says buyers search "large print word search". That research is secondary and its figures are estimates.

Type sizes are constants in code: 11 pt body and word list, 9 pt hints, 7 to 9 pt story beats. Grid letters scale with the cell. On 8.5 x 11 in a 15 x 15 grid gives about 23 pt letters, so only the text around the grid is small.

KDP's own pages (read 2026-12-06, see Sources) give the 8.5 x 11 in values but **no definition of large print**. They do not say whether a second trim needs a new title or ISBN.

## Decision
- **One trim per book (owner, 2026-12-06).** A book has one trim, set when it is created. A book is never built in two trims. `out/<slug>/` keeps its six files, so ARCHITECTURE §8 does not change. A large print edition of an existing theme is a new book (new slug, new `create`), not a switch on the old one.
- **Schema:** add `Book.trim TEXT NULL` and `Book.large_print BOOLEAN NOT NULL DEFAULT 0` with one append-only migration step (backup first, as today). NULL trim means the `[layout]` default, so old books build as before.
- **Config:** a `[layout.trims.<key>]` table per trim holds width, height and margins. The first new key is `"8.5x11"`. A `[layout.large_print]` table holds the type scale and the floor (16 pt). Values come from KDP's pages and carry source and date. The config loader rejects a trim whose margins break the KDP minimums.
- **Type floor:** in a large print book every reading text run is at least 16 pt: instructions, word list, hints, case text, labels. Page numbers and the copyright line may be smaller but not under 12 pt. The 16 pt value is our own choice, not a KDP rule, and `config.toml` says so. The build refuses a page that would print text under the floor. It does not shrink text to fit.
- **Threading:** the trim and the type scale reach layout, `pdf.py`, `story_pages.py`, scenes, the cover and `print_setup.py` from the book, not from global config.
- **Listing and checklist:** export and the upload checklist state the trim and "Large print: Yes". Counts still come from the built book.
- **Similarity (ADR 0018):** no change. A large print copy of a submitted theme will warn, and the warning never blocks.
- **No new dependency, no external call, no change to provenance or disclosure.** Content is created through the existing doors, so disclosure follows provenance as before.

## Alternatives rejected
- **A trim switch with two outputs per book** (owner's first answer). It needs a subfolder in `out/`, which amends the six-file contract, and KDP's pages do not say two trims may share one title.
- **Copy a published book into a new edition with its provenance.** A new command and copied events. Not asked for, and a risk to the append-only provenance rule.
- **Scale all text by one factor.** It would grow headings and tiny labels by the same ratio and hide a violation of the floor.

## Trade-off accepted
- A large print edition of an existing theme means writing its word lists again through the reply door. Copying is a later Slice.
- 16 pt is a guess at what buyers expect. No KDP page defines it.
- Page count and printing cost change with the trim. KDP prices large trim in its own table [53]. Price is the owner's choice in KDP.
- A book cannot change trim after it has content or an export. The build says so.

## Sources and gaps
New entries for REFERENCES, now added as [120] to [123]:
- KDP, "Set Trim Size, Bleed, and Margins," help topic GVBQ3CMEQW3W2VL6, read 2026-12-06 through a fetch agent. 8.5 x 11 in; bleed page 8.625 x 11.25 in; gutter 0.375 in up to 150 pages and 0.5 in up to 300; top, bottom and outside 0.375 in with bleed. No revision date.
- KDP, "Paperback Submission Guidelines," G201857950, read 2026-12-06. Black ink: 24 to 590 pages on white and 24 to 550 on cream at 8.5 x 11 in. Minimum font 7 pt.
- KDP, "Print Options," G201834180, read 2026-12-06. "Large trim" means over 6.12 in wide or over 9 in high. It is a cost category, not large print.
- KDP, "Paperback Fonts," G202145450, read 2026-12-06. Minimum font 7 pt.

Gaps: no KDP page defines large print or gives a large print font size. No page says whether a trim change needs a new title or ISBN. The Details page large print box is not described on these pages. The Print Options text showed only a 5 x 8 in row of its own table. The market claim that buyers search "large print" rests on secondary sources [111] to [113].

## As built (2026-12-06)
- **Scope (owner):** plain word search and story pages. One solution per page. The 8.5 x 11 margins match the 6 x 9 default.
- **Config:** `[layout.trims."8.5x11"]`, `[layout.large_print]` (trim, 16 pt floor, 12 pt small floor, one solution per page) and `[layout.large_print.scale]`. `Config.for_book(trim, large_print)` returns a copy with the book's trim, scale and floor, so `config.layout` readers did not change. The loader checks trim margins against KDP's minimum and every reading size in the scale against the floor.
- **Type scale:** `TypeScale` holds every point size by role. Its defaults are the old constants, so a book with no scale prints the same bytes. The scale rides on `PageGeometry`. The word search and case file plugins take `list_font_pt` and `caption_pt` as parameters, as `min_font_pt` already was.
- **Floor:** `core/type_floor.py` has `FloorCanvas`, used only for a large print book. It refuses any text under the floor where it is drawn. The page number and copyright line use the 12 pt floor. Letters in a grid fall under the existing `min_font_pt` check, which a large print book raises to 16.
- **Story pages:** a large print book prints one case per hint page and one per reveal page (`StoryShape.hints_per_page`, `reveals_per_page`), so its page total is larger. A beat takes up to four lines at 16 pt and is refused, not shrunk, if it needs more.
- **Book:** `Book.trim` and `Book.large_print` (schema version 6). `--large-print` without `--trim` takes the large print trim. No command or web form changes a trim after creation. The web page creates no large print book.
- **Listing:** the KDP print settings table has a "Large print" row. For a large print book it names the floor as our own choice. `book.json` records the trim.
- **Not done:** the first real theme, the owner's look at the pages, a print or Print Previewer check, and the `research` run on "large print mystery word search".

## Amendment 1 (2026-12-17): the large print word search page
The owner picked version A, "case file", from three sample versions.

- **Scope:** large print books only, plain word search and case file. Other books keep their bytes.
- **Page:** heading, story card, framed square grid, and a boxed word list of the grid's width. The list title holds the sub-theme.
- **Grid size:** the largest that fits. All puzzle pages of one mystery share it, or all pages of a book with no story. It replaces the fixed four-line story band.
- **Wording:** the case file page shortens the hidden clue line to "read the unused cells by rows" and the final puzzle note to "clue letter k goes in box b".
- **Solutions:** one page each, with the same frame and a "Solution: Puzzle n" heading.
- **Code:** `puzzles/framed.py` draws it. The pipeline sets the `framed` parameter, as it sets the point sizes.

## Amendment 2 (2026-12-17): words per puzzle and the cover sticker
- **Words:** a large print book takes `layout.large_print.words_per_puzzle` words a puzzle (12), in place of the plugin's 15 (owner's choice). Other books are unchanged. The grid size stays the book's own `--size`.
- **Sticker:** a pop cover takes `badges = ["large-print"]`. The build refuses it on a book that is not large print.

## Amendment 3 (2026-12-19): a full case board

A rich pack can set `full_board = true`. The case board then prints the motives, times and methods in a second column, and the verdict page asks for all six answers. Only `wintermere.v1` sets it. Its how-to page says the board lists all six, and the board printed three. `cruise.v4` and `cruise.v5` are also rich and still print three, so that books built with them do not change.
