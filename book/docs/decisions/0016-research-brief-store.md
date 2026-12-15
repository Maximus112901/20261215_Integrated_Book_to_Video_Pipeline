# ADR 0016: Research brief table and prompt gate

Status: accepted (owner chose the append-only table and approved the plan on 2026-11-21). Date: 2026-11-21. Builds ADR 0013 ("Research before content"); it changes no rule of that ADR.

> **Amended by [ADR 0039](0039-research-in-claude-ai.md) (2026-12-07):** the **Hooks** rule below changed. The code gate is unchanged.

## Context
ADR 0013 says a book gets no prompt until it has a stored research brief, and that the brief carries the search queries, at least 3 distinct source URLs, an access date and the vocabulary taken from them. A stored brief needs a place in the database. The six-file export folder is not for it, and a file beside the database would be a second data store. A new table needs schema version 3 and a migration, which is why this is a Decision.

## Decision
- **Table `researchbrief`**, append-only like `provenanceevent` and `nameevent` (triggers refuse UPDATE and DELETE). Columns: `book_id`, `queries` (JSON list), `sources` (JSON list of URLs), `accessed_on` (ISO date), `vocabulary` (JSON list), `model` (the writer's self-reported name, as for replies), `created_at`. A corrected brief is a new row; the **latest row** is the one the gate uses and the prompt carries. Migration 2 to 3 only adds the table, its index and the triggers (same backup-first path as ADR 0011).
- **Brief validation** (`content/research.py`, pure, then one write function). Nothing is repaired; every problem is listed.
  - Queries: 1 to `research_max_queries`, one line each, at most `research_max_query_chars`. A query is refused if it contains the book's author name, any `@`, a URL, or a term from `research_forbidden_terms` in config (owner email, account names). A query must share at least one word of 3 or more letters with the book's theme, so it is about the niche. This is text matching: it lowers a slip, it does not prove a query is clean.
  - Sources: `http` or `https` URLs, no user or password part, at least `research_min_sources` (3) that differ after folding case, dropping the fragment and a trailing slash.
  - Access date: an ISO date, not in the future.
  - Vocabulary: `research_min_vocabulary` to `research_max_vocabulary` entries, each 1 to 3 words of letters, spaces, hyphens or apostrophes, at most `max_subtheme_chars` long, different after folding, and passing the trademark and profanity screens. The shape is what keeps copied prose out (below) and leaves no room for an instruction.
- **Gate in `content/llm.py`.** `book_prompt`, `render_subthemes_prompt`, `check_reply` and `save_reply` need the book's latest brief and raise `BriefMissing` (a `ValueError`, so the CLI and the web page show it) when there is none. The message says "run research first". A human-only book is refused before the brief is looked at, as before.
- **Templates.** `words.v3` and `subthemes.v2` add a `$reference` block with the brief's vocabulary, so the stored prompt, and with it the provenance record, contains the research. `words.v2` and `subthemes.v1` stay as they were so old hashes stay true. (ADR 0013 called these v2 and v2; `words.v2` was already taken by the spare-words template.)
- **CLI.** `research-brief --book <slug>` shows the latest brief. With `--file` (or `-`) and `--chatbot` it checks and saves one from a JSON object `{"queries", "sources", "accessed_on", "vocabulary"}`, parsed strictly like a reply. `status` names a missing brief as the next step.
- **Hooks.** A PostToolUse hook on `WebSearch` and `WebFetch` writes a per-session marker and appends each query or URL to a session log. The existing PreToolUse guard denies `puzzlebook prompt`, `subthemes-prompt`, `save-reply` and `save-subthemes` run by an agent whose session has no marker. `--db` does not exempt these.
- **Web page.** It stays frozen (ADR 0013). Its prompt buttons now show "run research first" for a book with no brief; the owner can ask Claude Code to save one. This is a deliberate narrowing of the fallback paste, not an oversight.

## Alternatives rejected
- **A JSON column on `book`:** overwritable, no history of what was searched.
- **A file under `out/<slug>/` or beside the database:** breaks the six-file rule or adds a second store.
- **A gate that only the CLI applies:** the web page would still render prompts with no research.
- **Checking that queries are "clean" by an allow-list of words:** it would reject honest niche terms; a deny-list plus the theme-word check is the smaller step.

## Trade-off accepted
- The query check and the hooks are text matching, not a boundary (ADR 0013).
- The gate proves a brief exists and has the right shape, not that its vocabulary came from the pages listed or that Claude used it. The owner reads the brief with `research-brief`.
- A brief of up to `research_max_vocabulary` words is part of every prompt, so prompts get longer.
- The web fallback cannot make a prompt for a book that has no brief.
- Hook input fields for a subagent's search (whether it carries the parent's `session_id`) were not confirmed against the hooks page in this session; see Gaps.

## Sources and gaps
[36] Claude Code, "Data usage," read 2026-11-21: no revision date; it does not mention WebSearch or name a search provider; for WebFetch it says only the hostname goes to `api.anthropic.com` for a blocklist check. So **the terms of the search provider behind WebSearch are still unread**, and the niche term going to an unnamed provider is an accepted risk, audited by the stored query list. [37] U.S. Copyright Office, Circular 33 "Works Not Protected by Copyright," read 2026-11-21 from the saved PDF's text (the fetch agent could not read it): "Words and short phrases, such as names, titles, and slogans, are uncopyrightable because they contain an insufficient amount of authorship"; "there is no copyrightable authorship in a mere listing of ingredients"; selection and arrangement can be protected for that specific content. That supports taking single words and short phrases and not curated lists or prose, which is why the vocabulary shape is limited to 3 words. Gaps: US law only, a circular and not a statute or a ruling, no revision date on the page (PDF metadata 2021-03-26), and nothing on KDP's own rule for freely available content beyond ADR 0013's reading.
