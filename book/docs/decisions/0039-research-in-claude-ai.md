# ADR 0039: Research in claude.ai, pasted back, and a niche pair engine

Status: accepted (owner, 2026-12-07: Claude Code research kept as the fallback; themes and ledger tracked in git). Built the same day. Date: 2026-12-07. Amends ADR 0013, 0016 and 0022.

## Context
Claude Code does the research today: it reads the owner's screenshots and saved pages, and it searches the web for a book's vocabulary. The owner wants that work done in claude.ai and pasted back (roadmap R1). The owner also wants niche pairs to be the main source of ideas (R2). The first pair draw was done by hand in a chat and nothing stops a later draw from repeating it.

A hook refuses `prompt` and `save-reply` in a session with no web search, even when the book has a stored brief. That rule assumes the session did the research.

## Decision
**R1, claude.ai research**
- `research prompt brief|snapshot|themes` prints a fixed, versioned prompt with its reply schema. `content/llm.py` renders it. It holds the theme or keyword, the limits from `config.toml` and the rules. It holds no owner detail and no listing data. A human-only book gets no brief prompt.
- The owner runs the prompt in claude.ai and carries the reply back. Nothing drives the browser. The app still makes no network call (ADR 0008).
- The reply goes through a checked door: `research-brief --chatbot` for a brief, `research import` for a snapshot. Nothing is repaired.
- Claude Code's own research stays as the fallback.
- **Hook rule.** `prompt`, `subthemes-prompt`, `save-reply`, `save-subthemes`, `case-prompt` and `save-cases` no longer need a search in the session. The code gate in `content/llm.py` still refuses a book with no stored brief. The hook now guards the brief itself: it refuses an agent's `research-brief --file` save in a session with no search, unless `--chatbot` names claude.ai.
- Model text stays `llm`. The disclosure rule does not change.

**R2, niche pair engine**
- claude.ai reads the owner's chart screenshots and returns themes: a theme of 1 to 3 words, the chart, the category, the position and the capture date. The schema has no field for a title, price, author or ASIN, and rejects extra keys. Themes pass the trademark and profanity screens. The profanity screen flags the word "murder", so the brief and themes prompts ask for "crime" or "mystery" instead.
- `research themes --file --chatbot` checks a reply and stores one file per reply under `research/themes/`. The file records the writer, the prompt template and hashes, and the reply's hash. It does not keep the raw reply, because prose around the JSON could hold book titles.
- `research pairs` draws new pairs from all stored themes with a seed, and appends them to the ledger `research/pairs.md`. A pair is drawn once, in either order. One draw uses a theme once. The same themes, ledger and seed give the same pairs.
- The ledger also holds the verdict and the search check, which are filled in by hand. The tool appends rows and never rewrites one. It refuses a ledger it cannot read.
- Themes are idea notes, not book content, so they write no database event. If a theme's wording reaches a title or a list, the text answer is already "yes".

No new dependency, database table, migration or app network call.

## Alternatives rejected
- **Claude Code drives claude.ai in a browser:** `CLAUDE.md` forbids scripted driving of a chatbot's page.
- **Remove the research hook with no replacement:** an agent could then save a brief from stock knowledge.
- **Keep the hook and search again each session:** the brief would be researched twice, and the second search would prove nothing about the stored brief.
- **Themes in the database** (`NameEvent`, ADR 0011): append-only evidence, but it needs database writes for notes that are never printed.
- **Pair by judgement, not at random:** closer to what [132] found, but it repeats the model's habits. The draw is random and the verdict is the judgement.
- **A web page for pasting:** the web scope stays frozen (FR-90).

## Trade-off accepted
- Nothing proves claude.ai searched. The help page says it searches when a topic benefits from it [129], and the new experience has no switch. The prompt asks for a search, and the owner reads the brief.
- A source URL in a reply may not exist. [131] found 3% to 13% of citation URLs from search-enabled models hallucinated. The app checks the URL's shape only, because it makes no network call.
- A model can misread a position or a number in a screenshot. [133] found weak reading of measurement values. The owner checks the draft against the screenshot.
- The hook is text matching. Naming claude.ai on a brief that Claude Code wrote gets past it.
- Screenshots now go to claude.ai chats. They are used for training if the account allows it [130]. The owner should check the setting. Amazon's terms risk of ADR 0014 stays, and themes are now kept over time. This record does not claim that is permitted.
- Random pairs are mostly weak. Claude judged four of the first eight workable or better, and none has been tested against the market.

## Sources and gaps
[129] claude.ai web search, [130] consumer training setting, [131] citation URL hallucination (preprint), [132] atypical combinations, [133] visual reading (preprint). All read 2026-12-07 through a fetch agent. [131] to [133] were read as abstracts only.

Gaps: [130] does not mention uploaded images, so their treatment is not confirmed. [132] studies scientific papers, so it is a loose analogue, and it argues against purely random pairing: the strongest work was mostly conventional with a small unusual part. [133] is about measuring instruments, not chart pages. No source supports that a niche pair sells.
