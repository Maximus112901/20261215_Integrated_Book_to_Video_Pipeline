# Backlog: Puzzle Book Factory

Ideas and later work that are not ordered. The ordered work is in [ROADMAP.md](../../docs/ROADMAP.md). Nothing here is built.

## Phase 6: Growth (pick by results)

- **Requirements:** FR-11 (multi-section books), FR-23, FR-72.
- **Candidates:**
  - **Sudoku plugin:** needs no themed content, so it's the cheapest second type.
  - **Crossword plugin:** word + clue content, plus a grid-fitting algorithm.
  - **Multi-puzzle books:** e.g. word search + crossword + sudoku, as in the transcript.
  - **Hardcover editions** of proven sellers: now ordered as [ROADMAP](../../docs/ROADMAP.md#runs-c-to-f) K2.
  - **Large-print 8.5×11 variants** of proven themes. The first large print edition is [HISTORY](../../docs/HISTORY.md#book-runs-1-2-and-7) B4.
  - **New book from this one:** copy a book's settings and cover choices; series support (KDP's Details page has a series field). The series name in the upload checklist is ROADMAP B1 and B2. The 2026-12-05 research [112] also suggests numbered volumes with matching titles.
  - **KDP sales-report import**, to rank niches by real sales.
  - **Google Trends API adapter**, if alpha access is granted.
  - **Direct chatbot API client:** a **Decision** (ADR 0008 says no external calls in v1). Claude Code through the CLI (ADR 0013) already removes most of the copy-paste round trip, so this is no longer the only way; it would still let the app itself call a model. It needs an API key in `.env`, cost limits, and a provenance record per call.
  - **Chatbot-made text art** (after M1): a **Decision**. It needs a new content kind through `content/llm.py`, a reply check for size and characters, and an ADR, because it makes the images disclosure "yes" (KDP: AI-generated even after edits). Code-drawn ornaments (3c) need none of this.

## Angle and positioning ideas (from a secondary video transcript, 2026-11-24, [49]; none built)

The combination score and `--niche` link are built (ADR 0014 amendment). The same source names other ways to get a unique angle and other levers; none of its figures are used.

- **Niche down by audience:** the same puzzle for a specific reader (seniors, large print). Ties to the large-print 8.5×11 items above; needs trim values in `config.toml` and a 7 pt check.
- **New method or format:** a different puzzle type for a topic that sells (the transcript's example is train-track logic puzzles). It is a new puzzle plugin; Sudoku and Crossword above are the nearest.
- **Shotgun first, then a series:** publish a few distinct books, then build a series around the one that sells. Ties to "New book from this one" above; the weekly quota limits how fast.
- **Price review for a better book:** the source argues a clearly better book can be priced above page one. The tool has no price field; the owner decides in KDP. A royalty check is [ROADMAP](../../docs/ROADMAP.md#runs-c-to-f) K1.
- **Discovery scans stored over time** (Step 0 of the `research` skill is chat-only): a Decision, because it is a new stored format and touches the Amazon terms question in ADR 0014.
- **Outside the tool:** organic social media and TikTok Shop.

## Niche ideas to brainstorm (Claude's suggestions from the 2026-11-27 Puzzles & Games charts; untested)

If a suggestion's wording reaches a title or sub-theme, the text disclosure answer is yes.

| Combination | Variant | Chart basis (BS = Best Sellers, NR = New Releases) | State |
|---|---|---|---|
| Space murder mystery word search | Missing word + meta finale (built) | BS #2-4, #7; NR #8 | Checked 2026-11-27: score 0.30, 4 ranked books all 50k-200k; Claude advised against it |
| Weird facts word search | Hidden message or fill-in-the-blank | BS #1, #6; NR #7 | Checked 2026-11-27: score 0.21, lowest of 5; 3 ranked books, 1 under 200k; Claude advised against it |
| Space trivia word search | Clue list | NR #8; BS #1, #6 | Not checked |
| Kids space jokes word search | Hidden punchline | BS #5; NR #8 | Not checked |
| Couples murder mystery word search | Shared story book | NR #5; BS #2-4 | Not checked |
| Christmas murder mystery or advent calendar word search | 24 puzzles | NR #2, #3, #5, #6, #9 | Not checked; Christmas 2027; owner saw it as already listed |
| Fun facts / kids jokes word search | Hidden message | BS #1, #5, #6; NR #7 | Not checked |

Word search variants, least change first (only the missing word and meta finale are built):

1. Hidden message in the leftover cells (the case file without its missing word).
2. Missing word (built, `casefile`).
3. No-list mode: only a theme and a word count.
4. Scrambled word list.
5. Clue or trivia list: solvers find the answers.
6. Fill-in-the-blank passage whose blanks are the words.
7. Meta finale, one letter per puzzle (built, story layer).
8. Shape grid (rocket, star).
9. Number-coded message in the leftover letters.

### From the 2026-12-05 research notes (secondary, estimated figures [113]; untested)

- **Large print Bible word search:** the note rates competition low to medium, with Christmas and Easter peaks.
- **Hobby themes** (quilting, dog breeds, gardening, golf): the note reports few competitors for narrow ones.
- **Nostalgia themes** (70s, 80s, 90s), possibly with a "classic crime TV" mystery angle.
- **Large print word scramble for seniors**, and **number search or Kakuro for seniors**: new puzzle types.
- **Logic grid mysteries** (who, with what, where): rated low competition; harder to make.
- **YouTube:** the note judges solve-the-case books and cryptograms the best fit for long videos (its judgement, not measured).

## Random niche pairs

The pairs and their verdicts are in [research/pairs.md](../research/pairs.md). `research pairs` adds new ones (ADR 0039).

## Story layer leftovers (see the [Story layer](../../docs/BACKLOG.md#story-layer-case-files) in the roadmap)

- **Other story themes (future session, owner 2026-11-22):** a spy-mission pack (city, gadget, intercepted message, double agent, final codeword) to prove a theme needs no code change, and moving the case-page wording (headings, how-to, captions) out of code into the story pack. The wording half is built (`cruise.v3` and an optional `[pages]` section in `StoryPack`, ADR 0021); the spy pack stays here. Also here: interactive pages (evidence log, suspect notebook, tear-out accusation slip).
- **Outline follow-ups (ADR 0031, not built):** a printed thread line on each reveal page; a check that each culprit is named early; a check that a reveal does not give away the payoff.
- **Large print 8.5×11** for the case-file line: the three rival books are 6×9 and the general word-search best sellers are large print. Now ordered as [HISTORY](../../docs/HISTORY.md#book-runs-1-2-and-7) B4.
- **Rework Cozy Cruise and the historical book to the ghost dog standard (video needs list, 2026-12-07):** the same puzzle quality and Detective Auburn Curls branding. Keep the existing cases and culprits unless the owner says otherwise. Each rework is a new edition with its own slug (owner, 2026-12-07). It uses a weekly slot, and the similarity warning is shown. The half and half video split ([HISTORY](../../docs/HISTORY.md#book-runs-1-2-and-7) V2) applies to each one.
  - **Open:** the list also asks for "one culprit choice per case with page-jump endings, score page". Neither is built, and the ghost dog book does not have them. Ask what this means before a plan. A new page feature is a Decision that amends ADR 0019.
  - **Check:** the historical book uses pack `eras.v1`, which names no character. `eras.v2` and `eras.v3` name Auburn Curls. Check whether its saved cases can move to one of them.
- **Chapter difficulty ramp:** easy to hard directions across the 6 mysteries (`DIRECTIONS_BY_DIFFICULTY` already exists).
- **Notebook pages:** turn the blank Notes pages into an evidence log (case, place, culprit, letter).
- **Cipher shift:** later mysteries shift the hidden clue by a key printed on the page.
- **Read the rivals' 1 to 3 star reviews** (Kill Grid, Murder Among the Stacks, The Killer Never Checked In): the owner screenshots them for the `research` skill. This is the evidence for what buyers miss; today the differences above are our reading of the listings only.

- **Colour interior for story books (owner idea, 2026-11-22; a Decision):** brown envelopes, red underlines and a real wood table in true colour. The desk scene is drawn in greys from `core/scene/palette.py` so a colour palette could replace them. Colour means KDP's colour interior: a higher print cost per copy, a different spine factor and cover size, and a royalty change, none of which the tool stores. Needs KDP's help pages opened first (research.md), config values, a per-book ink choice and an ADR.

## Phase 4 leftovers (not ordered)

Step numbers are from the earlier roadmap. Steps 10 and 11 are now [HISTORY](../../docs/HISTORY.md#book-runs-1-2-and-7) B2 (built) and [ROADMAP](../../docs/ROADMAP.md#runs-c-to-f) B5.

- **8a. Decision: per-book words per puzzle** (today 15, fixed in the plugin) and `max_word_repeats`. Needs a Book column, a migration, an ADR and a check that the words fit the grid and page.
- **12. Decision: owner-pasted reference text in prompts.** Changes the prompt rule, so it needs an ADR and research: size cap, untrusted input, provenance record, no personal data, vocabulary only, disclosure still "yes".
- **14. Rest of Phase 4:** `theme_ideas` (ADR 0012) and niche linking (ADR 0011) only where the CLI path needs them. Thumbnails, niche screens and single-puzzle regenerate only if the owner asks.
- **14a. Tweak/Slice: a `resize` CLI command** over `resize_book`, today only on the web page.
- **15. Cover renderer C3 (ADR 0015):** PNGs for listings from the same templates.
- Delete or reorder a saved list. First decide what deleting a pasted list does to its provenance events: removing the evidence must not turn the disclosure into "no" while AI text is still printed.
- Ornament size (10 pt) into `[layout]`; move the tests to `httpx2` when FastAPI's docs do.

## Cover leftovers

Goal behind A5 and A6 (owner, 2026-11-28): better cover art and design, case pictures as real scenes, and one strong main character on the cover and in the scenes. Moved here from the roadmap on 2026-12-06. A5 (the character on the cover) went back to the [roadmap](../../docs/ROADMAP.md#runs-c-to-f) on 2026-12-07.

- **A6. Scene grey palette** (owner, 2026-12-05): make neighbouring shapes in scenes stand apart more. In the ghost dog scenes her hair merges with a door of the same grey. Not started; the region tracer ([ADR 0033](decisions/0033-region-greys-for-case-scenes.md)) is the starting point.
- Back-cover motif for the `full` template: repeat one object of the front composition on the back, clear of the blurb and barcode area (ADR 0028 keeps a plain field back).
- Redraw an older book in the flat style: only `designs/historical_murder_mystery_word_search` sets `style = "flat"`; the owner chooses after seeing a scratch cover.
- Re-export the cruise book's cover with the new `pop` art (`designs/cozy-cruise`, drawn 2026-11-24, looked at on a scratch build only). The real `out/cozy_cruise_...` still holds the old `story` cover until the owner chooses to re-export.
- Art and a `designs/<slug>/` folder for another theme (for example camping), on the `story` template. Dropped from the cover order by the owner on 2026-11-22 because the current theme is already researched; return to it when a second theme is chosen.

## Seasonal planning

- Holiday books must be live before demand peaks. `seasonal.py` (not built) would store a **lead time in config** (not hard-coded) and show a "build by" date for each event.
- With only 2 paperback slots a week, plan seasonal slots **weeks ahead**. The planned queue (Phase 5) would reserve them first.
- Until Phase 5 exists, keep a simple list of upcoming events and their build-by dates by hand. Christmas 2027 books need their build-by date set before the source's publish-by date below.
- **Publish-by dates suggested by the 2026-12-05 research** ([113], a source estimate, about six weeks before each peak):

| Window | Peak | Publish by | Suggested book |
|---|---|---|---|
| Easter | Feb to Apr 2027 | mid January 2027 | Large print Bible word search |
| Mother's Day | Apr to May 2027 | mid March 2027 | Large print cozy mystery word search |
| Father's Day | Jun 2027 | mid April 2027 | True crime cryptograms |
| Summer and travel | May to Aug 2027 | mid March 2027 | Kid detective easy word search |
| Halloween | Sep to Oct 2027 | mid July 2027 | Spooky murder mystery word search |
| Christmas | Oct to Dec 2027 | late August 2027 | Solve-the-case gift edition |
