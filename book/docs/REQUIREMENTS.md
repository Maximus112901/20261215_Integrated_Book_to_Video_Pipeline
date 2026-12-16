# Requirements: Puzzle Book Factory

A personal, local tool that turns a themed niche into a print-ready Amazon KDP puzzle book with as little manual work as possible.

Companion docs: [ARCHITECTURE.md](ARCHITECTURE.md) · [ROADMAP.md](../../docs/ROADMAP.md)

---

## 1. Problem

The workflow in [sources/](sources/) works, but most of it is manual copy-paste:

| Step | Today (from the transcripts) | Pain |
|---|---|---|
| 1. Niche research | Book Bolt keyword search: ≥1,000 searches/month and an "A" competition grade | Paid ($10–20/month), manual, one niche at a time |
| 2. Themed content | Custom ChatGPT prompt → paste into Google Sheets → replace `%` with blank cells → export CSV | Error-prone formatting, repeated for every book |
| 3. Interior | Book Bolt Studio: 6×9", 120 pages, puzzles in the first half and solutions in the second | Manual page-range selection for each puzzle type |
| 4. Cover | Duplicate a template and swap the colours, graphic and text | 30+ minutes per cover |
| 5. Listing | Title with niche + 2 synonyms; ChatGPT description that is checked by hand | Copy-paste; claims (e.g. "75+ puzzles") must be corrected by hand |

Sources: `docs/sources/How To Create Puzzle Books For Amazon KDP.md`, `docs/sources/How To Sell Amazon KDP Books Without Paid Ads.md`.

## 2. Goal

- Passive income from themed puzzle books that sell **without paid ads**, because they're in underserved niches.
- **Low upkeep:** pick a theme, review, export, upload.
- **Trend-aware:** surface seasonal and trending themes early enough to publish before demand peaks.
- **Account-safe:** never put the KDP account at risk (see §6).

### Why build, not subscribe
Book Bolt Pro (about $20/month) already covers research and interiors. The owner builds this tool for two equal reasons: to learn engineering and to earn income. What the tool adds over a subscription is reproducible builds and a provenance-derived AI disclosure. Build through M2; decide on Phase 5 at the go/no-go check below.

### Success measure (go/no-go)
Publish 4 books (two weeks of slots), then review sales 90 days after the first publish. Any organic sales: continue. None: rethink the niche method before building Phase 5. The number 4 is a proposal; the owner may change it.

### Strategy shift caused by the current KDP rules
KDP now allows **2 new titles per format per week** (§6). That is roughly 100 paperbacks a year at most. The value of the tool is therefore **picking the best niche for each slot and making each book clearly distinct**, not raw volume.

## 3. Users and scope

- **User:** one person (the owner) on one machine. No accounts, auth or multi-tenancy.
- **In scope:** niche research aids, book generation, cover generation, listing copy, compliance records, publish planning.
- **Out of scope:** SaaS or other users, automated KDP upload (KDP has no upload API), paid-ad management, ebooks (puzzle books are print-first).

Priority key: **M** = Must for v1, **S** = Should, **C** = Could (later).

## 4. Functional requirements

### Research
| ID | Requirement | Pri |
|---|---|---|
| FR-1 | Import niche lists from CSV exports (Book Bolt, Publisher Rocket, Google Trends), mapping columns to keyword, search volume and competition. | S |
| FR-2 | **Removed** (ADR 0008): no search-suggestion lookups. The app makes no external calls in v1. | n/a |
| FR-3 | Keep a seasonal calendar (holidays, events) with a configurable lead time, and show "build by" dates. | S |
| FR-4 | Score and rank niches from the available signals (imported volume and competition, seasonality, owner interest). | S |
| FR-5 | Let the owner add and edit niches by hand, with status: idea → building → ready → published. **Partly built:** `research import` stores a niche; no command or page adds or edits one by hand or sets its status. | M |

### Book building
| ID | Requirement | Pri |
|---|---|---|
| FR-10 | Create a book from a niche, choosing trim size (6×9 default, 8.5×11 large print), paper (white/cream), page count (a per-book setting; M1 target 80–100) and sections. **Partly built:** trim is per book (`new-book --trim` or `--large-print`, ADR 0035, 6×9 and 8.5×11); paper comes from `config.toml`, and there are no sections. | M |
| FR-11 | A section = a puzzle type + count + parameters + one sub-theme per puzzle. A book has one or more sections (multi-puzzle books). | M (one section) / S (multi) |
| FR-12 | Automatic page plan: front matter → all puzzles → all solutions → back matter, with page numbers. Solutions are packed several per page (a `solutions_per_page` parameter, 4 to 6 for word search). The total page count must be even. | M |
| FR-13 | Every book and puzzle is built from a stored seed, so the same `book.json` gives a byte-identical PDF (ReportLab invariant mode; a test checks it). **Partly built:** the saved book rebuilds byte-identically from the database; rebuilding from `book.json` needs re-import, which is not built. | M |
| FR-14 | Regenerate a single puzzle without touching the rest. | S |

### Puzzles (plugin system)
| ID | Requirement | Pri |
|---|---|---|
| FR-20 | Puzzle types are plugins behind a single interface (generate, render puzzle, render solution, declare content needs). | M |
| FR-21 | Word search plugin: configurable grid size, words per puzzle (default 15), directions, difficulty. Every word must be placed, and filler is A–Z only. | M |
| FR-22 | Adding a new puzzle type needs only a new plugin file and its tests. Core code doesn't change. | M |
| FR-23 | Further plugins: sudoku, crossword (word + clue), maze, cryptogram, word scramble. | C |

### Content
| ID | Requirement | Pri |
|---|---|---|
| FR-30 | Produce themed word lists with a model: the app renders one structured prompt per sub-theme batch in the shape the plugin asks for (words, or word + clue), and parses each JSON reply. The main path is Claude Code running the CLI round trip (ADR 0013); the fallback is copy-paste to an outside chatbot (ADR-7). A book needs many replies. No paid API is needed, and the app itself makes no model call. | M |
| FR-31 | Validate lists: length bounds that fit the grid, letters only in the grid form, no duplicates within a puzzle, repeats across puzzles capped by `content.max_word_repeats` in config, profanity and trademark screen. A multi-word entry keeps a display form ("CANDY CANE") and a grid form ("CANDYCANE"). | M |
| FR-32 | Edit any list in the UI before generating. | M |
| FR-33 | **Human-only mode:** type lists by hand with no prompt and no model reply (pasted or from a file), so a book can stay outside "AI-generated". | M |
| FR-34 | **Research before content:** no prompt is made for a book until it has a stored research brief (queries about the niche only, at least `research_min_sources` different source URLs, an access date, short vocabulary entries); the brief's vocabulary is part of the stored prompt. Nothing is repaired. A human-only book takes no brief (ADR 0013, 0016). | M |
| FR-35 | **Research in claude.ai:** print a fixed, versioned prompt for a book's brief, a search snapshot or chart themes, with no owner detail. Check the pasted reply strictly and repair nothing. The owner carries both; nothing drives the browser (ADR 0039). | M |
| FR-36 | **Niche pairs:** store chart themes (1 to 3 words, chart, category, position, date; no listing data) and draw seeded pairs never drawn before into a ledger that keeps hand-written verdicts (ADR 0039). | S |
| FR-37 | **Concept handoff:** print a fixed concept prompt with no owner detail. Check the reply strictly: one JSON file for each concept in `research/concepts/`, each finding labelled observed, interpretation or hypothesis, an observed one with a URL and a date. Refuse a duplicate ID or title. Status: proposed, approved, in production, published, dropped. Only the owner approves, in a terminal. `new-book` into the owner's database needs an approved concept and marks it in production. **Built (2026-12-16).** Not built: `research feedback`. An agent's edit tool could still change a concept file by hand. | M |

### Cover
| ID | Requirement | Pri |
|---|---|---|
| FR-40 | Calculate full-wrap cover dimensions from trim, page count and paper (KDP formula, §6). | M |
| FR-41 | Generate cover PDFs from reusable templates (background, title, subtitle, theme graphic, back blurb, barcode area left clear). | M |
| FR-42 | At least 3 visually distinct templates, so books don't all look the same. | S |
| FR-43 | Record where each cover image came from (human, licensed stock, AI) for disclosure. The plan is type-only covers plus the owner's own artwork (`human`); Claude-drawn vector art is allowed (ADR 0015 addendum, ADR 0020) and counts as AI images, as do single objects from a local image model traced to vector, each with a recorded model, licence, seed, prompt and reference (ADR 0023). A whole-cover composition traced or redrawn over a model draft counts the same way, and the build also refuses it without a likeness record signed by the owner (ADR 0028). So does a whole case scene with the series character, on the opening page of a story book (ADR 0029). Its likeness record is signed by the owner, or by Claude after a fixed check (ADR 0030). A story pack may add a companion of one book to those scenes; its master art needs a likeness record signed by the owner (ADR 0032). The `full` template puts one flat art file over the whole front. Its build refuses art in the title zone or too light behind the subtitle or author name, and warns about art at the trim edges or the spine fold (ADR 0028). Every cover font and art file needs a recorded commercial-use licence, or the build refuses it (ADR 0020). | M |

### Listing
| ID | Requirement | Pri |
|---|---|---|
| FR-50 | Title and subtitle from templates: main niche keyword in the title, and niche + 2 related terms in the subtitle (transcript strategy). | M |
| FR-51 | Suggest 7 backend keywords and a description. The description is filled from a template by default, with no chatbot. Counts in it (e.g. puzzle count) come from the actual book, never invented. The description is HTML in the layout of [the brief](briefs/listing-description-format.md). Its headline and hook may come from a reply through `content/llm.py` (`listing-prompt`, `check-listing-copy`, `save-listing-copy`); a chatbot-drafted title or description is optional and counts toward the text disclosure, because KDP's guidelines apply to "book content, including title, cover art, and product description" [KDP Content Guidelines, accessed 2026-11-18]. | M |
| FR-52 | Warn about risky listing metadata (other brands' trademarks, misleading claims). **Built:** trademarks are screened at listing time. The pre-flight panel warns about bundle and claim words from `config.toml` (our own lists). | S |
| FR-53 | Book metadata comes from config or the book, never from prompts: pen name, copyright page text, ISBN choice, price, categories. | M |
| FR-54 | **Pre-flight panel:** `preflight --book` and the book page check the last export: even page count, blank runs, embedded fonts, least text size, least line width, faintest grey fill, spine text rule, title and author on title page, cover and listing, whole subtitle, bundle and claim words, and the owner's Previewer record (`previewer-approved`, terminal only, void after a file changes). It reports and blocks nothing. It does not read inside images or shading. **Built (2026-12-16).** | S |

### Compliance
| ID | Requirement | Pri |
|---|---|---|
| FR-60 | **Provenance log:** every content item (word list, clue, description, image) records source = human / llm / algorithm / stock, plus model (for a reply: `Claude Code (<model id>)` or the chatbot name the owner reports; self-reported, not verified), prompt, raw reply, timestamp, and later edits. | M |
| FR-61 | **Disclosure answers:** worked out from provenance for each KDP category (text, images, translations). The rule is conservative: any LLM-drafted item → "yes". | M |
| FR-62 | **Similarity check:** warn when a new book is too close to an existing one (same theme, high word overlap; built, ADR 0018, against submitted books only. Same cover template and colours: not built, the cover choice is not stored). | S |
| FR-63 | **Weekly quota:** track KDP slots per format against the configured limit and reset time. | M |

### Publish queue
| ID | Requirement | Pri |
|---|---|---|
| FR-70 | Rank ready books into the upcoming weekly slots by score and seasonal deadline. | S |
| FR-71 | "Mark published" stores the ASIN and publish date, and uses up a quota slot. | M |
| FR-72 | Import KDP sales report CSVs to see which niches sell. | C |

### Export
| ID | Requirement | Pri |
|---|---|---|
| FR-80 | Export `out/<slug>/` containing `interior.pdf`, `cover.pdf`, `listing.md`, `disclosure.md`, `provenance.json`, `book.json`. | M |
| FR-81 | `video-pack` writes a video pack (format 6) beside a current export, or for a published book whose cover alone changed since the export. A book with no cases gets `video_pack.json`. A case book gets one pack and one 1920x1080 picture per case that the owner marked `video`, with at most half of the cases so marked, and no text of another case beyond the finale's detective name and prologue. A pack holds each printed grid, equal to the interior PDF letter for letter, with checked placements, extra video grids, story text, the owner's case notes, the Amazon link from the recorded ASIN, counts from the built book, and asset paths with their licence file (the cover's may be null). When the book's story pack names a character that has a rig, it also holds that rig (`assets.characters`, ADR 0036). A posable figure carries its poses, expressions and a sprite sheet, and a case pack holds the suspects that its notes give a kit figure, for all of them or none (ADR 0040). A suspect's head and body come from one kit group (ADR 0041). A companion that has a dog rig cut from the book's master is in the pack with its poses. A video case picture needs the owner's recorded video approval of those bytes. A case pack holds its own background when the book has one, with the owner's likeness record (ADR 0042). The pack is checked before it is written (ADR 0027, ADR 0034, ADR 0036, ADR 0038). `case-notes` writes the notes files and never overwrites one. A case marked `made` (its video exists) gets no new pack, keeps its files untouched and counts toward the half (ADR 0044). The notes enter no prompt and no book. Not an upload file. | S |
| FR-82 | Each case marked `video` has a cold open fact sheet in `book/designs/<slug>/cold_open/case-<n>.md`: case facts in the owner's fixed `FIELD: value` order, with no picture, camera, sound or script content. `cold-open` writes the missing sheets, prefilled from the saved case, never overwrites one, and checks every sheet. A sheet fails when a field is missing, misnamed, repeated, out of order or empty, when it has 40 lines or more, or when it disagrees with the solution, the suspects, the place clues or the fake-out pick (cases 2, 5, 8 and so on). It also fails on a gendered pronoun, a production word, or a motive or reaction line that names a suspect other than the frame target or a trait only the POV figure has. `video-pack` refuses a video case without a passing sheet and copies the sheet to `case-<nnn>-cold-open.md` (ADR 0043). A case marked `made` needs no sheet, and `cold-open` does not check it (ADR 0044). | S |

### Interface
| ID | Requirement | Pri |
|---|---|---|
| FR-90 | Local web UI: Niches, Book builder, Preview (page thumbnails + cover), Publish queue. Scope since 2026-11-21: built as a one-book page for review and the fallback paste, then frozen; thumbnails, niche screens and the queue UI are not planned (the CLI path carries the workflow, ADR 0013). | M |
| FR-91 | CLI for the same pipeline (`build`, `export`) for scripting and tests. | S |

## 5. Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | **Print-correct output:** page size = trim + bleed, fonts embedded, margins within KDP's limits, PDFs that pass KDP Print Previewer. |
| NFR-2 | **Reproducible:** the same `book.json` (including seeds) rebuilds identical puzzles and a byte-identical PDF (FR-13). **Partly built:** from the database, not from `book.json` (no re-import). |
| NFR-3 | **Rules as config:** quota, reset time, spine factors, bleed and margins live in one config file, because KDP changes them. |
| NFR-4 | **Local-only data:** SQLite + files on disk. The app itself sends nothing anywhere (ADR 0008). What goes to the model (Claude Code or a chatbot) is the rendered prompt, which holds no personal data. |
| NFR-5 | **Secrets:** v1 needs none. If one is ever added, it comes from `.env`, which is in `.gitignore`, and is never logged or exported. |
| NFR-6 | **Speed:** a 100-page word search interior builds in under 30 seconds on a laptop (excluding the model round trip). |
| NFR-7 | **Retired** with FR-2 (ADR 0008): the app makes no external calls. |
| NFR-8 | **Tested:** generator, layout, cover math and compliance logic have unit tests. |

## 6. KDP constraints (first verified 2026-11-17; later dates are in the rows)

| Rule | Value | Source |
|---|---|---|
| Upload API | None. The final upload is manual. | KDP has no public publishing API |
| Weekly publishing limit | **2 new titles per format per week**, counted the first time a title is submitted for publication (this includes titles saved as drafts). A separate creation limit of 2 per format per week exists; the page does not say what counts toward it. Updates to submitted titles do not count. Earlier limits: 10/week, and before that 3/day (2023). | [KDP, Create a Book](https://kdp.amazon.com/en_US/help/topic/G202172740), section "New title creation and submission limits", accessed 2026-11-21 (REFERENCES [38]); history: [ALLi, 2026-09-24](https://selfpublishingadvice.org/amazon-cuts-kdp-weekly-upload-limit/) and [Authors Guild, 2023](https://authorsguild.org/news/amazon-adds-to-kdp-generative-ai-policy-caps-daily-self-publishing-uploads/) (secondary) |
| Quota reset | **Sunday 12:00 AM UTC**, for both limits | Same KDP page, accessed 2026-11-21. Replaces the secondary source (ebookpbook, 2026-10-09). |
| AI disclosure | Required for AI-generated content; "edits don't change" the category. AI-assisted (you created it, AI edited or checked it) needs no disclosure. | [KDP Content Guidelines](https://kdp.amazon.com/en_US/help/topic/G200672390) |
| Draft-one test | Whoever made the first draft decides AI-generated vs AI-assisted. Text, images and translations are asked about separately. Disclosure is internal and not shown to buyers. | `docs/sources/6 Amazon KDP AI Rules That Get Authors Banned in 2026.md` |
| Penalty for false disclosure | Book blocked or removed; repeat offences risk account termination | `docs/sources/6 …` (rule 1) |
| Volume patterns | Many near-identical low-content books trigger automated review | `docs/sources/6 …` (rule 4) |
| Disappointing content | Not allowed, including content freely available on the web or misleading descriptions | [KDP Content Guidelines](https://kdp.amazon.com/en_US/help/topic/G200672390) |
| Spine width | Pages × 0.002252" (white paper) or × 0.0025" (cream) | [KDP cover help](https://kdp.amazon.com/en_US/help/topic/G201953020), accessed 2026-11-18 |
| Cover size | Width = 0.125" bleed + back + spine + front + 0.125" bleed; height = trim + 2 × bleed | [KDP cover help](https://kdp.amazon.com/en_US/help/topic/G201953020), accessed 2026-11-18 |
| Cover text limits | Text at least 0.125" inside the trim lines; spine text needs 0.0625" clearance and at least 79 pages; the help page states no barcode size (KDP places one on the back cover if none is supplied) | Same page, accessed 2026-11-18 |
| Cover calculator check | For 6×9", black ink, white paper, 100 pages: full cover 12.475 × 9.25", spine 0.225", spine safe area 0.1 × 8.75", safe area 5.875 × 8.75", barcode margin 0.25". `puzzlebook cover-size` gives 12.4752 × 9.25" and a 0.2252" spine (rounding only). | KDP cover calculator, from the owner's screenshot, 2026-11-18 (the owner opened the page; the agent did not) |
| Bleed and page size | Bleed 0.125" past the trim; 6×9" with bleed is 6.125 × 9.25" | [KDP, Set Trim Size, Bleed, and Margins](https://kdp.amazon.com/en_US/help/topic/GVBQ3CMEQW3W2VL6), accessed 2026-11-18 |
| Minimum margins | Outside 0.375" for books with bleed (0.25" without). Inside (gutter) by page count: 24–150 pages 0.375"; 151–300 0.5"; 301–500 0.625"; 501–700 0.75"; 701–828 0.875". `config.toml` holds the first two rows only; add the rest when a longer book needs them. | Same page, accessed 2026-11-18 |
| Fonts | Every font must show "Embedded" or "Embedded Subset"; minimum size 7 pt; the author secures font licences; "fonts that cause problems during production are no longer accepted". Names no allowed list. | [KDP, Paperback Fonts](https://kdp.amazon.com/en_US/help/topic/G202145450), accessed 2026-11-18 |
| Line width and grey fill | "give the lines a minimum thickness/weight of 0.75 point or 0.01\" (0.3 mm)"; a 10% minimum grayscale fill is a recommendation. No language may imply a bundled set. | [KDP, Save Your Manuscript File](https://kdp.amazon.com/en_US/help/topic/G202145060), accessed 2026-12-16 |
| Blank pages | No more than 4 consecutive blank pages at the beginning or middle, and 10 at the end. The 2018 Manuscript Guide PDF says 2 and 10; the live page is used. | [KDP, Fix Paperback and Hardcover Formatting Issues](https://kdp.amazon.com/en_US/help/topic/G201834260), accessed 2026-12-16 |
| Page count and names | The page count is rounded up to an even number if necessary. The interior and cover must match the title and author entered at title setup. | Same page, accessed 2026-12-16 |
| Title and subtitle | Together fewer than 200 characters. The title field holds only the title as on the cover. | [KDP, Metadata Guidelines for Books](https://kdp.amazon.com/en_US/help/topic/G201097560), accessed 2026-11-18 |
| Keywords | Up to seven keywords or short phrases. Do not repeat the title or category words, claim quality or time ("best", "new"), or use a brand or plural and spacing variants (suggestions drop title words; the owner's own keywords are not filtered). The page names a "character limit in the text field" but gives no number, so `config.toml` holds none. The two KDP pages disagree on phrase length (2-3 words vs single words). | [KDP, Make Your Book More Discoverable with Keywords](https://kdp.amazon.com/en_US/help/topic/G201298500), accessed 2026-11-18 and 2026-12-06 |
| Description | 4,000 characters at most; HTML tags count. Tags: br, p, b, em, i, u, h4 to h6, ol, ul, li (not h1 to h3). Not accepted: Unicode emojis, web addresses, prices, reviews, time-sensitive words, spoilers; double spaces collapse. | [KDP, Write a Book Description](https://kdp.amazon.com/en_US/help/topic/G201189630), accessed 2026-12-06 |
| Categories | 3 categories per book, chosen for the primary marketplace; they must describe the book ("We do not tolerate categorization that misleads readers"); KDP may remove or change an unrelated one. Changed through Edit details; up to 72 hours to show. The page names no category paths. | [KDP, KDP Categories](https://kdp.amazon.com/en_US/help/topic/G200652170), accessed 2026-11-22 |
| Google Trends API | Alpha, by application only; no GA or pricing announced | [PPC Land](https://ppc.land/google-opens-alpha-testing-for-new-trends-api-targeting-developers-and-journalists/) |

## 7. v1 acceptance criteria

**M1 (CLI, end of Phase 3):**
1. Build one **80–100-page, 6×9", white-paper word search on an evergreen theme** (the owner picks it, e.g. camping or birds) with the CLI. Each puzzle has its own sub-theme.
2. `interior.pdf` and `cover.pdf` pass the **KDP Print Previewer** as a draft. Don't publish yet, because creating a draft may use up a creation slot (open question 2). The book may be published later if the theme is still timely. The owner states (2026-12-07) that they approved the Print Previewer for every published book. A changed file or a new trim needs a new approval.
3. `listing.md`, `disclosure.md` and `provenance.json` are produced, and the disclosure answers match the provenance.
4. The same `book.json` rebuilds a byte-identical PDF. **Partly met:** a rebuild from the database is byte-identical; `book.json` cannot be re-imported yet.

**M2 (Claude Code path and review UI, end of Phase 4):** Claude Code takes a niche to a book ready to upload through the CLI (ADR 0013), and the web page lets the owner review the book and follow the upload checklist. The owner can still type lists or paste a reply on the web page.

## 8. Open questions

1. Can we get Google Trends API alpha access, or do we stay on CSV import?
2. Does a saved KDP draft count toward a weekly *creation* limit? Partly closed 2026-11-21: KDP's Create a Book page says the *submission* limit is counted at first submission, including titles saved as drafts, so a draft uses no submission slot until it is submitted. The page does not say what counts toward the separate creation limit, so that part stays open.
3. ~~Cover art source~~ Closed: type-only covers, Claude-drawn vector art (ADR 0020) and the owner's own artwork (FR-43).
4. ~~Margin and gutter values~~ Closed 2026-11-18: copied into `config.toml` from KDP's page (§6). Only the 24–300-page gutter rows are in config.
5. ~~Do puzzle books count as low-content?~~ Closed 2026-11-21 for the box: KDP's Low-Content Books page (help topic GGE5T76TWKA85DJM, accessed 2026-11-21, REFERENCES [28]) says low-content "does not typically include activity books, such as puzzle books", and its examples table lists puzzle books under "Not Generally Low-Content". So leaving the box unticked on book 1 was consistent with the page. The page also says "there can be exceptions", so the owner checks the box wording at upload. **Still open:** what this means for the ISBN choice (the page was not read for it).
6. Printing cost against page count, which sets the minimum price. Partly read 2026-11-24 for ADR 0021 (REFERENCES [53]: black-ink 6×9 paperbacks of 24 to 110 pages cost a fixed 2.30 USD). The minimum price is still open.
7. ~~Trademark and profanity lists~~ Closed 2026-11-18 for word lists (FR-31): profanity from better-profanity plus an owner file (ADR 0009); trademarks from an owner file that starts with a few brands. Listing keywords and terms go through the same screens (`listing/templates.py`); FR-52's warning about claim words is in the pre-flight panel (FR-54).
8. ~~Fonts~~ Closed 2026-11-18: Atkinson Hyperlegible Regular and Bold (SIL OFL 1.1, Braille Institute), bundled with their licence in `assets/fonts/`. KDP names no allowed fonts, so the Print Previewer at M1 is the real test.
