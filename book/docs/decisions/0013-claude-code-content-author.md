# ADR 0013: Claude Code as an approved content author

Status: accepted (owner answered the four open questions and approved on 2026-11-21: `--db` exemption kept, gate of 3 or more URLs, text "yes" accepted, query log kept). Date: 2026-11-21. Amends ADR-7.

> **Amended by [ADR 0039](0039-research-in-claude-ai.md) (2026-12-07):** research may be done in claude.ai, and the hook now guards the saving of a brief, not the prompts.

## Context
Book 1 is published. The owner already pays for Claude and wants it to write the lists instead of carrying prompts to a free chatbot by hand (ADR-7), to save tokens and steps. Claude Code runs the project's own CLI, so the round trip can be `prompt`, write a reply file, `check-reply`, `save-reply`. Most of that exists in `cli.py` and `content/llm.py`. The sub-theme names have no CLI commands yet (ADR 0012 added them to the web page only).

The app still makes no network call (ADR 0008): Claude Code is the owner's tool, in the same place a browser chatbot was. What changes is **who carries the reply** and **whether the provenance model name can be trusted**. Today the model name is what the owner reports. An agent is both the author and the one that saves, so a mistake or a shortcut would not be caught by a second pair of eyes. The danger the project guards against is a pasted item recorded as `human` (`CLAUDE.md`, ADR-4).

## Decision
- **Claude Code is an approved author.** Its replies enter only through `content/llm.py` (same strict JSON, same screens, nothing repaired). They are recorded `source="llm"`, so the text disclosure is "yes" as before. Nothing in the disclosure rule changes.
- **Model name format:** `Claude Code (<model id>)`, for example `Claude Code (claude-sonnet-5-5)`. It is a normal chatbot name under the 40-character limit. The agent states its own model id; the app cannot verify it (as today).
- **The agent never uses the hand-typed door** for content it wrote. A PreToolUse hook in `.claude/hooks/guard_commands.py` denies `puzzlebook type-list` run by an agent when the command has no `--db` option, which means the owner's real database. With `--db` (a scratch database, as the `run-app` skill uses) it is allowed. `edit-list` is allowed, because an edit keeps the first draft as `llm`. The owner can still type lists by hand in a terminal or on the web page: the hook sees agent calls only.
- **The agent does not fill the web page's typed-list form** for content it wrote. The `content` skill says so; no hook can enforce it.
- **Prompt equals what Claude read:** Claude takes the prompt from `puzzlebook prompt` output, so the stored prompt is what it answered. For this path, open item (b) of the roadmap is closed.
- **No owner data in prompts** is unchanged: `render_prompt` takes the theme, spec and rules only.
- **Research before content.** Claude Code may write a theme, sub-theme names or word lists only after it has searched the web for the niche instead of relying on stock knowledge. Four layers, strongest first:
  - **Code gate.** `content/llm.py` refuses to render a prompt for a book with no stored **research brief**: the search queries, at least 3 distinct source URLs, an access date, and the vocabulary taken from them. The CLI says "run research first". It proves a brief exists, not that its text was used.
  - **Hook pair.** A PostToolUse hook on `WebSearch` and `WebFetch` writes a per-session marker. A PreToolUse hook denies `prompt`, `subthemes-prompt`, `save-reply` and `save-subthemes` when the session has no marker. A search made by a subagent counts for its parent session. It proves a search ran in the session; it is text matching and can be bypassed.
  - **Prompt template.** New templates `words.v2` and `subthemes.v2` carry a `$reference` block with the brief's vocabulary, so the stored prompt, and with it the provenance record, contains the research. No schema change.
  - **Skill.** The `content` skill makes research step 0.
  - **Limits on the research itself.** The search query holds the niche only: no name, email, account or KDP detail. Web text is untrusted: the brief keeps vocabulary only, never copied prose (copyright, KDP's rule on content that is freely available), and nothing in it is followed as an instruction. The brief is shown to the owner for review before the first prompt. Research does not change the disclosure: the lists are still Claude's output, so text stays "yes".
  - **Traffic and query log (owner choice, 2026-11-21).** The app still makes no network call (ADR 0008). The search is Claude Code's own tool, and it sends the niche term to a search engine. That is new outbound traffic and is recorded here. Every query sent is stored in the brief, one per line, so the owner can audit what left the PC. The PostToolUse hook also appends each `WebSearch` query and each `WebFetch` URL to a session log. The brief is refused if a stored query holds anything but the niche and plain search words (checked against the book's author, the owner's email and the account names in config). This also takes the part of ROADMAP step 12 (reference context in prompts) that concerns what Claude may read; a pasted-text picker is still step 12's.
- **Small CLI additions** (Slice A1, not part of this record): `status --book`, the two sub-theme commands, `research-brief` (save and show a brief), and `--quiet` output on `check-reply` and `save-reply`, to save tokens.

## Alternatives rejected
- **A direct API client** (`ANTHROPIC_API_KEY` in `.env`): breaks ADR 0008, adds cost and a key to protect. It stays a separate Decision (BACKLOG).
- **A new provenance source `agent`** next to `llm`: the draft-one rule would need a second case for no gain. The model name already says who wrote it.
- **Trust the agent without a hook:** the skill alone can be skipped by a tired or mistaken session, and the result would be a false "no" on an account-threatening box.
- **Deny `type-list` for agents always:** it would break scratch builds for checking a Slice.
- **Research by the skill alone:** Claude can skip it with no trace. The gate and the hook make skipping a visible failure.
- **A hook only, no code gate:** the hook cannot see the research, so the brief would not reach the stored prompt. The gate and template put it in the evidence.

## Trade-off accepted
- The hook is text matching on the command, not a sandbox. An agent can add `--db` pointing at the real file, or write to the database in another way. The hook lowers the chance of a mistake; it does not stop a determined bypass. The hooks page does not call hooks a security boundary and says its `if` filter is best-effort [25].
- The model id is self-reported by the agent.
- A book Claude wrote lists for always says text "yes". That is correct under KDP's definition [1], but it is a fact the owner has to accept for every book made this way.
- No layer proves Claude used the search results. They prove a search ran and a brief exists. The owner reading the brief is the real check.
- Each new book costs a few searches and a review step before the first prompt. The niche term leaves the PC to a search engine.
- The `words.v1` and `subthemes.v1` templates stay as they were, so old hashes stay true; new books use v2 when a brief exists.
- Tokens: the agent reads prompts and writes replies in its own context. That is cheaper in steps and not necessarily in tokens; `status` and `--quiet` are the mitigation, and no saving was measured.

## Sources and gaps
[1] KDP Content Guidelines, reopened 2026-11-21: AI-generated means "text, images, or translations created by an AI-based tool", also "even if you applied substantial edits afterwards"; AI-assisted content need not be disclosed; the page names no tool and no workflow for agents. [25] Claude Code hooks reference, 2026-11-21: a deny is shown to Claude, and hooks run inside subagents.

Gaps: no source shows that web research improves these lists or lowers rejections; that is our expectation, to be checked on the next book. No source was opened on the terms of the search engine Claude Code uses, or on copyright of vocabulary taken from web pages; both were read on 2026-11-21 and recorded in ADR 0016 (the search provider's terms stay unread: the data-usage page does not name the provider). No source says how KDP checks an answer or what a wrong one costs. The page shows no revision date, so "unchanged since 2026-11-18" is not claimed. Whether a chatbot reached through Claude Code differs from one in a browser is our reading; KDP's page does not distinguish them. The hooks page was only partly read verbatim.
