# ADR 0022: Niche discovery loop from owner-saved Amazon pages

Status: accepted (owner, 2026-11-27, after a question-by-question walk-through: full facts stored, local parsing allowed, titles and figures in the ideas prompt, no sales estimate until calibrated, report file only, `beautifulsoup4` added, the terms risk accepted). Scaled back and built the same day: see the amendment. Date: 2026-11-27.

> **Read the amendment at the end first.** The owner scaled this back the same day: no new tables, no migration, no new dependency, nothing stored.

> **Amended by [ADR 0039](0039-research-in-claude-ai.md) (2026-12-07):** chart themes read in claude.ai are now stored and paired.

## Context
The research step (ADR 0014) starts from keywords the owner already has, and reads screenshots into bands. Its Step 0 "Discover" reads chart pages in chat and stores nothing. The owner wants research to start from the market: read Best Sellers and Hot New Releases, compare them with what the factory has made or researched, suggest keywords and combinations, check those, and repeat until one is worth `new-book --niche` (FR-4, FR-5). This covers all KDP print books, not only puzzle books.

That needs exact listing facts stored over time, a parser and new tables.

## Decision
- **The owner saves pages by hand; nothing fetches them.** Ctrl+S in an ordinary browser, into `research/inbox/` (gitignored). No Playwright, no browser extension, no paging, no scheduled pull, no network call. ADR 0008 stands unchanged.
- **Import after the save is automatic.** `research ingest` finds new files by sha256, classifies each (chart, search, product, unknown), parses it into strict Pydantic models and stores the facts. A field that cannot be read is `null` plus a reported problem. A page that does not match its expected shape is refused, never half-read. Saved HTML is untrusted input: it is parsed, never rendered or executed, and nothing it links to is loaded.
- **The loop.** Rounds of: ingest charts, compare (momentum, overlap with our niches and books, free slots), ask Claude Code for candidates, shortlist at most 5, the owner saves those searches, ingest, then a verdict per candidate: START, DIG DEEPER or DROP. A round may end with no START.
- **Stored per listing:** ASIN, title, format, list price, stars, review count, chart or search position, sponsored flag, release or publication date, and from product pages exact BSR, category ranks, page count and an independent-publisher yes or no. **Not stored:** descriptions, author or publisher names, images, review text, raw HTML.
- **Personal-data rule.** A saved page holds the owner's account name, delivery location and cart. Parsers select listing elements only. No raw HTML is stored, logged or put in a prompt. Test fixtures are cut down and scrubbed by hand.
- **Schema v6**, add-only, through `core/migrations.py` (ADR 0011: backup first, no downgrade):
  - `capture`: file sha256 (unique), page kind, saved-on date, category path, `keyword_key`, round number.
  - `chartentry`: capture, list kind, position, ASIN and the listing facts the card shows.
  - `listing`: capture, ASIN and the search or product facts above.
  - `candidate`: `keyword`, `keyword_key`, parent keywords, round, source (`llm` or `human`), name event, status (suggested, checked, dropped, picked), reason.
  - `ALTER TABLE niche ADD COLUMN book_kind` (puzzle, low-content, nonfiction, fiction; NULL on old rows).
- **AI candidates enter through `content/llm.py`** as `NameEvent(kind="niches")`. The reply is strict JSON; each candidate cites at least two stored chart entries. Unknown IDs, numbers not in the facts, trademarks and a duplicate of a book already made are rejected. Candidates are chatbot-made names and follow ADR 0012's disclosure rule. A candidate typed by the owner is `human`.
- **Scores are deterministic.** AI text never changes a score. Weights and thresholds live in `config.toml` `[research]`, marked "owner heuristic, no source". **No sales estimate** is shown: exact rank only, until the owner's own KDP sales can check a conversion (FR-72; adding one needs an amendment). The report labels each value Fact or AI, and states a confidence level.
- **Screenshot snapshots keep working** through the ADR 0014 path.
- **New dependency:** `beautifulsoup4` (MIT [54]) with Python's built-in `html.parser` backend [54], [55].
- **Output is the CLI and a report file** under `out/research/` (Markdown and HTML). No new web pages; the web scope (FR-90) stays frozen.

## Rule changes this needs
Approving this record means approving these; the files change in the Slice that first needs each.
1. **`CLAUDE.md`, "no scraping of Amazon results".** A program that reads listing data out of saved result pages can fairly be called scraping them. New wording: no automated access to Amazon and no scripted fetching; pages the owner saved by hand may be parsed locally.
2. **`CLAUDE.md`, "Prompts hold no personal data: the niche, the content spec and the rules only".** The ideas prompt also carries chart facts (other books' titles and figures) and our own keywords, statuses and book kinds. Personal data stays excluded.
3. **ADR 0014's narrow snapshot** no longer limits what is stored from saved pages; its rejection of a sales estimate stands. The `research` skill's rule against recording titles, prices and ASINs applies to the screenshot path only.

## Alternatives rejected
- **Playwright or another scripted browser:** the terms exclude robots [29], the project forbids it, and the owner's KDP account is an Amazon account.
- **Keepa or another paid data provider:** a recurring cost and an outbound call. It can return as its own Decision.
- **Amazon's product API:** it is reported to need recent affiliate sales (seen only in search results; not opened, so not cited).
- **Keep the narrow snapshot and read saved pages into bands:** far less exposed under [29] and no migration, but no momentum between rounds (no ASIN or title to match), no price signal and no evidence a candidate can cite. This is the fallback if the terms risk below is not accepted.
- **`lxml` or `html5lib`:** `lxml` is faster, which the library's page recommends [54], at the cost of a C dependency; speed does not matter at a few files per round. `html5lib` is very slow and one more dependency [54].
- **`html.parser` alone:** no new dependency, but it is a handler interface that does not check that end tags match [55], so element lookup would be our own code.

## Trade-off accepted
- **A larger terms risk than ADR 0014.** Amazon's license excludes "any collection and use of any product listings, descriptions, or prices" and "any use of data mining, robots, or similar data gathering and extraction tools", and limits use to personal and non-commercial [29]. ADR 0014 kept no listing data to lower exposure under the first phrase. This design keeps titles, prices and ASINs, and runs an extraction program over saved pages, which the second phrase may cover even though it never contacts Amazon. **This record does not claim it is permitted.**
- Other books' titles and figures go to Anthropic in the ideas prompt.
- Amazon can change its markup at any time, and the parsers then need work.
- More owner time per round than a paid tool, and charts are only as fresh as the last save.
- The scores predict nothing until compared with real sales.

## Sources and gaps
Details in [REFERENCES.md](../REFERENCES.md).
- [29] Amazon Conditions of Use: owner-supplied text read on 2026-11-21, not re-opened for this record.
- [54] Beautiful Soup documentation and PyPI page; [55] Python `html.parser`; [56] WHATWG HTML parsing. Opened 2026-11-27 through a fetch agent.
- [56] defines how browsers must parse HTML, errors included. No page opened says `html.parser` follows it, and [54] says parsers can build different trees from invalid documents. The parser choice is pinned for that reason, and real saved pages are the test.
- No research paper bears on this choice.
- The PyPI page text read lists no runtime dependencies, only extras; check what `uv` actually installs when adding it.
- **Not verified:** that a saved chart page contains all 50 entries (items may load on scroll), which fields survive Ctrl+S, or any selector. Phase 1 starts by checking real saved pages.
- No source supports any weight, threshold or momentum rule; [50] says rank gives no conversion to sales.

## Amendment, 2026-11-27 (scaled back by the owner; built)
The owner asked for a simpler workflow first: the top 10 of the two chart pages is enough to suggest ideas.
- **Built:** `research charts --folder` (`research/charts.py`) reads saved Best Sellers and New Releases pages and prints position, format, review count and title for the first `chart_top` entries, then our books and researched keywords. Star ratings are read but not printed. Price, author and ASIN are not read. Claude suggests ideas in chat from that output; the owner checks a chosen one with the ADR 0014 screenshots.
- **Dropped for now:** every new table and schema v6, `book_kind`, `beautifulsoup4` (the parser uses the standard library's `html.parser` [55]), the ideas prompt through `content/llm.py`, rounds and momentum, new scores and verdicts, product and search page parsers, the new report. Any of these returns as its own change; the stored ones need this record amended again.
- **Rule changes:** only the first (`CLAUDE.md`: pages saved by hand may be read locally) and the `research` skill, which may now show chart titles. The prompt rule is unchanged because no prompt is rendered. ADR 0014's snapshot stays as it is.
- **Disclosure:** chat suggestions leave no provenance record. If a suggestion's wording ends up in a title or sub-theme, the text answer is yes.
- **Terms risk:** smaller than described above, since nothing is stored and no price or ASIN is read, but titles are still extracted and sent to Anthropic [29]. The earlier acceptance covers it.
- **Parser limit:** it depends on Amazon's current class names, taken from two real pages saved on 2026-11-27. A layout change makes it refuse the page or report missing details.

## Amendment, 2026-11-27 (second: search page reader; built)
- **Built at the owner's request:** `research search --page --out` (`research/search.py`) reads one saved search results page and writes a draft of the ADR 0014 snapshot: keyword, result count, and per card a sponsored flag, review band and age band. The owner still reviews it and stores it with `research import`.
- **Not read into the output:** titles, prices, authors and ASINs. Nothing new is stored, so the snapshot schema, the database and the rule changes above are unchanged. No dependency.
- **Left null:** Best Sellers Rank, page count and publisher (product pages, which have no parser), cover style and low effort (judgements), and autocomplete.
- **Limit:** checked against one real page saved on 2026-11-27, which had no sponsored card; advert detection is tested only on a hand-made page.
